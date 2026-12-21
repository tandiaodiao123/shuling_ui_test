# config.py
import os
from pathlib import Path

STATE_FILE = "state.json"
LOGIN_URL  = "https://www-daily.yuntim.com/bizmodule/bteamLogin/login.htm"

# 商家后台（daily）登录入口；商家后台登录态与云协同分开保存
MERCHANT_BASE_URL = "https://www-daily.bookln.cn"
MERCHANT_LOGIN_URL = f"{MERCHANT_BASE_URL}/home/login.html"
MERCHANT_HOME_URL = f"{MERCHANT_BASE_URL}/home.html"
MERCHANT_STATE_FILE = "state_merchant.json"

# 商家后台测试账号：账号/密码从仓库根目录 .env 或环境变量读取，
# .env 已被 .gitignore 忽略，不写入仓库与提交内容（格式见 .env.example）
def _load_local_env() -> None:
    env_file = Path(__file__).with_name(".env")
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_local_env()
MERCHANT_ACCOUNT = os.getenv("MERCHANT_ACCOUNT", "")
MERCHANT_PASSWORD = os.getenv("MERCHANT_PASSWORD", "")

# 有头/无头：本地默认有头，CI 传 HEADLESS=true 即无头
HEADLESS = os.getenv("HEADLESS", "false").lower() == "true"
