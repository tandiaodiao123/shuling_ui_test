"""书灵 5.7.5 后台优化（DXCS-7）反查用例 Web 自动化。

覆盖本批实际通过的页面/DOM/接口观察用例：
- T-46 音频库任务类型筛选选中回显、切换、重置及选项唯一性
- T-49 题目 6911680 内部审核状态复核（列表 / 筛选 / 详情 / 审查报告 / 图书管理弹窗 / 接口）
- T-50 图书 57436「AI二审驳回」弹窗数据、归类 Tab、空态与分页
- T-53 内部审核状态筛选项 value 唯一性与 AI二审通过/驳回不串选
- T-54 审核状态文案在列表 / 筛选 / 详情 / 图书管理汇总的统一性

未覆盖边界（详见报告 v6）：
- T-54 未找到导出入口，导出文件核对未覆盖；
- T-46 刷新/深链态在报告中以 MCP 实测记录，不在此脚本中重复验证；
- T-49 仅覆盖复核样本 6911680，无其他空状态样本。

环境：daily（config.LOGIN_URL），登录态复用 config.STATE_FILE。
所有操作均为只读查询或页面筛选，不点击保存、上架、发起审查、投递等写操作。
"""

import re

from playwright.sync_api import Page, expect


def _open_module(page: Page, module: str):
    """从云协同首页进入书灵AI，再切到指定左侧菜单，返回 iframe locator。"""
    if page.locator("iframe").count() == 0:
        page.get_by_role("button", name="更多").click()
        page.get_by_role("button", name="书灵AI").click()
        page.wait_for_url("**/app.htm?**")
        page.locator("iframe").wait_for(state="visible")
    frame = page.frame_locator("iframe")
    frame.get_by_role("menuitem", name=module).click()
    return frame


def _wait_total(frame) -> None:
    expect(frame.get_by_text(re.compile(r"共\s*\d+\s*条数据")).first).to_be_visible(
        timeout=60000
    )


def _open_internal_status_filter(frame):
    """打开题库「内部审核状态筛选」弹窗，返回 (dialog, 选项 label->value 映射)。"""
    frame.get_by_role("columnheader", name=re.compile("内部审核状态")).get_by_role(
        "img", name="filter"
    ).click()
    dialog = frame.get_by_role("dialog").filter(has_text="内部审核状态筛选").first
    expect(dialog).to_be_visible(timeout=15000)
    return dialog, _checkbox_values(dialog)


def _checkbox_values(dialog) -> dict:
    return dialog.evaluate(
        """el => Object.fromEntries(
            [...el.querySelectorAll('input[type=checkbox]')].map(cb => {
                const label = cb.closest('label');
                return [
                    (label ? label.innerText : (cb.parentElement?.innerText || '')).trim(),
                    cb.value
                ];
            })
        )"""
    )


def _confirm_internal_status_filter(frame, dialog) -> None:
    dialog.get_by_role("button", name="确定筛选").click()
    expect(dialog).to_be_hidden(timeout=15000)


def _question_status_cells(frame) -> list:
    """读取题库表格「内部审核状态」列（第 9 列）的非空单元格文本。"""
    cells = frame.locator("tbody tr td:nth-child(9)").all_inner_texts()
    return [c.strip() for c in cells if c.strip()]


def _search_question(frame, question_id: str) -> None:
    frame.get_by_role("textbox", name="题目 ID").fill(question_id)
    frame.get_by_role("button", name=re.compile(r"查\s*询")).click()


# CASE_WEB_575_07 / T-46：任务类型筛选选中回显、切换、重置与枚举唯一
def test_t46_audio_task_type_filter_selected_state_and_enum(page: Page) -> None:
    frame = _open_module(page, "音频库")
    expect(
        frame.get_by_role("columnheader", name=re.compile("任务类型")).first
    ).to_be_visible(timeout=60000)

    # T-46：任务类型筛选仅两个唯一选项，DOM 选项标签唯一且单选框唯一
    header = frame.get_by_role("columnheader", name=re.compile("任务类型")).first
    header.get_by_role("button").click()
    dropdown = frame.locator(".yt5-antd-table-filter-dropdown:visible").first
    expect(dropdown).to_be_visible(timeout=15000)
    options = [t.strip() for t in dropdown.locator(".yt5-antd-dropdown-menu-item").all_inner_texts()]
    assert options == ["系统创建", "人工创建"], f"任务类型筛选选项不符：{options}"
    assert len(set(options)) == len(options)
    assert dropdown.locator("input[type=radio]").count() == 2

    # T-46：选系统创建后选中态回显，接口枚举 type=1，结果全为系统创建
    dropdown.get_by_role("menuitem", name="系统创建", exact=True).click()
    expect(dropdown.locator("input[type=radio]").nth(0)).to_be_checked()
    with page.expect_response(
        lambda r: "aiExplainAudioTask/listPage.do" in r.url
        and "type=1" in (r.request.post_data or "")
    ) as resp_info:
        dropdown.get_by_role("button", name=re.compile(r"确\s*定")).click()
    payload = resp_info.value.json()
    page_data = payload["data"]["pageData"]
    assert page_data, "系统创建筛选未返回数据"
    assert {str(item.get("type")) for item in page_data} == {"1"}
    expect(
        frame.locator("th").filter(has_text="任务类型").locator(
            ".yt5-antd-table-filter-trigger.active"
        )
    ).to_have_count(1)
    task_types = [
        t.strip()
        for t in frame.locator("tbody tr td:nth-child(11)").all_inner_texts()
        if t.strip()
    ]
    assert task_types and set(task_types) == {"系统创建"}, f"系统创建筛选结果混入：{set(task_types)}"

    # T-46：再次打开筛选，选中态回显系统创建；切换人工创建后接口 type=2
    header.get_by_role("button").click()
    dropdown = frame.locator(".yt5-antd-table-filter-dropdown:visible").first
    expect(dropdown.locator("input[type=radio]").nth(0)).to_be_checked()
    dropdown.get_by_role("menuitem", name="人工创建", exact=True).click()
    with page.expect_response(
        lambda r: "aiExplainAudioTask/listPage.do" in r.url
        and "type=2" in (r.request.post_data or "")
    ) as resp_info:
        dropdown.get_by_role("button", name=re.compile(r"确\s*定")).click()
    payload = resp_info.value.json()
    page_data = payload["data"]["pageData"]
    assert page_data and {str(item.get("type")) for item in page_data} == {"2"}
    task_types = [
        t.strip()
        for t in frame.locator("tbody tr td:nth-child(11)").all_inner_texts()
        if t.strip()
    ]
    assert task_types and set(task_types) == {"人工创建"}, f"人工创建筛选结果混入：{set(task_types)}"

    # T-46：重置清空单选并恢复不限任务类型（请求不带 type 参数）
    header.get_by_role("button").click()
    dropdown = frame.locator(".yt5-antd-table-filter-dropdown:visible").first
    expect(dropdown.locator("input[type=radio]").nth(1)).to_be_checked()
    dropdown.get_by_role("button", name="重置").click()
    assert dropdown.locator("input[type=radio]:checked").count() == 0
    with page.expect_response(
        lambda r: "aiExplainAudioTask/listPage.do" in r.url
        and "type=" not in (r.request.post_data or "")
    ) as resp_info:
        dropdown.get_by_role("button", name=re.compile(r"确\s*定")).click()
    payload = resp_info.value.json()
    page_data = payload["data"]["pageData"]
    assert page_data and {str(item.get("type")) for item in page_data} == {"1", "2"}
    expect(
        frame.locator("th").filter(has_text="任务类型").locator(
            ".yt5-antd-table-filter-trigger.active"
        )
    ).to_have_count(0)


# CASE_WEB_575_08 / T-53：内部审核状态筛选项 value 唯一，AI二审通过/驳回不串选
def test_t53_internal_status_filter_values_unique_and_no_cross_select(
    page: Page,
) -> None:
    frame = _open_module(page, "题库")
    _wait_total(frame)
    frame.get_by_role("button", name="重置全部").click()
    _wait_total(frame)

    # T-53：读取 15 个筛选项 value，AI二审通过=16、AI二审驳回=17，整体唯一
    dialog, values = _open_internal_status_filter(frame)
    assert len(values) == 15, f"内部审核状态筛选项数量不符：{len(values)}：{values}"
    assert len(set(values.values())) == len(values), f"筛选项 value 重复：{values}"
    assert values.get("AI二审通过") == "16", values
    assert values.get("AI二审驳回") == "17", values
    assert "AI初审通过" in values and "AI初审驳回" in values
    assert "AI审查通过" not in values and "AI审查驳回" not in values

    # T-53：只选 AI二审驳回，不串选 AI二审通过
    dialog.get_by_role("checkbox", name="AI二审驳回", exact=True).click()
    _confirm_internal_status_filter(frame, dialog)
    expect(frame.get_by_text("内部审核状态：AI二审驳回")).to_be_visible(timeout=15000)
    statuses = _question_status_cells(frame)
    assert statuses and set(statuses) == {"AI二审驳回"}, f"筛 AI二审驳回 结果异常：{set(statuses)}"

    # T-53：再次打开回显 AI二审驳回，并加选 AI二审通过（并集语义，不串选）
    dialog, _ = _open_internal_status_filter(frame)
    expect(dialog.get_by_role("checkbox", name="AI二审驳回", exact=True)).to_be_checked()
    expect(dialog.get_by_role("checkbox", name="AI二审通过", exact=True)).not_to_be_checked()
    dialog.get_by_role("checkbox", name="AI二审通过", exact=True).click()
    _confirm_internal_status_filter(frame, dialog)
    expect(frame.get_by_text("内部审核状态：AI二审通过")).to_be_visible(timeout=15000)
    expect(frame.get_by_text("内部审核状态：AI二审驳回")).to_be_visible(timeout=15000)
    statuses = _question_status_cells(frame)
    assert set(statuses) == {"AI二审通过", "AI二审驳回"}, f"多选结果异常：{set(statuses)}"

    # T-53：取消不应用刚改的勾选，保留上次筛选条件
    dialog, _ = _open_internal_status_filter(frame)
    dialog.get_by_role("checkbox", name="AI二审通过", exact=True).click()
    dialog.get_by_role("button", name=re.compile(r"取\s*消")).click()
    expect(dialog).to_be_hidden(timeout=10000)
    expect(frame.get_by_text("内部审核状态：AI二审通过")).to_be_visible(timeout=10000)
    expect(frame.get_by_text("内部审核状态：AI二审驳回")).to_be_visible(timeout=10000)

    # T-53：清除此列恢复全部题库
    dialog, _ = _open_internal_status_filter(frame)
    dialog.get_by_role("button", name="清除此列").click()
    expect(dialog).to_be_hidden(timeout=15000)
    expect(frame.locator(".question-bank-filter-tags")).to_have_text("")
    _wait_total(frame)


# CASE_WEB_575_09 / T-54：审核状态文案全页面统一，旧文案不残留
def test_t54_audit_status_wording_unified(page: Page) -> None:
    frame = _open_module(page, "题库")
    _wait_total(frame)
    frame.get_by_role("button", name="重置全部").click()
    _wait_total(frame)

    # T-54：列表使用 AI初审通过/驳回、AI二审通过/驳回，不残留旧状态文案
    list_text = frame.locator("body").inner_text()
    assert "AI初审驳回" in list_text and "AI二审通过" in list_text and "AI二审驳回" in list_text
    assert "AI审查通过" not in list_text and "AI审查驳回" not in list_text

    # T-54：筛选项同步新状态文案，不残留旧状态文案
    dialog, values = _open_internal_status_filter(frame)
    assert {"AI初审通过", "AI初审驳回", "AI二审通过", "AI二审驳回"} <= set(values)
    assert "AI审查通过" not in values and "AI审查驳回" not in values
    dialog.get_by_role("button", name=re.compile(r"取\s*消")).click()
    expect(dialog).to_be_hidden(timeout=10000)

    # T-54：详情页状态文案为 AI二审通过（样本 6911680）
    _search_question(frame, "6911680")
    row = frame.locator("tbody tr").filter(has_text="6911680").first
    expect(row).to_be_visible(timeout=30000)
    detail = None
    try:
        with page.context.expect_page(timeout=60000) as detail_info:
            row.get_by_text("审核题目", exact=True).click()
        detail = detail_info.value
        detail.set_default_timeout(60000)
        detail.wait_for_url("**/questionReview.htm**")
        expect(detail.get_by_text("AI二审通过").first).to_be_visible(timeout=30000)
        assert "AI审查通过" not in detail.locator("body").inner_text()
        assert "AI审查驳回" not in detail.locator("body").inner_text()
    finally:
        if detail is not None:
            detail.close()

    # T-54：图书管理汇总/看板计数文案统一；页面未发现导出入口，导出文件未覆盖
    book_frame = _open_module(page, "图书管理")
    expect(book_frame.get_by_text(re.compile(r"共\s*\d+\s*条图书数据")).first).to_be_visible(
        timeout=60000
    )
    book_text = book_frame.locator("body").inner_text()
    assert "AI初审通过：" in book_text or "AI初审驳回：" in book_text
    assert "AI二审通过：" in book_text and "AI二审驳回：" in book_text
    assert "AI审查通过" not in book_text and "AI审查驳回" not in book_text


# CASE_WEB_575_10 / T-49：题目 6911680 内部审核状态复核（列表/筛选/详情/报告/汇总/接口）
def test_t49_question_6911680_internal_status_consistent(page: Page) -> None:
    frame = _open_module(page, "题库")
    _wait_total(frame)
    frame.get_by_role("button", name="重置全部").click()
    _wait_total(frame)

    # T-49：按题目 ID 查询，接口 auditStatus=16，列表显示 AI二审通过（非空）
    with page.expect_response(
        lambda r: "aiExplainQuestion/listPage.do" in r.url
        and "bizQuestionId=6911680" in (r.request.post_data or "")
    ) as resp_info:
        _search_question(frame, "6911680")
    payload = resp_info.value.json()
    records = payload["data"]["pageData"]
    target = next((x for x in records if str(x.get("bizQuestionId")) == "6911680"), None)
    assert target is not None, "接口未返回题目 6911680"
    assert target.get("auditStatus") == 16, f"auditStatus 非 16：{target.get('auditStatus')}"
    row = frame.locator("tbody tr").filter(has_text="6911680").first
    expect(row).to_be_visible(timeout=30000)
    assert row.locator("td").nth(8).inner_text().strip() == "AI二审通过"

    # T-49：筛选 AI二审通过 + 题目 6911680 仍可定位
    dialog, _ = _open_internal_status_filter(frame)
    dialog.get_by_role("checkbox", name="AI二审通过", exact=True).click()
    _confirm_internal_status_filter(frame, dialog)
    _search_question(frame, "6911680")
    expect(frame.locator("tbody tr").filter(has_text="6911680").first).to_be_visible(timeout=30000)

    # T-49：详情页显示 AI二审通过，AI审查报告可打开并显示多轮节点
    detail = None
    try:
        with page.context.expect_page(timeout=60000) as detail_info:
            frame.locator("tbody tr").filter(has_text="6911680").first.get_by_text(
                "审核题目", exact=True
            ).click()
        detail = detail_info.value
        detail.set_default_timeout(60000)
        detail.wait_for_url("**/questionReview.htm**")
        expect(detail.get_by_text("AI二审通过").first).to_be_visible(timeout=30000)
        detail.get_by_role("button", name="更多", exact=True).click()
        detail.locator(".yt5-antd-dropdown-menu-item").filter(
            has_text="查看AI审查记录"
        ).click()
        report = detail.locator("[role=dialog]").filter(has_text="AI审查报告").first
        expect(report).to_be_visible(timeout=30000)
        expect(report.get_by_text("AI审查进度")).to_be_visible(timeout=15000)
        assert "6911680" in report.inner_text()
        assert report.locator(".ai-audit-report-step-num").count() >= 2
        close_btn = report.locator("button[aria-label=Close]")
        if close_btn.count():
            close_btn.first.click()
    finally:
        if detail is not None:
            detail.close()

    # T-49：图书管理 57436 审核状态明细弹窗包含 6911680（AI二审通过）
    book_frame = _open_module(page, "图书管理")
    book_frame.get_by_placeholder("输入 BookID").fill("57436")
    book_frame.get_by_role("button", name=re.compile(r"筛\s*选")).click()
    book_row = book_frame.locator("tbody tr").filter(has_text="57436").first
    expect(book_row).to_be_visible(timeout=30000)
    book_row.locator("span", has_text="AI二审通过").locator("a").click()
    status_dialog = book_frame.locator("[role=dialog]").filter(has_text="6911680").first
    expect(status_dialog).to_be_visible(timeout=15000)
    assert "6911680" in status_dialog.inner_text()
    assert "AI二审通过" in status_dialog.inner_text()
    close_btn = status_dialog.locator("button[aria-label=Close]")
    if close_btn.count():
        close_btn.first.click()


# CASE_WEB_575_11 / T-50：图书 57436「AI二审驳回」弹窗数据、归类 Tab、空态与分页
def test_t50_book57436_ai_second_reject_dialog_data(page: Page) -> None:
    frame = _open_module(page, "图书管理")
    frame.get_by_placeholder("输入 BookID").fill("57436")
    frame.get_by_role("button", name=re.compile(r"筛\s*选")).click()
    row = frame.locator("tbody tr").filter(has_text="57436").first
    expect(row).to_be_visible(timeout=30000)

    # T-50：点击 AI二审驳回 计数，真实打开弹窗并返回驳回数据
    with page.expect_response(
        lambda r: "aiExplainBook/listQuestion/v2.do" in r.url
    ) as resp_info:
        row.locator("span", has_text="AI二审驳回").locator("a").click()
    payload = resp_info.value.json()
    assert payload.get("success") is True, f"弹窗接口失败：{payload}"
    dialog = frame.locator("[role=dialog]").filter(has_text="AI二审驳回").first
    expect(dialog).to_be_visible(timeout=15000)
    text = dialog.inner_text()
    assert "全部（17）" in text and "结构化驳回（17）" in text
    assert "讲稿驳回（0）" in text and "板书驳回（0）" in text
    assert "6911616" in text and "AI二审驳回" in text
    assert "暂无数据" not in text

    # T-50：结构化驳回 Tab 保留数据；讲稿驳回 Tab 显示明确空态
    dialog.get_by_role("tab", name="结构化驳回（17）").click()
    expect(dialog.get_by_text("6911616")).to_be_visible(timeout=10000)
    dialog.get_by_role("tab", name="讲稿驳回（0）").click()
    expect(dialog.get_by_text("暂无数据")).to_be_visible(timeout=10000)

    # T-50：分页第二页有数据，总条数 17
    dialog.get_by_role("tab", name="全部（17）").click()
    expect(dialog.get_by_text("共 17 条")).to_be_visible(timeout=10000)
    dialog.locator(".yt5-antd-pagination-item-2").click()
    expect(dialog.get_by_text("6911687")).to_be_visible(timeout=10000)
    expect(dialog.get_by_text("共 17 条")).to_be_visible(timeout=10000)
    dialog.locator("button[aria-label=Close]").click()
    expect(dialog).to_be_hidden(timeout=10000)
