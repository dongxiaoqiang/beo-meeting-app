from copy import deepcopy


# 领域常量集中维护，避免状态文案、采购方向和评分默认值散落在路由或前端页面里。
# 会议状态覆盖会前、会中、会后三个阶段；旧状态继续保留兼容历史数据。
MEETING_STATUS_LABELS = {
    "draft": "草稿",
    "preparing": "准备中",
    "agenda_locked": "议程已锁定",
    "in_progress": "会议中",
    "completed": "已完成",
    "cancelled": "已取消",
}
TOPIC_STATUS_LABELS = {
    "pending": "待准备",
    "ready": "已就绪",
    "scheduled": "已排程",
    "presenting": "汇报中",
    "presented": "已汇报",
    "follow_up": "待跟踪",
    "closed": "已关闭",
    "skipped": "已跳过",
}
WORKFLOW_STATUS_LABELS = {
    "draft": "草稿",
    "submitted": "已提交",
    "approved": "已通过",
    "rejected": "已驳回",
    "withdrawn": "已撤回",
}

TOPIC_CATEGORY_OPTIONS = ("提案", "决策")
PROCUREMENT_SCOPE_OPTIONS = ("TPE", "TPM", "BEP", "IDP")
DEFAULT_PROCUREMENT_SCOPE = "IDP"
TOPIC_DURATION_DEFAULT_MINUTES = 15
TOPIC_DURATION_MIN_MINUTES = 5
TOPIC_DURATION_MAX_MINUTES = 180

DEFAULT_GROUPS = (
    ("crm", "CRM", True),
    ("tpe", "TPE", False),
    ("tpm", "TPM", False),
    ("bep", "BEP", False),
    ("idp", "IDP", False),
)

ADMIN_GROUP_CODE = "crm"
MEETING_READINESS_CONFIG_KEY = "meeting_readiness"
TOPIC_COMPLETENESS_CONFIG_KEY = "topic_completeness"

DEFAULT_MEETING_READINESS_CONFIG = {
    "weights": {"meeting_info": 20, "topic_completeness": 80},
    "thresholds": {"ready": 90, "mostly_ready": 70, "preparing": 40},
}

DEFAULT_TOPIC_COMPLETENESS_RULE = {
    "weights": {"basic_info": 30, "background_purpose": 30, "attachment": 20, "review": 20},
    "thresholds": {"ready": 90, "mostly_ready": 70, "preparing": 40},
}
DEFAULT_TOPIC_COMPLETENESS_CONFIG = {
    "rules": {scope: deepcopy(DEFAULT_TOPIC_COMPLETENESS_RULE) for scope in PROCUREMENT_SCOPE_OPTIONS}
}

AI_PROMPT_SCOPE_OPTIONS = ("GLOBAL", *PROCUREMENT_SCOPE_OPTIONS, "CUSTOM")
AI_PROMPT_OUTPUT_OPTIONS = {
    "include_score": True,
    "include_issues": True,
    "include_suggestions": True,
    "include_risk_points": False,
}

DEFAULT_AI_REVIEW_PROMPT = (
    "你是 BEO Meeting 材料 Review 助手。\n"
    "当前 Topic「{topic_title}」属于 {scope} 采购方向。\n\n"
    "【该方向的 know-how / 关注点】\n"
    "{knowhow}\n\n"
    "请基于以上 know-how 评估材料，并严格输出 JSON，且只输出 JSON："
    '{"result":"approved 或 needs_revision","score":0-100,'
    '"summary":"一句话总结","issues":"主要问题","suggestions":"补充建议"}'
)

PREVIEWABLE_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "ppt", "pptx", "doc", "docx", "xls", "xlsx"}
FILEVIEW_DOCUMENT_EXTENSIONS = {"pdf", "ppt", "pptx", "doc", "docx", "xls", "xlsx"}
DECRYPTABLE_OFFICE_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx"}
