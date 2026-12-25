# 用例覆盖映射

用例 ID → 脚本位置的唯一索引。新增、修改、删除用例时同步维护本表；
删除失效用例时连同映射一起删除，不允许只加不减。

| 用例 ID | 端 | 场景 | 文件 | 函数 | 状态 | 最近更新 |
|---|---|---|---|---|---|---|
| CASE_WEB_001 | Web | 工作台入口 → 书灵AI → 题型下拉选项可见 | `WEB_UI_TEST/tests/test_shuling_ui.py` | `test_shuling_ui` | 已入库（历史） | 2026-11-24 |
| CASE_WEB_573_01 | Web | 反馈列表列顺序且无「最近编辑」（T-01） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t01_feedback_columns` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_02 | Web | 分配/处理时间显示操作人（T-02） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t02_assign_and_process_operator` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_03 | Web | 题库 12 列与题型/母题标签（T-08） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t08_question_bank_columns_and_tags` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_04 | Web | 题库顶部四项搜索与重置（T-09） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t09_question_bank_search` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_05 | Web | 操作栏上下架展示（T-10） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t10_shelf_actions` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_06 | Web | 驳回次数区间筛选（T-11） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t11_reject_count_range` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_07 | Web | 驳回次数非法区间提示（T-13） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t13_reject_count_invalid_range` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_08 | Web | 空结果筛选与清除（T-14） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t14_empty_filter_result` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_09 | Web | 筛选接口失败保留旧结果（T-17） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t17_filter_api_failure_keeps_old_result` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_10 | Web | 多选枚举并集/交集语义（T-21） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t21_multi_select_union` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_11 | Web | 切换学段清空题型（T-22） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t22_subject_switch_clears_type` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_12 | Web | 四入口 1440×900 无横向溢出（T-27） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t27_four_entries_no_overflow_at_1440` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_13 | Web | 题库列表深链直达（T-29） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t29_question_bank_deep_link` | 待人工验证 | 2026-11-25 |
| CASE_WEB_573_14 | Web | 错误明细错误原因单选与筛选（T-12） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t12_error_detail_single_reason_filter` | 待人工验证 | 2026-11-26 |
| CASE_WEB_573_15 | Web | 题库 1280×720 表头对齐与横向滚动（T-19） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t19_question_bank_1280_alignment` | 待人工验证 | 2026-11-26 |
| CASE_WEB_573_16 | Web | 切换错误分类重置错误原因（T-20） | `WEB_UI_TEST/tests/test_shuling_573_admin.py` | `test_t20_error_category_switch_resets_reason` | 待人工验证 | 2026-11-26 |
| CASE_WEB_575_01 | Web | 音频库待处理任务显示查看题目（T-06） | `WEB_UI_TEST/tests/test_shuling_575_admin.py` | `test_t06_pending_audio_task_shows_view_question` | 待人工验证 | 2026-12-17 |
| CASE_WEB_575_02 | Web | AI 审查报告多轮节点与数字排查（T-17） | `WEB_UI_TEST/tests/test_shuling_575_admin.py` | `test_t17_ai_audit_report_multi_round_nodes` | 待人工验证 | 2026-12-17 |
| CASE_WEB_575_03 | Web | 答案附件浮窗与下载（T-21） | `WEB_UI_TEST/tests/test_shuling_575_admin.py` | `test_t21_answer_attachment_modal_and_download` | 待人工验证 | 2026-12-17 |
| CASE_WEB_575_04 | Web | 答案附件无删除入口（T-22） | `WEB_UI_TEST/tests/test_shuling_575_admin.py` | `test_t22_answer_attachment_has_no_delete_entry` | 待人工验证 | 2026-12-17 |
| CASE_WEB_575_05 | Web | 工作台标签列表接口失败占位（T-24） | `WEB_UI_TEST/tests/test_shuling_575_admin.py` | `test_t24_workbench_label_api_failure_shows_placeholder` | 待人工验证 | 2026-12-17 |
| CASE_WEB_575_06 | Web | AI 审查错误明细一级+二级筛选重置（T-39） | `WEB_UI_TEST/tests/test_shuling_575_admin.py` | `test_t39_error_detail_level1_level2_filter_reset` | 待人工验证 | 2026-12-17 |
| CASE_WEB_MERCHANT_01 | Web | 商家后台 daily 登录态与书链管理后台首页 | `WEB_UI_TEST/tests/test_bookln_merchant.py` | `test_merchant_home_logged_in` | 待人工验证 | 2026-12-21 |
| CASE_WEB_MERCHANT_02 | Web | T-20/T-33 功能设置班级/智慧作业本开关独立且取消不保存 | `WEB_UI_TEST/tests/test_bookln_merchant.py` | `test_t20_t33_function_settings_class_workbook_switches` | 待人工验证 | 2026-12-21 |
| CASE_WEB_MERCHANT_03 | Web | T-19 单元题目全选二次确认/取消不选中/确认后整单元全选中（书 57322 卷一 4 题） | `WEB_UI_TEST/tests/test_bookln_merchant.py` | `test_t19_merchant_unit_select_all_requires_confirm` | 待人工验证 | 2026-12-21 |
| CASE_WEB_MERCHANT_04 | Web | T-34 剩余题量 10<单元 19 题，确认后按上限选 10 题并提示剩余不足（书 57332） | `WEB_UI_TEST/tests/test_bookln_merchant.py` | `test_t34_unit_select_all_respects_remaining_quota` | 待人工验证 | 2026-12-21 |
| CASE_WEB_MERCHANT_05 | Web | T-55 多单元/空单元/部分已选/重复确认/额度不足截断 | `WEB_UI_TEST/tests/test_bookln_merchant.py` | `test_t55_merchant_unit_select_all_multi_unit_and_partial` | 待人工验证 | 2026-12-21 |
| CASE_WEB_MERCHANT_06 | Web | T-55 二次确认取消/关闭不改状态，取消后重进 | `WEB_UI_TEST/tests/test_bookln_merchant.py` | `test_t55_merchant_unit_select_all_cancel_close_and_reenter` | 待人工验证 | 2026-12-21 |
| CASE_WEB_575_07 | Web | 音频库任务类型筛选回显/切换/重置与枚举唯一（T-46） | `WEB_UI_TEST/tests/test_shuling_575_reverse_check.py` | `test_t46_audio_task_type_filter_selected_state_and_enum` | 待人工验证 | 2026-12-21 |
| CASE_WEB_575_08 | Web | 内部审核状态筛选 value 唯一与 AI二审通过/驳回不串选（T-53） | `WEB_UI_TEST/tests/test_shuling_575_reverse_check.py` | `test_t53_internal_status_filter_values_unique_and_no_cross_select` | 待人工验证 | 2026-12-21 |
| CASE_WEB_575_09 | Web | 审核状态文案全页面统一（T-54） | `WEB_UI_TEST/tests/test_shuling_575_reverse_check.py` | `test_t54_audit_status_wording_unified` | 待人工验证 | 2026-12-21 |
| CASE_WEB_575_10 | Web | 题目 6911680 内部审核状态复核（T-49） | `WEB_UI_TEST/tests/test_shuling_575_reverse_check.py` | `test_t49_question_6911680_internal_status_consistent` | 待人工验证 | 2026-12-21 |
| CASE_WEB_575_11 | Web | 图书 57436 AI二审驳回弹窗数据/归类/空态/分页（T-50） | `WEB_UI_TEST/tests/test_shuling_575_reverse_check.py` | `test_t50_book57436_ai_second_reject_dialog_data` | 待人工验证 | 2026-12-21 |

状态取值：已入库 / 待人工验证 / 已废弃。

维护约定：

1. 新增脚本时追加一行，用例 ID 与脚本注释中的编号一致。
2. 函数改名或文件迁移时更新对应行。
3. 用例因页面改版失效且不打算修复时，标“已废弃”并在下一轮清理中删除。
