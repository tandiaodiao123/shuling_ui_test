from __future__ import annotations

import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from settings import Settings, load_settings  # noqa: E402
from core.browser import BrowserSession  # noqa: E402
from pages.ai_tutor_page import AiTutorPage  # noqa: E402
from pages.login_page import LoginPage  # noqa: E402

SETTINGS = load_settings()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


def pytest_collection_modifyitems(session, config, items):
    """返回按钮用例会把共享页面带到 about:blank，固定放到最后执行，避免其后用例再前进恢复。"""
    back_tests = [item for item in items if "test_back_button_returns_to_previous_page" in item.name]
    if back_tests:
        rest = [item for item in items if item not in back_tests]
        items[:] = rest + back_tests


def pytest_configure(config):
    config.addinivalue_line("markers", "smoke: 核心冒烟用例")
    config.addinivalue_line("markers", "ui: 页面交互用例")
    config.addinivalue_line("markers", "auth: 登录页与登录态用例")
    SETTINGS.artifacts_dir.mkdir(parents=True, exist_ok=True)


@pytest.fixture(scope="session")
def settings() -> Settings:
    return SETTINGS


@pytest.fixture(scope="session")
def playwright_instance():
    with sync_playwright() as pw:
        yield pw


@pytest.fixture(scope="session")
def h5_session(playwright_instance, settings):
    session = BrowserSession(playwright_instance, settings).start()
    try:
        yield session
    finally:
        session.close()


def _save_failure_artifacts(request, settings: Settings, pg) -> None:
    report = getattr(request.node, "rep_call", None)
    if report is None or not report.failed:
        return
    safe_name = "".join(
        ch if (ch.isalnum() or ch in "-_.") else "_" for ch in request.node.name
    )[:120]
    failure_dir = settings.artifacts_dir / "failures"
    failure_dir.mkdir(parents=True, exist_ok=True)
    try:
        pg.screenshot(path=str(failure_dir / f"{safe_name}.png"))
    except Exception:
        pass
    try:
        (failure_dir / f"{safe_name}.txt").write_text(
            f"URL: {pg.url}\n\n{pg.locator('body').inner_text()}",
            encoding="utf-8",
        )
    except Exception:
        pass


@pytest.fixture(scope="session")
def h5_page(h5_session):
    """整个测试会话共用的同一个 Page：H5 只打开一次。"""
    with h5_session.page() as pg:
        yield pg


@pytest.fixture(scope="session")
def _session_tutor(h5_page, settings):
    """会话级 H5 页面对象：只导航一次链接，后续用例复用同一页面。"""
    tutor = AiTutorPage(h5_page, settings)
    tutor.page_errors = tutor.collect_page_errors()
    tutor.open(settings.base_url)
    baseline = tutor.normalize_restorable_state()
    tutor.baseline_state = baseline
    yield tutor


@pytest.fixture
def page(_session_tutor, settings, request):
    """返回会话共享的 Page；用例失败时保存截图与页面文本。"""
    pg = _session_tutor.page
    yield pg
    _save_failure_artifacts(request, settings, pg)


@pytest.fixture
def ai_tutor_page(_session_tutor, settings, request):
    """复用同一个已打开的 H5 页面；每个用例开始前还原本地 UI 状态。"""
    tutor = _session_tutor
    tutor.restore_state(tutor.baseline_state)
    yield tutor
    _save_failure_artifacts(request, settings, tutor.page)


@pytest.fixture
def login_page(page, settings):
    return LoginPage(page, settings)


@pytest.fixture
def anonymous_trial_page(h5_session, settings):
    """无登录态的移动端 H5 页面（站点展示「试看中」模式）。"""
    with h5_session.anonymous_page(emulation="mobile") as pg:
        tutor = AiTutorPage(pg, settings)
        tutor.page_errors = tutor.collect_page_errors()
        tutor.open(settings.base_url, require_login=False)
        yield tutor


@pytest.fixture
def anonymous_login_page(h5_session, settings):
    """无登录态的 PC 版登录页（desktop 模拟，用于验证微信扫码入口）。"""
    with h5_session.anonymous_page(emulation="desktop") as pg:
        login = LoginPage(pg, settings)
        login.open(settings.base_url)
        yield login
