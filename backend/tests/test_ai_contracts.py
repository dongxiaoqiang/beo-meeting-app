from app.services.ai_service import AIService
from app.services.permissions import can_manage_ai_scope, visible_ai_scopes


class FakeGroup:
    """模拟用户组，避免权限单测依赖数据库。"""

    def __init__(self, code):
        self.code = code


class FakeUser:
    """模拟当前用户，只保留权限判断需要的字段。"""

    def __init__(self, role="user", group=None):
        self.role = role
        self.group = group
        self.group_id = 1 if group else None


def test_ai_output_options_are_normalized_to_backend_contract():
    """AI 输出项必须统一成 include_* 后端契约，未知字段不能透传。"""
    service = AIService(db=None)
    result = service._normalize_output_options({"include_score": False, "unknown": True})
    assert result == {
        "include_score": False,
        "include_issues": True,
        "include_suggestions": True,
        "include_risk_points": False,
    }


def test_ai_review_score_is_clamped():
    """手动 Review 评分必须限制在 0-100。"""
    service = AIService(db=None)
    assert service._clamp_score(-5) == 0
    assert service._clamp_score(120) == 100
    assert service._clamp_score("86") == 86


def test_procurement_user_can_only_manage_own_ai_scope():
    """采购用户只能维护本采购方向的 Prompt/Know-how。"""
    user = FakeUser(group=FakeGroup("tpe"))
    assert can_manage_ai_scope("TPE", user) is True
    assert can_manage_ai_scope("TPM", user) is False
    assert visible_ai_scopes(user) == ("TPE",)
