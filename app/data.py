import copy
import json
from pathlib import Path
import threading
from typing import Any

from app.clock import DATA_DIR, get_now


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class DataStore:
    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.data_dir = data_dir
        self.lock = threading.Lock()
        self._orig_students = {s["student_id"]: s for s in _load_json(data_dir / "students.json")}
        self._orig_parents = {p["parent_id"]: p for p in _load_json(data_dir / "parents.json")}
        self._orig_coaches = {c["coach_id"]: c for c in _load_json(data_dir / "coaches.json")}
        self._orig_roadmaps = {r["student_id"]: r for r in _load_json(data_dir / "roadmaps.json")}
        self._orig_sessions = {s["session_id"]: s for s in _load_json(data_dir / "sessions.json")}
        self._orig_progress = _load_json(data_dir / "progress_logs.json")
        self._orig_faqs = _load_json(data_dir / "faqs.json")
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.students = copy.deepcopy(self._orig_students)
            self.parents = copy.deepcopy(self._orig_parents)
            self.coaches = copy.deepcopy(self._orig_coaches)
            self.roadmaps = copy.deepcopy(self._orig_roadmaps)
            self.sessions = copy.deepcopy(self._orig_sessions)
            self.progress_logs = copy.deepcopy(self._orig_progress)
            self.faqs = copy.deepcopy(self._orig_faqs)
            self.now = get_now(self.data_dir)


store = DataStore()
