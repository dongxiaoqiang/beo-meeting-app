from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.admin import AuditLogOut
from app.schemas.ai import AIKnowHowIn, AIKnowHowOut, AIPromptIn, AIPromptOut, AIWorkshopState, MaterialReviewIn, TopicMaterialReviewOut
from app.services.ai_service import AIService
from app.services.audit_service import AuditService


router = APIRouter(tags=["ai"])


@router.get("/ai-workshop", response_model=None)
def workshop_state(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取 AI Workshop 初始数据。"""
    service = AIService(db)
    service.ensure_default_prompt(user)
    state = service.workshop_state(user)
    data = AIWorkshopState(
        prompts=[AIPromptOut.model_validate(item) for item in state["prompts"]],
        knowhow=[AIKnowHowOut.model_validate(item) for item in state["knowhow"]],
        scopes=state["scopes"],
        history=[AuditLogOut.model_validate(item) for item in state["history"]],
    )
    return ok(data=data)


@router.post("/ai-workshop/prompts")
def create_prompt(payload: AIPromptIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """创建 AI Review Prompt。"""
    prompt = AIService(db).save_prompt(payload, user)
    AuditService(db).record(user=user, action="create_ai_prompt", target_type="ai_prompt", target_id=prompt.id, target_label=prompt.name, request=request)
    return ok(data=AIPromptOut.model_validate(prompt), message="Prompt 已创建")


@router.put("/ai-workshop/prompts/{prompt_id}")
def update_prompt(prompt_id: int, payload: AIPromptIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """更新 AI Review Prompt。"""
    prompt = AIService(db).save_prompt(payload, user, prompt_id=prompt_id)
    AuditService(db).record(user=user, action="update_ai_prompt", target_type="ai_prompt", target_id=prompt.id, target_label=prompt.name, request=request)
    return ok(data=AIPromptOut.model_validate(prompt), message="Prompt 已更新")


@router.delete("/ai-workshop/prompts/{prompt_id}")
def delete_prompt(prompt_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """删除 AI Review Prompt。"""
    AIService(db).delete_prompt(prompt_id, user)
    AuditService(db).record(user=user, action="delete_ai_prompt", target_type="ai_prompt", target_id=prompt_id, request=request)
    return ok(message="Prompt 已删除")


@router.post("/ai-workshop/knowhow")
def create_knowhow(payload: AIKnowHowIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """创建 Know-how。"""
    entry = AIService(db).save_knowhow(payload, user)
    AuditService(db).record(user=user, action="create_knowhow", target_type="knowhow", target_id=entry.id, target_label=entry.scope, request=request)
    return ok(data=AIKnowHowOut.model_validate(entry), message="Know-how 已创建")


@router.put("/ai-workshop/knowhow/{knowhow_id}")
def update_knowhow(knowhow_id: int, payload: AIKnowHowIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """更新 Know-how。"""
    entry = AIService(db).save_knowhow(payload, user, knowhow_id=knowhow_id)
    AuditService(db).record(user=user, action="update_knowhow", target_type="knowhow", target_id=entry.id, target_label=entry.scope, request=request)
    return ok(data=AIKnowHowOut.model_validate(entry), message="Know-how 已更新")


@router.delete("/ai-workshop/knowhow/{knowhow_id}")
def delete_knowhow(knowhow_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """删除 Know-how。"""
    AIService(db).delete_knowhow(knowhow_id, user)
    AuditService(db).record(user=user, action="delete_knowhow", target_type="knowhow", target_id=knowhow_id, request=request)
    return ok(message="Know-how 已删除")


@router.get("/topics/{topic_id}/material-reviews")
def list_material_reviews(topic_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取 Topic 材料 Review 历史。"""
    reviews = AIService(db).list_reviews(topic_id, user)
    return ok(data=[TopicMaterialReviewOut.model_validate(item) for item in reviews])


@router.post("/topics/{topic_id}/material-reviews")
def create_material_review(topic_id: int, payload: MaterialReviewIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """创建手动材料 Review。"""
    review = AIService(db).create_manual_review(topic_id, payload, user)
    AuditService(db).record(
        user=user,
        action="review_material",
        target_type="topic",
        target_id=topic_id,
        metadata={"source": review.source, "result": review.result, "score": review.score},
        request=request,
    )
    return ok(data=TopicMaterialReviewOut.model_validate(review), message="材料 Review 已保存")


@router.post("/topics/{topic_id}/material-reviews/ai")
def create_ai_material_review(topic_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """生成 AI 材料 Review。"""
    review = AIService(db).create_ai_review(topic_id, user)
    AuditService(db).record(
        user=user,
        action="review_material",
        target_type="topic",
        target_id=topic_id,
        metadata={"source": review.source, "result": review.result, "score": review.score},
        request=request,
    )
    return ok(data=TopicMaterialReviewOut.model_validate(review), message="AI Review 已生成")
