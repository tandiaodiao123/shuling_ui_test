# save_merchant_state.py
"""使用 .env 或环境变量中的商家后台测试账号自动登录，并保存商家后台登录态 state_merchant.json。"""
import os
import sys
from pathlib import Path

WEB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = WEB_ROOT.parent
for _path in (REPO_ROOT, WEB_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from playwright.sync_api import sync_playwright

from config import HEADLESS, MERCHANT_STATE_FILE
from utils.merchant_auth import dismiss_merchant_onboarding, login_merchant


def main():
    if os.path.exists(MERCHANT_STATE_FILE):
        os.remove(MERCHANT_STATE_FILE)
        print(f"🗑️  已删除旧的 {MERCHANT_STATE_FILE}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        context = browser.new_context()
        page = context.new_page()

        login_merchant(page)
        print(f"✅ 已进入商家后台: {page.url}")
        dismiss_merchant_onboarding(page)

        context.storage_state(path=MERCHANT_STATE_FILE)
        print(f"✅ 登录状态已保存到 {MERCHANT_STATE_FILE}")

        browser.close()


if __name__ == "__main__":
    main()
