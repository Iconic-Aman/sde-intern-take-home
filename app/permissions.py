from app.data import DataStore


def is_valid_caller(store: DataStore, caller_id: str, role: str) -> bool:
    if role == "teen":
        return caller_id in store.students
    if role == "parent":
        return caller_id in store.parents
    if role == "coach":
        return caller_id in store.coaches
    return False


def allowed_student_ids(store: DataStore, caller_id: str, role: str) -> list[str]:
    if not is_valid_caller(store, caller_id, role):
        return []
    if role == "teen":
        return [caller_id]
    if role == "parent":
        sids = store.parents[caller_id].get("student_ids", [])
        return [sid for sid in sids if sid in store.students and caller_id in store.students[sid].get("parent_ids", [])]
    sids = store.coaches[caller_id].get("student_ids", [])
    return [sid for sid in sids if sid in store.students and store.students[sid].get("coach_id") == caller_id]


def can_access(store: DataStore, caller_id: str, role: str, student_id: str) -> bool:
    return student_id in allowed_student_ids(store, caller_id, role)
