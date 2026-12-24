# tests/web/test_question_detail_api.py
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
