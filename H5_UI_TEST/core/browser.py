from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from playwright.sync_api import Browser, BrowserContext, Page, Playwright

from settings import DESKTOP_USER_AGENT, DESKTOP_VIEWPORT, Settings

# Chrome 在 macOS 上普通窗口的最小宽度约为 500px；「窗口填充」模式下用手机宽度的窄窗口展示 H5。
MOBILE_WINDOW_WIDTH = 500
MOBILE_WINDOW_MAX_HEIGHT = 900


class BrowserSession:
    """浏览器会话管理：支持 persistent profile / storageState / 无登录态。

    emulation:
    - mobile（默认）：移动端视口 + 移动 UA + 触屏，站点渲染真实 H5 页面；
    - desktop：桌面端 UA + 宽屏，站点会进入 PC 版（platform=pc），仅用于扫码登录/PC 登录页校验。
    """

    def __init__(
        self,
        playwright: Playwright,
        settings: Settings,
        auth_mode: str | None = None,
        emulation: str = "mobile",
    ):
        self._pw = playwright
        self.settings = settings
        self.auth_mode = (auth_mode or settings.auth_mode).lower()
        self.emulation = emulation.lower()
        if self.emulation not in {"mobile", "desktop"}:
            raise ValueError(f"emulation 只支持 ['mobile', 'desktop']，当前值：{emulation!r}")
        # 窗口填充模式：有界面 + 移动端 + H5_FILL_WINDOW=1（默认有界面即开启）。
        # 不固定模拟视口，页面直接自适应真实浏览器窗口大小，内容撑满整个窗口。
        self.fill_window = self.emulation == "mobile" and settings.use_fill_window
        self._persistent_context: BrowserContext | None = None
        self._browser: Browser | None = None
        self._started = False

    def _browser_launch_options(self, headless: bool, fill_window: bool = False) -> dict:
        options: dict = {"headless": headless}
        if self.settings.chrome_executable:
            options["executable_path"] = self.settings.chrome_executable
        else:
            options["channel"] = self.settings.browser_channel
        if fill_window:
            # 启动时先给一个窄窗口，随后 _fit_mobile_window 会按屏幕可用区域重新定位/调整高度
            options["args"] = [
                f"--window-size={MOBILE_WINDOW_WIDTH},{MOBILE_WINDOW_MAX_HEIGHT}",
            ]
        return options

    def _context_options(self, emulation: str | None = None) -> dict:
        mode = (emulation or self.emulation).lower()
        common = {"locale": "zh-CN", "timezone_id": "Asia/Shanghai"}
        if mode == "desktop":
            return {
                **common,
                "user_agent": DESKTOP_USER_AGENT,
                "viewport": dict(DESKTOP_VIEWPORT),
                "device_scale_factor": 1,
                "is_mobile": False,
                "has_touch": False,
            }
        if self.fill_window:
            # Playwright 的 is_mobile / device_scale_factor 必须配合固定 viewport 使用；
            # 窗口填充模式改用 no_viewport，由真实窗口决定视口，DPR 使用屏幕实际值（Retina 为 2）。
            return {
                **common,
                "user_agent": self.settings.user_agent,
                "no_viewport": True,
                "has_touch": self.settings.has_touch,
            }
        return {
            **common,
            "user_agent": self.settings.user_agent,
            "viewport": self.settings.viewport,
            "device_scale_factor": self.settings.device_scale_factor,
            "is_mobile": self.settings.is_mobile,
            "has_touch": self.settings.has_touch,
        }

    def _fit_mobile_window(self, page: Page, fill_window: bool) -> None:
        """窗口填充模式：把真实 Chrome 窗口调整成手机比例的窄窗口，并贴合屏幕可用区域。"""
        if not fill_window:
            return
        try:
            cdp = page.context.new_cdp_session(page)
            try:
                area = page.evaluate(
                    """() => ({
                        left: window.screen.availLeft || 0,
                        top: window.screen.availTop || 0,
                        width: window.screen.availWidth,
                        height: window.screen.availHeight,
                    })"""
                )
                avail_w = int(area["width"])
                avail_h = int(area["height"])
                win_w = max(320, min(MOBILE_WINDOW_WIDTH, avail_w))
                win_h = max(480, min(MOBILE_WINDOW_MAX_HEIGHT, avail_h))
                left = int(area["left"]) + max(0, min(40, avail_w - win_w))
                top = int(area["top"]) + max(0, avail_h - win_h)
                window_id = cdp.send("Browser.getWindowForTarget")["windowId"]
                cdp.send(
                    "Browser.setWindowBounds",
                    {
                        "windowId": window_id,
                        "bounds": {
                            "left": left,
                            "top": top,
                            "width": win_w,
                            "height": win_h,
                            "windowState": "normal",
                        },
                    },
                )
            finally:
                cdp.detach()
        except Exception:
            # 窗口调整失败不影响页面功能，继续使用当前窗口大小
            pass

    def start(self) -> "BrowserSession":
        if self._started:
            return self
        if self.auth_mode == "profile":
            self.settings.profile_dir.mkdir(parents=True, exist_ok=True)
            options = {
                **self._browser_launch_options(self.settings.headless, self.fill_window),
                **self._context_options(),
            }
            try:
                self._persistent_context = self._pw.chromium.launch_persistent_context(
                    str(self.settings.profile_dir), **options
                )
            except Exception as exc:
                raise RuntimeError(
                    f"启动 persistent profile 失败：{self.settings.profile_dir}。"
                    "请确认没有其他 Chrome 进程占用该目录。原始错误：" + str(exc)
                ) from exc
            self._persistent_context.set_default_timeout(self.settings.timeout_ms)
            self._persistent_context.set_default_navigation_timeout(self.settings.timeout_ms)
        else:
            self._browser = self._pw.chromium.launch(
                **self._browser_launch_options(self.settings.headless, self.fill_window)
            )
        self._started = True
        return self

    @contextmanager
    def page(self) -> Iterator[Page]:
        if not self._started:
            self.start()
        if self._persistent_context is not None:
            context = self._persistent_context
            # 复用启动时自带的空白页，避免浏览器里多出一个 about:blank 标签页
            blank_pages = [p for p in context.pages if not p.is_closed() and p.url == "about:blank"]
            page = blank_pages[0] if blank_pages else context.new_page()
            self._fit_mobile_window(page, self.fill_window)
            try:
                yield page
            finally:
                try:
                    page.close()
                except Exception:
                    pass
            return

        assert self._browser is not None
        options = self._context_options()
        if self.auth_mode == "storage":
            options["storage_state"] = str(self.settings.require_storage_state())
        context = self._browser.new_context(**options)
        context.set_default_timeout(self.settings.timeout_ms)
        context.set_default_navigation_timeout(self.settings.timeout_ms)
        page = context.new_page()
        self._fit_mobile_window(page, self.fill_window)
        try:
            yield page
        finally:
            context.close()

    @contextmanager
    def anonymous_page(self, emulation: str = "mobile") -> Iterator[Page]:
        """创建无登录态的独立浏览器上下文，用于验证未登录 H5 / PC 登录页。"""
        fill_window = self.fill_window and emulation.lower() == "mobile"
        browser = self._pw.chromium.launch(
            **self._browser_launch_options(self.settings.headless, fill_window)
        )
        context = browser.new_context(**self._context_options(emulation))
        context.set_default_timeout(self.settings.timeout_ms)
        context.set_default_navigation_timeout(self.settings.timeout_ms)
        page = context.new_page()
        self._fit_mobile_window(page, fill_window)
        try:
            yield page
        finally:
            context.close()
            browser.close()

    def close(self) -> None:
        if self._persistent_context is not None:
            try:
                self._persistent_context.close()
            except Exception:
                pass
            self._persistent_context = None
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None
        self._started = False
