import pytest
from playwright.sync_api import expect


@pytest.mark.ui
def test_question_and_board_show(ai_tutor_page, page):
    expect(ai_tutor_page.start_button).to_be_visible()
    expect(ai_tutor_page.board_scroll).to_be_visible()
    expect(ai_tutor_page.teacher_image).to_be_visible()

    body = page.locator("body").inner_text()
    assert "点击开始讲题" in body
    assert "试看中" not in body, "已登录状态不应展示「试看中」标记"
    assert "讲解板书" not in body, "移动端 H5 不应出现 PC 版的「讲解板书」两栏布局"

    question = ai_tutor_page.question_text()
    assert "西门豹治邺（节选）" in question
    for keyword in ("推断分析", "评价鉴赏", "创新运用"):
        assert keyword in question


@pytest.mark.ui
def test_start_explain_button_ready(ai_tutor_page):
    button = ai_tutor_page.start_button
    expect(button).to_be_visible()
    expect(button).to_be_enabled()
    assert "点击开始讲题" in button.inner_text()


@pytest.mark.ui
def test_board_scale_menu_changes_board(ai_tutor_page):
    items = ai_tutor_page.open_board_menu()
    assert items == ["20%", "40%", "60%", "隐藏黑板"]

    current = ai_tutor_page.board_trigger.inner_text().strip()
    target = "40%" if current != "40%" else "60%"
    stem_before = ai_tutor_page.stem_panel_height()
    board_before = ai_tutor_page.board_height()

    ai_tutor_page.select_dropdown_item(target)
    expect(ai_tutor_page.board_trigger).to_have_text(target)
    expect(ai_tutor_page.board_scroll).to_be_visible()

    ai_tutor_page.page.wait_for_timeout(400)
    stem_after = ai_tutor_page.stem_panel_height()
    board_after = ai_tutor_page.board_height()
    assert abs(stem_after - stem_before) > 30 or abs(board_after - board_before) > 30, (
        f"切换黑板比例后布局高度应变化：stem {stem_before}->{stem_after}, board {board_before}->{board_after}"
    )


@pytest.mark.ui
def test_board_can_hide_and_restore(ai_tutor_page):
    ai_tutor_page.select_board_option("隐藏黑板")
    expect(ai_tutor_page.board_trigger).to_have_text("关")

    ai_tutor_page.select_board_option("40%")
    expect(ai_tutor_page.board_trigger).to_have_text("40%")
    expect(ai_tutor_page.board_scroll).to_be_visible()


@pytest.mark.ui
def test_speed_menu_selects_rate(ai_tutor_page):
    items = ai_tutor_page.open_speed_menu()
    assert items == ["0.75x", "0.9x", "1.0x", "1.25x", "1.5x"]

    # 倍速会写入 localStorage，选一个与当前不同的值验证后恢复，避免污染 persistent profile
    current = ai_tutor_page.speed_trigger.inner_text().strip()
    target = "0.9x" if current != "0.9x" else "1.25x"
    ai_tutor_page.select_dropdown_item(target)
    expect(ai_tutor_page.speed_trigger).to_have_text(target)

    ai_tutor_page.select_speed(current)
    expect(ai_tutor_page.speed_trigger).to_have_text(current)


@pytest.mark.ui
def test_subtitle_toggle_switches(ai_tutor_page):
    toggle = ai_tutor_page.subtitle_toggle
    expect(toggle).to_have_text("开")

    ai_tutor_page.toggle_subtitle()
    expect(toggle).to_have_text("关")

    ai_tutor_page.toggle_subtitle()
    expect(toggle).to_have_text("开")


@pytest.mark.ui
def test_large_screen_drawer_opens_and_closes(ai_tutor_page):
    drawer = ai_tutor_page.open_large_screen_drawer()
    text = ai_tutor_page.drawer_text()
    assert "在大屏上看讲解" in text
    assert "电脑、Pad 都能看，题目板书更清晰" in text
    assert "复制链接" in text
    expect(ai_tutor_page.drawer_copy_button).to_be_visible()
    expect(ai_tutor_page.drawer_close_button).to_be_visible()

    ai_tutor_page.close_large_screen_drawer()
    expect(drawer).to_be_hidden()


@pytest.mark.ui
def test_resize_handle_changes_stem_height(ai_tutor_page):
    before = ai_tutor_page.stem_panel_height()
    ai_tutor_page.drag_resize_handle(-90)
    ai_tutor_page.page.wait_for_timeout(400)
    after = ai_tutor_page.stem_panel_height()
    assert after < before - 30, f"向上拖拽手柄后题目面板应变矮：{before} -> {after}"
