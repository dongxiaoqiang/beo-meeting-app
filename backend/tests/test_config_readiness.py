import pytest

from app.core.errors import bad_request
from app.domains.normalizers import default_topic_completeness_config
from app.services.config_service import ConfigService
from app.services.readiness_service import ReadinessService


class FakeTopic:
    """模拟 Topic，用于验证准备度评分不依赖数据库会话。"""

    def __init__(self, scope="IDP", attachments=None, latest_review=None):
        self.title = "测试 Topic"
        self.category = "提案"
        self.procurement_scope = scope
        self.owner = "采购负责人"
        self.background = "背景"
        self.purpose = "目的"
        self.attachments = attachments if attachments is not None else [object()]
        self.latest_material_review = latest_review


class FakeReview:
    """模拟材料 Review 最新记录。"""

    id = 1
    result = "approved"


def test_config_service_rejects_invalid_weight_total():
    """系统配置保存时必须拒绝权重合计不等于 100 的规则。"""
    service = ConfigService(db=None)
    with pytest.raises(Exception) as exc:
        service._validate_weight_total({"meeting_info": 10, "topic_completeness": 20}, ("meeting_info", "topic_completeness"))
    assert exc.value.status_code == bad_request("x").status_code


def test_topic_completeness_uses_scope_specific_weights():
    """Topic 完善度按采购方向读取对应规则。"""
    config = default_topic_completeness_config()
    config["rules"]["TPE"]["weights"] = {"basic_info": 10, "background_purpose": 20, "attachment": 60, "review": 10}
    service = ReadinessService(topic_config=config)
    tpe_score = service.topic_completeness(FakeTopic(scope="TPE", latest_review=None))["score"]
    idp_score = service.topic_completeness(FakeTopic(scope="IDP", latest_review=None))["score"]
    assert tpe_score == 90
    assert idp_score == 80


def test_topic_completeness_marks_review_passed_with_latest_approved_review():
    """最新材料 Review 通过后应计入 review 权重。"""
    service = ReadinessService()
    result = service.topic_completeness(FakeTopic(latest_review=FakeReview()))
    assert result["score"] == 100
    assert result["review_passed"] is True
