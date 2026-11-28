"""Per-session state stored in <project>/.token-router/state/ (git-ignored)."""
import json
import os
import time

from . import config as cfg


def base_dir(cwd=None):
    return os.path.join(cfg.project_dir(cwd), ".token-router")


def state_dir(cwd=None):
    d = os.path.join(base_dir(cwd), "state")
    os.makedirs(d, exist_ok=True)
    gi = os.path.join(d, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w") as fh:
            fh.write("*\n")
    return d


def _path(session_id, cwd=None):
    safe = "".join(c for c in (session_id or "unknown") if c.isalnum() or c in "-_")
    return os.path.join(state_dir(cwd), "%s.json" % safe)


def load(session_id, cwd=None):
    try:
        with open(_path(session_id, cwd), "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"session_id": session_id, "history": [], "prompt_count": 0}


def save(state, cwd=None):
    state["updated_at"] = time.time()
    path = _path(state.get("session_id"), cwd)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    # pointer used by the CLI (skills run it through Bash, without hook input)
    with open(os.path.join(state_dir(cwd), "current.json"), "w", encoding="utf-8") as fh:
        json.dump({"session_id": state.get("session_id"), "transcript_path": state.get("transcript_path"),
                   "updated_at": state["updated_at"]}, fh)


def current(cwd=None):
    try:
        with open(os.path.join(state_dir(cwd), "current.json"), "r", encoding="utf-8") as fh:
            ptr = json.load(fh)
        return load(ptr.get("session_id"), cwd), ptr
    except (OSError, ValueError):
        return None, {}


def log_event(kind, payload, cwd=None):
    try:
        with open(os.path.join(state_dir(cwd), "decisions.log.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(payload, event=kind, ts=time.time()), ensure_ascii=False) + "\n")
    except OSError:
        pass
