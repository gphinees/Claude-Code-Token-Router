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
    has_tests = any(os.path.isdir(os.path.join(root, d)) for d in TEST_DIRS)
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
    return {"stack": stack, "frameworks": frameworks, "has_tests": has_tests, "has_ci": has_ci,
            "files": n_files, "size": size}


def one_line(info):
    parts = [", ".join(info["stack"]) or "stack non détectée"]
    if info["frameworks"]:
        parts.append("frameworks : " + ", ".join(info["frameworks"]))
    parts.append("taille %s (~%d fichiers)" % (info["size"], info["files"]))
    parts.append("tests : %s" % ("oui" if info["has_tests"] else "non détectés"))
    parts.append("CI : %s" % ("oui" if info["has_ci"] else "non"))
    return " ; ".join(parts)
