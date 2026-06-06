from app.domains.constants import DEFAULT_PROCUREMENT_SCOPE, PROCUREMENT_SCOPE_OPTIONS, TOPIC_CATEGORY_OPTIONS
from app.domains.normalizers import default_meeting_readiness_config, default_topic_completeness_config, normalize_procurement_scope
from app.models import Meeting, Topic


class ReadinessService:
    """会议准备度与 Topic 完善度评分。

    评分规则来自系统配置；没有传入配置时使用默认规则，便于单测和初始化阶段稳定运行。
    """

    def __init__(self, meeting_config: dict | None = None, topic_config: dict | None = None):
        self.meeting_config = meeting_config or default_meeting_readiness_config()
        self.topic_config = topic_config or default_topic_completeness_config()

    def topic_completeness(self, topic: Topic) -> dict:
        rule = self._topic_rule(topic)
        weights = rule["weights"]
        thresholds = rule["thresholds"]
        missing = []
        score = 0
        if topic.title and topic.category in TOPIC_CATEGORY_OPTIONS and topic.procurement_scope in PROCUREMENT_SCOPE_OPTIONS and topic.owner:
            score += weights["basic_info"]
        else:
            missing.append("基础信息")
        if topic.background and topic.purpose:
            score += weights["background_purpose"]
        else:
            missing.append("背景/目的")
        if len(topic.attachments) > 0:
            score += weights["attachment"]
        else:
            missing.append("附件")
        latest_review = topic.latest_material_review
        review_passed = bool(latest_review and latest_review.result == "approved")
        if review_passed:
            score += weights["review"]
        else:
            missing.append("材料 Review")
        status_key, status_label = self._status_for_score(score, thresholds)
        return {
            "score": score,
            "status_key": status_key,
            "status_label": status_label,
            "missing": missing,
            "review_passed": review_passed,
            "latest_review_id": latest_review.id if latest_review else None,
        }

    def meeting_summary(self, meeting: Meeting, topics: list[Topic]) -> dict:
        if not topics:
            return {
                "score": 0,
                "status_key": "not_started",
                "status_label": "未开始",
                "topic_count": 0,
                "review_missing": 0,
                "scope_labels": [],
            }
        meeting_info_values = [
            meeting.title,
            meeting.planned_start_at,
            meeting.location_text,
            meeting.host_text,
        ]
        weights = self.meeting_config["weights"]
        thresholds = self.meeting_config["thresholds"]
        meeting_info_ratio = sum(1 for value in meeting_info_values if value) / len(meeting_info_values)
        topic_ratio = sum(self.topic_completeness(topic)["score"] / 100 for topic in topics) / len(topics)
        score = round(meeting_info_ratio * weights["meeting_info"] + topic_ratio * weights["topic_completeness"])
        status_key, status_label = self._status_for_score(score, thresholds)
        return {
            "score": score,
            "status_key": status_key,
            "status_label": status_label,
            "topic_count": len(topics),
            "review_missing": sum(1 for topic in topics if not self.topic_completeness(topic)["review_passed"]),
            "scope_labels": sorted(
                {topic.procurement_scope or DEFAULT_PROCUREMENT_SCOPE for topic in topics},
                key=lambda value: PROCUREMENT_SCOPE_OPTIONS.index(value) if value in PROCUREMENT_SCOPE_OPTIONS else 999,
            ),
        }

    def _topic_rule(self, topic: Topic) -> dict:
        scope = normalize_procurement_scope(topic.procurement_scope)
        return self.topic_config["rules"].get(scope) or self.topic_config["rules"][DEFAULT_PROCUREMENT_SCOPE]

    def _status_for_score(self, score: int, thresholds: dict) -> tuple[str, str]:
        if score >= thresholds["ready"]:
            return "ready", "已就绪"
        if score >= thresholds["mostly_ready"]:
            return "mostly_ready", "基本就绪"
        if score >= thresholds["preparing"]:
            return "preparing", "准备中"
        return "risk", "风险"
