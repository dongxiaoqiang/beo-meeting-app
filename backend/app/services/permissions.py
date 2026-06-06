from dataclasses import asdict, dataclass

from app.domains.constants import PROCUREMENT_SCOPE_OPTIONS
from app.models import Meeting, Topic, User


@dataclass(frozen=True)
class MeetingPermissionContext:
    """单场会议权限上下文。

    后端接口和前端页面都应消费这一份结果，避免参会人会前/会后权限在页面和接口里各自判断。
    """

    can_view: bool
    can_review: bool
    can_manage: bool
    can_manage_agenda: bool
    can_control_live: bool
    can_edit_minutes: bool
    can_manage_followup: bool
    can_view_followup: bool
    can_view_own_topics: bool
    is_participant: bool
    participant_after_finish: bool
    is_finished: bool
    role_labels: list[str]

    def as_dict(self) -> dict:
        """转换成可直接进入 API 响应的普通字典。"""
        return asdict(self)


def user_group_code(user: User | None) -> str:
    group = getattr(user, "group", None)
    return (getattr(group, "code", "") or "").lower()


def is_admin(user: User | None) -> bool:
    return bool(user and user.role == "admin")


def is_crm_group_user(user: User | None) -> bool:
    return bool(user and user_group_code(user) == "crm")


def is_builtin_procurement_group_user(user: User | None) -> bool:
    return bool(user and user_group_code(user) in {"tpe", "tpm", "bep", "idp"})


def is_group_leader(user: User | None) -> bool:
    return bool(user and user.role == "group_leader" and user.group_id is not None)


def can_manage_meetings(user: User | None) -> bool:
    """会议管理权限。

    CRM 组在旧系统中拥有准管理员会议权限，新系统继续保留该业务规则。
    """
    return is_admin(user) or is_crm_group_user(user)


def can_access_agenda(user: User | None) -> bool:
    """跨会议议程入口权限。"""
    return can_manage_meetings(user)


def can_manage_agenda(meeting: Meeting | None, user: User | None) -> bool:
    """单场会议议程编排权限。"""
    return meeting_permission_context(meeting, user).can_manage_agenda


def can_manage_config(user: User | None) -> bool:
    return can_manage_meetings(user)


def can_manage_users(user: User | None) -> bool:
    return is_admin(user) or is_group_leader(user)


def can_manage_user(target: User | None, user: User | None) -> bool:
    """判断当前用户是否可以维护目标用户。

    复刻旧系统权限：管理员可维护所有人；组长只能维护本组普通成员，不能维护自己或管理员。
    """
    if not target or not user:
        return False
    if is_admin(user):
        return True
    if is_group_leader(user):
        if target.role == "admin" or target.id == user.id:
            return False
        return target.group_id == user.group_id
    return False


def can_manage_ai_prompt(user: User | None) -> bool:
    return can_manage_meetings(user) or is_builtin_procurement_group_user(user)


def manageable_procurement_scope(user: User | None) -> str | None:
    code = user_group_code(user).upper()
    return code if code in PROCUREMENT_SCOPE_OPTIONS else None


def can_manage_ai_scope(scope: str, user: User | None) -> bool:
    """判断用户是否可以维护某个 AI Prompt/Know-how 范围。"""
    normalized = (scope or "").upper()
    if can_manage_meetings(user):
        return True
    own_scope = manageable_procurement_scope(user)
    return bool(own_scope and normalized == own_scope)


def visible_ai_scopes(user: User | None) -> tuple[str, ...]:
    """返回当前用户可见的采购方向范围。"""
    own_scope = manageable_procurement_scope(user)
    if own_scope and not can_manage_meetings(user):
        return (own_scope,)
    return PROCUREMENT_SCOPE_OPTIONS


def can_review_meeting(meeting: Meeting | None, user: User | None) -> bool:
    return meeting_permission_context(meeting, user).can_review


def is_meeting_finished(meeting: Meeting | None) -> bool:
    """判断会议是否已经进入会后阶段。"""
    return bool(meeting and (getattr(meeting, "status", "") == "completed" or getattr(meeting, "actual_end_at", None) is not None))


def is_meeting_participant(meeting: Meeting | None, user: User | None) -> bool:
    """判断用户是否为会议参会人。"""
    return bool(user and meeting and user.id in getattr(meeting, "participant_user_ids", []))


def can_view_meeting(meeting: Meeting | None, user: User | None) -> bool:
    """会议可见权限。

    会议结束前保持原有权限逻辑；会议结束后，参会人才获得会后查看和追踪权限。
    """
    return meeting_permission_context(meeting, user).can_view


def can_view_meeting_detail(meeting: Meeting | None, user: User | None) -> bool:
    """会议详情入口权限。

    详情页是整场会议信息、附件和会后内容的聚合入口，不能因为用户创建过某个 Topic
    或负责某个行动项就放开整场会议；这些场景应回到 Topic 草稿箱或“我的会议/我的行动项”入口。
    """
    return meeting_permission_context(meeting, user).can_view


def can_view_meeting_followup(meeting: Meeting | None, user: User | None) -> bool:
    """会后追踪查看权限。

    参会人只在会议结束后可查看；主持人和会议管理员全程可查看，便于会前/会中准备追踪模板。
    """
    return meeting_permission_context(meeting, user).can_view_followup


def can_update_own_action_item_after_meeting(meeting: Meeting | None, user: User | None) -> bool:
    """行动项负责人状态更新权限。

    普通负责人只能在会议结束后推进自己的行动项状态，避免会前或会中通过行动项入口间接读取整场会议。
    """
    context = meeting_permission_context(meeting, user)
    return context.can_manage_followup or context.is_finished


def meeting_permission_context(meeting: Meeting | None, user: User | None) -> MeetingPermissionContext:
    """生成单场会议的统一权限矩阵。

    参会人在会议结束前不获得会议详情、Topic、附件和 Copilot 可见权；会议结束后才开放会后查看。
    主持人、CRM/admin、创建人、组织人、纪要人仍保持原有权限。
    """
    if not user or not meeting:
        return MeetingPermissionContext(
            can_view=False,
            can_review=False,
            can_manage=False,
            can_manage_agenda=False,
            can_control_live=False,
            can_edit_minutes=False,
            can_manage_followup=False,
            can_view_followup=False,
            can_view_own_topics=False,
            is_participant=False,
            participant_after_finish=False,
            is_finished=False,
            role_labels=[],
        )
    manage = can_manage_meetings(user)
    finished = is_meeting_finished(meeting)
    participant = is_meeting_participant(meeting, user)
    participant_after_finish = participant and finished
    host = getattr(meeting, "host_user_id", None) == user.id
    creator = getattr(meeting, "created_by", None) == user.id
    organizer = getattr(meeting, "organizer_user_id", None) == user.id
    recorder = getattr(meeting, "recorder_user_id", None) == user.id
    reviewer = manage or host
    direct_viewer = reviewer or creator or organizer or recorder
    can_view = direct_viewer or participant_after_finish
    role_labels: list[str] = []
    if manage:
        role_labels.append("会议管理员")
    if host:
        role_labels.append("主持人")
    if organizer:
        role_labels.append("组织人")
    if recorder:
        role_labels.append("纪要人")
    if creator:
        role_labels.append("创建人")
    if participant_after_finish:
        role_labels.append("参会人")
    elif participant:
        role_labels.append("参会人（会后可见）")
    return MeetingPermissionContext(
        can_view=can_view,
        can_review=reviewer,
        can_manage=manage,
        can_manage_agenda=reviewer,
        can_control_live=reviewer,
        can_edit_minutes=reviewer,
        can_manage_followup=reviewer,
        can_view_followup=can_view,
        can_view_own_topics=False,
        is_participant=participant,
        participant_after_finish=participant_after_finish,
        is_finished=finished,
        role_labels=role_labels or (["相关人"] if can_view else []),
    )


def can_review_topic_material(topic: Topic | None, user: User | None) -> bool:
    """Topic 材料 Review 权限。"""
    if not topic or not user:
        return False
    if can_manage_meetings(user):
        return True
    if topic.meeting:
        # 已进入会议议程后，主持人可 Review 全部材料；提报人仍可 Review 自己的 Topic 材料。
        return topic.created_by == user.id or can_review_meeting(topic.meeting, user)
    if can_review_meeting(topic.meeting, user) or can_review_meeting(topic.requested_meeting, user):
        return True
    return topic.created_by == user.id


def should_limit_meetings_to_own_approved_topics(user: User | None) -> bool:
    return bool(user and not can_manage_meetings(user))


def can_view_topic(topic: Topic | None, user: User | None) -> bool:
    """Topic 工作台可见性入口。

    这里服务草稿箱、提报详情和 Topic 授权页：创建人仍然可以查看自己提交过的 Topic。
    会议详情、Live、会议材料和 Copilot 会议上下文必须改走 can_view_meeting_topic，
    避免 Topic 创建人绕过会议级权限看到整场会议内容。
    """
    if not user or not topic:
        return False
    if is_admin(user) or is_crm_group_user(user) or topic.created_by == user.id:
        return True
    if can_view_meeting(topic.meeting, user) or can_view_meeting(topic.requested_meeting, user):
        return True
    if can_review_meeting(topic.meeting, user) or can_review_meeting(topic.requested_meeting, user):
        return True
    return user.id in topic.shared_user_ids


def can_view_meeting_topic(topic: Topic | None, user: User | None) -> bool:
    """会议内 Topic 可见性入口。

    只要 Topic 已经绑定到会议，就必须服从会议权限矩阵；创建人身份不再天然放大为会议内可见。
    这样可以保证会议详情、会中材料、会议 Copilot 上下文和附件预览下载保持一致收缩。
    """
    if not user or not topic:
        return False
    if is_admin(user) or is_crm_group_user(user):
        return True
    if topic.meeting:
        # Topic 提报人保留本人 Topic 范围权限；会议详情仍由服务层限制为“只返回自己的 Topic”。
        return topic.created_by == user.id or can_view_meeting(topic.meeting, user) or can_review_meeting(topic.meeting, user)
    if topic.requested_meeting:
        return can_review_meeting(topic.requested_meeting, user)
    return can_view_topic(topic, user)


def can_view_topic_attachment(topic: Topic | None, user: User | None) -> bool:
    """Topic 附件访问权限。

    草稿/待审批阶段按 Topic 工作台权限开放；一旦进入会议议程，附件即成为会议材料，
    必须按会议内 Topic 权限判断，避免通过附件 URL 旁路会议权限。
    """
    if not topic:
        return False
    if topic.meeting:
        return can_view_meeting_topic(topic, user)
    return can_view_topic(topic, user)


def can_share_topic(topic: Topic | None, user: User | None) -> bool:
    """Topic 授权管理权限。

    复刻旧系统规则：系统管理员和 Topic 创建人可以把 Topic 授权给其他启用用户查看，
    被授权用户只获得查看权限，不获得编辑、提交或审批权限。
    """
    if not user or not topic:
        return False
    return is_admin(user) or topic.created_by == user.id


def can_delete_topic(topic: Topic | None, user: User | None) -> bool:
    """Topic 删除权限，和旧系统保持一致。"""
    if not topic or not user:
        return False
    if is_admin(user):
        return True
    if topic.meeting and can_review_meeting(topic.meeting, user):
        return True
    return topic.created_by == user.id and topic.workflow_status in {"draft", "rejected", "withdrawn"}


def can_edit_topic(topic: Topic | None, user: User | None) -> bool:
    """Topic 编辑权限。

    已提交 Topic 在审批期间必须锁定，避免申请人和审批人同时修改材料。
    """
    if not can_view_topic(topic, user) or not topic:
        return False
    if topic.workflow_status == "submitted":
        return False
    if is_admin(user):
        return True
    if topic.meeting and can_review_meeting(topic.meeting, user):
        return True
    return topic.created_by == user.id and topic.workflow_status in {"draft", "rejected", "withdrawn"}
