"""书链管理后台（SaaS 商家后台 daily）Web 自动化用例。

覆盖 DXCS-7 / 书灵5.7.5 商家后台侧可在 daily 验证的场景：
- CASE_WEB_MERCHANT_01：登录态可进入「书链管理后台」首页
- CASE_WEB_MERCHANT_02 / T-20、T-33（Web 配置部分）：「功能设置」弹窗中
  「班级作业本」「智慧作业本」开关可见、互相独立，取消不落库
- CASE_WEB_MERCHANT_03 / T-19：商家选题「单元题目全选」先二次确认；取消不选中；
  确认后按剩余题量处理并提示
- CASE_WEB_MERCHANT_04 / T-34（剩余题量=0 场景）：单元题目数大于剩余题量时
  拦截并提示，不产生超选

环境：daily（config.MERCHANT_*）；登录态复用/自动生成 config.MERCHANT_STATE_FILE。
用例只读或仅取消，不点击「保存草稿」「提交选题」「功能设置-确定」等写操作。
正常「确认后全部题目选中」路径需剩余题量足够的数据；daily 现有待商家选题图书
剩余题量均为 0（已选=上限），本轮脚本仅验证确认弹窗与上限拦截，保留该缺口。
"""

import re

from playwright.sync_api import Page, expect

from config import MERCHANT_ACCOUNT, MERCHANT_BASE_URL

PHOTO_CORRECTION_URL = (
    f"{MERCHANT_BASE_URL}/home.html#/microwebapp/bms_micro/photoCorrection"
)
MERCHANT_HOME_URL = f"{MERCHANT_BASE_URL}/home.html"
SELECT_BOOK_ID = "57332"


def _open_photo_correction(page: Page) -> None:
    """打开商家后台「拍照批改·AI讲题」列表页。"""
    page.goto(PHOTO_CORRECTION_URL, wait_until="domcontentloaded", timeout=60000)
    expect(page.get_by_text("功能设置", exact=True).first).to_be_visible(timeout=60000)


def _open_merchant_select_page(page: Page, book_id: str = SELECT_BOOK_ID) -> Page:
    """拍照批改·AI讲题 → 讲题制作状态=待商家选题 → 选择讲题题目 → aiExplain(select)。"""
    _open_photo_correction(page)

    # 筛选项「讲题制作状态」：打开下拉后选「待商家选题」
    status_select = page.locator(
        ".bms_micro-select-selection-placeholder", has_text="讲题制作状态"
    ).first
    status_select.locator(
        "xpath=ancestor::div[contains(@class,'bms_micro-select-selector')]"
    ).click()
    page.locator(".bms_micro-select-item-option", has_text="待商家选题").first.click()
    page.get_by_role("button", name="筛 选").click()

    # 定位指定图书行（默认 57332：本书累计 19 题，已选=上限 10）
    row = page.locator("tbody tr").filter(has_text=f"图书ID：{book_id}").first
    expect(row).to_be_visible(timeout=30000)

    with page.context.expect_page(timeout=60000) as new_page_info:
        row.get_by_text("选择讲题题目", exact=True).click()

    select_page = new_page_info.value
    select_page.set_default_timeout(60000)
    select_page.wait_for_url("**/aiExplain.htm**", timeout=60000)
    expect(
        select_page.get_by_text("选择需要制作AI讲题的题目", exact=True)
    ).to_be_visible(timeout=30000)
    return select_page


# CASE_WEB_MERCHANT_01：登录态可进入书链管理后台首页
def test_merchant_home_logged_in(merchant_page: Page) -> None:
    merchant_page.goto(MERCHANT_HOME_URL, wait_until="domcontentloaded", timeout=60000)
    expect(merchant_page).to_have_title(re.compile("书链管理后台"))
    expect(merchant_page.get_by_text("商家概况", exact=True).first).to_be_visible(
        timeout=30000
    )
    expect(merchant_page.get_by_text(MERCHANT_ACCOUNT, exact=True).first).to_be_visible(
        timeout=30000
    )
    expect(
        merchant_page.get_by_text("拍照批改·AI讲题", exact=True).first
    ).to_be_visible(timeout=30000)


# CASE_WEB_MERCHANT_02 / T-20、T-33（Web 配置部分）：功能设置弹窗中班级作业本/智慧作业本开关独立，取消不保存
def test_t20_t33_function_settings_class_workbook_switches(merchant_page: Page) -> None:
    _open_photo_correction(merchant_page)
    merchant_page.get_by_text("功能设置", exact=True).first.click()

    dialog = merchant_page.locator("[role=dialog]").first
    expect(dialog).to_be_visible(timeout=15000)
    for label in [
        "功能设置",
        "主功能区域",
        "拍照批改",
        "AI讲题",
        "次功能区域",
        "班级作业本",
        "智慧作业本",
        "抹除笔迹",
        "答案查看权限",
    ]:
        expect(dialog).to_contain_text(label)

    homework = dialog.get_by_role("checkbox", name="班级作业本", exact=True)
    items = dialog.get_by_role("checkbox", name="智慧作业本", exact=True)
    expect(homework).to_be_visible()
    expect(items).to_be_visible()

    homework_before, items_before = homework.is_checked(), items.is_checked()
    # 切换智慧作业本，不应联动改变班级作业本
    items.click()
    if items_before:
        expect(items).not_to_be_checked()
    else:
        expect(items).to_be_checked()
    assert homework.is_checked() == homework_before

    # 取消后重新打开，两个开关都恢复原值（不落库）
    dialog.get_by_role("button", name="取 消").click()
    expect(dialog).to_be_hidden(timeout=10000)

    merchant_page.get_by_text("功能设置", exact=True).first.click()
    dialog2 = merchant_page.locator("[role=dialog]").first
    expect(dialog2).to_be_visible(timeout=15000)
    assert (
        dialog2.get_by_role("checkbox", name="班级作业本", exact=True).is_checked()
        == homework_before
    )
    assert (
        dialog2.get_by_role("checkbox", name="智慧作业本", exact=True).is_checked()
        == items_before
    )
    dialog2.get_by_role("button", name="取 消").click()
    expect(dialog2).to_be_hidden(timeout=10000)


# CASE_WEB_MERCHANT_03 / T-19：单元题目全选先弹二次确认；取消不选中，确认后出现选中结果并提示
def test_t19_merchant_unit_select_all_requires_confirm(merchant_page: Page) -> None:
    select_page = _open_merchant_select_page(merchant_page)

    select_page.get_by_text("单元题目全选", exact=True).click()
    dialog = select_page.locator("[role=dialog]").filter(
        has_text="确认全选单元题目"
    ).first
    expect(dialog).to_be_visible(timeout=15000)
    text = dialog.inner_text()
    assert "确认将「" in text and "题选中" in text, f"二次确认文案不符：{text!r}"

    # 取消：弹窗关闭，不出现「已选 N 题」目录标记
    dialog.get_by_role("button", name="取 消").click()
    expect(dialog).to_be_hidden(timeout=10000)
    expect(select_page.get_by_text(re.compile(r"已选\d+题"))).to_have_count(0)

    # 确认：弹窗关闭，目录出现已选标记（daily 57332 剩余题量为 0，仅选满上限 10 题）
    select_page.get_by_text("单元题目全选", exact=True).click()
    dialog = select_page.locator("[role=dialog]").filter(
        has_text="确认全选单元题目"
    ).first
    expect(dialog).to_be_visible(timeout=15000)
    dialog.get_by_role("button", name="确认全选").click()
    expect(dialog).to_be_hidden(timeout=10000)
    expect(select_page.get_by_text(re.compile(r"已选\d+题")).first).to_be_visible(
        timeout=15000
    )


# CASE_WEB_MERCHANT_04 / T-34：单元题目数大于剩余题量时，确认全选被拦截并提示，不产生超选
def test_t34_unit_select_all_respects_remaining_quota(merchant_page: Page) -> None:
    select_page = _open_merchant_select_page(merchant_page)
    body = select_page.locator("body").inner_text()
    assert "本书累计" in body and "本书免费选题制作" in body

    select_page.get_by_text("单元题目全选", exact=True).click()
    dialog = select_page.locator("[role=dialog]").filter(
        has_text="确认全选单元题目"
    ).first
    expect(dialog).to_be_visible(timeout=15000)
    assert re.search(r"全部 \d+ 题选中", dialog.inner_text()), dialog.inner_text()

    dialog.get_by_role("button", name="确认全选").click()
    expect(dialog).to_be_hidden(timeout=10000)

    # daily bookId=57332：已选 10 / 上限 10，单元共 19 题，确认后拦截并提示，不超选
    expect(
        select_page.get_by_text("剩余题量不足，无法继续选择", exact=True)
    ).to_be_visible(timeout=15000)
    expect(select_page.get_by_text("已选10题", exact=True).first).to_be_visible()
    expect(select_page.get_by_text("已选19题", exact=True)).to_have_count(0)
