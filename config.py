# config.py
"""仓库共享配置（Web / H5 共用）。

- 位于仓库最外层，统一加载根目录 `.env`（可选、不入库，模板见 `.env.example`）；
- 配置优先级：环境变量 > 根目录 `.env`（存在时才加载）> 内置默认值；
- 提供通用的环境变量解析工具，供 H5 端 `settings.py` 复用；
- 定义 Web 端环境、URL、商家后台与接口相关配置。
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
WEB_DIR = ROOT_DIR / "WEB_UI_TEST"
H5_DIR = ROOT_DIR / "H5_UI_TEST"

TRUE_VALUES = {"1", "true", "yes", "y", "on"}
FALSE_VALUES = {"0", "false", "no", "n", "off"}


def load_dotenv(path: Path | None = None) -> None:
    """极简 .env 读取（避免额外依赖）：不覆盖已存在的环境变量。"""
    env_file = path or (ROOT_DIR / ".env")
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv()


def env_str(name: str, default: str) -> str:
    value = os.environ.get(name)
    return value.strip() if value is not None and value.strip() else default


def env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() in TRUE_VALUES


def env_optional_bool(name: str) -> bool | None:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return None
    value = raw.strip().lower()
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    raise ValueError(f"环境变量 {name} 需要是布尔值（1/0/true/false），当前值：{raw!r}")


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"环境变量 {name} 需要是整数，当前值：{value!r}") from exc


def env_float(name: str, default: float) -> float:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"环境变量 {name} 需要是数字，当前值：{value!r}") from exc


def env_path(name: str, default: Path, base_dir: Path = ROOT_DIR) -> Path:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base_dir / path)


# ---------------- Web 端配置 ----------------

# 云协同登录入口与登录态（Web 专属运行产物放在 WEB_UI_TEST/）
LOGIN_URL = "https://www-daily.yuntim.com/bizmodule/bteamLogin/login.htm"
STATE_FILE = str(WEB_DIR / "state.json")

# 商家后台（daily）登录入口；商家后台登录态与云协同分开保存
MERCHANT_BASE_URL = "https://www-daily.bookln.cn"
MERCHANT_LOGIN_URL = f"{MERCHANT_BASE_URL}/home/login.html"
MERCHANT_HOME_URL = f"{MERCHANT_BASE_URL}/home.html"
MERCHANT_STATE_FILE = str(WEB_DIR / "state_merchant.json")

# 商家后台测试账号：账号/密码从仓库根目录 .env 或环境变量读取，
# .env 已被 .gitignore 忽略，不写入仓库与提交内容（格式见 .env.example）
MERCHANT_ACCOUNT = os.getenv("MERCHANT_ACCOUNT", "")
MERCHANT_PASSWORD = os.getenv("MERCHANT_PASSWORD", "")

# 题目合成状态查询接口（daily）；仅用于异步任务轮询/取证，需求验证仍以 UI 实测为准
QUESTION_DETAIL_API_URL = os.getenv(
    "QUESTION_DETAIL_API_URL",
    "https://booklnboot-daily.bookln.cn/aiExplainQuestion/queryDetailById.do",
)
BOOKLN_API_LOGIN_URL = f"{MERCHANT_BASE_URL}/userservice/login.do"
# 接口测试账号：同样从 .env / 环境变量读取，禁止写入代码、报告与提交内容
BOOKLN_API_ACCOUNT = os.getenv("BOOKLN_API_ACCOUNT", "")
BOOKLN_API_PASSWORD = os.getenv("BOOKLN_API_PASSWORD", "")

# 有头/无头：本地默认有头，CI 传 HEADLESS=true 即无头
HEADLESS = env_bool("HEADLESS", False)
