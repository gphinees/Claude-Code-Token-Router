"""Read-only extraction of facts from a Claude Code transcript (JSONL).

The transcript format is not a documented API. Every accessor is defensive:
unknown shapes are skipped, and callers must tolerate empty results.
Observed (Claude Code 2.1.x): assistant entries carry message.model,
message.usage and a top-level "effort"; user entries carry message.content.
"""
import json
import os
import re

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
DECISION_RE = re.compile(
    r"(d[ée]cid|choisi|opt[ée]|retenu|plut[ôo]t que|on part sur|je pars sur|on garde|"
    r"decided|we'll go with|going with|chose|instead of|trade-?off|compromis|hypoth[èe]se|assum)",
    re.I,
)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def _iter_lines(path, max_bytes):
    """Yield parsed entries: the head (first 256 KB, for the original goal) and the tail."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return
    with open(path, "rb") as fh:
        if size <= max_bytes:
            chunks = [fh.read()]
        else:
            head = fh.read(256 * 1024)
            fh.seek(size - max_bytes)
            tail = fh.read()
            chunks = [head.rsplit(b"\n", 1)[0], tail.split(b"\n", 1)[-1]]
    for chunk in chunks:
        for raw in chunk.splitlines():
            try:
                yield json.loads(raw)
            except ValueError:
                continue


def _text_of(content):
    if isinstance(content, str):
        return content
    out = []
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                out.append(block.get("text", ""))
    return "\n".join(out)


def _is_human_prompt(entry):
    if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return False
    text = _text_of(content).strip()
    if not text or text.startswith("<command-") or text.startswith("<local-command") or text.startswith("Caveat:"):
        return False
    return True


def summarize(path, max_bytes=4000000):
    """Return a dict of facts; empty values if the transcript is missing."""
    facts = {
        "prompts": [], "files": [], "commands": [], "todos": [], "decisions": [],
        "last_assistant": "", "model": None, "effort": None, "context_tokens": None,
        "agents": [],
    }
    if not path or not os.path.exists(path):
        return facts
    seen_files = []
    for entry in _iter_lines(path, max_bytes):
        if entry.get("isSidechain"):
            continue
        etype = entry.get("type")
        msg = entry.get("message") or {}
        if _is_human_prompt(entry):
            facts["prompts"].append(_text_of(msg.get("content")).strip())
        elif etype == "assistant":
            if msg.get("model") and not str(msg.get("model")).startswith("<"):
                facts["model"] = msg["model"]
            if isinstance(entry.get("effort"), str):
                facts["effort"] = entry["effort"]
            usage = msg.get("usage") or {}
            ctx = sum(int(usage.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            if ctx:
                facts["context_tokens"] = ctx
            for block in msg.get("content") or []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "text" and block.get("text", "").strip():
                    text = block["text"].strip()
                    facts["last_assistant"] = text
                    for sent in SENT_SPLIT.split(text):
                        sent = sent.strip(" -*#>")
                        if 25 <= len(sent) <= 300 and DECISION_RE.search(sent):
                            facts["decisions"].append(sent)
                elif block.get("type") == "tool_use":
                    name, inp = block.get("name"), block.get("input") or {}
                    if name in EDIT_TOOLS:
                        fp = inp.get("file_path") or inp.get("notebook_path")
                        if fp:
                            if fp in seen_files:
                                seen_files.remove(fp)
                            seen_files.append(fp)
                    elif name == "Bash" and inp.get("command"):
                        facts["commands"].append(inp["command"].strip().splitlines()[0][:160])
                    elif name == "TodoWrite" and isinstance(inp.get("todos"), list):
                        facts["todos"] = [
                            {"content": t.get("content", ""), "status": t.get("status", "")}
                            for t in inp["todos"] if isinstance(t, dict)
                        ]
                    elif name == "TaskCreate" and inp.get("subject"):
                        facts["todos"].append({"content": inp["subject"], "status": "pending"})
                    elif name in ("Agent", "Task"):
                        facts["agents"].append("%s: %s" % (inp.get("subagent_type", "?"), inp.get("description", "")))
    facts["files"] = seen_files
    facts["decisions"] = _dedupe(facts["decisions"])[-10:]
    facts["commands"] = facts["commands"][-12:]
    facts["agents"] = facts["agents"][-8:]
    return facts


def _dedupe(items):
    seen, out = set(), []
    for it in items:
        key = it.lower()[:80]
        if key not in seen:
            seen.add(key)
            out.append(it)
    return out
