import re

import pytest
from playwright.sync_api import expect


@pytest.mark.smoke
def test_home_enters_mobile_h5_without_login(ai_tutor_page, page, settings):
    expect(page).to_have_title("AI讲题")
    assert ai_tutor_page.is_h5_layout(), "应展示移动端 H5 页面（.question-explain-root）"
    assert not ai_tutor_page.is_pc_layout(), "不应进入 PC 版页面（platform=pc / .pc-workspace）"
    assert ai_tutor_page.is_logged_in(), "应直接进入已登录的 H5，而不是未登录的「试看中」模式"
    assert "platform=pc" not in page.url

    viewport = page.evaluate(
        "() => ({width: window.innerWidth, height: window.innerHeight, outerWidth: window.outerWidth, dpr: window.devicePixelRatio})"
    )
    if settings.use_fill_window:
        # 窗口填充模式：页面视口等于真实浏览器窗口内容区，H5 内容应横向撑满整个窗口
        assert viewport["width"] == viewport["outerWidth"], "H5 内容应撑满浏览器窗口宽度"
        root_box = ai_tutor_page.root.bounding_box()
        assert root_box is not None and abs(root_box["width"] - viewport["width"]) <= 1, (
            f"H5 根容器宽度应撑满窗口：root={root_box}, innerWidth={viewport['width']}"
        )
    else:
        assert viewport["width"] == settings.viewport_width
        assert viewport["height"] == settings.viewport_height
        assert viewport["dpr"] == settings.device_scale_factor

    expect(ai_tutor_page.timer).to_be_visible()
    expect(ai_tutor_page.start_button).to_be_visible()
    expect(ai_tutor_page.board_scroll).to_be_visible()
    expect(ai_tutor_page.teacher_image).to_be_visible()
    expect(ai_tutor_page.large_screen_button).to_be_visible()

    topbar = ai_tutor_page.topbar_values()
    assert topbar[0] == "大屏"
    assert len(topbar) == 4, f"顶栏应有 大屏/黑板/倍速/字幕 四个控制，实际：{topbar}"
    assert re.fullmatch(r"\d+%|关", topbar[1]), f"黑板比例文案异常：{topbar[1]}"
    assert re.fullmatch(r"\d+(\.\d+)?x", topbar[2]), f"倍速文案异常：{topbar[2]}"
    assert topbar[3] in {"开", "关"}

    question = ai_tutor_page.question_text()
    assert "西门豹治邺（节选）" in question
    assert "1. 整体感知" in question


@pytest.mark.smoke
def test_page_loads_without_js_errors(ai_tutor_page):
    assert ai_tutor_page.page_errors == [], f"页面存在 JS 运行时错误：{ai_tutor_page.page_errors}"
