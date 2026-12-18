from datetime import timedelta
from typing import Any

from app.clock import parse_dt
from app.data import DataStore
from app.permissions import can_access, is_valid_caller
from app.schemas import EscalateToCoachArgs, ErrorCode, LogFeedbackArgs, RescheduleSessionArgs


class ToolError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        self.message = message


def format_session(s: dict[str, Any]) -> dict[str, Any]:
    return {
        "session_id": s["session_id"], "student_id": s["student_id"],
        "type": s["type"], "mentor_name": s["mentor_name"], "start": s["start"],
        "duration_min": s["duration_min"], "status": s["status"],
        "summary": s.get("summary_for_family"),
    }


def _overlaps(a_start: Any, a_min: int, b_start: Any, b_min: int) -> bool:
    return a_start < b_start + timedelta(minutes=b_min) and b_start < a_start + timedelta(minutes=a_min)


def reschedule_session(store: DataStore, caller_id: str, role: str, args: RescheduleSessionArgs) -> dict[str, Any]:
    if not is_valid_caller(store, caller_id, role):
        raise ToolError("forbidden", "Access denied.")
    try:
        new_dt = parse_dt(args.new_datetime)
    except ValueError as exc:
        raise ToolError("invalid_request", "Unreadable new_datetime. Use ISO 8601.") from exc
    with store.lock:
        s = store.sessions.get(args.session_id)
        if not s or not can_access(store, caller_id, role, s["student_id"]):
            raise ToolError("forbidden", "Access denied.")
        cur_dt = parse_dt(s["start"])
        if s.get("status") in ("cancelled", "completed") or cur_dt <= store.now:
            raise ToolError("invalid_request", "Cannot reschedule a past, cancelled, or completed session.")
        if new_dt <= store.now or new_dt == cur_dt:
            raise ToolError("invalid_request", "new_datetime must be in the future and different from current time.")
        dur = int(s.get("duration_min", 45))
        for oid, o in store.sessions.items():
            if oid == args.session_id or o.get("status") == "cancelled":
                continue
            same_actor = o["student_id"] == s["student_id"] or (o.get("mentor_id") and o.get("mentor_id") == s.get("mentor_id"))
            if same_actor and _overlaps(new_dt, dur, parse_dt(o["start"]), int(o.get("duration_min", 45))):
                raise ToolError("invalid_request", "Requested time clashes with another scheduled session.")
        s["start"] = new_dt.isoformat()
        store.append_log({"action": "reschedule_session", "caller_id": caller_id, "role": role, "session_id": s["session_id"], "new_start": s["start"]})
        return {"session": format_session(s)}


def escalate_to_coach(store: DataStore, caller_id: str, role: str, args: EscalateToCoachArgs) -> dict[str, Any]:
    if not can_access(store, caller_id, role, args.student_id):
        raise ToolError("forbidden", "Access denied.")
    reason, summary = args.reason.strip(), args.summary.strip()
    if not reason or not summary:
        raise ToolError("invalid_request", "reason and summary must not be empty.")
    coach_id = store.students[args.student_id].get("coach_id")
    if not coach_id or coach_id not in store.coaches:
        raise ToolError("not_found", "No coach assigned to this student.")
    with store.lock:
        store.task_seq += 1
        task = {"task_id": f"T-{store.task_seq:04d}", "student_id": args.student_id, "coach_id": coach_id, "reason": reason}
        store.append_log({"action": "escalate_to_coach", "caller_id": caller_id, "role": role, **task, "summary": summary})
        return {"task": task}


def log_feedback(store: DataStore, caller_id: str, role: str, args: LogFeedbackArgs) -> dict[str, Any]:
    if not can_access(store, caller_id, role, args.student_id):
        raise ToolError("forbidden", "Access denied.")
    text = args.text.strip()
    if not text:
        raise ToolError("invalid_request", "text must not be empty.")
    with store.lock:
        store.feedback_seq += 1
        fb = {"feedback_id": f"FB-{store.feedback_seq:04d}", "student_id": args.student_id}
        store.append_log({"action": "log_feedback", "caller_id": caller_id, "role": role, **fb, "text": text})
        return {"feedback": fb}
