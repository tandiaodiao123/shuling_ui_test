# 合成类测试点执行流程（题目生成 / 重新合成）

本文是 `CONVENTIONS.md` 第 12 节的展开说明，回答两个问题：
1. 拿到小帅的测试点后，**在流水线哪个环节**触发“UI 触发合成 + 接口轮询 + 回 UI 验收”；
2. 轮询辅助代码怎么用、怎么判终态、留哪些证据。

## 1. 先给测试点打标：哪些属于「合成依赖」

拿到小帅的测试点后，逐条判断“结果是否只有异步任务跑完才能看到”，满足任一条即标 `[合成依赖]`：

- 断言对象是任务产出节点：讲稿、口播文稿、板书、音频、答案回填、题干高亮、latex 修复、提问生成、结构化解析等；
- 断言对象是生成/重新合成后的题目内容、内部审核状态、讲稿差异、任务完成弹窗；
- 断言某个数据必须由题目生成/重新合成流程产出（如待商家选题前的 AI 讲题内容）。

以下**不标**合成依赖：列表筛选/排序/分页、页面布局与文案入口、只读详情、上传/选择素材等不依赖任务产出的动作。

> 原则：同一个测试点不要拆成“触发合成”和“看结果”两条用例。一条用例完整走完
> **触发 → 等待 → 终态验收**，等待是这条用例内部的步骤，不单独计用例，也不算独立测试点。

## 2. 在标准流水线中的触发环节

| 流水线步骤 | 是否触发轮询 | 做什么 |
|---|---|---|
| 1 接任务 | 否 | 把测试点标记 `[合成依赖]`，写清触发入口、要勾选的节点、预期终态；缺 URL/账号/环境按原规则先列缺项 |
| 2 预检仓库 | 否（仅准备） | 确认 `config.py` 的 `BOOKLN_API_*` 已由 `.env` 或环境变量提供、`WEB_UI_TEST/state.json` 可用；确认 `WEB_UI_TEST/scripts/query_question_status.py` 可运行 |
| 3 MCP 实测 —— **执行到该用例的“触发合成”动作时** | **是，唯一触发点** | 顺序固定：① 先查基线 taskId → ② UI 触发并截图弹窗 → ③ 起轮询等待 → ④ 终态回 UI 验收并截图 |
| 3 其他不依赖合成的用例 | 否 | 等待期间可并行执行，但不得对同一题目重复触发，不得改动该题数据 |
| 4 出报告 | 否 | 分别记录排队时长、处理时长、是否人工调过优先级；区分“接口到终态”与“UI 验收通过” |
| 5 脚本沉淀 | 仅已通过用例 | 复用 `WEB_UI_TEST/utils/question_detail_api.py`；不把 20~30 分钟真实等待塞进默认 pytest 执行路径 |

**一句话：触发点是标准流水线第 3 步（Playwright MCP 实测）里，点下“确认重新合成/生成”的前后——触发前记基线 taskId，触发后立即转接口轮询，终态再回 UI 断言。** 不要等整批用例跑完再补查，也不要用接口结果代替 UI 验收。

## 3. 单条用例内部时序

```mermaid
sequenceDiagram
    participant M as Playwright MCP
    participant UI as 题目编辑页
    participant CLI as query_question_status.py
    participant API as queryDetailById.do
    M->>CLI: 触发前查询基线
    CLI->>API: queryDetailById
    API-->>CLI: 旧 taskId + workflowStatus
    M->>UI: 重新合成/生成 → 勾选节点 → 确认
    UI-->>M: 弹窗「任务正在生成中…」（节点、推送时间）
    M->>M: 截图 step1/step2
    M->>CLI: --wait --previous-task-id 旧taskId --json --save-timeline
    loop 30s 起、60s 封顶、总超时 30min
        CLI->>API: queryDetailById
        API-->>CLI: workflowStatus / taskId / taskState
    end
    CLI-->>M: 终态 detail + outcome + 时间线
    M->>UI: 点「刷新进度」
    UI-->>M: 弹窗关闭/报错 + 题目内容/进度节点
    M->>M: 截图 + 保存 network JSON
```

## 4. 命令与操作

```bash
# ① 触发前：先记基线 taskId（不带 --wait）
python3 WEB_UI_TEST/scripts/query_question_status.py "<题目编辑页URL>"

# ② 用 Playwright MCP 在页面触发「重新合成/生成」：
#    勾选节点 → 确认 → 截图「任务正在生成中…」弹窗（节点 + 推送时间）

# ③ 轮询等待到新 taskId 且 workflowStatus 非 5，时间线留证
python3 WEB_UI_TEST/scripts/query_question_status.py "<题目编辑页URL>" --wait \
  --previous-task-id <基线taskId> \
  --json --save-timeline evidence/<CASE>-poll-timeline.jsonl

# ④ 回到页面点「刷新进度」，断言弹窗关闭/报错与题目实际内容，截图并保留 network 响应
```

- `--previous-task-id`：触发前记录的旧 taskId。接口仍返回旧 taskId 时，即使 `workflowStatus` 非 5 也继续等待，避免新任务尚未落库就误判完成；时间线会标 `"stale": true`。
- `--json`：最终结果（outcome + summary + detail + history）输出为 JSON，便于留证与二次判断；等待过程日志走 stderr。
- `--save-timeline`：每轮写一行 JSONL，结束追加 `final` / `timeout` / `error` 记录；进程被中断也保留已等待证据。
- 退出码：`0` 已到终态；`1` 超时/查询失败；`2` URL 缺 `id`/`idSign`；`3` 接口账号缺失或登录失败；`4` 终态归类为 `failed`。

## 5. 终态判定

`workflowStatus != 5` 只代表“不在处理中”，**不等于成功**。结合 helper 的 `outcome` 与 UI 判断：

| 接口结果 | UI 结果 | 结论 |
|---|---|---|
| `workflowStatus == 5` | — | 仍在处理，继续等，不判定 |
| 非 5，但 `taskId` 仍是触发前旧值（`stale`） | 弹窗仍显示生成中/未开始 | 新任务尚未落库或仍在排队，继续等；超过 10~15 分钟记录 taskId 去查调度/优先级 |
| 非 5 + 新 `taskId` + `outcome=success` | 刷新后弹窗关闭，题目内容/节点符合预期 | **通过** |
| `outcome=failed`（`finalState` 失败或节点 `fail`/`errMsg` 非空） | 弹窗仍报错或内容异常 | **失败**，记录 taskId、失败节点、errMsg |
| `outcome=pending` / `unknown` | 内容不完整或无法判断 | **待确认**，回 UI 核实，不得写通过 |
| 30 分钟超时 | — | **阻塞**：附时间线、taskId、优先级与排队时长 |

## 6. 证据清单

按顺序保留，文件名带用例编号：

1. 触发弹窗截图：勾选的节点、推送时间；
2. `poll-timeline.jsonl`：每轮时间戳 + taskId + workflowStatus（含 error/stale/final）；
3. 终态 JSON（`--json` 输出或接口响应摘要）：`workflowStatus`、`taskId`、`taskState.finalState`、各节点 state/errMsg；
4. 回 UI 点「刷新进度」后的页面截图 + 对应 network（`queryDetailById.do`）；
5. 耗时拆分：排队时长（提交 → 开始处理）、处理时长（开始 → 终态）、是否人工调优先级。

## 7. 已踩过的环境注意点（2026-12-24 实测，taskId=16780）

- **排队不等于处理慢**：默认优先级 100 时提交后 42 分钟仍是「未处理/未开始」，人工把优先级调到 1000 后立即开始，实际处理约 3 分 47 秒。超时先查后台任务状态/优先级，不要直接判产品失败；结论必须注明是否人工调过优先级，不能当默认性能。
- **浏览器 Local Network Access**：首次确认重新合成报「上传失败，请重试」，network 显示 `getMediaFileUploadInfo.do` 的 `CORS: LocalNetworkAccessPermissionDenied`（域名解析到内网 IP）。这是 MCP 浏览器策略，不是产品缺陷；授予 `local-network-access` 后重试即可。
- **瞬时断连**：轮询会遇到 `RemoteDisconnected`，helper 连续 3 次才中断；时间线保留 error 记录，恢复后继续，不因一次抖动判阻塞。
- **弹窗只是中间态**：不到终态不能截图当通过；终态必须回 UI 点「刷新进度」确认弹窗关闭和题目内容更新。

## 8. 脚本沉淀边界

- 只沉淀最终报告中 `通过` 的合成类用例；失败/阻塞/待确认/未执行逐条写未沉淀原因。
- 等待与取证步骤留在 MCP 实测流程；脚本复用 `WEB_UI_TEST/utils/question_detail_api.py` 的函数，不重复实现签名与轮询。
- 真实合成等待耗时长，默认 `pytest` 套件只保留零网络的单元测试（`WEB_UI_TEST/tests/test_question_detail_api.py`）；需要真实轮询的脚本必须显式单独执行，不进默认收集执行路径。
