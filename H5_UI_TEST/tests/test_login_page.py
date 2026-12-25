import pytest
from playwright.sync_api import expect


@pytest.mark.auth
def test_anonymous_visit_shows_trial_h5(anonymous_trial_page):
    """无登录态访问移动端 H5：页面仍展示 H5，但为「试看中」模式（无大屏入口）。"""
    tutor = anonymous_trial_page
    expect(tutor.root).to_be_visible()
    expect(tutor.trial_flag).to_be_visible()
    expect(tutor.trial_flag).to_have_text("试看中")
    expect(tutor.start_button).to_be_visible()
    assert tutor.is_h5_layout(), "未登录也应展示移动端 H5 页面"
    assert not tutor.is_pc_layout(), "不应出现 PC 版布局"
    assert not tutor.has_large_screen_button(), "未登录试看模式不应出现「大屏」入口"
    assert "西门豹治邺（节选）" in tutor.question_text()

    topbar = tutor.topbar_values()
    assert len(topbar) == 3, f"未登录顶栏应有 黑板/倍速/字幕 三个控制，实际：{topbar}"
    assert "大屏" not in topbar


@pytest.mark.auth
def test_unauthenticated_pc_login_page_shows_wechat_qr(anonymous_login_page):
    """PC 版登录页仍展示微信扫码二维码（扫码登录脚本依赖此入口）。"""
    page = anonymous_login_page
    expect(page.card).to_be_visible(timeout=15_000)
    page.wait_for_qr(timeout_ms=20_000)
    expect(page.qr_image).to_be_visible()
    assert "微信扫码即可登录" in page.body_text()
    assert "platform=pc" in page.page.url
