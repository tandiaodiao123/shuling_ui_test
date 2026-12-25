"""书链管理后台（SaaS 商家后台 daily）登录辅助。"""
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from config import (
    MERCHANT_ACCOUNT,
    MERCHANT_HOME_URL,
    MERCHANT_LOGIN_URL,
    MERCHANT_PASSWORD,
)

HOME_MARKER = "商家概况"
LOGIN_TIMEOUT = 60000


def login_merchant(page: Page) -> None:
    """使用 .env/环境变量中的商家后台测试账号自动登录，并等待首页出现。"""
    if not MERCHANT_ACCOUNT or not MERCHANT_PASSWORD:
        raise RuntimeError(
            "缺少商家后台测试账号或密码：请在仓库根目录 .env（可从 .env.example 复制）"
            "或环境变量设置 MERCHANT_ACCOUNT / MERCHANT_PASSWORD"
            "（CI 用 Secrets 注入环境变量；模板见 .env.example）"
        )

    page.goto(MERCHANT_LOGIN_URL, wait_until="domcontentloaded", timeout=LOGIN_TIMEOUT)
    page.get_by_placeholder("请输入用户名").fill(MERCHANT_ACCOUNT)
    page.get_by_placeholder("请输入密码").fill(MERCHANT_PASSWORD)
    page.locator("input[type=checkbox]").check()
    page.get_by_role("button", name="登 录").click()
    page.wait_for_url("**/home.html**", timeout=LOGIN_TIMEOUT)
    page.wait_for_load_state("domcontentloaded")
    page.get_by_text(HOME_MARKER, exact=True).first.wait_for(
        state="visible", timeout=LOGIN_TIMEOUT
    )


def is_merchant_login_page(page: Page) -> bool:
    """当前 page 是否停留在商家后台登录页。"""
    return "login" in page.url.lower() or page.get_by_placeholder("请输入用户名").count() > 0


def ensure_merchant_logged_in(page: Page) -> bool:
    """确保商家后台已登录。

    返回 True 表示本次发生了重新登录，False 表示复用已有登录态。
    """
    if not is_merchant_login_page(page):
        try:
            page.get_by_text(HOME_MARKER, exact=True).first.wait_for(
                state="visible", timeout=15000
            )
            return False
        except PlaywrightTimeoutError:
            pass
    login_merchant(page)
    return True


def open_merchant_home(page: Page) -> None:
    """打开商家后台首页，必要时自动登录。"""
    page.goto(MERCHANT_HOME_URL, wait_until="domcontentloaded", timeout=LOGIN_TIMEOUT)
    ensure_merchant_logged_in(page)


def dismiss_merchant_onboarding(page: Page) -> None:
    """关闭商家后台新手引导/账户管理提示，避免遮罩拦截点击。"""
    tooltip = page.locator(".introjs-tooltip")
    if tooltip.count():
        know = tooltip.get_by_text("知道了", exact=True)
        if know.count():
            know.first.click()
        else:
            skip = page.locator(".introjs-skipbutton")
            if skip.count():
                skip.first.click()
    # 引导可能有延时出现，若仍存在 overlay 再兜底关闭
    overlay = page.locator(".introjs-overlay")
    if overlay.count() and overlay.first.is_visible():
        skip = page.locator(".introjs-skipbutton")
        if skip.count():
            skip.first.click()
