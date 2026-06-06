from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.models import Group, User


class UserRepository:
    """用户数据访问层。

    Repository 只负责查询和持久化，不写业务规则，方便后续替换查询实现或拆分页。
    """

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        return self.db.query(User).filter(User.username == username).first()

    def list_enabled_admins(self) -> list[User]:
        return (
            self.db.query(User)
            .filter(User.role == "admin", User.enabled.is_(True))
            .order_by(User.display_name.asc(), User.username.asc())
            .all()
        )

    def list_enabled_users_excluding(self, excluded_ids: set[int], search: str = "", limit: int = 30) -> list[User]:
        """查询可作为授权对象的启用用户，并排除创建人、当前已授权用户等不可选对象。"""
        query = self.db.query(User).filter(User.enabled.is_(True))
        if excluded_ids:
            query = query.filter(User.id.notin_(excluded_ids))
        query = self._apply_user_search(query, search)
        return query.options(joinedload(User.group)).order_by(User.display_name.asc(), User.username.asc()).limit(self._normalize_limit(limit)).all()

    def list_enabled_users(self, search: str = "", limit: int = 30, include_ids: set[int] | None = None) -> list[User]:
        """查询启用用户选项。

        真实用户规模约 2w，不再全量返回；前端按姓名、账号、邮箱远程模糊搜索。
        include_ids 用于编辑页回显已选用户，避免搜索结果分页后丢失当前值。
        """
        normalized_ids = {int(user_id) for user_id in include_ids or set() if user_id}
        query = self.db.query(User).options(joinedload(User.group)).filter(User.enabled.is_(True))
        query = self._apply_user_search(query, search)
        users = query.order_by(User.display_name.asc(), User.username.asc()).limit(self._normalize_limit(limit)).all()

        if not normalized_ids:
            return users

        existing_ids = {item.id for item in users}
        missing_ids = normalized_ids - existing_ids
        if not missing_ids:
            return users

        # 已选用户即使当前被搜索词过滤掉，也要额外带回给前端显示名称。
        selected_users = (
            self.db.query(User)
            .options(joinedload(User.group))
            .filter(User.id.in_(missing_ids))
            .order_by(User.display_name.asc(), User.username.asc())
            .all()
        )
        return selected_users + users

    def _apply_user_search(self, query, search: str):
        """按显示名称、登录账号、邮箱做大小写不敏感模糊匹配。"""
        keyword = (search or "").strip()
        if not keyword:
            return query
        pattern = f"%{keyword}%"
        return query.filter(or_(User.display_name.ilike(pattern), User.username.ilike(pattern), User.email.ilike(pattern)))

    def _normalize_limit(self, limit: int) -> int:
        """限制候选返回量，防止真实用户量上来后拖慢页面。"""
        return min(max(int(limit or 30), 1), 100)

    def list_groups(self) -> list[Group]:
        return self.db.query(Group).order_by(Group.is_admin_group.desc(), Group.name.asc()).all()
