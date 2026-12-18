from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


ErrorCode = Literal["forbidden", "not_found", "invalid_request", "needs_clarification"]


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "alcovia-tools"


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    caller_id: str = Field(..., min_length=1)
    role: str = Field(..., min_length=1)
    args: dict[str, Any] = Field(default_factory=dict)


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str


class ToolResponse(BaseModel):
    ok: bool
    data: dict[str, Any] | None = None
    error: ErrorDetail | None = None


class ListStudentsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = None


class GetRoadmapArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_id: str = Field(..., min_length=1)


class ListSessionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_id: str = Field(..., min_length=1)
    status: Literal["upcoming", "past"] | None = None


class GetProgressArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_id: str = Field(..., min_length=1)
    from_date: str | None = Field(default=None, alias="from")
    to_date: str | None = Field(default=None, alias="to")


class SearchFaqsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(..., min_length=1)
