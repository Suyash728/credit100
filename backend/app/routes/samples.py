"""GET /samples: pre-loaded credit dispute sample cases."""

from __future__ import annotations

from fastapi import APIRouter

from app.envelope import ok
from app.seed import SAMPLES

router = APIRouter()


@router.get("/samples")
def samples():
    return ok(SAMPLES)
