from datetime import datetime
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def get_now(data_dir: Path = DATA_DIR) -> datetime:
    meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    return datetime.fromisoformat(meta["now"])
