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
  结合 taskState 各节点状态与页面展示判断）。
"""
from __future__ import annotations

import datetime
import hashlib
import random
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


class WorkflowPollTimeout(TimeoutError):
    """轮询在超时时间内仍未离开处理中状态。"""


def _md5_upper(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest().upper()


def _nonce() -> str:
    return "".join(random.sample(string.ascii_letters + string.digits, 36))


def _timestamp() -> str:
    return str(int(time.time()))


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
            raise RuntimeError(
                "缺少接口登录账号或密码：请在仓库根目录 .env 设置 "
                "BOOKLN_API_ACCOUNT / BOOKLN_API_PASSWORD，或通过环境变量提供"
            )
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
        if not result.get("success"):
            raise RuntimeError(
                "接口登录失败，请确认 .env 中 BOOKLN_API_ACCOUNT / BOOKLN_API_PASSWORD 有效"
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
        sleep: Callable[[float], None] = time.sleep,
        on_status: Callable[[dict[str, Any]], None] | None = None,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """轮询直到 workflowStatus 非 5，返回 (终态详情, 状态时间线)。"""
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
                    "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "workflowStatus": None,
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
                entry = {
                    "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "workflowStatus": detail.get("workflowStatus"),
                }
                history.append(entry)
                if on_status is not None:
                    on_status(entry)
                if not is_processing(entry["workflowStatus"]):
                    return detail, history
            elapsed = time.monotonic() - started
            if elapsed >= timeout:
                raise WorkflowPollTimeout(
                    f"轮询超时（{timeout} 秒），最后 workflowStatus="
                    f"{entry['workflowStatus']}，共查询 {len(history)} 次"
                )
            sleep(min(current_interval, timeout - elapsed))
            current_interval = min(current_interval * 2, max_interval)
