"""书灵 5.7.5 后台优化（DXCS-7）Web 用例。

覆盖本次实际通过的用例：
- T-06 音频库待处理任务显示「查看题目」并打开只读弹窗
- T-17 AI 审查报告多轮节点、审查时间与节点工作流排查
- T-21 批改制作详情页答案附件浮窗与下载
- T-22 答案附件无删除入口
- T-24 工作台标签列表接口失败时显示占位、不白屏
- T-39 AI 审查错误明细一级+二级筛选与重置

未覆盖（报告中已说明缺口）：其余用例为失败、待确认或阻塞，不沉淀脚本。

环境：daily（config.LOGIN_URL 所在环境），登录态复用 config.STATE_FILE。
用例只读查询/下载既有附件，不做保存、发起审查、投放或删除等写操作。
"""

import re

from playwright.sync_api import Page, expect

TOTAL_PATTERN = re.compile(r"共\s*\d+\s*条")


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
    expect(frame.get_by_text(TOTAL_PATTERN).first).to_be_visible(timeout=60000)


def _open_answer_attachment_dialog(page: Page, book_id: str = "57429"):
    """图书管理点图书名称 → 拍照批改详情页 → 查看答案附件，返回 (cut页, 附件弹窗)。"""
    frame = _open_module(page, "图书管理")
    frame.get_by_placeholder("输入 BookID").fill(book_id)
    frame.get_by_role("button", name=re.compile(r"筛\s*选")).click()
    row = frame.locator("tbody tr").filter(has_text=book_id).first
    expect(row).to_be_visible(timeout=30000)

    with page.context.expect_page(timeout=60000) as cut_info:
        row.locator("td").nth(2).locator("div.text-blue-6").first.click()
    cut = cut_info.value
    cut.set_default_timeout(60000)
    cut.wait_for_url("**/cutPage.htm**")
    cut.get_by_role("button", name="查看答案附件").click()

    dialog = cut.locator("[role=dialog]").filter(has_text="附件").first
    expect(dialog).to_be_visible(timeout=30000)
    return cut, dialog


# CASE_WEB_575_01 / T-06：待处理任务显示「查看题目」，点开为只读弹窗
def test_t06_pending_audio_task_shows_view_question(page: Page) -> None:
    frame = _open_module(page, "音频库")
    expect(frame.get_by_role("button", name="批量投放讲题系统")).to_be_visible(timeout=60000)

    # T-06：待处理任务操作栏显示「查看题目」
    rows = frame.locator("tbody tr").filter(has_text="待处理")
    expect(rows.first).to_be_visible(timeout=30000)
    assert rows.count() > 0
    for i in range(rows.count()):
        expect(rows.nth(i).get_by_text("查看题目", exact=True)).to_be_visible()

    # T-06：点开弹窗展示题目信息
    rows.first.get_by_text("查看题目", exact=True).click()
    dialog = frame.locator("[role=dialog]").filter(has_text="查看题目").first
    expect(dialog).to_be_visible(timeout=15000)
    text = dialog.inner_text()
    assert "题目名称" in text and "题目ID" in text
    dialog.locator("button[aria-label=Close]").click()
    expect(dialog).to_be_hidden(timeout=10000)


# CASE_WEB_575_02 / T-17：AI 审查报告展示多轮节点、审查时间，点数字可排查工作流
def test_t17_ai_audit_report_multi_round_nodes(page: Page) -> None:
    frame = _open_module(page, "题库")
    _wait_total(frame)

    # T-17：定位存在多轮审查记录的题目 6911325
    frame.get_by_role("textbox", name="题目 ID").fill("6911325")
    frame.get_by_role("button", name=re.compile(r"查\s*询")).click()
    row = frame.locator("tbody tr").filter(has_text="6911325").first
    expect(row).to_be_visible(timeout=30000)
    with page.context.expect_page(timeout=60000) as wb_info:
        row.locator("a").filter(has_text=re.compile(r"^审核题目$")).click()
    wb = wb_info.value
    wb.set_default_timeout(60000)
    try:
        wb.wait_for_url("**/questionReview.htm**")
        # 既有待确认 AI 优化结果浮窗会自动打开；关闭它，不点击保存/暂不保存
        opt_dialog = wb.locator("[role=dialog]").filter(has_text="AI优化结果")
        if opt_dialog.count() > 0 and opt_dialog.first.is_visible():
            opt_dialog.first.locator("button[aria-label=Close]").click()

        # T-17：更多 → 查看AI审查记录
        wb.get_by_role("button", name="更多", exact=True).click()
        wb.locator(".yt5-antd-dropdown-menu-item").filter(has_text="查看AI审查记录").click()
        report = wb.locator("[role=dialog]").filter(has_text="AI审查报告").first
        expect(report).to_be_visible(timeout=30000)
        expect(report.get_by_text("AI审查进度")).to_be_visible(timeout=15000)

        # T-17：多轮节点与审查时间可见（6911325 有 2 轮共 5 个节点）
        nodes = report.locator(".ai-audit-report-step-num")
        expect(nodes.first).to_be_visible(timeout=15000)
        assert nodes.count() >= 2, f"多轮节点数量不足：{nodes.count()}"
        assert re.search(
            r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", report.inner_text()
        ), "审查报告未显示审查时间"
        assert "暂无AI审查错误" in report.inner_text()

        # T-17：点击节点数字按对应 runId 打开 dify 工作流排查
        with wb.context.expect_event(
            "request",
            predicate=lambda r: "dify.yuntim.com" in r.url,
            timeout=15000,
        ):
            report.locator(".ai-audit-report-step-num").filter(
                has_text=re.compile(r"^4$")
            ).first.click()
    finally:
        wb.close()


# CASE_WEB_575_03 / T-21：答案附件浮窗显示附件，点击可下载且文件名/格式正确
def test_t21_answer_attachment_modal_and_download(page: Page) -> None:
    cut, dialog = _open_answer_attachment_dialog(page, "57429")
    try:
        # T-21：浮窗显示答案附件
        filename = dialog.locator("div.cursor-pointer").filter(
            has_text=re.compile(r"\.pdf$")
        ).first
        expect(filename).to_be_visible(timeout=10000)
        assert ".pdf" in filename.inner_text()

        # T-21：点击附件触发下载，文件名保留且为 PDF
        with cut.expect_download(timeout=30000) as dl_info:
            filename.click()
        download = dl_info.value
        assert download.suggested_filename.endswith(".pdf")
        assert download.failure() is None, "附件下载失败"
    finally:
        cut.close()


# CASE_WEB_575_04 / T-22：答案附件浮窗无删除入口，附件仍可正常展示
def test_t22_answer_attachment_has_no_delete_entry(page: Page) -> None:
    cut, dialog = _open_answer_attachment_dialog(page, "57429")
    try:
        # T-22：附件存在且浮窗内无删除按钮/删除文案
        filename = dialog.locator("div.cursor-pointer").filter(
            has_text=re.compile(r"\.pdf$")
        ).first
        expect(filename).to_be_visible(timeout=10000)
        assert dialog.get_by_text(re.compile("删除")).count() == 0
        assert dialog.get_by_role("button", name=re.compile("删除")).count() == 0
        assert dialog.locator("button[aria-label=Close]").count() == 1
        assert ".pdf" in filename.inner_text()
    finally:
        cut.close()


# CASE_WEB_575_05 / T-24：工作台标签列表接口失败时显示占位，不白屏、不残留旧标签
def test_t24_workbench_label_api_failure_shows_placeholder(page: Page) -> None:
    frame = _open_module(page, "题库")
    _wait_total(frame)
    frame.get_by_role("button", name="重置全部").click()
    _wait_total(frame)

    def _fail_list_api(route):
        route.fulfill(
            status=500,
            content_type="application/json",
            body='{"success":false,"msg":"QA injected 500"}',
        )

    page.context.route("**/aiExplainQuestion/listPage.do", _fail_list_api)
    wb = None
    try:
        # T-24：进入工作台时列表接口 500
        with page.context.expect_page(timeout=60000) as wb_info:
            frame.get_by_role("button", name="进入工作台").click()
        wb = wb_info.value
        wb.set_default_timeout(60000)

        # T-24：显示空态占位与 0 道题，不白屏、不误显示旧标签
        expect(wb.get_by_text("暂无题目数据").first).to_be_visible(timeout=30000)
        body = wb.locator("body").inner_text()
        assert re.search(r"审核题目（共0道题）", body), f"未显示 0 题占位：{body[:200]}"
        assert "商家待审" not in body
    finally:
        page.context.unroute("**/aiExplainQuestion/listPage.do")
        if wb is not None:
            wb.close()


def _open_error_detail_dialog(frame, category: str):
    """在图书管理 57429 行打开指定一级错误分类的明细弹窗。"""
    row = frame.locator("tbody tr").filter(has_text="57429").first
    expect(row).to_be_visible(timeout=30000)
    cell = row.locator("td").nth(11)
    index = 0 if category == "题目结构化错误" else 1
    cell.locator("a").nth(index).click()
    dialog = frame.locator("[role=dialog]").filter(has_text=category).first
    expect(dialog).to_be_visible(timeout=15000)
    return dialog


def _open_reason_filter(frame, dialog):
    dialog.locator("thead th").filter(has_text="错误原因").locator(
        ".yt5-antd-table-filter-trigger"
    ).click()
    popup = frame.locator(".yt5-antd-table-filter-dropdown:visible").first
    expect(popup).to_be_visible(timeout=10000)
    return popup


def _checked_reason(popup) -> str:
    return popup.evaluate(
        """el => {
            const r = el.querySelector('input[type=radio]:checked');
            return r ? (r.closest('li')?.innerText || '').trim() : '';
        }"""
    )


# CASE_WEB_575_06 / T-39：AI 审查错误明细一级+二级筛选、取消二级与切换一级重置
def test_t39_error_detail_level1_level2_filter_reset(page: Page) -> None:
    frame = _open_module(page, "图书管理")
    frame.get_by_placeholder("输入 BookID").fill("57429")
    frame.get_by_role("button", name=re.compile(r"筛\s*选")).click()

    # T-39：一级=题目结构化错误，默认二级=全部
    dialog = _open_error_detail_dialog(frame, "题目结构化错误")
    popup = _open_reason_filter(frame, dialog)
    assert _checked_reason(popup) == "全部", "错误原因默认未选中全部"

    # T-39：同时选一级错误与二级类型（降级过度）→ 结果收窄且匹配
    popup.get_by_text("降级过度", exact=True).click()
    popup.get_by_role("button", name=re.compile(r"确\s*定")).click()
    rows = dialog.locator("tbody tr").filter(has_text=re.compile(r".+"), visible=True)
    expect(rows).to_have_count(6, timeout=15000)
    assert all("降级过度" in text for text in rows.all_inner_texts())

    # T-39：取消二级（选回全部）→ 恢复该一级全部 15 条，无异常残留
    popup = _open_reason_filter(frame, dialog)
    popup.get_by_text("全部", exact=True).click()
    popup.get_by_role("button", name=re.compile(r"确\s*定")).click()
    expect(dialog.get_by_text("共 15 条")).to_be_visible(timeout=15000)
    dialog.locator("button[aria-label=Close]").click()
    expect(dialog).to_be_hidden(timeout=10000)

    # T-39：切换一级（讲稿错误）→ 二级筛选重置为全部，结果正确
    dialog = _open_error_detail_dialog(frame, "讲稿错误")
    expect(dialog.get_by_text("共 5 条")).to_be_visible(timeout=15000)
    popup = _open_reason_filter(frame, dialog)
    assert _checked_reason(popup) == "全部", "切换一级错误分类后二级未重置"
    popup.get_by_role("button", name=re.compile(r"取\s*消")).click()
    dialog.locator("button[aria-label=Close]").click()
    expect(dialog).to_be_hidden(timeout=10000)

