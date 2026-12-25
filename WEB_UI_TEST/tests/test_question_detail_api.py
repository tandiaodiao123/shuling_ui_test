# WEB_UI_TEST/tests/test_question_detail_api.py
"""题目合成状态查询辅助的纯函数/轮询逻辑单元测试（零网络、零浏览器）。

覆盖：
- 从题目编辑页 URL 提取 id / idSign 等参数
- sign_params 的签名字段与签名计算
- workflowStatus == 5 处理中判据
- 轮询在非 5 时停止、处理中按退避间隔等待、超时抛错

说明：真实查询接口/UI 合成状态验证仍以 Playwright MCP 实测为准，本文件仅验证
辅助代码本身。
"""
import hashlib

import pytest
import requests

from utils.question_detail_api import (
    WORKFLOW_STATUS_PROCESSING,
    QuestionDetailClient,
    WorkflowPollTimeout,
    classify_terminal_state,
    extract_question_params,
    is_processing,
    sign_params,
)

SAMPLE_URL = (
    "https://www-daily.yuntim.com/bizmodule/aiTutorWeb/questionReview.htm"
    "?id=8457&idSign=8457_1797819122000_FAECF7&subject=1&stage=1&mode=editor"
)


class _StubClient(QuestionDetailClient):
    """固定返回预设 workflowStatus 序列的桩客户端。"""

    def __init__(self, statuses):
        super().__init__(session=object())
        self._statuses = list(statuses)
        self.queries = []

    def query_detail(self, question_id, id_sign):
        self.queries.append((question_id, id_sign))
        status = self._statuses.pop(0)
        if isinstance(status, Exception):
            raise status
        if isinstance(status, dict):
            detail = dict(status)
            detail.setdefault("id", question_id)
            return detail
        return {"workflowStatus": status, "id": question_id}


def test_extract_question_params_from_editor_url():
    """从题目编辑页 URL 提取 id / idSign 等参数。"""
    params = extract_question_params(SAMPLE_URL)
    assert params["id"] == "8457"
    assert params["id_sign"] == "8457_1797819122000_FAECF7"
    assert params["subject"] == "1"
    assert params["stage"] == "1"
    assert params["mode"] == "editor"


def test_extract_question_params_missing_keys():
    """URL 不含 id / idSign 时返回 None，由调用方判断缺失。"""
    params = extract_question_params("https://example.com/page.htm?mode=editor")
    assert params["id"] is None
    assert params["id_sign"] is None


def test_sign_params_contains_signing_fields():
    """sign_params 追加 v/_nonce/_timestamp/_sign 且签名可复算。"""
    params = sign_params({"id": 8457, "idSign": "8457_1797819122000_FAECF7"})
    assert params["v"] == 2
    assert len(params["_nonce"]) == 36
    assert len(params["_timestamp"]) == 10
    sign = params.pop("_sign")
    assert len(sign) == 20 and sign == sign.upper()
    raw = "".join(
        f"{value}{key}" for key, value in sorted(params.items(), key=lambda item: item[0])
    )
    assert hashlib.md5(raw.encode("utf-8")).hexdigest().upper()[:20] == sign


def test_is_processing_only_status_5():
    """只有 workflowStatus == 5 视为处理中。"""
    assert is_processing(WORKFLOW_STATUS_PROCESSING) is True
    assert is_processing("5") is True
    assert is_processing(1) is False
    assert is_processing(6) is False


def test_is_processing_rejects_invalid_status():
    """workflowStatus 缺失/非法时报错，避免误判为终态。"""
    with pytest.raises(ValueError):
        is_processing(None)


def test_wait_until_finished_stops_on_non_5_with_backoff():
    """轮询遇到非 5 立即停止，处理中按 30s→60s 退避。"""
    client = _StubClient([5, 5, 1])
    sleeps = []
    detail, history = client.wait_until_finished(
        "8457",
        "8457_1797819122000_FAECF7",
        interval=30,
        max_interval=60,
        timeout=600,
        sleep=sleeps.append,
    )
    assert detail["workflowStatus"] == 1
    assert [entry["workflowStatus"] for entry in history] == [5, 5, 1]
    assert sleeps == [30, 60]


def test_wait_until_finished_raises_on_timeout():
    """始终处理中且已超时，抛 WorkflowPollTimeout。"""
    client = _StubClient([5])
    with pytest.raises(WorkflowPollTimeout):
        client.wait_until_finished(
            "8457",
            "8457_1797819122000_FAECF7",
            interval=30,
            timeout=0,
            sleep=lambda seconds: None,
        )


def test_wait_until_finished_retries_transient_network_error():
    """单次网络抖动记录后继续轮询，恢复后正常返回终态。"""
    client = _StubClient([requests.ConnectionError("boom"), 1])
    sleeps = []
    detail, history = client.wait_until_finished(
        "8457",
        "8457_1797819122000_FAECF7",
        interval=30,
        timeout=600,
        sleep=sleeps.append,
    )
    assert detail["workflowStatus"] == 1
    assert history[0]["workflowStatus"] is None
    assert "boom" in history[0]["error"]
    assert [entry["workflowStatus"] for entry in history] == [None, 1]
    assert sleeps == [30]


def _detail(status=1, task_id=16780, final="success", node_states=None):
    """构造与真实 queryDetailById.do 返回同形的精简详情。"""
    node_states = node_states or {"script": "success", "tts": "success"}
    return {
        "workflowStatus": status,
        "taskId": task_id,
        "status": 1,
        "sellerAuditStatus": 1,
        "taskState": {
            "explanationState": {
                name: {"state": state, "errMsg": "合成失败" if state == "fail" else ""}
                for name, state in node_states.items()
            },
            "finalState": {
                "state": final,
                "errMsg": "节点失败" if final == "fail" else "",
            },
        },
    }


def test_classify_terminal_state_success():
    """finalState=success 且节点全部成功时归类 success。"""
    summary = classify_terminal_state(_detail())
    assert summary["outcome"] == "success"
    assert summary["finalState"] == "success"
    assert summary["failedNodes"] == []
    assert summary["pendingNodes"] == []


def test_classify_terminal_state_failed_node():
    """非 5 但存在失败节点时归类 failed，不能当成功。"""
    summary = classify_terminal_state(_detail(final="fail", node_states={"script": "success", "tts": "fail"}))
    assert summary["outcome"] == "failed"
    assert [item["node"] for item in summary["failedNodes"]] == ["tts"]
    assert "合成失败" in summary["failedNodes"][0]["errMsg"]


def test_classify_terminal_state_pending_nodes():
    """非 5 但仍有 todo 节点时归类 pending，提示回 UI 核实。"""
    summary = classify_terminal_state(_detail(final="", node_states={"script": "success", "tts": "todo"}))
    assert summary["outcome"] == "pending"
    assert [item["node"] for item in summary["pendingNodes"]] == ["tts"]


def test_classify_terminal_state_unknown_without_task_state():
    """无 taskState 时非 5 不能判成功，归类 unknown。"""
    summary = classify_terminal_state({"workflowStatus": 1, "taskId": 16780})
    assert summary["outcome"] == "unknown"


def test_wait_ignores_stale_previous_task_id():
    """接口仍返回触发前旧 taskId 时，即使非 5 也继续等待新任务落库。"""
    client = _StubClient(
        [
            _detail(status=1, task_id=16779, final="success"),
            _detail(status=5, task_id=16780, final=""),
            _detail(status=1, task_id=16780, final="success"),
        ]
    )
    sleeps = []
    detail, history = client.wait_until_finished(
        "8457",
        "8457_1797819122000_FAECF7",
        interval=30,
        timeout=600,
        previous_task_id="16779",
        sleep=sleeps.append,
    )
    assert detail["taskId"] == 16780
    assert [entry["taskId"] for entry in history] == [16779, 16780, 16780]
    assert history[0].get("stale") is True
    assert sleeps == [30, 60]


def test_wait_raises_after_three_consecutive_network_errors():
    """连续 3 次网络失败才中断，不无限重试。"""
    client = _StubClient(
        [
            requests.ConnectionError("boom-1"),
            requests.ConnectionError("boom-2"),
            requests.ConnectionError("boom-3"),
        ]
    )
    with pytest.raises(RuntimeError, match="连续 3 次"):
        client.wait_until_finished(
            "8457",
            "8457_1797819122000_FAECF7",
            interval=30,
            timeout=600,
            sleep=lambda seconds: None,
        )
