"""Policy loading: plugin defaults merged with the project profile.

Lookup order (later wins):
  1. <plugin>/config/policy.json            (defaults, grounded in the docs)
  2. ~/.claude/shiftwise.json            (user preferences, optional)
  3. <project>/.claude/shiftwise.json    (project profile, optional)
"""
import copy
import json
import os

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_POLICY = os.path.join(PLUGIN_ROOT, "config", "policy.json")
PROFILE_NAME = "shiftwise.json"


def deep_merge(base, override):
    """Recursively merge dicts; lists and scalars in override replace base."""
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def project_dir(cwd=None):
    return os.environ.get("CLAUDE_PROJECT_DIR") or cwd or os.getcwd()


def profile_path(cwd=None):
    return os.path.join(project_dir(cwd), ".claude", PROFILE_NAME)


def load_policy(cwd=None):
    policy = _read_json(DEFAULT_POLICY) or {}
    user = _read_json(os.path.join(os.path.expanduser("~"), ".claude", PROFILE_NAME))
    if user:
        policy = deep_merge(policy, user.get("policy", user))
    profile = load_profile(cwd)
    if profile:
        policy = deep_merge(policy, profile.get("policy", {}))
        policy["_profile"] = profile
    prof = os.environ.get("SHIFTWISE_PROFILE") or policy.get("profile")
    if prof == "auto":
        # economy only when failures can be verified (a test command is configured or detected): starting low
        # without a way to check the result would mean a cheap model with no safety net.
        from . import project
        root = project_dir(cwd)
        verifiable = bool((policy.get("autopilot") or {}).get("test_command")) or bool(project.detect_test_command(root))
        prof = "economy" if verifiable else "quality"
        policy["_verifiable"] = verifiable
    policy["_active_profile"] = prof
    if prof in policy.get("profiles", {}):
        policy = deep_merge(policy, policy["profiles"][prof])
    if os.environ.get("SHIFTWISE_SAVERS"):  # e.g. "terse,compact_output" (bench / quick opt-in)
        for name in os.environ["SHIFTWISE_SAVERS"].split(","):
            policy.setdefault("savers", {})[name.strip()] = True
    if os.environ.get("SHIFTWISE_STRATEGY"):
        policy["strategy"] = os.environ["SHIFTWISE_STRATEGY"]
    return policy


def load_profile(cwd=None):
    return _read_json(profile_path(cwd))


def tier(policy, tier_id):
    tiers = policy["tiers"]
    tier_id = max(0, min(int(tier_id), len(tiers) - 1))
    return tiers[tier_id]


def model_rank(policy, alias_or_id):
    """Rank of a model alias or full id (haiku=0 ... fable=3); None if unknown."""
    if not alias_or_id:
        return None
    needle = alias_or_id.lower()
    for alias, meta in policy["models"].items():
        if needle == alias or needle.startswith(meta["id"]) or alias in needle:
            return meta["rank"]
    return None


def alias_for(policy, alias_or_id):
    rank = model_rank(policy, alias_or_id)
    if rank is None:
        return None
    for alias, meta in policy["models"].items():
        if meta["rank"] == rank:
            return alias
    return None


def max_tier_for_model(policy, alias):
    """Highest tier whose model rank <= rank(alias). Used to cap (limits.max_model)."""
    cap_rank = model_rank(policy, alias)
    if cap_rank is None:
        return len(policy["tiers"]) - 1
    best = 0
    for t in policy["tiers"]:
        if model_rank(policy, t["model"]) <= cap_rank:
            best = max(best, t["id"])
    return best
