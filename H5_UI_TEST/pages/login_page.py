from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import Locator, TimeoutError as PlaywrightTimeoutError, expect

from settings import Settings
from core.base_page import BasePage


class LoginPage(BasePage):
    """PC 端扫码登录页对象。

    H5 未登录时会以「试看中」模式展示；扫码登录仍走 PC 版登录页（platform=pc），
    因此仅 scripts/login_bootstrap.py 与登录页用例在 desktop 模拟下使用本 Page Object。
    """

    LOGIN_CARD = ".pc-auth-card"
    QR_IMAGE = 'img[alt="微信登录二维码"]'
    WORKSPACE = ".pc-workspace"

    def __init__(self, page, settings: Settings | None = None):
        super().__init__(page)
        self.settings = settings

    @property
    def card(self) -> Locator:
        return self.page.locator(self.LOGIN_CARD).first

    @property
    def qr_image(self) -> Locator:
        return self.page.locator(self.QR_IMAGE).first

    def open(self, url: str | None = None) -> "LoginPage":
        if url is None:
            if self.settings is None:
                raise ValueError("未提供 url 与 settings，无法打开登录页")
            url = self.settings.base_url
        self.goto(url)
        return self

    def is_visible(self, timeout_ms: int = 3000) -> bool:
        try:
            self.card.wait_for(state="visible", timeout=timeout_ms)
            return True
        except PlaywrightTimeoutError:
            return False

    def wait_for_qr(self, timeout_ms: int = 20_000) -> Locator:
        expect(self.card).to_be_visible(timeout=timeout_ms)
        expect(self.qr_image).to_be_visible(timeout=timeout_ms)
        self.page.wait_for_function(
            """() => {
                const img = document.querySelector('img[alt="微信登录二维码"]');
                return !!img && img.complete && img.naturalWidth > 0;
            }""",
            timeout=timeout_ms,
        )
        return self.qr_image

    def save_qr(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        self.qr_image.screenshot(path=str(target))
        return target

    def is_logged_in(self) -> bool:
        try:
            return self.page.locator(self.WORKSPACE).first.is_visible() and not self.card.is_visible()
        except Exception:
            return False

    def wait_for_login_success(self, timeout_ms: int = 300_000) -> bool:
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            try:
                if self.page.locator(self.WORKSPACE).first.is_visible():
                    return True
                if not self.card.is_visible():
                    self.page.locator(self.WORKSPACE).first.wait_for(state="visible", timeout=3000)
                    return True
            except PlaywrightTimeoutError:
                pass
            except Exception:
                pass
            self.page.wait_for_timeout(1000)
        return False
