from fastapi import APIRouter, Depends

from app.security import get_current_user
from app.services.stats import enquiry_stats

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/enquiries")
def get_enquiry_stats(_: dict = Depends(get_current_user)) -> dict:
    return enquiry_stats()
