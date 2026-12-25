from __future__ import annotations

import re

from playwright.sync_api import Locator, TimeoutError as PlaywrightTimeoutError, expect

from settings import Settings
from core.auth import AuthExpiredError
from core.base_page import BasePage


class AiTutorPage(BasePage):
    """AI 讲题移动端 H5 页面对象（竖屏 H5：顶栏控制 + 题目卡片 + 板书区 + 开始讲题）。"""

    ROOT = ".question-explain-root"
    PC_WORKSPACE = ".pc-workspace"
    PC_LOGIN_CARD = ".pc-auth-card"
    TRIAL_FLAG = ".trial-flag"
    QUESTION_STEM = ".question-stem-content"
    TEACHER_IMAGE = "img.question-stem-teacher"
    RESIZE_HANDLE = ".question-stem-resize-handle"
    STEM_PANEL = ".question-stem-resizable-panel"
    BOARD_SCROLL = ".question-explain-board-scroll"
    DISPLAY_BLOCKS = ".question-explain-board-scroll .display-blocks"
    START_BAR = ".question-explain-start-bar"
    START_BUTTON = ".question-explain-start-button"
    BACK_BUTTON = ".question-explain-root button.button-press-feedback"
    DROPDOWN_TRIGGER = ".question-explain-root .ant-dropdown-trigger"
    DROPDOWN_ITEM = ".ant-dropdown:visible .ant-dropdown-menu-item"
    LARGE_SCREEN_DRAWER = ".large-screen-drawer"
    LARGE_SCREEN_CLOSE = ".large-screen-drawer-close"
    LARGE_SCREEN_COPY = ".large-screen-copy"

    def __init__(self, page, settings: Settings | None = None):
        super().__init__(page)
        self.settings = settings
        self.page_errors: list[str] = []

    # ---------- 基础区域 ----------

    @property
    def root(self) -> Locator:
        return self.page.locator(self.ROOT).first

    @property
    def trial_flag(self) -> Locator:
        return self.page.locator(self.TRIAL_FLAG).first

    @property
    def start_button(self) -> Locator:
        return self.page.locator(self.START_BUTTON).first

    @property
    def start_bar(self) -> Locator:
        return self.page.locator(self.START_BAR).first

    @property
    def board_scroll(self) -> Locator:
        return self.page.locator(self.BOARD_SCROLL).first

    @property
    def display_blocks(self) -> Locator:
        return self.page.locator(self.DISPLAY_BLOCKS).first

    @property
    def teacher_image(self) -> Locator:
        return self.page.locator(self.TEACHER_IMAGE).first

    @property
    def resize_handle(self) -> Locator:
        return self.page.locator(self.RESIZE_HANDLE).first

    @property
    def stem_panel(self) -> Locator:
        return self.page.locator(self.STEM_PANEL).first

    @property
    def back_button(self) -> Locator:
        return self.page.locator(self.BACK_BUTTON).first

    @property
    def timer(self) -> Locator:
        return self.page.get_by_text(re.compile(r"^\d{1,3}:\d{2}$")).first

    # ---------- 顶栏控制 ----------

    @property
    def board_trigger(self) -> Locator:
        """黑板比例下拉（70% / 40% / 关）。"""
        return self.page.locator(self.DROPDOWN_TRIGGER).nth(0)

    @property
    def speed_trigger(self) -> Locator:
        """讲解倍速下拉（1.0x 等）。"""
        return self.page.locator(self.DROPDOWN_TRIGGER).nth(1)

    @property
    def topbar_controls(self) -> Locator:
        """顶栏右侧按钮组（大屏 / 黑板 / 倍速 / 字幕），以第一个下拉触发器的父容器定位。"""
        return self.board_trigger.locator("xpath=..")

    @property
    def subtitle_toggle(self) -> Locator:
        """字幕开关（开 / 关），顶栏右侧按钮组的最后一个。"""
        return self.topbar_controls.locator("xpath=./*").last

    @property
    def large_screen_button(self) -> Locator:
        """已登录时出现的「大屏」入口（未登录试看模式没有）。"""
        return self.page.locator(f"{self.ROOT} div.press-feedback").filter(has_text="大屏").first

    @property
    def drawer(self) -> Locator:
        return self.page.locator(self.LARGE_SCREEN_DRAWER).first

    @property
    def drawer_close_button(self) -> Locator:
        return self.page.locator(self.LARGE_SCREEN_CLOSE).first

    @property
    def drawer_copy_button(self) -> Locator:
        return self.page.locator(self.LARGE_SCREEN_COPY).first

    def topbar_values(self) -> list[str]:
        return [text.strip() for text in self.topbar_controls.locator("xpath=./*").all_inner_texts()]

    # ---------- 打开与状态判断 ----------

    def open(self, url: str, require_login: bool = True) -> "AiTutorPage":
        self.goto(url)
        self.wait_loaded(require_login=require_login)
        return self

    def wait_loaded(self, timeout_ms: int = 30_000, require_login: bool = True) -> None:
        try:
            self.root.wait_for(state="visible", timeout=timeout_ms)
        except PlaywrightTimeoutError as exc:
            if self.is_pc_layout():
                raise RuntimeError(
                    f"当前打开的是 PC 版页面（{self.page.url}），不是移动端 H5。"
                    "请检查 H5_USER_AGENT / H5_VIEWPORT_WIDTH / H5_VIEWPORT_HEIGHT / H5_IS_MOBILE 配置。"
                ) from exc
            raise RuntimeError(f"H5 页面加载超时，当前 URL：{self.page.url}") from exc

        expect(self.start_button).to_be_visible(timeout=10_000)
        if require_login:
            self._ensure_logged_in()

    def _ensure_logged_in(self) -> None:
        if not self.wait_for_logged_in(timeout_ms=10_000):
            raise AuthExpiredError(
                "当前为未登录试看模式（或登录态已失效）：H5 顶栏未出现「大屏」入口、页面仍显示「试看中」。"
                "请运行 `python scripts/login_bootstrap.py` 扫码更新登录态后再执行测试。"
            )

    def wait_for_logged_in(self, timeout_ms: int = 10_000) -> bool:
        """等待前端异步拉取用户信息完成：登录态下顶栏会出现「大屏」入口并移除「试看中」。"""
        try:
            self.large_screen_button.wait_for(state="visible", timeout=timeout_ms)
        except PlaywrightTimeoutError:
            return False
        try:
            self.page.locator(self.TRIAL_FLAG).first.wait_for(state="hidden", timeout=3_000)
        except PlaywrightTimeoutError:
            pass
        return self.is_logged_in()

    def is_pc_layout(self) -> bool:
        if "platform=pc" in self.page.url:
            return True
        try:
            if self.page.locator(self.PC_WORKSPACE).first.is_visible():
                return True
            return self.page.locator(self.PC_LOGIN_CARD).first.is_visible()
        except Exception:
            return False

    def is_h5_layout(self) -> bool:
        try:
            return self.root.is_visible() and not self.is_pc_layout()
        except Exception:
            return False

    def is_login_page(self) -> bool:
        try:
            return self.page.locator(self.PC_LOGIN_CARD).first.is_visible()
        except Exception:
            return False

    def is_trial_mode(self) -> bool:
        try:
            return self.trial_flag.is_visible()
        except Exception:
            return False

    def is_logged_in(self) -> bool:
        try:
            return (
                self.root.is_visible()
                and self.large_screen_button.is_visible()
                and not self.is_trial_mode()
            )
        except Exception:
            return False

    def has_large_screen_button(self) -> bool:
        try:
            return self.large_screen_button.is_visible()
        except Exception:
            return False

    # ---------- 内容读取 ----------

    def question_text(self) -> str:
        return self.page.locator(self.QUESTION_STEM).first.inner_text()

    def board_text(self) -> str:
        return self.board_scroll.inner_text()

    # ---------- 会话复用：页面状态快照与还原 ----------

    # 黑板菜单里可选的恢复项（初始顶栏 70% 不在菜单中，无法通过 UI 恢复）
    RESTORE_BOARD_OPTIONS = {"20%", "40%", "60%", "关", "隐藏黑板"}

    def capture_state(self) -> dict:
        """记录当前页面 UI 状态，供下一个用例开始前还原（不重新打开页面）。"""
        return {
            "board": self.board_trigger.inner_text().strip(),
            "speed": self.speed_trigger.inner_text().strip(),
            "subtitle": self.subtitle_toggle.inner_text().strip(),
            "stem_height": self.stem_panel_height(),
            "url": self.page.url,
        }

    def normalize_restorable_state(self) -> dict:
        """把初始状态调整到可通过菜单恢复的基线（黑板初始 70% 不在下拉菜单里）。"""
        board = self.board_trigger.inner_text().strip()
        if board not in self.RESTORE_BOARD_OPTIONS:
            default_board = "40%"
            self.select_board_option(default_board)
            expect(self.board_trigger).to_have_text(default_board)
            self.page.wait_for_timeout(300)
        return self.capture_state()

    def restore_state(self, state: dict) -> None:
        """把共享页面还原到基线状态（同一页面只打开一次，用例间复用）。"""
        if "aiTutor/home.htm" not in self.page.url:
            # 返回按钮用例会回到 about:blank，用浏览器前进回到原 H5 页面（不新开页面/标签）
            self.page.go_forward()
            self.root.wait_for(state="visible", timeout=30_000)
            expect(self.start_button).to_be_visible(timeout=10_000)
            self.wait_for_logged_in(timeout_ms=10_000)

        # 关闭可能残留的大屏抽屉
        try:
            if self.drawer.is_visible():
                self.close_large_screen_drawer()
        except Exception:
            pass

        # 顶栏：黑板比例 / 字幕 / 倍速
        if self.board_trigger.inner_text().strip() != state["board"]:
            self.select_board_option(state["board"])
            expect(self.board_trigger).to_have_text(state["board"])
            self.page.wait_for_timeout(300)
        if self.subtitle_toggle.inner_text().strip() != state["subtitle"]:
            self.toggle_subtitle()
            expect(self.subtitle_toggle).to_have_text(state["subtitle"])
        if self.speed_trigger.inner_text().strip() != state["speed"]:
            self.select_speed(state["speed"])
            expect(self.speed_trigger).to_have_text(state["speed"])

        # 题目/板书分隔手柄：把题目面板高度拖回基线
        for _ in range(3):
            current = self.stem_panel_height()
            diff = state["stem_height"] - current
            if abs(diff) <= 5:
                break
            self.drag_resize_handle(diff)
            self.page.wait_for_timeout(300)

    # ---------- 顶栏交互 ----------

    def _open_menu(self, trigger: Locator) -> list[str]:
        trigger.click()
        items = self.page.locator(self.DROPDOWN_ITEM)
        expect(items.first).to_be_visible(timeout=5_000)
        # 等下拉展开动画/React 重渲染稳定后再取文案，避免偶发取到空列表
        self.page.wait_for_timeout(200)
        return [text.strip() for text in items.all_inner_texts()]

    def open_board_menu(self) -> list[str]:
        return self._open_menu(self.board_trigger)

    def open_speed_menu(self) -> list[str]:
        return self._open_menu(self.speed_trigger)

    def select_dropdown_item(self, option: str) -> None:
        item = self.page.locator(self.DROPDOWN_ITEM).filter(has_text=option).first
        expect(item).to_be_visible(timeout=5_000)
        item.click()

    def select_board_option(self, option: str) -> None:
        self.open_board_menu()
        self.select_dropdown_item(option)

    def select_speed(self, option: str) -> None:
        self.open_speed_menu()
        self.select_dropdown_item(option)

    def toggle_subtitle(self) -> None:
        self.subtitle_toggle.click()

    # ---------- 大屏抽屉 ----------

    def open_large_screen_drawer(self) -> Locator:
        self.large_screen_button.click()
        expect(self.drawer).to_be_visible(timeout=5_000)
        return self.drawer

    def close_large_screen_drawer(self) -> None:
        self.drawer_close_button.click()
        expect(self.drawer).to_be_hidden(timeout=5_000)

    def drawer_text(self) -> str:
        return self.drawer.inner_text()

    # ---------- 题目 / 板书拖拽 ----------

    def stem_panel_height(self) -> float:
        box = self.stem_panel.bounding_box()
        assert box is not None, "未找到题目面板"
        return box["height"]

    def board_height(self) -> float:
        box = self.board_scroll.bounding_box()
        assert box is not None, "未找到板书区域"
        return box["height"]

    def drag_resize_handle(self, delta_y: float) -> None:
        box = self.resize_handle.bounding_box()
        assert box is not None, "未找到题目/板书拖拽手柄"
        x = box["x"] + box["width"] / 2
        y = box["y"] + box["height"] / 2
        self.page.mouse.move(x, y)
        self.page.mouse.down()
        self.page.mouse.move(x, y + delta_y, steps=10)
        self.page.mouse.up()

    # ---------- 其它 ----------

    def click_back(self) -> None:
        self.back_button.click()

    def start_explain(self) -> None:
        self.start_button.click()
