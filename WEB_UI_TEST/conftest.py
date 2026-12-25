# conftest.py
import os
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright, Page, TimeoutError as PlaywrightTimeoutError

WEB_ROOT = Path(__file__).resolve().parent
REPO_ROOT = WEB_ROOT.parent
for _path in (REPO_ROOT, WEB_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from config import (
    STATE_FILE,
    LOGIN_URL,
    HEADLESS,
    MERCHANT_HOME_URL,
    MERCHANT_STATE_FILE,
)
from utils.merchant_auth import dismiss_merchant_onboarding, ensure_merchant_logged_in

# 首屏较慢，且会先跳 app.htm 再跳 chat.htm；networkidle 因长轮询永不静默
LOAD_TIMEOUT = 60000


@pytest.fixture(scope="session")
def page() -> Page:
    """整个测试会话共用一个 page / context / browser。"""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)

        # ---------- 分支 A：有 state.json，加载并校验 ----------
        if os.path.exists(STATE_FILE):
            print(f"\n✅ 检测到 {STATE_FILE}，自动加载登录状态...")
            context = browser.new_context(storage_state=STATE_FILE)
            pg = context.new_page()
            pg.set_default_timeout(LOAD_TIMEOUT)

            # 已登录 → login 页会自动重定向到 chat.htm
            pg.goto(LOGIN_URL, wait_until="commit", timeout=LOAD_TIMEOUT)
            try:
                pg.wait_for_url("**/bizmodule/bteam/home/chat.htm", timeout=LOAD_TIMEOUT)
            except PlaywrightTimeoutError:
                pass

            # 若 URL 还停在 login，说明状态失效
            if "login" in pg.url.lower():
                pg.screenshot(path="login_expired.png")
                context.close()
                browser.close()
                raise RuntimeError(
                    f"❌ 登录状态已失效（当前 URL={pg.url}）。"
                    f"请先运行 save_state.py 重新生成 {STATE_FILE}"
                )

        # ---------- 分支 B：没有 state.json，手动登录并保存 ----------
        else:
            print(f"\n⚠️  未检测到 {STATE_FILE}，请在弹出的浏览器中手动登录！")
            context = browser.new_context()
            pg = context.new_page()
            pg.goto(LOGIN_URL)
            print("请手动输入手机号和验证码，登录成功后会自动保存状态...")

            pg.wait_for_url("**/bizmodule/bteam/home/chat.htm", timeout=180000)
            pg.wait_for_load_state("networkidle")
            context.storage_state(path=STATE_FILE)
            print(f"✅ 登录成功！状态已保存至 {STATE_FILE}")

        yield pg

        context.close()
        browser.close()


@pytest.fixture()
def merchant_page() -> Page:
    """书链管理后台（SaaS 商家后台 daily）函数级 page（独立 context）。

    优先加载 state_merchant.json；缺失或失效时使用 .env/环境变量中的
    商家后台测试账号自动登录，并刷新 state_merchant.json。
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        storage = MERCHANT_STATE_FILE if os.path.exists(MERCHANT_STATE_FILE) else None
        context = browser.new_context(storage_state=storage)
        pg = context.new_page()
        pg.set_default_timeout(LOAD_TIMEOUT)

        pg.goto(MERCHANT_HOME_URL, wait_until="domcontentloaded", timeout=LOAD_TIMEOUT)
        relogged = ensure_merchant_logged_in(pg)
        dismiss_merchant_onboarding(pg)
        if relogged or storage is None:
            context.storage_state(path=MERCHANT_STATE_FILE)

        yield pg

        context.close()
        browser.close()
