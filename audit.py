import json, time
from pathlib import Path

LOG_PATH = Path("audit_log.jsonl")

def record(event_type: str, detail: dict):
    entry = {"ts": time.time(), "type": event_type, **detail}
    with LOG_PATH.open("a") as f:
        f.write(json.dumps(entry) + "\n")
    return entry

def recent(n: int = 50):
    if not LOG_PATH.exists():
        return []
    lines = LOG_PATH.read_text().splitlines()
    return [json.loads(line) for line in lines[-n:] if line.strip()]