from typing import Any, Callable
from pydantic import BaseModel

from app.data import DataStore
from app.permissions import allowed_student_ids, can_access, is_valid_caller
from app.schemas import ErrorCode, GetRoadmapArgs, ListStudentsArgs


class ToolError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        self.message = message


def list_students(store: DataStore, caller_id: str, role: str, args: ListStudentsArgs) -> dict[str, Any]:
    if not is_valid_caller(store, caller_id, role):
        raise ToolError("forbidden", "Access denied.")
    query = args.name.strip().lower() if args.name else ""
    students = []
    for sid in allowed_student_ids(store, caller_id, role):
        s = store.students[sid]
        if query and query not in s["name"].strip().lower():
            continue
        students.append({k: s[k] for k in ("student_id", "name", "grade", "coach_id", "status") if k in s})
    return {"students": students}


def get_roadmap(store: DataStore, caller_id: str, role: str, args: GetRoadmapArgs) -> dict[str, Any]:
    if not can_access(store, caller_id, role, args.student_id):
        raise ToolError("forbidden", "Access denied.")
    roadmap = store.roadmaps.get(args.student_id)
    if not roadmap:
        raise ToolError("not_found", "No roadmap found for this student.")
    return roadmap


TOOL_REGISTRY: dict[str, tuple[type[BaseModel], Callable[..., dict[str, Any]]]] = {
    "list_students": (ListStudentsArgs, list_students),
    "get_roadmap": (GetRoadmapArgs, get_roadmap),
}
