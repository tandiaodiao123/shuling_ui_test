# query_question_status.py
"""查询题目编辑页当前的合成状态（workflowStatus）。

用法：
    python3 query_question_status.py "<题目编辑页 URL>"
    python3 query_question_status.py "<题目编辑页 URL>" --wait

说明：
- workflowStatus == 5 为处理中，非 5 为不在处理中（不等于成功）。
- 接口查询只用于异步任务的等待与取证；需求验证仍以 Playwright MCP 的 UI 实测为准。
"""
import argparse
import sys

from utils.question_detail_api import (
    POLL_INTERVAL_SECONDS,
    POLL_TIMEOUT_SECONDS,
    QuestionDetailClient,
    WorkflowPollTimeout,
    extract_question_params,
    is_processing,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="查询题目合成状态（workflowStatus）")
    parser.add_argument("url", help="题目编辑页 URL（含 id 与 idSign）")
    parser.add_argument("--wait", action="store_true", help="处理中时持续轮询直到非 5")
    parser.add_argument(
        "--interval", type=float, default=POLL_INTERVAL_SECONDS, help="首次轮询间隔（秒）"
    )
    parser.add_argument(
        "--timeout", type=float, default=POLL_TIMEOUT_SECONDS, help="轮询总超时（秒）"
    )
    args = parser.parse_args()

    params = extract_question_params(args.url)
    if not params["id"] or not params["id_sign"]:
        print("URL 中缺少 id 或 idSign，请从题目编辑页地址栏复制完整链接", file=sys.stderr)
        return 2

    client = QuestionDetailClient()
    try:
        client.login()
        if args.wait:
            detail, _ = client.wait_until_finished(
                params["id"],
                params["id_sign"],
                interval=args.interval,
                timeout=args.timeout,
                on_status=lambda entry: print(
                    f"[{entry['time']}] workflowStatus={entry['workflowStatus']}",
                    flush=True,
                ),
            )
        else:
            detail = client.query_detail(params["id"], params["id_sign"])
    except WorkflowPollTimeout as exc:
        print(f"轮询超时：{exc}", file=sys.stderr)
        return 1
    except (RuntimeError, ValueError) as exc:
        print(f"查询失败：{exc}", file=sys.stderr)
        return 1

    status = detail.get("workflowStatus")
    state = "处理中" if is_processing(status) else "不在处理中"
    print(
        f"id={params['id']} workflowStatus={status}（{state}）"
        f" taskId={detail.get('taskId')} status={detail.get('status')}"
        f" sellerAuditStatus={detail.get('sellerAuditStatus')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
