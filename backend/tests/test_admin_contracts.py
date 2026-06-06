import pytest

from app.services.admin_service import AdminService


def test_admin_role_normalization_accepts_known_roles():
    """用户管理只允许三类既定角色。"""
    service = AdminService(db=None)
    assert service._normalize_role("admin") == "admin"
    assert service._normalize_role("group_leader") == "group_leader"
    assert service._normalize_role("user") == "user"


def test_admin_role_normalization_rejects_unknown_role():
    """非法角色必须被拦截，避免权限字符串自由扩散。"""
    service = AdminService(db=None)
    with pytest.raises(Exception):
        service._normalize_role("owner")
