from datetime import datetime, timedelta

from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.core.time_utils import app_now
from app.core.errors import forbidden, not_found
from app.models import Meeting, MeetingActionItem, Notification, Topic, User
from app.services.email_delivery_service import EmailDeliveryService


def utc_now() -> datetime:
    """生成与数据库 DateTime 字段兼容的系统业务时区 naive 时间。"""
    return app_now()


class NotificationService:
    """站内通知服务。

    业务服务只告诉这里“通知谁、通知什么、跳到哪里”，由本服务统一写入通知表并维护已读状态。
    """

    def __init__(self, db: Session):
        self.db = db
        self.email_delivery = EmailDeliveryService(db)

    def list_for_user(
        self,
        user: User,
        unread_only: bool = False,
        limit: int | None = None,
        *,
        keyword: str = "",
        category: str = "",
        title: str = "",
        content: str = "",
        target_type: str = "",
        target_label: str = "",
        read_status: str = "",
        created_start=None,
        created_end=None,
        page: int = 1,
        page_size: int = 10,
    ) -> dict | list[Notification]:
        """读取当前用户通知。

        limit 用于兼容旧调用；传 page/page_size 时返回分页结构，通知中心不再一次性渲染大量记录。
        """
        query = self.db.query(Notification).options(selectinload(Notification.email_deliveries)).filter(Notification.user_id == user.id)
        if unread_only:
            query = query.filter(Notification.read_at.is_(None))
        if read_status == "unread":
            query = query.filter(Notification.read_at.is_(None))
        if read_status == "read":
            query = query.filter(Notification.read_at.isnot(None))
        if category:
            query = query.filter(Notification.category == category)
        keyword_text = keyword.strip()
        if keyword_text:
            pattern = f"%{keyword_text}%"
            category_aliases = self._keyword_category_aliases(keyword_text)
            category_condition = Notification.category.in_(category_aliases) if category_aliases else False
            query = query.filter(
                or_(
                    Notification.title.ilike(pattern),
                    Notification.content.ilike(pattern),
                    Notification.target_label.ilike(pattern),
                    Notification.target_type.ilike(pattern),
                    Notification.category.ilike(pattern),
                    category_condition,
                )
            )
        # 通知中心专项查询拆分为标题、内容和关联对象，避免一个搜索框无法解释命中来源。
        if title:
            query = query.filter(Notification.title.ilike(f"%{title}%"))
        if content:
            query = query.filter(Notification.content.ilike(f"%{content}%"))
        if target_type:
            query = query.filter(Notification.target_type == target_type)
        if target_label:
            query = query.filter(Notification.target_label.ilike(f"%{target_label}%"))
        if created_start:
            query = query.filter(Notification.created_at >= created_start)
        if created_end:
            query = query.filter(Notification.created_at < created_end)
        query = query.order_by(Notification.created_at.desc(), Notification.id.desc())
        if limit is not None:
            safe_limit = min(max(limit, 1), 100)
            return query.limit(safe_limit).all()
        safe_page = max(int(page or 1), 1)
        safe_page_size = min(max(int(page_size or 10), 1), 100)
        total = query.count()
        items = query.offset((safe_page - 1) * safe_page_size).limit(safe_page_size).all()
        return {"items": items, "total": total, "page": safe_page, "page_size": safe_page_size}

    def _keyword_category_aliases(self, keyword: str) -> list[str]:
        """把用户输入的中文业务词映射到通知分类编码。

        前端展示的是“会议、行动项”等中文类型，数据库存储的是 meeting/followup 等编码；
        搜索时做一次别名扩展，用户不需要知道内部枚举值。
        """
        text = keyword.lower()
        aliases: list[str] = []
        mapping = {
            "meeting": ["会议", "meeting", "会前"],
            "topic": ["topic", "审批", "议题"],
            "agenda": ["议程", "agenda", "排程"],
            "followup": ["行动项", "行动", "待办", "followup"],
            "system": ["系统", "system"],
        }
        for category, words in mapping.items():
            if any(word in text for word in words):
                aliases.append(category)
        return aliases

    def unread_count(self, user: User) -> int:
        """统计当前用户未读通知数量。"""
        return self.db.query(Notification).filter(Notification.user_id == user.id, Notification.read_at.is_(None)).count()

    def create_for_user(
        self,
        user_id: int | None,
        title: str,
        content: str = "",
        *,
        category: str = "system",
        target_type: str | None = None,
        target_id: int | None = None,
        target_label: str | None = None,
        link: str | None = None,
        commit: bool = True,
    ) -> Notification | None:
        """给单个用户创建通知。

        user_id 为空时直接跳过，方便业务层处理可选主持人、负责人等字段。
        """
        if not user_id:
            return None
        notification = Notification(
            user_id=user_id,
            title=title.strip() or "系统通知",
            content=content.strip(),
            category=(category or "system").strip(),
            target_type=target_type,
            target_id=target_id,
            target_label=target_label,
            link=link,
        )
        self.db.add(notification)
        self.db.flush()
        self.email_delivery.create_for_notification(notification)
        if commit:
            self.db.commit()
            self.db.refresh(notification)
        return notification

    def notify_users(
        self,
        user_ids: list[int | None] | set[int | None],
        title: str,
        content: str = "",
        *,
        category: str = "system",
        target_type: str | None = None,
        target_id: int | None = None,
        target_label: str | None = None,
        link: str | None = None,
        exclude_user_ids: set[int] | None = None,
        commit: bool = True,
    ) -> list[Notification]:
        """批量通知用户，自动去重并排除触发动作的本人。"""
        exclude_user_ids = exclude_user_ids or set()
        notifications: list[Notification] = []
        for user_id in sorted({item for item in user_ids if item}):
            if user_id in exclude_user_ids:
                continue
            item = self.create_for_user(
                user_id,
                title,
                content,
                category=category,
                target_type=target_type,
                target_id=target_id,
                target_label=target_label,
                link=link,
                commit=False,
            )
            if item:
                notifications.append(item)
        if commit and notifications:
            self.db.commit()
            for notification in notifications:
                self.db.refresh(notification)
        return notifications

    def mark_read(self, notification_id: int, user: User) -> Notification:
        """标记单条通知为已读，用户只能处理自己的通知。"""
        notification = self.db.get(Notification, notification_id)
        if not notification:
            raise not_found("通知不存在")
        if notification.user_id != user.id:
            raise forbidden()
        if not notification.read_at:
            notification.read_at = utc_now()
            self.db.commit()
            self.db.refresh(notification)
        return notification

    def mark_all_read(self, user: User) -> int:
        """把当前用户全部未读通知标记为已读。"""
        now = utc_now()
        count = (
            self.db.query(Notification)
            .filter(Notification.user_id == user.id, Notification.read_at.is_(None))
            .update({"read_at": now}, synchronize_session=False)
        )
        self.db.commit()
        return count

    def generate_action_item_due_reminders(self, user: User, days: int = 7) -> int:
        """为当前用户生成行动项临期/逾期提醒。

        这里先提供手动触发的幂等能力，后续接定时任务时可直接复用；同一行动项每天只生成一次提醒。
        """
        now = utc_now()
        remind_before = now + timedelta(days=max(1, min(days, 30)))
        today_prefix = now.strftime("%Y-%m-%d")
        rows = (
            self.db.query(MeetingActionItem, Meeting)
            .join(Meeting, Meeting.id == MeetingActionItem.meeting_id)
            .filter(
                MeetingActionItem.owner_user_id == user.id,
                MeetingActionItem.status.in_(["todo", "doing", "overdue"]),
                MeetingActionItem.due_at.isnot(None),
                MeetingActionItem.due_at <= remind_before,
            )
            .order_by(MeetingActionItem.due_at.asc(), MeetingActionItem.id.asc())
            .all()
        )
        created = 0
        for item, meeting in rows:
            target_label = f"{today_prefix}:{item.id}"
            exists = (
                self.db.query(Notification.id)
                .filter(
                    Notification.user_id == user.id,
                    Notification.category == "followup",
                    Notification.target_type == "action_item_due",
                    Notification.target_id == item.id,
                    Notification.target_label == target_label,
                )
                .first()
            )
            if exists:
                continue
            due_text = item.due_at.strftime("%Y-%m-%d %H:%M") if item.due_at else "-"
            overdue = item.due_at < now if item.due_at else False
            title = "行动项已逾期" if overdue else "行动项即将到期"
            content = f"行动项「{item.title}」截止时间 {due_text}，来源会议：{meeting.meeting_no}。"
            self.create_for_user(
                user.id,
                title,
                content,
                category="followup",
                target_type="action_item_due",
                target_id=item.id,
                target_label=target_label,
                link=f"/meetings/{meeting.meeting_no}?view=followup",
                commit=False,
            )
            if overdue and item.status != "overdue":
                item.status = "overdue"
            created += 1
        if created:
            self.db.commit()
        return created

    def generate_meeting_preparation_reminders(self, user: User, days: int = 7) -> int:
        """生成当前用户相关会议的会前准备提醒。

        覆盖会议开始、材料截止、Review 截止和议程锁定四类节点；同一用户同一会议同一节点每天只提醒一次。
        """
        now = utc_now()
        remind_before = now + timedelta(days=max(1, min(days, 30)))
        today_prefix = now.strftime("%Y-%m-%d")
        meetings = (
            self.db.query(Meeting)
            .filter(
                Meeting.status.in_(["draft", "preparing", "agenda_locked"]),
                or_(
                    Meeting.planned_start_at.between(now, remind_before),
                    Meeting.material_deadline_at.between(now, remind_before),
                    Meeting.review_deadline_at.between(now, remind_before),
                    Meeting.agenda_lock_deadline_at.between(now, remind_before),
                ),
            )
            .order_by(Meeting.planned_start_at.asc().nullslast(), Meeting.updated_at.asc())
            .all()
        )
        created = 0
        for meeting in meetings:
            if user.id not in self._meeting_user_ids(meeting):
                continue
            created += self._create_meeting_reminder_if_due(
                user,
                meeting,
                "meeting_start",
                meeting.planned_start_at,
                "会议即将开始",
                "计划开始时间",
                today_prefix,
                now,
                remind_before,
            )
            created += self._create_meeting_reminder_if_due(
                user,
                meeting,
                "material_deadline",
                meeting.material_deadline_at,
                "材料截止即将到期",
                "材料截止时间",
                today_prefix,
                now,
                remind_before,
            )
            created += self._create_meeting_reminder_if_due(
                user,
                meeting,
                "review_deadline",
                meeting.review_deadline_at,
                "Review 截止即将到期",
                "Review 截止时间",
                today_prefix,
                now,
                remind_before,
            )
            created += self._create_meeting_reminder_if_due(
                user,
                meeting,
                "agenda_lock",
                meeting.agenda_lock_deadline_at,
                "议程锁定即将到期",
                "议程锁定时间",
                today_prefix,
                now,
                remind_before,
            )
        if created:
            self.db.commit()
        return created

    def _create_meeting_reminder_if_due(
        self,
        user: User,
        meeting: Meeting,
        reminder_type: str,
        due_at: datetime | None,
        title: str,
        due_label: str,
        today_prefix: str,
        now: datetime,
        remind_before: datetime,
    ) -> int:
        """单个会议节点满足提醒窗口时创建通知。"""
        if not due_at or due_at < now or due_at > remind_before:
            return 0
        target_label = f"{today_prefix}:{meeting.id}:{reminder_type}"
        exists = (
            self.db.query(Notification.id)
            .filter(
                Notification.user_id == user.id,
                Notification.category == "meeting",
                Notification.target_type == reminder_type,
                Notification.target_id == meeting.id,
                Notification.target_label == target_label,
            )
            .first()
        )
        if exists:
            return 0
        due_text = due_at.strftime("%Y-%m-%d %H:%M")
        self.create_for_user(
            user.id,
            title,
            f"{meeting.meeting_no} {meeting.title} 的{due_label}为 {due_text}，请确认会前准备状态。",
            category="meeting",
            target_type=reminder_type,
            target_id=meeting.id,
            target_label=target_label,
            link=f"/meetings/{meeting.meeting_no}",
            commit=False,
        )
        return 1

    def _meeting_user_ids(self, meeting: Meeting) -> set[int]:
        """聚合会议相关用户，供会前提醒判断当前用户是否相关。"""
        topic_creator_ids = {
            row[0]
            for row in self.db.query(Topic.created_by)
            .filter(Topic.meeting_id == meeting.id, Topic.created_by.isnot(None))
            .distinct()
            .all()
        }
        return {
            item
            for item in {
                meeting.created_by,
                meeting.host_user_id,
                meeting.organizer_user_id,
                meeting.recorder_user_id,
                *meeting.participant_user_ids,
                *topic_creator_ids,
            }
            if item
        }
