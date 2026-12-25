# query_question_status.py
"""查询题目编辑页当前的合成状态（workflowStatus / taskState）。

用法：
    python3 query_question_status.py "<题目编辑页 URL>"
    python3 query_question_status.py "<题目编辑页 URL>" --wait \
        --previous-task-id <触发前记录的 taskId> \
        --json --save-timeline evidence/poll-timeline.jsonl

说明：
- workflowStatus == 5 为处理中，非 5 为不在处理中（不等于成功）。
- --wait 轮询前先用不带 --wait 的命令记录基线 taskId；触发新合成后传入
  --previous-task-id，若接口仍返回旧 taskId 会继续等待，避免读到旧终态提前结束。
- 接口查询只用于异步任务的等待与取证；需求验证仍以 Playwright MCP 的 UI 实测为准。

退出码：0 已到终态；1 轮询超时/查询失败；2 URL 缺少 id 或 idSign；
        3 接口登录配置缺失或登录失败；4 终态归类为 failed。
"""
import argparse
import json
import sys
from pathlib import Path

WEB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = WEB_ROOT.parent
for _path in (REPO_ROOT, WEB_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from utils.question_detail_api import (
    POLL_INTERVAL_SECONDS,
    POLL_TIMEOUT_SECONDS,
    LoginFailedError,
    MissingCredentialsError,
    QuestionDetailClient,
    WorkflowPollTimeout,
    classify_terminal_state,
    extract_question_params,
    is_processing,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="查询题目合成状态（workflowStatus）")
    parser.add_argument("url", help="题目编辑页 URL（含 id 与 idSign）")
    parser.add_argument("--wait", action="store_true", help="处理中时持续轮询直到非 5")
    parser.add_argument(
        "--interval", type=float, default=POLL_INTERVAL_SECONDS, help="首次轮询间隔（秒）"
    )
    parser.add_argument(
        "--timeout", type=float, default=POLL_TIMEOUT_SECONDS, help="轮询总超时（秒）"
    )
    parser.add_argument(
        "--previous-task-id",
        default=None,
        help="触发新合成前记录的旧 taskId；旧 taskId 未变化时继续等待新任务落库",
    )
    parser.add_argument(
        "--json", action="store_true", help="最终结果以 JSON 输出到 stdout（适合留证/脚本）"
    )
    parser.add_argument(
        "--save-timeline",
        metavar="PATH",
        default=None,
        help="把轮询时间线按 JSONL 写入文件，并在结束时追加 final 记录",
    )
    return parser


def _print_terminal_summary(params, detail, summary) -> None:
    status = summary["workflowStatus"]
    try:
        state = "处理中" if is_processing(status) else "不在处理中"
    except ValueError:
        state = "状态缺失/非法"
    print(
        f"id={params['id']} workflowStatus={status}（{state}）"
        f" taskId={summary['taskId']} status={detail.get('status')}"
        f" sellerAuditStatus={detail.get('sellerAuditStatus')}"
    )
    final_state = summary["finalState"] or "无"
    print(
        f"终态归类：{summary['outcome']}（finalState={final_state}）"
        f" 失败节点 {len(summary['failedNodes'])} 个 / 待处理节点 {len(summary['pendingNodes'])} 个"
    )
    for item in summary["failedNodes"]:
        print(f"  失败节点：{item['group']}.{item['node']} state={item['state']} errMsg={item['errMsg']}")
    for item in summary["pendingNodes"]:
        print(f"  待处理节点：{item['group']}.{item['node']} state={item['state']!r}")
    if summary["outcome"] != "success":
        print("注意：非 5 不等于成功，需回 UI 点「刷新进度」并核对题目内容后再判定。")


def main() -> int:
    args = _build_parser().parse_args()
    params = extract_question_params(args.url)
    if not params["id"] or not params["id_sign"]:
        print("URL 中缺少 id 或 idSign，请从题目编辑页地址栏复制完整链接", file=sys.stderr)
        return 2

    timeline_path = Path(args.save_timeline) if args.save_timeline else None
    timeline_fp = None
    if timeline_path is not None:
        timeline_path.parent.mkdir(parents=True, exist_ok=True)
        timeline_fp = timeline_path.open("w", encoding="utf-8")

    def emit(entry: dict) -> None:
        if timeline_fp is not None:
            timeline_fp.write(json.dumps(entry, ensure_ascii=False) + "\n")
            timeline_fp.flush()
        if args.json:
            return
        if entry.get("error"):
            print(
                f"[{entry['time']}] 查询失败：{entry['error']}",
                file=sys.stderr,
                flush=True,
            )
        elif entry.get("stale"):
            print(
                f"[{entry['time']}] taskId={entry.get('taskId')} "
                f"workflowStatus={entry.get('workflowStatus')}（旧任务，等待新任务落库）",
                file=sys.stderr,
                flush=True,
            )
        else:
            print(
                f"[{entry['time']}] taskId={entry.get('taskId')} "
                f"workflowStatus={entry.get('workflowStatus')}",
                file=sys.stderr,
                flush=True,
            )

    def close_timeline(event: str | None = None, payload: dict | None = None) -> None:
        if timeline_fp is None:
            return
        if event is not None:
            timeline_fp.write(json.dumps({"event": event, **(payload or {})}, ensure_ascii=False) + "\n")
            timeline_fp.flush()
        timeline_fp.close()

    client = QuestionDetailClient()
    history = []
    try:
        client.login()
        if args.wait:
            detail, history = client.wait_until_finished(
                params["id"],
                params["id_sign"],
                interval=args.interval,
                timeout=args.timeout,
                previous_task_id=args.previous_task_id,
                on_status=emit,
            )
        else:
            detail = client.query_detail(params["id"], params["id_sign"])
            history = [
                {
                    "time": "",
                    "workflowStatus": detail.get("workflowStatus"),
                    "taskId": detail.get("taskId"),
                }
            ]
    except (MissingCredentialsError, LoginFailedError) as exc:
        close_timeline("error", {"outcome": "login_failed", "error": str(exc)})
        print(f"接口登录不可用：{exc}", file=sys.stderr)
        return 3
    except WorkflowPollTimeout as exc:
        close_timeline("timeout", {"error": str(exc)})
        print(f"轮询超时：{exc}", file=sys.stderr)
        return 1
    except (RuntimeError, ValueError, OSError) as exc:
        close_timeline("error", {"outcome": "query_failed", "error": str(exc)})
        print(f"查询失败：{exc}", file=sys.stderr)
        return 1

    summary = classify_terminal_state(detail)
    close_timeline("final", {"outcome": summary["outcome"], "detail": detail})
    if args.json:
        print(
            json.dumps(
                {
                    "id": params["id"],
                    "idSign": params["id_sign"],
                    "outcome": summary["outcome"],
                    "summary": summary,
                    "detail": detail,
                    "history": history,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        _print_terminal_summary(params, detail, summary)
    return 4 if summary["outcome"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
