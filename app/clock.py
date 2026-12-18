from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
IST = timezone(timedelta(hours=5, minutes=30))


def parse_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=IST)


def parse_date(value: str) -> date | None:
    s = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def get_now(data_dir: Path = DATA_DIR) -> datetime:
    meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    return parse_dt(meta["now"])
