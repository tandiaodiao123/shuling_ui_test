# H5_UI_TEST — 移动端 H5（AI 讲题）页面自动化测试框架

基于 **Python + Playwright + pytest** 的**移动端 H5** 页面测试框架。使用移动 UA + 触屏打开测试链接，站点渲染真实 H5 页面；并复用已经扫码登录好的 **persistent profile**，直接进入已登录 H5，无需每次扫码。有界面预览（`H5_HEADLESS=0`）默认采用**窗口填充模式**：把 Chrome 调整成手机比例的窄窗口，H5 自适应真实窗口大小、内容撑满整个窗口；无界面运行（`H5_HEADLESS=1`，CI/截图）固定使用 iPhone 竖屏 `390x844 @3x` 模拟视口。

> 为什么之前打开的是 PC 页面？
> 站点会根据 UA / 视口判断端类型：桌面 UA + 宽屏（如 `1280x800`）会被重定向到 PC 版（URL 带 `platform=pc`，左右两栏「讲解板书」布局）。
> 框架现在始终以移动端环境打开（移动 UA + 触屏 + 窄窗口，有界面时窗口填充、无界面时固定 `390x844 @3x` 模拟），打开的就是顶栏 `04:48 / 大屏 / 黑板 70% / 倍速 1.0x / 字幕 开` + 深色题目卡片 + 老师形象 + 底部「点击开始讲题」按钮的真实 H5 页面。PC 模拟仅保留给 PC 扫码登录页使用。

## 目录结构

```text
shuling_ui_test/
├── config.py                       # 仓库共享配置（环境变量解析 / Web 配置 / 根目录 .env）
├── .env.example                    # 共享环境变量示例（复制为根目录 .env 可覆盖）
├── requirements.txt                # 共享依赖：playwright、pytest 等
└── H5_UI_TEST/
    ├── conftest.py                 # pytest fixtures（会话级共享页面、失败截图）
    ├── pytest.ini                  # pytest 配置与 marker
    ├── settings.py                 # H5 配置加载（复用根 config.py，环境变量 / 根 .env / 默认值）
    ├── .auth/                      # 登录态（已 gitignore，含敏感凭据）
    │   ├── profile/                # persistent profile（默认使用）
    │   └── storageState.json       # 导出/复用用 storageState
    ├── core/
    │   ├── auth.py                 # AuthExpiredError
    │   ├── base_page.py            # 页面基类
    │   └── browser.py              # BrowserSession：mobile / desktop 模拟 + profile / storage / 匿名
    ├── pages/
    │   ├── login_page.py           # PC 扫码登录页对象（仅扫码登录与登录页用例用）
    │   └── ai_tutor_page.py        # 移动端 AI 讲题 H5 页面对象
    ├── tests/
    │   ├── test_smoke.py           # 直接进入已登录移动端 H5、无 JS 错误
    │   ├── test_ai_tutor.py        # 题目内容、黑板比例、倍速、字幕、大屏抽屉、拖拽、开始讲题按钮
    │   ├── test_navigation.py      # 顶栏返回按钮
    │   └── test_login_page.py      # 未登录 H5「试看中」模式、PC 登录页微信二维码
    ├── scripts/
    │   ├── open_h5.py              # 打开真实移动端 H5 预览并截图
    │   ├── login_bootstrap.py      # 登录失效时重新扫码并刷新登录态（PC 登录页扫码，移动端 H5 校验）
    │   └── export_storage_state.py # 从 profile 导出 storageState
    └── artifacts/                  # 运行产物：junit.xml、h5-home.png、失败截图、二维码
```

## 快速开始

1. 在 PyCharm 里打开仓库根目录（`shuling_ui_test/`），H5 代码位于其中的 `H5_UI_TEST/`。
2. 选择 Python 解释器（当前机器 Python 3.15 已安装 playwright 与 pytest）。
   如果换新解释器，在仓库根目录执行：

   ```bash
   python3 -m pip install -r requirements.txt
   ```

   本框架默认调用系统 Chrome（`channel=chrome`），不需要 `playwright install chromium`；若机器没有 Chrome，可安装 Chrome，或设置 `H5_CHROME_PATH` 指向 Chromium/Chrome。

3. **先看真实 H5 页面**（推荐验证环境）：

   ```bash
   cd H5_UI_TEST
   python scripts/open_h5.py
   ```

   会以手机比例的窄窗口打开 Chrome 并展示真实 H5 页面（窗口填充模式，页面自适应并撑满整个窗口），同时保存当前窗口截图 `artifacts/h5-home.png`（本机为 500x690 内容区 @2x，即 1000x1380 像素）。关闭窗口或按 `Ctrl+C` 退出。

   如果想强制用固定的 `390x844 @3x` 模拟视口显示有界面窗口（窗口宽于视口时右侧会留白），可执行：

   ```bash
   H5_FILL_WINDOW=0 python scripts/open_h5.py
   ```

4. 运行用例：

   ```bash
   pytest -v
   # 无界面运行（不弹窗口）：
   H5_HEADLESS=1 pytest -v
   # 只跑冒烟：
   pytest -m smoke -v
   ```

5. 测试报告与产物：

   - JUnit 报告：`artifacts/junit.xml`
   - H5 首页截图：`artifacts/h5-home.png`
   - 失败截图与页面文本：`artifacts/failures/<用例名>.png|.txt`

## 移动端模拟配置（关键）

站点是否展示 H5 由浏览器环境决定：有界面预览使用**窗口填充模式**（`no_viewport`，移动 UA + 触屏 + 手机比例窄窗口，不固定模拟视口）；无界面运行（含 CI/截图）使用下表固定模拟视口。

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `H5_VIEWPORT_WIDTH` | `390` | iPhone 竖屏宽度（PC 版为 1280）；无界面固定视口宽度。有界面窗口填充模式下窗口宽度固定取 500（Chrome 最小窗口宽度） |
| `H5_VIEWPORT_HEIGHT` | `844` | iPhone 竖屏高度；有界面窗口填充模式下窗口高度贴合屏幕可用高度（本机 833，内容区 690） |
| `H5_DEVICE_SCALE_FACTOR` | `3` | 无界面固定视口的设备像素比；有界面窗口填充模式用屏幕实际 DPR（Retina 为 2） |
| `H5_IS_MOBILE` | `1` | 无界面固定视口下开启移动端布局（`is_mobile`）；窗口填充模式不传该项 |
| `H5_HAS_TOUCH` | `1` | 开启触屏 |
| `H5_USER_AGENT` | 默认 iPhone Safari UA | 移动端 UA；改成桌面 UA 会跳 PC 版 |
| `H5_FILL_WINDOW` | 有界面=1 / 无界面=0 | 1 页面自适应并撑满真实浏览器窗口；0 固定 390x844 模拟视口 |

> 不要把 `H5_VIEWPORT_WIDTH` 改回 `1280`，也不要把 `H5_USER_AGENT` 改成桌面 UA，否则会重新打开 PC 页面。测试代码用 `is_pc_layout()` / `is_h5_layout()` 与 `"platform=pc" not in url` 断言防止回退到 PC 版。

## 登录态与换链接

- 移动端 H5 未登录时仍会展示页面，但为「试看中」模式：右上角没有「大屏」入口，题目卡片右上角有「试看中」角标。
- 已登录状态：右上角出现「大屏」入口，无「试看中」角标。用例默认要求已登录，若检测到试看模式会抛出 `AuthExpiredError` 并提示重新登录。
- 默认 `H5_AUTH_MODE=profile`，使用 `.auth/profile` 持久化目录，打开链接直接进入已登录 H5。
- 登录态失效时，运行：

  ```bash
  python scripts/login_bootstrap.py
  ```

  移动端 H5 没有独立登录页；脚本会用 **desktop 模拟**打开同一链接进入 PC 登录页（`platform=pc`）展示微信二维码，扫码确认后自动更新 `.auth/profile` 与 `.auth/storageState.json`，最后再用移动端 H5 校验登录态生效。无界面模式可加 `--headless`（二维码保存到 `artifacts/login/login-qr.png`）。

- 并行/CI 场景可改用 storageState 模式：

  ```bash
  H5_AUTH_MODE=storage pytest -v
  ```

- 登录态切换账号或换链接：修改仓库根目录 `.env` 里的 `H5_BASE_URL`，或用环境变量临时覆盖：

  ```bash
  H5_BASE_URL='https://...' pytest -v
  ```

- 重要：`.auth/` 下是登录凭据，不要提交 git、不要发给别人；`.gitignore` 已忽略。当前 `.auth/profile` 和 `.auth/storageState.json` 是从已扫码成功的登录态复制来的，账号为「大喜」。

## 用例执行方式（单页面复用）

- 整个测试会话只在开始时打开一次 H5 链接（`h5_page` / `_session_tutor` 为 session 级 fixture，所有用例共享同一个 `Page`/标签页），不会每个用例重新打开页面或新建标签页。
- 每个用例开始前，`ai_tutor_page` fixture 会把共享页面的 UI 状态还原到会话基线（黑板比例、字幕开关、倍速、大屏抽屉、题目/板书分隔手柄高度），用例之间互不影响；还原通过页面交互完成，不重新导航。
- 黑板初始顶栏显示 `70%`，但下拉菜单只提供 `20% / 40% / 60% / 隐藏黑板`，无法通过 UI 还原到 `70%`，因此会话开始时统一把黑板比例设为可恢复的 `40%` 作为基线。
- 「返回按钮」用例会把共享页面带到 `about:blank`，已固定放到最后执行；若在其它位置被单独运行，`restore_state` 会用浏览器前进（同一页面历史）回到 H5。
- 只有 `anonymous_trial_page` / `anonymous_login_page` 这两个未登录专项夹具会各自创建独立的匿名上下文（各只有一个用例使用）。

## 配置项（根目录 `.env` 或环境变量）

> `.env` 是可选的本地配置（不入库；模板为根目录 `.env.example`），不存在时直接使用环境变量或 `settings.py` 内置默认值。非敏感默认值已内置（入口链接、移动端视口/UA、超时等），没有 `.env` 也能运行本目录用例；需要覆盖配置时用环境变量或 `.env`。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `H5_BASE_URL` | 当前测试链接 | H5 入口地址 |
| `H5_AUTH_MODE` | `profile` | `profile` / `storage` / `none` |
| `H5_HEADLESS` | `1` | `1` 无界面，`0` 显示浏览器窗口 |
| `H5_FILL_WINDOW` | 自动（有界面=1 / 无界面=0） | `1` H5 自适应并撑满真实 Chrome 窗口（窗口填充模式）；`0` 固定 390x844 模拟视口 |
| `H5_BROWSER_CHANNEL` | `chrome` | Playwright 浏览器通道 |
| `H5_CHROME_PATH` | 空 | 指定 Chrome/Chromium 可执行文件，覆盖 channel |
| `H5_PROFILE_DIR` | `.auth/profile` | persistent profile 目录 |
| `H5_STORAGE_STATE` | `.auth/storageState.json` | storageState 路径 |
| `H5_TIMEOUT_MS` | `30000` | 默认操作/导航超时 |
| `H5_LOGIN_TIMEOUT_MS` | `300000` | 扫码等待超时 |

## 现有用例

| 用例 | 覆盖点 |
|---|---|
| `test_home_enters_mobile_h5_without_login` | 用 profile 直接进入**移动端 H5**（非 PC 版、无 `platform=pc`），视口为移动端/撑满浏览器窗口，已登录（有大屏入口、无试看中），题目/老师/板书区/顶栏控制正常 |
| `test_page_loads_without_js_errors` | 页面加载无 JS `pageerror` |
| `test_question_and_board_show` | 题目正文、板书区、老师形象、开始讲题按钮，且不是 PC 两栏布局 |
| `test_start_explain_button_ready` | 底部「点击开始讲题」按钮可见且可用 |
| `test_board_scale_menu_changes_board` | 黑板比例菜单 `20%/40%/60%/隐藏黑板`，切换后顶栏文案与题目/板书区域高度变化 |
| `test_board_can_hide_and_restore` | 隐藏黑板后顶栏显示「关」，重新选择比例可恢复 |
| `test_speed_menu_selects_rate` | 倍速菜单 `0.75x/0.9x/1.0x/1.25x/1.5x`，选择后顶栏倍速更新（并恢复原值） |
| `test_subtitle_toggle_switches` | 字幕开关「开/关」切换 |
| `test_large_screen_drawer_opens_and_closes` | 点击「大屏」打开底部抽屉（在大屏上看讲解/复制链接），可关闭 |
| `test_resize_handle_changes_stem_height` | 拖拽题目/板书分隔手柄可改变题目面板高度 |
| `test_back_button_returns_to_previous_page` | 点击左上角返回按钮返回上一页 |
| `test_anonymous_visit_shows_trial_h5` | 无登录态访问展示移动端 H5「试看中」模式（无大屏入口、有试看中角标） |
| `test_unauthenticated_pc_login_page_shows_wechat_qr` | PC 登录页（desktop 模拟）展示微信扫码二维码 |

> 说明：点击「点击开始讲题」会触发 AI 讲题生成，可能产生耗时/费用，默认用例只验证按钮状态，不自动点击。需要端到端验证时，可在 `tests/test_ai_tutor.py` 中新增用例调用 `ai_tutor_page.start_explain()` 并按实际响应补充断言。

## 二次开发

- 新增页面对象放在 `pages/`，继承 `core/base_page.py` 的 `BasePage`。
- 新增用例放在 `tests/`，直接使用 `ai_tutor_page` fixture（共享会话级已打开页面，不会再导航/新开页面）；用例若修改了页面 UI，建议改完恢复或补充到 `restore_state` 基线还原里。
- 需要未登录 H5 用 `anonymous_trial_page` fixture；需要 PC 登录页用 `anonymous_login_page` fixture。
- 失败时自动保存截图和页面文本到 `artifacts/failures/`。

## 常见问题

1. **打开的是 PC 版页面（URL 带 `platform=pc`）**
   检查根目录 `.env` 中 `H5_VIEWPORT_WIDTH/HEIGHT` 是否为 `390x844`、`H5_IS_MOBILE=1`、`H5_HAS_TOUCH=1`，以及 `H5_USER_AGENT` 是否被改成了桌面 UA。
1. **有界面窗口里页面右侧留白 / 底部按钮被截断**
   这是固定 390x844 模拟视口与真实窗口尺寸不一致导致的（Chrome 窗口最小宽度约 500，屏幕可用高度小于 844 + 浏览器栏）。请使用默认的窗口填充模式（`H5_FILL_WINDOW=1` 或不设置），不要设置 `H5_FILL_WINDOW=0`；窗口填充模式下 H5 会自适应真实窗口，内容撑满整个窗口。
2. **`启动 persistent profile 失败` / profile 被占用**
   Chrome 的 persistent profile 同一时间只能被一个进程使用。关闭正在使用该 profile 的浏览器窗口（或使用 `H5_AUTH_MODE=storage`），再跑测试。也不要在同一时间并行运行 `open_h5.py` / `login_bootstrap.py` / `pytest`。
3. **登录态失效 / 页面显示「试看中」**
   运行 `python scripts/login_bootstrap.py` 重新扫码；或修改根目录 `.env` 后重新导出。
4. **没有 Chrome**
   安装 Google Chrome；或设置 `H5_CHROME_PATH` 指向本机 Chromium/Chrome 可执行文件。
