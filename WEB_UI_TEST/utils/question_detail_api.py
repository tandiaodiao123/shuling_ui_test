# utils/question_detail_api.py
"""题目编辑页合成状态查询（/aiExplainQuestion/queryDetailById.do）辅助。

用途：题目生成 / 重新合成是异步长任务（可能 20 分钟左右），接口轮询只用于
等待与取证；需求验证仍以 Playwright MCP 在 UI 上真实操作为准，接口结果不能
单独作为需求通过依据。

约定（2026-12-24 大喜确认）：
- 题目编辑页 URL 形如 questionReview.htm?id=<id>&idSign=<idSign>&subject=..&stage=..&mode=..
- 查询接口 POST QUESTION_DETAIL_API_URL，参数 id、idSign，并附 sign 生成的
  v / _nonce / _timestamp / _sign；
- workflowStatus == 5 表示处理中；非 5 表示已不在处理中（不等于成功，终态还需
  结合 taskState 各节点状态与页面展示判断）；
- 触发新合成前先记录旧 taskId，轮询时传 previous_task_id，避免新任务尚未落库时
  读到旧任务的终态而提前结束。
"""
from __future__ import annotations

import datetime
import hashlib
import secrets
import string
import time
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

import requests
import urllib3

from config import (
    BOOKLN_API_ACCOUNT,
    BOOKLN_API_LOGIN_URL,
    BOOKLN_API_PASSWORD,
    QUESTION_DETAIL_API_URL,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

WORKFLOW_STATUS_PROCESSING = 5
POLL_INTERVAL_SECONDS = 30
POLL_MAX_INTERVAL_SECONDS = 60
POLL_TIMEOUT_SECONDS = 30 * 60
LOGIN_APP_TYPE = 3
MAX_CONSECUTIVE_ERRORS = 3

FAILED_NODE_STATES = {"fail", "failed", "error", "exception"}
PENDING_NODE_STATES = {"", "todo", "doing", "processing", "wait", "waiting", "init", "pending"}
OK_NODE_STATES = {"success", "ignore"}
_NONCE_ALPHABET = string.ascii_letters + string.digits


class WorkflowPollTimeout(TimeoutError):
    """轮询在超时时间内仍未离开处理中状态。"""


class MissingCredentialsError(RuntimeError):
    """缺少接口登录账号/密码（.env 或环境变量）。"""


class LoginFailedError(RuntimeError):
    """接口登录失败（账号/密码无效或服务异常）。"""


def _md5_upper(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest().upper()


def _nonce() -> str:
    return "".join(secrets.choice(_NONCE_ALPHABET) for _ in range(36))


def _timestamp() -> str:
    return str(int(time.time()))


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def sign_params(parameter: dict[str, Any]) -> dict[str, Any]:
    """按接口要求追加 v/_nonce/_timestamp 并生成 _sign（20 位大写）。"""
    parn = dict(parameter)
    parn["v"] = 2
    parn["_nonce"] = _nonce()
    parn["_timestamp"] = _timestamp()
    ordered = sorted(parn.items(), key=lambda item: item[0])
    raw = "".join(f"{value}{key}" for key, value in ordered)
    parn["_sign"] = _md5_upper(raw)[:20]
    return parn


def extract_question_params(url: str) -> dict[str, str | None]:
    """从题目编辑页 URL 提取 id / idSign 等查询参数。"""
    query = parse_qs(urlparse(url).query)

    def _first(key: str) -> str | None:
        values = query.get(key)
        return values[0] if values else None

    return {
        "id": _first("id"),
        "id_sign": _first("idSign"),
        "subject": _first("subject"),
        "stage": _first("stage"),
        "mode": _first("mode"),
    }


def is_processing(workflow_status: Any) -> bool:
    """workflowStatus == 5 为处理中；缺失或非法值直接报错，避免误判。"""
    try:
        return int(workflow_status) == WORKFLOW_STATUS_PROCESSING
    except (TypeError, ValueError) as exc:
        raise ValueError(f"workflowStatus 非法: {workflow_status!r}") from exc


def _task_groups(detail: dict[str, Any]) -> dict[str, dict[str, Any]]:
    task_state = detail.get("taskState")
    if not isinstance(task_state, dict):
        return {}
    return {
        name: nodes
        for name, nodes in task_state.items()
        if name != "finalState" and isinstance(nodes, dict)
    }


def classify_terminal_state(detail: dict[str, Any]) -> dict[str, Any]:
    """把接口详情归类为 processing / success / failed / pending / unknown。

    非 5 只表示“不在处理中”，不等于成功：
    - finalState.state 为失败态，或任意节点处于失败态（含非成功节点的 errMsg）→ failed；
    - finalState.state == success → success；
    - 还有节点处于 todo/空 等未完成态 → pending（非 5 但结果不完整，需继续核实）；
    - 无 finalState 时，节点全部 success/ignore 且至少一个 success → success；
    - 其余 → unknown（需回 UI 核实，不能判通过）。
    """
    workflow_status = detail.get("workflowStatus")
    try:
        processing = int(workflow_status) == WORKFLOW_STATUS_PROCESSING
    except (TypeError, ValueError):
        processing = False

    groups = _task_groups(detail)
    nodes: dict[str, dict[str, dict[str, Any]]] = {}
    failed_nodes: list[dict[str, Any]] = []
    pending_nodes: list[dict[str, Any]] = []
    states: list[str] = []

    for group_name, group_nodes in groups.items():
        nodes[group_name] = {}
        for node_name, node in group_nodes.items():
            if not isinstance(node, dict):
                continue
            state = str(node.get("state") or "").strip().lower()
            err_msg = str(node.get("errMsg") or "").strip()
            nodes[group_name][node_name] = {"state": state, "errMsg": err_msg}
            states.append(state)
            item = {"group": group_name, "node": node_name, "state": state, "errMsg": err_msg}
            if state in FAILED_NODE_STATES or (err_msg and state not in OK_NODE_STATES):
                failed_nodes.append(item)
            elif state in PENDING_NODE_STATES:
                pending_nodes.append(item)

    task_state = detail.get("taskState")
    final_raw = task_state.get("finalState") if isinstance(task_state, dict) else None
    if isinstance(final_raw, dict):
        final_state = str(final_raw.get("state") or "").strip().lower()
        final_err = str(final_raw.get("errMsg") or "").strip()
    else:
        final_state = str(final_raw or "").strip().lower()
        final_err = ""

    if processing:
        outcome = "processing"
    elif final_state in FAILED_NODE_STATES or failed_nodes:
        outcome = "failed"
    elif final_state == "success":
        outcome = "success"
    elif pending_nodes:
        outcome = "pending"
    elif final_state:
        outcome = "unknown"
    elif states and all(state in OK_NODE_STATES for state in states) and "success" in states:
        outcome = "success"
    else:
        outcome = "unknown"

    return {
        "outcome": outcome,
        "workflowStatus": workflow_status,
        "taskId": detail.get("taskId"),
        "finalState": final_state,
        "finalErrMsg": final_err,
        "nodes": nodes,
        "failedNodes": failed_nodes,
        "pendingNodes": pending_nodes,
    }


class QuestionDetailClient:
    """登录 daily 账号并查询题目详情 / 轮询合成状态。"""

    def __init__(
        self,
        session: requests.Session | None = None,
        *,
        api_url: str = QUESTION_DETAIL_API_URL,
        login_url: str = BOOKLN_API_LOGIN_URL,
        timeout: int = 30,
    ):
        self.session = session or requests.Session()
        self.api_url = api_url
        self.login_url = login_url
        self.timeout = timeout

    def login(self) -> None:
        """用 .env / 环境变量中的测试账号获取接口 cookie（不写死在代码里）。"""
        if not BOOKLN_API_ACCOUNT or not BOOKLN_API_PASSWORD:
            raise MissingCredentialsError(
                "缺少接口登录账号或密码：请在仓库根目录 .env（可从 .env.example 复制）"
                "或环境变量设置 BOOKLN_API_ACCOUNT / BOOKLN_API_PASSWORD"
                "（CI 用 Secrets 注入环境变量）"
            )
        try:
            resp = self.session.post(
                self.login_url,
                data={
                    "name": BOOKLN_API_ACCOUNT,
                    "appType": LOGIN_APP_TYPE,
                    "pwd": BOOKLN_API_PASSWORD,
                },
                timeout=self.timeout,
                verify=False,
            )
            resp.raise_for_status()
            result = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise LoginFailedError(f"接口登录请求失败: {exc}") from exc
        if not result.get("success"):
            raise LoginFailedError(
                "接口登录失败，请确认 .env 或环境变量中 BOOKLN_API_ACCOUNT / BOOKLN_API_PASSWORD 有效"
            )

    def query_detail(self, question_id: Any, id_sign: str) -> dict[str, Any]:
        """查询单个题目详情，返回 data 字段。"""
        payload = sign_params({"id": question_id, "idSign": id_sign})
        resp = self.session.post(
            self.api_url, data=payload, timeout=self.timeout, verify=False
        )
        resp.raise_for_status()
        result = resp.json()
        if not result.get("success"):
            message = result.get("message") or result.get("msg") or "unknown"
            raise RuntimeError(f"查询题目详情失败: {message}")
        data = result.get("data")
        return data if isinstance(data, dict) else {}

    def query_by_url(self, page_url: str) -> dict[str, Any]:
        """从题目编辑页 URL 提取 id/idSign 后查询详情。"""
        params = extract_question_params(page_url)
        if not params["id"] or not params["id_sign"]:
            raise ValueError("URL 中缺少 id 或 idSign")
        return self.query_detail(params["id"], params["id_sign"])

    def wait_until_finished(
        self,
        question_id: Any,
        id_sign: str,
        *,
        interval: float = POLL_INTERVAL_SECONDS,
        max_interval: float = POLL_MAX_INTERVAL_SECONDS,
        timeout: float = POLL_TIMEOUT_SECONDS,
        previous_task_id: str | int | None = None,
        sleep: Callable[[float], None] = time.sleep,
        on_status: Callable[[dict[str, Any]], None] | None = None,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """轮询直到 workflowStatus 非 5，返回 (终态详情, 状态时间线)。

        previous_task_id 为触发新合成前记录的旧 taskId；若接口仍返回该旧 taskId，
        说明新任务尚未落库，即使 workflowStatus 非 5 也继续等待，避免提前收尾。
        """
        started = time.monotonic()
        history: list[dict[str, Any]] = []
        current_interval = interval
        consecutive_errors = 0
        while True:
            try:
                detail = self.query_detail(question_id, id_sign)
            except requests.RequestException as exc:
                # 网络抖动：记录并重试，连续失败达到上限才中断
                consecutive_errors += 1
                entry = {
                    "time": _now(),
                    "workflowStatus": None,
                    "taskId": None,
                    "error": str(exc),
                }
                history.append(entry)
                if on_status is not None:
                    on_status(entry)
                if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                    raise RuntimeError(
                        f"轮询连续 {consecutive_errors} 次请求失败: {exc}"
                    ) from exc
            else:
                consecutive_errors = 0
                task_id = detail.get("taskId")
                stale = previous_task_id is not None and str(task_id) == str(previous_task_id)
                entry = {
                    "time": _now(),
                    "workflowStatus": detail.get("workflowStatus"),
                    "taskId": task_id,
                }
                if stale:
                    entry["stale"] = True
                    entry["note"] = f"taskId 仍为旧任务 {task_id}，等待新任务落库"
                history.append(entry)
                if on_status is not None:
                    on_status(entry)
                if not stale and not is_processing(entry["workflowStatus"]):
                    return detail, history
            elapsed = time.monotonic() - started
            if elapsed >= timeout:
                raise WorkflowPollTimeout(
                    f"轮询超时（{timeout} 秒），最后 taskId={entry.get('taskId')} "
                    f"workflowStatus={entry.get('workflowStatus')}，共查询 {len(history)} 次"
                )
            sleep(min(current_interval, timeout - elapsed))
            current_interval = min(current_interval * 2, max_interval)
