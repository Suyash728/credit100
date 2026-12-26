"""GET /api/samples: pre-loaded credit dispute sample cases."""

from __future__ import annotations

from fastapi import APIRouter

from app.envelope import ok
from app.seed import get_samples

router = APIRouter(prefix="/api", tags=["samples"])


@router.get("/samples")
def samples():
    return ok(get_samples())
