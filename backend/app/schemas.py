from enum import Enum

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class EnquiryStatus(str, Enum):
    new = "new"
    contacted = "contacted"
    documents_pending = "documents pending"
    applied = "applied"
    visa_in_process = "visa in process"
    closed = "closed"


class EnquiryCreate(BaseModel):
    student_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=40)
    nationality: str = Field(min_length=2, max_length=80)
    course: str = Field(min_length=2, max_length=120)
    intake: str = Field(min_length=2, max_length=40)
    assigned_counsellor_id: str
    status: EnquiryStatus = EnquiryStatus.new
    note: str | None = Field(default=None, max_length=2000)


class EnquiryUpdate(BaseModel):
    student_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=40)
    nationality: str | None = Field(default=None, min_length=2, max_length=80)
    course: str | None = Field(default=None, min_length=2, max_length=120)
    intake: str | None = Field(default=None, min_length=2, max_length=40)
    assigned_counsellor_id: str | None = None
    status: EnquiryStatus | None = None
    note: str | None = Field(default=None, max_length=2000)


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    conversation_id: str | None = None
    document_ids: list[str] | None = None
