import re
from typing import Any, Callable
from pydantic import BaseModel

from app.action_tools import ToolError, escalate_to_coach, format_session, log_feedback, reschedule_session
from app.clock import parse_date, parse_dt
from app.data import DataStore
from app.permissions import allowed_student_ids, can_access, is_valid_caller
from app.schemas import (
    EscalateToCoachArgs, GetProgressArgs, GetRoadmapArgs, ListSessionsArgs,
    ListStudentsArgs, LogFeedbackArgs, RescheduleSessionArgs, SearchFaqsArgs,
)

_STOPWORDS = {"a", "an", "the", "is", "are", "how", "what", "when", "where", "who", "do", "does", "can", "i", "my", "to", "of", "in", "for", "on", "with"}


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
    return {"sessions": [format_session(s) for s in items]}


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


TOOL_REGISTRY: dict[str, tuple[type[BaseModel], Callable[..., dict[str, Any]], str]] = {
    "list_students": (ListStudentsArgs, list_students, "Call first when you do not know student_id. Returns students in caller's scope (optional case-insensitive name filter). Errors: forbidden (invalid caller/role)."),
    "get_roadmap": (GetRoadmapArgs, get_roadmap, "Get goals and milestones for student_id. Errors: forbidden (out of scope or unknown id), not_found (no roadmap on file), invalid_request (missing student_id)."),
    "list_sessions": (ListSessionsArgs, list_sessions, "List mentor/coach sessions for student_id, sorted earliest-first. Pass status='upcoming' or 'past' (compared to current time) or omit for all. Errors: forbidden, invalid_request."),
    "get_progress": (GetProgressArgs, get_progress, "Get dated progress entries for student_id, optionally filtered by inclusive YYYY-MM-DD 'from'/'to' dates. Errors: forbidden, invalid_request (bad date or from > to)."),
    "search_faqs": (SearchFaqsArgs, search_faqs, "Search program FAQs by keywords; newest updated_at ranks first on same topic. Errors: forbidden, invalid_request (empty query), not_found (no matching FAQ)."),
    "reschedule_session": (RescheduleSessionArgs, reschedule_session, "Move an upcoming scheduled session_id to new_datetime (ISO 8601; IST assumed if no timezone). Errors: forbidden (unknown/out-of-scope session), invalid_request (past/cancelled/completed, non-future time, or clash)."),
    "escalate_to_coach": (EscalateToCoachArgs, escalate_to_coach, "Create an action-log task for student_id's assigned coach with short reason and summary. Errors: forbidden, invalid_request (empty/too-long text), not_found (no coach assigned)."),
    "log_feedback": (LogFeedbackArgs, log_feedback, "Record feedback or a complaint about student_id as plain data in the action log. Errors: forbidden, invalid_request (empty/too-long text)."),
}
