#!/usr/bin/env python3
"""Single entry point for every token-router hook.

Fail-open: any error is logged and the hook exits 0 with no output, so the
plugin can never block a prompt, a sub-agent or a model switch by accident.
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from token_router import config as cfg  # noqa: E402
from token_router import hooks  # noqa: E402
from token_router import state as st  # noqa: E402


def main():
    raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return 0
    if os.environ.get("TOKEN_ROUTER_DISABLE") == "1":
        return 0
    if os.environ.get("TOKEN_ROUTER_DEBUG") == "1":
        try:
            st.log_event("debug-input", {"data": data}, data.get("cwd"))
        except Exception:
            pass
    event = data.get("hook_event_name")
    handler = hooks.HANDLERS.get(event)
    if not handler:
        return 0
    try:
        policy = cfg.load_policy(data.get("cwd"))
        out = handler(data, policy)
    except Exception:  # fail open
        try:
            st.log_event("error", {"hook": event, "trace": traceback.format_exc()[-2000:]}, data.get("cwd"))
        except Exception:
            pass
        return 0
    if out:
        sys.stdout.write(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
