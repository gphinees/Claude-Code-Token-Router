"""Token savers: project map, persistent memory, test-failure detection, noisy-output
compaction and configuration audit. Standard library only, all local (0 model tokens)."""
import ast
import json
import os
import re
import shlex
import time

from . import config as cfg
from . import state as st
from . import transcript as tr

SRC_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".cs", ".swift"}
SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "target", "__pycache__", ".venv", "venv", ".token-router", ".next", "coverage"}
DEF_RE = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:pub(?:\(\w+\))?\s+)?"
                    r"(?:function|class|interface|type|def|fn|func|struct|enum|trait|impl)\s+([A-Za-z_][\w]*)", re.M)
TEST_CMD_RE = re.compile(r"\b(pytest|unittest|jest|vitest|mocha|go test|cargo test|npm (?:run )?test|yarn test|pnpm test|"
                         r"mvn test|gradle test|rspec|phpunit|dotnet test|make test|tox)\b")
FAIL_RE = re.compile(r"(\bFAILED\b|\bFAIL\b|\bfailed\b|Traceback|AssertionError|\bERRORS?\b|✗|✕|panicked)")
PASS_RE = re.compile(r"(\bOK\b|\bpassed\b|\bPASS\b|test result: ok|Tests:\s+\d+ passed)")


def tr_dir(cwd=None):
    d = os.path.join(cfg.project_dir(cwd), ".token-router")
    os.makedirs(d, exist_ok=True)
    return d


# ----------------------------------------------------------------- project map
def _symbols(path, text):
    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        out = []
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append("%s(%s):%d" % (n.name, ", ".join(a.arg for a in n.args.args), n.lineno))
            elif isinstance(n, ast.ClassDef):
                meths = [m.name for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("__")]
                out.append("class %s:%d%s" % (n.name, n.lineno, " [" + ", ".join(meths[:12]) + "]" if meths else ""))
        return out
    out = []
    for m in DEF_RE.finditer(text):
        out.append("%s:%d" % (m.group(1), text.count("\n", 0, m.start()) + 1))
    return out[:40]


def _sources(root, limit=5000):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(filenames):
            if os.path.splitext(f)[1] in SRC_EXT:
                yield os.path.join(dirpath, f)
                limit -= 1
                if limit <= 0:
                    return


def build_map(cwd=None, max_lines=5000):
    """Write .token-router/map.md: one line per source file with its top-level symbols."""
    root = cfg.project_dir(cwd)
    lines = ["# Carte du projet (générée par token-router — consulter avant d'explorer)", ""]
    for path in _sources(root):
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                text = fh.read(200000)
        except OSError:
            continue
        syms = _symbols(path, text)
        rel = os.path.relpath(path, root)
        lines.append("- `%s` (%d l.)%s" % (rel, text.count("\n") + 1, ": " + "; ".join(syms) if syms else ""))
        if len(lines) >= max_lines:
            lines.append("- … (tronqué à %d fichiers)" % max_lines)
            break
    path = os.path.join(tr_dir(cwd), "map.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path, len(lines) - 2


def map_is_stale(cwd=None):
    path = os.path.join(tr_dir(cwd), "map.md")
    if not os.path.exists(path):
        return True
    built = os.path.getmtime(path)
    return any(os.path.getmtime(p) > built for p in _sources(cfg.project_dir(cwd)))


# ----------------------------------------------------------------- persistent memory
def update_memory(transcript_path, cwd=None, max_entries=60):
    """Merge decisions found in the transcript into .token-router/memory.md (dedup, newest last)."""
    facts = tr.summarize(transcript_path, 600000)
    path = os.path.join(tr_dir(cwd), "memory.md")
    existing = []
    if os.path.exists(path):
        existing = [l[2:].split(" — ", 1)[-1] for l in open(path, encoding="utf-8").read().splitlines() if l.startswith("- ")]
    keys = {e.lower()[:80] for e in existing}
    day = time.strftime("%Y-%m-%d")
    added = [d for d in facts.get("decisions", []) if d.lower()[:80] not in keys]
    if not added:
        return path, 0
    entries = ["- " + e for e in existing] + ["- %s — %s" % (day, d) for d in added]
    entries = entries[-max_entries:]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# Mémoire du projet (décisions extraites automatiquement par token-router)\n\n" + "\n".join(entries) + "\n")
    return path, len(added)


def memory_tail(cwd=None, n=8, max_chars=1200):
    path = os.path.join(tr_dir(cwd), "memory.md")
    if not os.path.exists(path):
        return ""
    items = [l for l in open(path, encoding="utf-8").read().splitlines() if l.startswith("- ")][-n:]
    return "\n".join(items)[:max_chars]


# ----------------------------------------------------------------- verified failures
def record_test_result(data, cwd=None):
    """PostToolUse(Bash): remember whether the last test command failed (drives escalation)."""
    cmd = (data.get("tool_input") or {}).get("command", "")
    if not TEST_CMD_RE.search(cmd):
        return None
    resp = data.get("tool_response")
    text = json.dumps(resp, ensure_ascii=False) if not isinstance(resp, str) else resp
    failed = data.get("hook_event_name") == "PostToolUseFailure" or (bool(FAIL_RE.search(text)) and not re.search(r"\b0 failed\b", text))
    if not failed and not PASS_RE.search(text):
        return None
    state = st.load(data.get("session_id"), cwd)
    state["last_test"] = {"failed": failed, "ts": time.time(), "cmd": cmd[:120]}
    state["test_failures"] = state.get("test_failures", 0) + (1 if failed else 0)
    st.save(state, cwd)
    return failed


# ----------------------------------------------------------------- noisy output compaction
NOISY_RE = re.compile(TEST_CMD_RE.pattern[:-3] + r"|git (log|diff|show|status)|(npm|yarn|pnpm|pip3?|poetry|uv) (install|add|i)\b|"
                      r"\bmake\b|cargo (build|check|clippy)|\btsc\b|webpack|vite build|docker build|ls -[a-zA-Z]*R|\bfind \S|\btree\b)\b")


def compact_command(cmd, compactor):
    """RTK-style: wrap a noisy command so only the useful part of its output reaches the context.
    The exit code is preserved (pipefail). Skipped for pipes, redirections, heredocs and background jobs."""
    c = cmd.strip()
    if (not NOISY_RE.search(c) or any(x in c for x in ("|", ">", "<<", "tr_compact")) or c.endswith("&")):
        return None
    return "bash -o pipefail -c %s" % shlex.quote("(%s) 2>&1 | python3 %s" % (c, shlex.quote(compactor)))


def user_allows(cmd, cwd=None):
    """True if the user's own permission rules already allow this Bash command (so the wrapped
    command can be allowed without widening anything)."""
    root = cfg.project_dir(cwd)
    rules = []
    for path in (os.path.join(root, ".claude", "settings.local.json"), os.path.join(root, ".claude", "settings.json"),
                 os.path.join(os.path.expanduser("~"), ".claude", "settings.json")):
        try:
            rules += (json.load(open(path, encoding="utf-8")).get("permissions") or {}).get("allow") or []
        except (OSError, ValueError, AttributeError):
            continue
    c = cmd.strip()
    for r in rules:
        if r == "Bash":
            return True
        m = re.match(r"^Bash\((.*)\)$", r or "")
        if not m:
            continue
        pat = m.group(1)
        if pat.endswith(":*") and c.startswith(pat[:-2]):
            return True
        if pat.endswith(" *") and c.startswith(pat[:-1]):
            return True
        if pat == c:
            return True
    return False


# ----------------------------------------------------------------- audit
STALE = [
    (r"v[ée]rifie(?:z)? deux fois|double[- ]check|verify twice", "« vérifier deux fois » (la doc : ~1/3 du coût par ticket en moins une fois retiré)"),
    (r"(aussi|le plus) exhaustif|as exhaustive as possible|be exhaustive", "« soyez exhaustif » : allonge les réponses"),
    (r"think step by step|réfléchis étape par étape|pense étape par étape", "échafaudage de raisonnement manuel (inutile avec la réflexion adaptative)"),
    (r"budget_tokens", "paramètre obsolète budget_tokens"),
    (r"\b(ALWAYS|NEVER|MUST|IMPORTANT|CRITICAL)\b", "consignes en MAJUSCULES : les modèles récents sur-réagissent"),
]


def audit(cwd=None):
    root = cfg.project_dir(cwd)
    report = {"files": [], "mcp_servers": [], "findings": []}
    for path in (os.path.join(root, "CLAUDE.md"), os.path.join(root, ".claude", "CLAUDE.md"),
                 os.path.join(os.path.expanduser("~"), ".claude", "CLAUDE.md")):
        if os.path.exists(path):
            text = open(path, encoding="utf-8", errors="ignore").read()
            report["files"].append({"path": path, "chars": len(text), "tokens_est": len(text) // 4})
            for pat, why in STALE:
                hits = re.findall(pat, text, re.I if "ALWAYS" not in pat else 0)
                if hits:
                    report["findings"].append("%s : %s (%d occurrence(s))" % (os.path.basename(os.path.dirname(path)) + "/CLAUDE.md", why, len(hits)))
            if len(text) > 12000:
                report["findings"].append("%s fait ~%d tokens, rechargés à chaque session : déplacer le détail dans des skills chargés à la demande" % (path, len(text) // 4))
    for path in (os.path.join(root, ".mcp.json"), os.path.join(os.path.expanduser("~"), ".claude.json")):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        servers = list((data.get("mcpServers") or {}).keys())
        for proj in (data.get("projects") or {}).values():
            servers += list((proj.get("mcpServers") or {}).keys())
        report["mcp_servers"] += sorted(set(servers))
    if len(report["mcp_servers"]) > 3:
        report["findings"].append("%d serveurs MCP configurés : désactiver ceux qui ne servent pas à ce projet (chaque définition d'outil coûte des tokens à chaque tour)" % len(report["mcp_servers"]))
    if not report["findings"]:
        report["findings"].append("rien à signaler")
    return report


# ----------------------------------------------------------------- local verification (0 model tokens)
def detect_test_command(root):
    """Best-effort test command for the project, or None."""
    import json as _json
    import shutil
    pkg = os.path.join(root, "package.json")
    if os.path.exists(pkg):
        try:
            if (_json.load(open(pkg, encoding="utf-8")).get("scripts") or {}).get("test"):
                return "npm test --silent"
        except (OSError, ValueError):
            pass
    if os.path.exists(os.path.join(root, "go.mod")) and shutil.which("go"):
        return "go test ./..."
    if os.path.exists(os.path.join(root, "Cargo.toml")) and shutil.which("cargo"):
        return "cargo test -q"
    for d in ("tests", "test"):
        if os.path.isdir(os.path.join(root, d)) and any(f.endswith(".py") for f in os.listdir(os.path.join(root, d))):
            try:
                import importlib.util
                if importlib.util.find_spec("pytest"):
                    return "python3 -m pytest -q -x"
            except ImportError:
                pass
            return "python3 -m unittest discover -s %s -t ." % d
    return None


def run_tests(root, command, timeout=600):
    """Run the project's tests locally. Returns (passed, short_output)."""
    import subprocess
    try:
        r = subprocess.run(command, shell=True, cwd=root, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "tests: timeout after %ds" % timeout
    out = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, "\n".join(out[-30:])
