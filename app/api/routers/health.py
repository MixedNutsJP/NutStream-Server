"""ヘルスチェック（認証不要・監視用）。"""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.common import BaseSchema

router = APIRouter(tags=["health"])


class HealthOut(BaseSchema):
    status: str


@router.get("/health", response_model=HealthOut)
async def health() -> HealthOut:
    return HealthOut(status="ok")
