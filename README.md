# shuling_ui_test

Web 与移动端 H5 自动化测试仓库（Python + Playwright + pytest）。

## 目录结构

```text
shuling_ui_test/
├── config.py                 # 仓库共享配置：根 .env 加载、环境变量解析、Web 配置
├── pytest.ini                # 根 pytest 配置（可一次收集两端用例）
├── requirements.txt          # Web / H5 共享依赖
├── .env.example              # 共享环境变量模板（复制为根目录 .env，不入库）
├── CONVENTIONS.md            # 编码与入库约定
├── COVERAGE.md               # Web 用例覆盖映射
├── WEB_UI_TEST/              # Web 自动化
│   ├── conftest.py           # Web fixtures（page / merchant_page）
│   ├── pytest.ini            # Web 独立 pytest 配置
│   ├── tests/                # Web 用例
│   ├── utils/                # Web 公共方法（商家登录、题目状态接口）
│   ├── scripts/              # 登录态维护、校验、题目合成状态查询
│   ├── docs/                 # 报告模板与异步合成测试流程
│   └── state*.json           # Web 运行时登录态（不入库）
└── H5_UI_TEST/               # H5 自动化
    ├── conftest.py           # H5 fixtures（会话共享页面、失败截图）
    ├── pytest.ini            # H5 独立 pytest 配置与 marker
    ├── settings.py           # H5 配置（复用根 config.py 的环境变量加载）
    ├── core/                 # 页面基类、浏览器会话、登录态异常
    ├── pages/                # H5 页面对象
    ├── tests/                # H5 用例
    ├── scripts/              # H5 预览、扫码登录、导出 storageState
    ├── .auth/                # H5 登录态（不入库）
    └── artifacts/            # H5 运行产物（不入库）
```

## 运行方式

```bash
# 安装依赖
python3 -m pip install -r requirements.txt

# Web 用例（按需选择文件）
pytest WEB_UI_TEST/tests -v
pytest WEB_UI_TEST/tests/test_question_detail_api.py -v

# H5 用例
cd H5_UI_TEST
pytest -v
H5_HEADLESS=1 pytest -v
python scripts/open_h5.py

# 从仓库根目录一次收集两端用例
pytest --collect-only -q
```

Web / H5 共用仓库根目录 `.env`（模板见 `.env.example`）：

- Web 商家后台/接口账号：`MERCHANT_ACCOUNT`、`MERCHANT_PASSWORD`、`BOOKLN_API_ACCOUNT`、`BOOKLN_API_PASSWORD`
- H5 配置：`H5_*`（入口、登录态、移动端模拟、超时等）

Web 登录态维护脚本位于 `WEB_UI_TEST/scripts/`；H5 登录态维护脚本位于 `H5_UI_TEST/scripts/`，详细说明见 `H5_UI_TEST/README.md`。
