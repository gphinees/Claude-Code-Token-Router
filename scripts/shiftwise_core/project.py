"""Cheap project analysis (file markers only, < 50 ms) used when no profile exists."""
import json
import os

MARKERS = [
    ("package.json", "Node.js / JavaScript"), ("tsconfig.json", "TypeScript"),
    ("pyproject.toml", "Python"), ("requirements.txt", "Python"), ("setup.py", "Python"),
    ("go.mod", "Go"), ("Cargo.toml", "Rust"), ("pom.xml", "Java (Maven)"),
    ("build.gradle", "JVM (Gradle)"), ("build.gradle.kts", "Kotlin (Gradle)"),
    ("Gemfile", "Ruby"), ("composer.json", "PHP"), ("mix.exs", "Elixir"),
    ("pubspec.yaml", "Dart / Flutter"), ("Package.swift", "Swift"),
    ("CMakeLists.txt", "C/C++ (CMake)"), ("Dockerfile", "Docker"),
    ("docker-compose.yml", "Docker Compose"), ("terraform.tf", "Terraform"),
    (".claude-plugin/plugin.json", "Claude Code plugin"),
]
EXT_LANG = {".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".go": "Go",
            ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".rb": "Ruby", ".php": "PHP", ".cs": "C#",
            ".cpp": "C++", ".c": "C", ".swift": "Swift", ".sql": "SQL", ".sh": "Shell"}
TEST_DIRS = ("tests", "test", "__tests__", "spec")
CI_FILES = (".github/workflows", ".gitlab-ci.yml", ".circleci", "Jenkinsfile")


def detect(root):
    stack = []
    for marker, label in MARKERS:
        if os.path.exists(os.path.join(root, marker)) and label not in stack:
            stack.append(label)
    frameworks = []
    pkg = os.path.join(root, "package.json")
    if os.path.exists(pkg):
        try:
            data = json.load(open(pkg, encoding="utf-8"))
            deps = dict(data.get("dependencies", {}), **data.get("devDependencies", {}))
            for name in ("react", "next", "vue", "svelte", "express", "nestjs", "@nestjs/core", "jest", "vitest", "playwright"):
                if name in deps:
                    frameworks.append(name)
        except (OSError, ValueError):
            pass
    has_tests_flag = has_tests(root)
    has_ci = any(os.path.exists(os.path.join(root, f)) for f in CI_FILES)
    n_files = 0
    ext_count = {}
    for _dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "vendor", "dist", "build", "target", "__pycache__", ".venv", "venv")]
        n_files += len(filenames)
        for name in filenames:
            ext = os.path.splitext(name)[1].lower()
            if ext in EXT_LANG:
                ext_count[EXT_LANG[ext]] = ext_count.get(EXT_LANG[ext], 0) + 1
        if n_files > 5000:
            break
    if not stack and ext_count:
        stack = [lang for lang, _n in sorted(ext_count.items(), key=lambda kv: -kv[1])[:3]]
    size = "petit" if n_files < 200 else "moyen" if n_files < 3000 else "grand"
    if n_files > 5000:
        n_files = 5000
    if any(f == "__manifest__.py" for _d, _s, fs in os.walk(root) for f in fs):
        frameworks.append("odoo")
    return {"stack": stack, "frameworks": frameworks, "has_tests": has_tests_flag, "has_ci": has_ci,
            "test_command": detect_test_command(root),
            "files": n_files, "size": size}


def one_line(info):
    parts = [", ".join(info["stack"]) or "stack non détectée"]
    if info["frameworks"]:
        parts.append("frameworks : " + ", ".join(info["frameworks"]))
    parts.append("taille %s (~%d fichiers)" % (info["size"], info["files"]))
    parts.append("tests : %s" % ("oui" if info["has_tests"] else "non détectés"))
    parts.append("CI : %s" % ("oui" if info["has_ci"] else "non"))
    return " ; ".join(parts)


# ----------------------------------------------------------------- tests: presence and runnable command
TEST_FILE_RE = __import__("re").compile(r"(^test_.*\.py$|_test\.py$|_test\.go$|\.(spec|test)\.[jt]sx?$)")


def has_tests(root, max_depth=4):
    """Tests anywhere in the first levels (e.g. Odoo addons/*/tests), not only at the root."""
    base = root.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "vendor", "venv", ".venv", "dist", "build")]
        if dirpath.count(os.sep) - base >= max_depth:
            dirnames[:] = []
        if os.path.basename(dirpath) in ("tests", "test", "__tests__", "spec") and filenames:
            return True
        if any(TEST_FILE_RE.search(f) for f in filenames):
            return True
    return False


def detect_test_command(root):
    """Best-effort command that runs the project's tests, or None (then no automatic escalation is possible)."""
    import importlib.util
    import json as _json
    import re as _re
    import shutil
    j = lambda *p: os.path.join(root, *p)
    if os.path.exists(j("package.json")):
        try:
            if (_json.load(open(j("package.json"), encoding="utf-8")).get("scripts") or {}).get("test"):
                return "npm test --silent"
        except (OSError, ValueError):
            pass
    for mk in ("Makefile", "makefile"):
        if os.path.exists(j(mk)) and _re.search(r"^test\s*:", open(j(mk), encoding="utf-8", errors="ignore").read(), _re.M):
            return "make test"
    for d in (".", "scripts", "bin"):
        if os.path.isdir(j(d)):
            for f in sorted(os.listdir(j(d))):
                if _re.match(r"^(run[_-]?)?tests?([_-].*)?\.sh$", f):
                    return "bash %s" % os.path.normpath(os.path.join(d, f))
    if os.path.exists(j("go.mod")) and shutil.which("go"):
        return "go test ./..."
    if os.path.exists(j("Cargo.toml")) and shutil.which("cargo"):
        return "cargo test -q"
    if os.path.exists(j("manage.py")):
        return "python3 manage.py test"
    pytest_cfg = any(os.path.exists(j(f)) for f in ("pytest.ini", "conftest.py")) or (
        os.path.exists(j("pyproject.toml")) and "[tool.pytest" in open(j("pyproject.toml"), encoding="utf-8", errors="ignore").read())
    for d in ("tests", "test"):
        if os.path.isdir(j(d)) and any(f.endswith(".py") for f in os.listdir(j(d))):
            if pytest_cfg or importlib.util.find_spec("pytest"):
                return "python3 -m pytest -q -x"
            return "python3 -m unittest discover -s %s -t ." % d
    if pytest_cfg and importlib.util.find_spec("pytest"):
        return "python3 -m pytest -q -x"
    return None  # e.g. Odoo (needs a database: set autopilot.test_command in .claude/shiftwise.json)
