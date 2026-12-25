# verify_merchant_state.py
"""校验商家后台登录态 state_merchant.json 是否仍然有效（不自动登录）。"""
import os
import sys
from pathlib import Path

WEB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = WEB_ROOT.parent
for _path in (REPO_ROOT, WEB_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from config import HEADLESS, MERCHANT_HOME_URL, MERCHANT_STATE_FILE
from utils.merchant_auth import HOME_MARKER, is_merchant_login_page


def main():
    if not os.path.exists(MERCHANT_STATE_FILE):
        raise SystemExit(f"❌ {MERCHANT_STATE_FILE} 不存在，请先运行 save_merchant_state.py")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        context = browser.new_context(storage_state=MERCHANT_STATE_FILE)
        page = context.new_page()

        page.goto(MERCHANT_HOME_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_load_state("domcontentloaded")
        page.screenshot(path="verify_merchant_state.png")

        logged_in = False
        if not is_merchant_login_page(page):
            try:
                page.get_by_text(HOME_MARKER, exact=True).first.wait_for(
                    state="visible", timeout=30000
                )
                logged_in = True
            except PlaywrightTimeoutError:
                pass

        print("当前 URL =", page.url)
        if logged_in:
            print("✅ 商家后台登录状态有效，截图已保存 verify_merchant_state.png")
        else:
            print("❌ 商家后台登录状态无效，请重新运行 save_merchant_state.py")

        browser.close()


if __name__ == "__main__":
    main()
