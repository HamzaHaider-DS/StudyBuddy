import uuid
from celery.exceptions import OperationalError
from celery.result import AsyncResult
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from app.core.celery_app import celery_app
from app.core.dependencies import get_current_user
from app.core.rate_limiter import rate_limiter
from app.models.user import User
from app.tasks.export_tasks import export_chat_session_task

router = APIRouter(prefix="/export", tags=["export"])


@router.post("/{session_id}", status_code=status.HTTP_202_ACCEPTED)
async def trigger_chat_export(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    _rate_ok: None = Depends(rate_limiter),
):
    """
    Triggers an async Celery background task to generate a session export file.
    Returns task_id to track execution status.
    """
    try:
        task = export_chat_session_task.delay(str(session_id), str(current_user.id))
        return {
            "message": "Export task queued successfully.",
            "task_id": task.id,
            "status_url": f"/export/status/{task.id}",
        }
    except OperationalError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message broker (Redis) is unreachable. Please ensure Redis server is running.",
        )


@router.get("/status/{task_id}")
async def get_export_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
):
    """
    Checks status of queued export task and returns JSON export when completed.
    Enforces authorization check to prevent cross-user data access.
    """
    try:
        task_result = AsyncResult(task_id, app=celery_app)

        if task_result.state == "PENDING":
            return {"task_id": task_id, "state": task_result.state, "status": "Task is waiting/processing..."}
            
        elif task_result.state == "SUCCESS":
            result_data = task_result.result
            
            # Check ownership after fetching the result
            if not isinstance(result_data, dict) or result_data.get("user_id") != str(current_user.id):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, 
                    detail="Export not found"
                )
                
            return {
                "task_id": task_id,
                "state": task_result.state,
                "data": result_data,
            }
            
        elif task_result.state == "FAILURE":
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"task_id": task_id, "state": task_result.state, "error": str(task_result.info)},
            )
            
        else:
            return {"task_id": task_id, "state": task_result.state}

    except HTTPException as http_exc:
        # Re-raise explicit HTTP exceptions (like 404 for authorization failure)
        raise http_exc
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to query task status: {str(e)}",
        )