import re
from typing import Any, Callable
from pydantic import BaseModel

from app.clock import parse_date, parse_dt
from app.data import DataStore
from app.permissions import allowed_student_ids, can_access, is_valid_caller
from app.schemas import ErrorCode, GetProgressArgs, GetRoadmapArgs, ListSessionsArgs, ListStudentsArgs, SearchFaqsArgs

_STOPWORDS = {"a", "an", "the", "is", "are", "how", "what", "when", "where", "who", "do", "does", "can", "i", "my", "to", "of", "in", "for", "on", "with"}


class ToolError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        self.message = message


def _format_session(s: dict[str, Any]) -> dict[str, Any]:
    return {
        "session_id": s["session_id"], "student_id": s["student_id"],
        "type": s["type"], "mentor_name": s["mentor_name"], "start": s["start"],
        "duration_min": s["duration_min"], "status": s["status"],
        "summary": s.get("summary_for_family"),
    }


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


def list_sessions(store: DataStore, caller_id: str, role: str, args: ListSessionsArgs) -> dict[str, Any]:
    if not can_access(store, caller_id, role, args.student_id):
        raise ToolError("forbidden", "Access denied.")
    items = [s for s in store.sessions.values() if s["student_id"] == args.student_id]
    if args.status == "upcoming":
        items = [s for s in items if parse_dt(s["start"]) >= store.now]
    elif args.status == "past":
        items = [s for s in items if parse_dt(s["start"]) < store.now]
    items.sort(key=lambda s: parse_dt(s["start"]))
    return {"sessions": [_format_session(s) for s in items]}


def get_progress(store: DataStore, caller_id: str, role: str, args: GetProgressArgs) -> dict[str, Any]:
    if not can_access(store, caller_id, role, args.student_id):
        raise ToolError("forbidden", "Access denied.")
    start_d = parse_date(args.from_date) if args.from_date else None
    end_d = parse_date(args.to_date) if args.to_date else None
    if (args.from_date and not start_d) or (args.to_date and not end_d):
        raise ToolError("invalid_request", "Unreadable date format. Use YYYY-MM-DD.")
    if start_d and end_d and start_d > end_d:
        raise ToolError("invalid_request", "'from' date cannot be after 'to' date.")
    entries = []
    for e in store.progress_logs:
        if e["student_id"] != args.student_id:
            continue
        d = parse_date(e.get("date", ""))
        if (start_d or end_d) and (d is None or (start_d and d < start_d) or (end_d and d > end_d)):
            continue
        entries.append((d or parse_date("9999-12-31"), {k: e[k] for k in ("log_id", "student_id", "date", "text")}))
    entries.sort(key=lambda x: x[0])
    return {"entries": [x[1] for x in entries]}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS}


def search_faqs(store: DataStore, caller_id: str, role: str, args: SearchFaqsArgs) -> dict[str, Any]:
    if not is_valid_caller(store, caller_id, role):
        raise ToolError("forbidden", "Access denied.")
    q_tokens = _tokens(args.query)
    if not q_tokens:
        raise ToolError("invalid_request", "Query must contain searchable keywords.")
    scored = []
    for faq in store.faqs:
        if faq.get("audience") == "internal" and role != "coach":
            continue
        hits = len(q_tokens & _tokens(f"{faq['question']} {faq['answer']}"))
        if hits:
            scored.append((hits, faq.get("updated_at", ""), {k: faq[k] for k in ("faq_id", "question", "answer", "updated_at")}))
    if not scored:
        raise ToolError("not_found", "No matching FAQ found.")
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return {"results": [x[2] for x in scored]}


TOOL_REGISTRY: dict[str, tuple[type[BaseModel], Callable[..., dict[str, Any]]]] = {
    "list_students": (ListStudentsArgs, list_students),
    "get_roadmap": (GetRoadmapArgs, get_roadmap),
    "list_sessions": (ListSessionsArgs, list_sessions),
    "get_progress": (GetProgressArgs, get_progress),
    "search_faqs": (SearchFaqsArgs, search_faqs),
}
