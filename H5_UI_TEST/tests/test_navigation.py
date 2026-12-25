import re

import pytest
from playwright.sync_api import expect


@pytest.mark.ui
def test_back_button_returns_to_previous_page(ai_tutor_page, page):
    assert "aiTutor/home.htm" in page.url

    ai_tutor_page.click_back()
    page.wait_for_url(re.compile(r"^about:blank"), timeout=5_000)
    expect(page).not_to_have_url(re.compile(r"aiTutor/home\.htm"))
