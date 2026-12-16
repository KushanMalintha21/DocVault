from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.schemas.user import MeResponse

router = APIRouter(tags=["me"])


@router.get("/me", response_model=MeResponse)
async def read_me(user: CurrentUser) -> MeResponse:
    """The signed-in user. Groups are added when groups exist (FR-AUTH-006)."""
    return MeResponse.model_validate(user)
