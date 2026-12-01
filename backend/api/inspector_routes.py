"""Routes for the activity log, the DSA Inspector and sample data."""
from fastapi import APIRouter, Depends

from backend.api.deps import current_user, get_planner
from backend.api.task_routes import _bad_input
from backend.models.user import User

router = APIRouter(prefix="/api", tags=["inspector"])


@router.get("/activity")
def activity(user: User = Depends(current_user), planner=Depends(get_planner)):
    return planner.activity(user.id)


@router.get("/inspector")
def inspector(user: User = Depends(current_user), planner=Depends(get_planner)):
    return planner.inspect(user.id)


@router.post("/sample-data", status_code=201)
def sample_data(count: int = 20, user: User = Depends(current_user),
                planner=Depends(get_planner)):
    with _bad_input("count"):
        created = planner.add_sample_tasks(user.id, count)
    return {"added": len(created)}