# 书灵 AI UI 自动化 · 仓库编码约定

适用范围：本仓库全部 Python + pytest + Playwright 代码。
新增或修改代码前先读本文件；与本文冲突的写法以本文为准。
本文件是规范事实源，`欧拉` 的提示词只引用、不复制。

## 1. 目录结构

```
shuling_ui_test/
├── config.py             # 仓库共享配置（环境变量解析 / 根目录 .env / Web 配置）
├── .env.example          # Web / H5 共享环境变量模板
├── requirements.txt      # Web / H5 共享依赖
├── pytest.ini            # 仓库根 pytest 配置（可一次性收集两端用例）
├── CONVENTIONS.md        # 本文件
├── COVERAGE.md           # 用例 ID → 文件 → 函数 映射
├── WEB_UI_TEST/          # Web 自动化
│   ├── conftest.py       # Web fixture（登录态、merchant_page）
│   ├── pytest.ini        # 仅跑 Web 的 pytest 配置
│   ├── tests/            # Web 用例，test_<模块>_<功能>.py
│   ├── utils/            # Web 公共方法：iframe、新标签页、等待、登录、数据
│   ├── scripts/          # 登录态维护、状态校验、题目合成查询命令行
│   ├── docs/             # 报告模板与异步合成测试流程
│   └── state*.json       # 运行时登录态（不入库）
└── H5_UI_TEST/           # 移动端 H5 自动化
    ├── conftest.py       # H5 fixture（共享页面、失败截图）
    ├── settings.py       # H5 配置（复用根 config.py）
    ├── core/             # 基类、浏览器会话、登录态异常
    ├── pages/            # H5 页面对象
    ├── tests/            # H5 用例
    ├── scripts/          # 预览、扫码登录、导出 storageState
    └── artifacts/        # 运行产物，不入库
```

演进规则：**只有同一页面/方法被第二个文件复用时**，才抽到 `pages/` 或 `utils/`。不提前造框架，不为“整洁”重构已有脚本。

## 2. 命名

| 对象 | 规则 | 示例 |
|---|---|---|
| 测试文件 | `test_<模块>_<功能>.py` | `test_review_workbench.py` |
| 测试函数 | `test_<场景>_<预期>`，snake_case，中文场景写注释 | `test_open_question_type_dropdown` |
| 页面对象 | `<页面>Page`，文件 `<页面>_page.py` | `class ReviewPage` / `review_page.py` |
| 页面方法 | 用户视角动作，不用实现细节 | `open_shuling_ai()`、`select_question_type()` |
| fixture | session 级保留 `page`；新用例用函数级 `new_page` | — |
| 用例 ID | 常量或注释，形如 `CASE_WEB_001` | `# CASE_WEB_001：...` |

## 3. 定位

优先级：

1. `get_by_role(...)`
2. `get_by_label(...)` / `get_by_text(...)`（需要时加 `exact=True`）
3. `get_by_test_id(...)`
4. CSS

禁止：绝对 XPath、`nth-child` 长链、坐标点击、MCP 临时元素引用、依赖元素顺序的下标定位。

iframe：

```python
iframe = page.frame_locator("iframe")
iframe.get_by_role("combobox", name="题型").click()
```

跨 frame 不混用 locator；`frame_locator` 在函数内声明一次复用。

新标签页：

```python
with page.context.expect_page() as new_page_info:
    page.get_by_role("button", name="进入工作台").click()
workbench = new_page_info.value
workbench.wait_for_load_state("domcontentloaded")
```

## 4. 等待与断言

- 禁止把 `time.sleep()` / `wait_for_timeout()` 当主要等待手段；只可用于极短的 UI 动画兜底，且需注释原因。
- 优先 `expect(locator).to_be_visible(timeout=...)`、`to_have_text()`、`to_have_count()`、`to_contain_text()`。
- 页面跳转用 `page.wait_for_url("**/chat.htm")`；本项目首屏 `app.htm → chat.htm`，等 URL 不要等固定时长。
- **不用 `networkidle` 作为唯一判据**（站点有长轮询，可能长期不静默）。
- 每个测试函数至少一个业务断言；只点击不断言不计为通过。
- 断言业务结果（列表有数据、状态变更、文案正确），不用“元素可见”凑数。

## 5. 登录态

- 云协同 `state.json` 由 `WEB_UI_TEST/scripts/save_state.py` 人工登录生成；代码只引用 `config.STATE_FILE`。
- 云协同缺失时明确报错并提示人工执行 `WEB_UI_TEST/scripts/save_state.py`，**不自动登录、不代填验证码**。
- 禁止在代码、配置、注释、提交中出现 cookie、token、手机号、密码、验证码。
- `state.json` 不入库（见 `.gitignore`）。
- 商家后台（daily）入口配置在 `config.py` 的 `MERCHANT_*`；测试账号/密码放仓库根目录 `.env`（已被 `.gitignore` 忽略，模板见 `.env.example`），禁止提交 `.env` 与 `state_merchant.json`。
- 商家后台 `state_merchant.json` 由 `WEB_UI_TEST/scripts/save_merchant_state.py` 使用 `.env`/环境变量中的测试账号自动登录生成；`WEB_UI_TEST/conftest.py` 的 `merchant_page` 缺失或失效时会自动重新登录并刷新该文件（2026-12-21 大喜明确提供账号密码用于自动化脚本）。测试正文不得出现明文账号密码。
- H5 登录态、移动端配置与根目录 `.env` 共用加载；H5 专属配置在 `H5_UI_TEST/settings.py`。
- `.env` 是可选本地配置（不入库；模板 `.env.example`）；配置优先级为环境变量 > `.env` > `config.py`/`settings.py` 内置默认值。非敏感默认值已内置，没有 `.env` 也能运行默认/只读用例；`MERCHANT_*`/`BOOKLN_API_*` 等凭据缺失时，商家登录与题目详情接口必须快速失败并给出缺项错误，禁止用假值或空凭据兜底；CI 由 Secrets 注入环境变量或生成登录态文件。

## 6. 用例隔离

- 新用例用函数级 `new_page`：独立 context + 加载 `storage_state`，用完即关。
- 不依赖上一函数留下的页面状态；需要入口就自己 `goto`。
- 同一文件内可共享只读数据（常量、参数化列表），不共享可变页面状态。

## 7. 测试数据

- 数据集中放 `tests/data/` 或 `utils/data.py`，不散落魔法字符串（Web 在 `WEB_UI_TEST/`，H5 在 `H5_UI_TEST/`）。
- 新建数据带可识别前缀（如 `QA_AUTO_`）；需求允许时在使用后清理。
- 不操作与本次任务无关的业务数据；涉及删除、提交只对测试数据做。

## 8. 注释与证据

- 每个关键操作和断言前：`# CASE_WEB_001：打开题型下拉并校验选项`。
- 文件头可写覆盖清单，但不能替代步骤注释。
- 业务脚本不加截图命令；失败截图沿用 `conftest.py` 既有机制。
- 截图命名：`CASE_WEB_001-01-open-dropdown.png`，独立文件，不打包。

## 9. 提交与合入

- 提交说明：`test(web): 场景描述 [TASK-xxx]`；无任务号用需求名称。修复 CI 用 `fix(ci): ...`。
- 一个任务一个提交；只 `git add` 明确文件，**禁用 `git add -A`**。
- 推送前 `git fetch` + `git rebase origin/develop`；只合 `develop`，不 force push，不碰 `main`。
- 提交前检查 diff 是否含敏感信息与无关文件。
- 禁入提交：`state.json`、`reports/`、截图、日志、`.idea/`、`__pycache__/`。

## 10. 入库前自检

```bash
python -m compileall -q .
pytest --collect-only -q
```

两项必须通过才允许提交。真实冒烟默认不做；用户显式授权时最多跑一次新增文件，失败只记录、不进入排障循环。

## 11. 商家后台验证

- 需求只要提及「商家」相关场景（如商家后台入口、待商家选题、讲题制作状态、已选题量/剩余题量、商家额度、商家侧提交与回读等），必须实地调用商家后台验证，不得仅凭主站或云协同侧的表现下结论。
- 商家后台（daily）登录入口：`config.MERCHANT_LOGIN_URL`（`https://www-daily.bookln.cn/home/login.html`），登录态与云协同分开，走 `MERCHANT_STATE_FILE` 与既有 `WEB_UI_TEST/utils/merchant_auth` / `WEB_UI_TEST/conftest.merchant_page`，不另建登录机制、不写明文账号密码。
- 商家侧涉及入口、筛选项、额度文案、弹窗、写操作等逐项点开核对，留页面截图 + 对应 network 证据；不以「元素存在」冒充验证通过。
- 需求同时覆盖主站与商家时，两端分别记录账号角色、操作、实际结果与证据，不用一端通过替代另一端；报告与交接中明确标注「商家后台已实测」及账号角色、版本依据、证据位置。

## 12. 异步任务（题目合成）状态验证

完整流程、触发环节与终态判定表见 `WEB_UI_TEST/docs/async_synthesis_test_flow.md`，本节只保留硬性约定。

- 拿到测试点先给需要任务产出才能看到结果的条目标 `[合成依赖]`；同一测试点不拆成「触发」和「看结果」两条用例，等待是这条用例内部的步骤。
- **触发环节固定在标准流水线第 3 步（Playwright MCP 实测）执行到「触发合成」动作时**：① 不带 `--wait` 查一次记录基线 `taskId` → ② UI 触发并截图弹窗 → ③ 接口轮询 → ④ 终态回 UI 验收。接口只用于等待与取证，不替代 UI 验证需求。
- 题目生成 / 重新合成是异步长任务（可能 20 分钟左右），验证方式固定为：**UI 触发 + 接口轮询等待 + 终态回 UI 验收**。
- 查询接口：`POST /aiExplainQuestion/queryDetailById.do`（`config.QUESTION_DETAIL_API_URL`），参数 `id`、`idSign`，外加 sign 生成的 `v` / `_nonce` / `_timestamp` / `_sign`；辅助实现见 `WEB_UI_TEST/utils/question_detail_api.py`，命令行入口 `WEB_UI_TEST/scripts/query_question_status.py`。
- `id` / `idSign` 从题目编辑页地址栏 URL 提取（`page.url` / `location.href` → `extract_question_params`），`idSign` 原样使用，不手工拼接签名。
- 判据：`workflowStatus == 5` 为处理中；非 5 为不在处理中。**非 5 不等于成功**，终态还需结合 `taskState.finalState`、各节点 `state` / `errMsg` 与页面实际展示判断（helper 的 `classify_terminal_state` 给出 success / failed / pending / unknown）。
- 轮询：30 秒起、60 秒封顶、总超时 30 分钟，记录「时间戳 + taskId + workflowStatus」时间线；不挂 UI 等 20 分钟，不用固定 sleep。`--wait` 必须传 `--previous-task-id`（触发前基线），旧 taskId 未变化时继续等待，避免新任务未落库就误判完成；用 `--json` + `--save-timeline` 留证。
- 触发后先在 UI 看一次「任务正在生成中…」弹窗（处理节点、推送时间、刷新进度按钮）并截图；终态后回 UI 刷新，断言题目内容/状态并截图 + 留 network JSON（「刷新进度」按钮调用的即该接口）。
- 排队时长与处理时长分开记录；等待超时先查任务后台状态/优先级，注明是否人工调过优先级，不直接当默认性能或产品失败。
- 接口登录账号从 `.env` / 环境变量 `BOOKLN_API_ACCOUNT` / `BOOKLN_API_PASSWORD` 读取，禁止写入代码、报告与提交内容。
- 表述区分：接口查到状态 ≠ 需求验证通过；轮询超时或失败记阻塞/缺陷，附状态时间线与证据。
