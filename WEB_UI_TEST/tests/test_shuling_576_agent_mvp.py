"""书灵 5.7.6 agent讲解MVP（DXCS-8）Web 用例。

覆盖本次实际通过的用例（只读/拦截验证，不提交写操作）：
- T-001 / UI-27 抓题弹窗生成模式必选单选（默认传统模式、选项切换）
- T-011 终审审核按钮与下拉选项（只读，不提交）
- T-012 / T-013 图书管理统计映射与任务状态（接口对账）
- T-018 agent题与传统题详情顶部按钮显隐
- T-019 讲解 JSON 默认收起、展开/收起内容保留
- T-021 详情内嵌 H5 预览渲染、无录音、上下步与目录可用
- T-040 AI优化空文本必填拦截
- T-056 优化历史倒序展示
- T-066 书灵AI 原有菜单入口回归
- T-069 详情页 125%/150% 页面缩放无横向溢出（CSS zoom 模拟）
- T-073 题目详情直达与刷新数据恢复

未沉淀（报告中已说明）：失败、阻塞、待确认与未执行项；抓题提交、终审提交、AI优化提交等写操作
仅沉淀实际通过的只读或拦截部分，不自动改业务数据。

环境：daily（config.LOGIN_URL 所在环境），登录态复用 config.STATE_FILE。
"""

import re

from playwright.sync_api import Page, expect

TOTAL_PATTERN = re.compile(r"共\s*\d+\s*条数据")
BOOK_TOTAL_PATTERN = re.compile(r"共\s*\d+\s*条图书数据")
DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")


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


def _open_question_detail(page: Page, question_id: str):
    """在题库按题目 ID 查询并打开「审核题目」新标签页。"""
    frame = _open_module(page, "题库")
    expect(frame.get_by_text(TOTAL_PATTERN).first).to_be_visible(timeout=60000)
    frame.get_by_role("textbox", name="题目 ID").fill(question_id)
    frame.get_by_placeholder("输入 bookid，精确搜索").fill("")
    with page.expect_response(
        lambda r: "aiExplainQuestion/listPage.do" in r.url, timeout=30000
    ):
        frame.get_by_role("button", name=re.compile(r"查\s*询")).click()
    row = frame.locator("tbody tr").filter(has_text=question_id).first
    expect(row).to_be_visible(timeout=30000)
    with page.context.expect_page(timeout=60000) as popup_info:
        row.get_by_text("审核题目", exact=True).click()
    detail = popup_info.value
    detail.set_default_timeout(60000)
    detail.wait_for_load_state("domcontentloaded")
    expect(detail.get_by_text(f"题目ID: {question_id}")).to_be_visible(timeout=30000)
    return detail


# CASE_WEB_576_01 / T-001 / UI-27：抓题弹窗生成模式必选单选与默认态
def test_t001_grab_dialog_gen_mode_radio(page: Page) -> None:
    frame = _open_module(page, "题库")
    expect(frame.get_by_text(TOTAL_PATTERN).first).to_be_visible(timeout=60000)

    # T-001 / UI-27：按题目 ID 抓取弹窗显示传统模式/agent模式，默认选中传统模式
    frame.get_by_role("button", name="抓取题目").click()
    frame.locator(".yt5-antd-dropdown-menu").get_by_text("按题目id抓取", exact=True).click()
    dialog = frame.locator("[role=dialog]").filter(has_text="按题目id抓取题目").first
    expect(dialog).to_be_visible(timeout=15000)
    radios = dialog.locator("input[type=radio]")
    assert radios.count() == 2
    labels = [r.locator("xpath=..").inner_text().strip() for r in radios.all()]
    assert labels == ["传统模式", "agent模式"], labels
    assert radios.nth(0).is_checked()
    assert not radios.nth(1).is_checked()

    # T-001：可切换为 agent 模式，单选互斥
    radios.nth(1).check()
    assert radios.nth(1).is_checked()
    assert not radios.nth(0).is_checked()
    radios.nth(0).check()
    assert radios.nth(0).is_checked()
    dialog.locator("button[aria-label=Close]").click()
    expect(dialog).to_be_hidden(timeout=10000)

    # UI-27：按书抓取弹窗同样包含生成模式两项且默认传统模式
    frame.get_by_role("button", name="抓取题目").click()
    frame.locator(".yt5-antd-dropdown-menu").get_by_text("按书抓取", exact=True).click()
    book_dialog = frame.locator("[role=dialog]").filter(has_text="按书抓取题目").first
    expect(book_dialog).to_be_visible(timeout=15000)
    # 生成模式两项位于「生成模式」表单项内
    gen_group = book_dialog.locator(".yt5-antd-form-item").filter(has_text="生成模式").first
    gen_inputs = gen_group.locator("input[type=radio]")
    assert gen_inputs.count() == 2
    gen_labels = [r.locator("xpath=..").inner_text().strip() for r in gen_inputs.all()]
    assert gen_labels == ["传统模式", "agent模式"], gen_labels
    assert gen_inputs.nth(0).is_checked()
    book_dialog.locator("button[aria-label=Close]").click()
    expect(book_dialog).to_be_hidden(timeout=10000)


# CASE_WEB_576_02 / T-011：终审审核按钮与下拉选项（只读）
def test_t011_final_review_dropdown_options(page: Page) -> None:
    detail = _open_question_detail(page, "6902387")
    try:
        # T-011：agent 题详情顶部显示「终审审核」
        review_btn = detail.get_by_role("button", name=re.compile(r"终审审核"))
        expect(review_btn).to_be_visible(timeout=30000)
        review_btn.click()
        # T-011：下拉包含终审通过/终审驳回
        items = detail.locator(".yt5-antd-dropdown-menu-item")
        expect(items.filter(has_text="终审通过")).to_be_visible(timeout=10000)
        expect(items.filter(has_text="终审驳回")).to_be_visible(timeout=10000)
        assert items.count() == 2
        detail.keyboard.press("Escape")
    finally:
        detail.close()


# CASE_WEB_576_03 / T-012 / T-013：图书管理统计映射与任务状态
def test_t012_t013_book_stats_and_task_status(page: Page) -> None:
    frame = _open_module(page, "图书管理")
    expect(frame.get_by_text(BOOK_TOTAL_PATTERN).first).to_be_visible(timeout=60000)

    # T-013：含任一 agent 题的图书任务状态为待平台终审（book 55460 全 agent 题）
    frame.get_by_placeholder("输入 BookID").fill("55460")
    with page.expect_response(
        lambda r: "aiExplainBook/listPage.do" in r.url, timeout=30000
    ) as resp_info:
        frame.get_by_role("button", name=re.compile(r"筛\s*选")).click()
    book = resp_info.value.json()["data"]["pageData"][0]
    assert book["bookId"] == 55460
    assert book["taskStatus"] == 8
    gen = book["genStatus"]
    assert gen["finish"] + gen["explanationFail"] + gen["explanationing"] == book["totalItem"]
    assert sum(book["auditStatus"].values()) == book["totalItem"]
    row = frame.locator("tbody tr").filter(has_text="55460").first
    expect(row).to_contain_text("待平台终审", timeout=30000)
    expect(row).to_contain_text("讲解稿生成失败", timeout=10000)
    expect(row).to_contain_text("任务完成", timeout=10000)
    expect(row).to_contain_text("AI审查完成：--", timeout=10000)

    # T-013：仅传统题的图书保持原任务状态（book 57463 仅 1 道传统题）
    frame.get_by_placeholder("输入 BookID").fill("57463")
    with page.expect_response(
        lambda r: "aiExplainBook/listPage.do" in r.url, timeout=30000
    ) as resp_info2:
        frame.get_by_role("button", name=re.compile(r"筛\s*选")).click()
    book2 = resp_info2.value.json()["data"]["pageData"][0]
    assert book2["bookId"] == 57463
    assert book2["taskStatus"] == 5
    row2 = frame.locator("tbody tr").filter(has_text="57463").first
    expect(row2).to_contain_text("待平台初审", timeout=30000)


# CASE_WEB_576_04 / T-018：agent题隐藏4按钮并显示终审审核，传统题保留原按钮
def test_t018_agent_and_traditional_detail_buttons(page: Page) -> None:
    agent_detail = _open_question_detail(page, "6902391")
    try:
        # T-018：agent 题顶部隐藏重新合成/AI审查报告/AI优化/发起AI审查
        for name in ("重新合成", "AI审查报告", "AI优化", "发起AI审查"):
            assert agent_detail.get_by_role("button", name=name, exact=True).count() == 0, name
        expect(agent_detail.get_by_role("button", name=re.compile(r"终审审核"))).to_be_visible(
            timeout=30000
        )
        expect(agent_detail.get_by_role("button", name="保 存")).to_be_visible(timeout=10000)
    finally:
        agent_detail.close()

    trad_detail = _open_question_detail(page, "6908806")
    try:
        # T-018：传统题保留重新合成/AI审查报告/AI优化等入口
        for name in ("重新合成", "AI审查报告"):
            expect(trad_detail.get_by_role("button", name=name)).to_be_visible(timeout=30000)
        expect(trad_detail.get_by_role("button", name=re.compile(r"AI优化"))).to_be_visible(
            timeout=10000
        )
        # T-018：传统题「更多」菜单中仍有发起AI审查
        trad_detail.get_by_role("button", name="更多").click()
        expect(
            trad_detail.locator(".yt5-antd-dropdown-menu-item").filter(has_text="发起AI审查")
        ).to_be_visible(timeout=10000)
        trad_detail.keyboard.press("Escape")
    finally:
        trad_detail.close()


# CASE_WEB_576_05 / T-019：讲解JSON默认收起、展开/收起内容保留
def test_t019_json_collapsed_and_expand(page: Page) -> None:
    detail = _open_question_detail(page, "6902391")
    try:
        # T-019：默认收起
        expand_btn = detail.locator('[role=button][title="展开 JSON 编辑器"]')
        expect(expand_btn).to_be_visible(timeout=30000)
        wrapper_class = detail.locator(".monaco-editor").first.evaluate(
            "el => { let p = el; while (p && !p.className.includes('pointer-events-none') && p.parentElement) p = p.parentElement; return p.className; }"
        )
        assert "opacity-0" in wrapper_class

        # T-019：展开后显示完整 JSON（tutor-local-v2）
        expand_btn.click()
        collapse_btn = detail.locator('[role=button][title="收起 JSON 编辑器"]')
        expect(collapse_btn).to_be_visible(timeout=10000)
        editor = detail.locator(".monaco-editor").first
        expect(editor).to_contain_text("tutor-local-v2", timeout=15000)
        assert editor.bounding_box()["width"] > 300
        expanded_len = editor.evaluate("el => el.innerText.length")
        assert expanded_len > 100

        # T-019：收起后再展开不丢内容
        collapse_btn.click()
        expect(detail.locator('[role=button][title="展开 JSON 编辑器"]')).to_be_visible(
            timeout=10000
        )
        detail.locator('[role=button][title="展开 JSON 编辑器"]').click()
        expect(detail.locator('[role=button][title="收起 JSON 编辑器"]')).to_be_visible(
            timeout=10000
        )
        assert editor.evaluate("el => el.innerText.length") > 100
    finally:
        detail.close()


# CASE_WEB_576_06 / T-021：详情内嵌H5预览渲染、无录音、上下步与目录可用
def test_t021_detail_h5_preview_controls(page: Page) -> None:
    detail = _open_question_detail(page, "6902391")
    try:
        # T-021：无录音按钮
        assert "录音" not in detail.locator("body").inner_text()

        # T-021：内嵌 H5 预览渲染并包含上下步/目录/播放控制
        iframe = detail.locator("iframe[title='H5 Preview Player']")
        expect(iframe).to_be_visible(timeout=30000)
        h5 = detail.frame(url=re.compile(r"mp-daily\.bookln\.cn/web/aiTutor"))
        h5.wait_for_load_state("domcontentloaded")

        def collect_h5_buttons() -> list[str]:
            return h5.evaluate(
                """() => {
                    const acc = [];
                    const walk = (root) => {
                        for (const e of root.querySelectorAll('*')) {
                            if (e.shadowRoot) walk(e.shadowRoot);
                        }
                        for (const e of root.querySelectorAll('button')) {
                            acc.push((e.innerText || e.textContent || '').trim());
                        }
                    };
                    walk(document);
                    return acc;
                }"""
            )

        h5.wait_for_function(
            """() => {
                const acc = [];
                const walk = (root) => {
                    for (const e of root.querySelectorAll('*')) {
                        if (e.shadowRoot) walk(e.shadowRoot);
                    }
                    for (const e of root.querySelectorAll('button')) acc.push(e);
                };
                walk(document);
                return acc.some(b => ((b.innerText || b.textContent || '').trim()).includes('上一步'));
            }""",
            timeout=30000,
        )
        buttons = collect_h5_buttons()
        assert any("上一步" in b for b in buttons), buttons
        assert any("下一步" in b for b in buttons), buttons
        assert "目录" in buttons, buttons

        # T-021：点击目录可打开讲解目录
        h5.evaluate(
            """() => {
                const acc = [];
                const walk = (root) => {
                    for (const e of root.querySelectorAll('*')) {
                        if (e.shadowRoot) walk(e.shadowRoot);
                    }
                    for (const e of root.querySelectorAll('button')) acc.push(e);
                };
                walk(document);
                const dir = acc.find(b => ((b.innerText || b.textContent || '').trim()) === '目录');
                if (dir) dir.click();
            }"""
        )
        expect(h5.locator("body")).to_contain_text("讲解目录", timeout=15000)
    finally:
        detail.close()


# CASE_WEB_576_07 / T-040：AI优化文本为空提交拦截
def test_t040_optimize_empty_text_blocked(page: Page) -> None:
    detail = _open_question_detail(page, "6902391")
    try:
        # T-040：不填写文本直接点击发起优化，应提示必填且不提交
        detail.get_by_role("button", name="发起优化").click()
        expect(detail.get_by_text("请先输入优化建议")).to_be_visible(timeout=10000)
        assert detail.locator("[role=dialog]").filter(has_text="AI优化中").count() == 0
    finally:
        detail.close()


# CASE_WEB_576_08 / T-056：优化历史按时间倒序展示
def test_t056_optimize_history_descending(page: Page) -> None:
    detail = _open_question_detail(page, "6908807")
    try:
        # T-056：优化历史展示多条记录且最新在前
        expect(detail.get_by_text("优化历史").first).to_be_visible(timeout=30000)
        expect(detail.get_by_text("Agent优化").first).to_be_visible(timeout=15000)
        body_text = detail.locator("body").inner_text()
        history_text = body_text[body_text.index("优化历史") :]
        dates = DATE_PATTERN.findall(history_text)
        assert len(dates) >= 2, dates
        assert dates == sorted(dates, reverse=True), dates
    finally:
        detail.close()


# CASE_WEB_576_09 / T-066：原有后台菜单入口回归
def test_t066_menu_entries_regression(page: Page) -> None:
    frame = _open_module(page, "题库")
    expect(frame.get_by_text(TOTAL_PATTERN).first).to_be_visible(timeout=60000)
    # T-066：原有书灵AI后台菜单入口仍在
    for name in (
        "题库",
        "图书管理",
        "商家审核反馈",
        "我的审核任务",
        "TTS管理",
        "批量订正数据",
        "提示词管理",
        "知识库管理",
        "音频库",
        "高频错题投放池",
        "高频追问题",
        "权限设置",
    ):
        expect(frame.get_by_text(name, exact=True).first).to_be_visible(timeout=15000)


# CASE_WEB_576_10 / T-069：详情页125%/150%缩放无横向溢出（CSS zoom模拟）
def test_t069_zoom_layout_no_horizontal_overflow(page: Page) -> None:
    detail = _open_question_detail(page, "6902391")
    try:
        detail.set_viewport_size({"width": 1920, "height": 1080})
        for zoom in ("1.25", "1.5"):
            detail.evaluate("z => { document.documentElement.style.zoom = z; }", zoom)
            metrics = detail.evaluate(
                """() => ({
                    scrollW: document.documentElement.scrollWidth,
                    clientW: document.documentElement.clientWidth,
                    reviewVisible: !!Array.from(document.querySelectorAll('button'))
                        .find(b => b.innerText.includes('终审审核') && b.offsetParent !== null),
                })"""
            )
            assert metrics["scrollW"] <= metrics["clientW"], (zoom, metrics)
            assert metrics["reviewVisible"], (zoom, metrics)
        detail.evaluate("() => { document.documentElement.style.zoom = '1'; }")
    finally:
        detail.close()


# CASE_WEB_576_11 / T-073：题目详情直达与刷新数据恢复
def test_t073_detail_deeplink_and_refresh(page: Page) -> None:
    detail = _open_question_detail(page, "6902391")
    try:
        url = detail.url
        # T-073：刷新后按 URL 参数恢复题目数据
        detail.reload(wait_until="domcontentloaded")
        expect(detail.get_by_text("题目ID: 6902391")).to_be_visible(timeout=30000)
        expect(detail.get_by_text("讲解 JSON").first).to_be_visible(timeout=15000)

        # T-073：复制深链在新标签打开可恢复
        new_page = page.context.new_page()
        try:
            new_page.goto(url, wait_until="domcontentloaded")
            expect(new_page.get_by_text("题目ID: 6902391")).to_be_visible(timeout=30000)
        finally:
            new_page.close()
    finally:
        detail.close()
