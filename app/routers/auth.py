from fastapi import APIRouter, Depends

from app.routers.dependencies import auth_service
from app.schemas import TokenRequest, TokenResponse


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/token",
    response_model=TokenResponse,
    operation_id="issueToken",
)
async def issue_token(
    data: TokenRequest,
    service=Depends(auth_service),
):
    return TokenResponse(
        access_token=await service.login(
            data.username,
            data.password,
        )
    )