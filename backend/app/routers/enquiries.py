from fastapi import APIRouter, Depends, Query

from app.schemas import EnquiryCreate, EnquiryUpdate
from app.security import get_current_user
from app.services.enquiries import create_enquiry, facets, get_enquiry, list_enquiries, update_enquiry

router = APIRouter(prefix="/enquiries", tags=["enquiries"])


@router.get("/facets")
def enquiry_facets(_: dict = Depends(get_current_user)) -> dict:
    return facets()


@router.post("", status_code=201)
def post_enquiry(payload: EnquiryCreate, user: dict = Depends(get_current_user)) -> dict:
    return create_enquiry(user, payload)


@router.get("")
def get_enquiries(
    status: str | None = None,
    course: str | None = None,
    nationality: str | None = None,
    assigned_counsellor_id: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    q: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: dict = Depends(get_current_user),
) -> dict:
    return list_enquiries(
        status,
        course,
        nationality,
        assigned_counsellor_id,
        date_from,
        date_to,
        q,
        page,
        page_size,
    )


@router.get("/{enquiry_id}")
def read_enquiry(enquiry_id: str, _: dict = Depends(get_current_user)) -> dict:
    return get_enquiry(enquiry_id)


@router.patch("/{enquiry_id}")
def patch_enquiry(
    enquiry_id: str,
    payload: EnquiryUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    return update_enquiry(user, enquiry_id, payload)
