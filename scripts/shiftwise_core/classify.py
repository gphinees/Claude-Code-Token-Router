"""Deterministic task classifier: text -> tier -> (model, effort).

No LLM call: zero tokens, a few milliseconds. Rules (see docs/ARCHITECTURE.md):
  1. Task kind = matched category with the highest specificity
     (tie -> highest tier: quality first). Nothing matched -> default_tier
     (Opus 5.5 / medium, the documented starting point).
  2. Risk signals (security, payments, prod, data...) set a floor, never lower.
  3. Size / multi-step bump by one tier, capped.
  4. User failure feedback -> one tier above the previous recommendation.
  5. Project profile: critical keywords/paths floor, min_tier, max_model cap.
  6. Explicit overrides in the prompt (tr:opus, tr:effort=high, tr:t4, tr:off).
"""
import re
import unicodedata

from . import config as cfg

PATH_RE = re.compile(r"(?:[\w.-]+/)+[\w.-]+|\b[\w-]+\.(?:py|ts|tsx|js|jsx|go|rs|java|kt|rb|php|cs|cpp|c|h|sql|ya?ml|json|toml|md|sh)\b")
LIST_ITEM_RE = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+\S", re.M)
EFFORTS = ["low", "medium", "high", "xhigh", "max"]


def normalize(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower().replace("’", "'")


def _any(patterns, text):
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return m.group(0)
    return None


def _profile_floors(policy, norm):
    """Quality floors coming from the project profile."""
    profile = policy.get("_profile") or {}
    reasons = []
    floor = 0
    crit = profile.get("critical", {})
    for kw in crit.get("keywords", []):
        if kw and normalize(kw) in norm:
            floor = max(floor, int(crit.get("floor_tier", 4)))
            reasons.append("profil projet : mot-clé critique « %s »" % kw)
            break
    for path in crit.get("paths", []):
        stem = normalize(path).replace("**", "").replace("*", "").strip("/")
        if stem and stem in norm:
            floor = max(floor, int(crit.get("floor_tier", 4)))
            reasons.append("profil projet : chemin critique « %s »" % path)
            break
    for rule in profile.get("task_overrides", []):
        pat = rule.get("pattern")
        if pat and re.search(normalize(pat), norm):
            floor = max(floor, int(rule.get("min_tier", 0)))
            reasons.append("profil projet : règle « %s »" % rule.get("name", pat))
    return floor, reasons


def classify(text, policy, previous_tier=None, context="main", failed=False):
    """Return a decision dict: tier, model, effort, kind, reasons, confidence, override flags."""
    norm = normalize(text)
    reasons = []
    ov = policy.get("overrides", {})

    if ov.get("off") and re.search(ov["off"], norm):
        return {"off": True, "reasons": ["tr:off dans le prompt"]}

    # 1. kind
    best = None
    for kind in policy["kinds"]:
        hit = _any(kind["patterns"], norm)
        if not hit:
            continue
        key = (kind["specificity"], kind["tier"])
        if best is None or key > best[0]:
            best = (key, kind, hit)
    if best:
        kind_name, tier_id = best[1]["name"], best[1]["tier"]
        reasons.append("type de tâche « %s » (indice : « %s »)" % (kind_name, best[2].strip()))
        confidence = "high" if best[1]["specificity"] >= 2 else "medium"
    else:
        kind_name, tier_id = "unknown", int(policy.get("default_tier", 3))
        reasons.append("aucun signal clair : niveau par défaut (qualité d'abord)")
        confidence = "low"
    # Short message without any task signal ("merci", "continue", "ok") -> neutral:
    # keep whatever the session is doing, never recommend a switch for it.
    neutral = best is None and len(norm.strip()) < int(policy.get("neutral_max_chars", 60))

    # 2. risk floor
    risk = policy.get("risk", {})
    hits = [m.group(0) for m in (re.search(p, norm) for p in risk.get("patterns", [])) if m]
    hit = hits[0] if hits else None
    if hit:
        neutral = False
        floor = int(risk.get("floor_tier", 4)) + (1 if len(hits) >= 2 else 0)
        if tier_id >= floor:
            tier_id = min(tier_id + int(risk.get("bump_if_already_at_floor", 1)), 5) if tier_id < 6 else tier_id
        else:
            tier_id = floor
        reasons.append("signal(s) de risque « %s » : plancher qualité" % " », « ".join(h.strip() for h in hits))

    # 3. size / multi-step
    size = policy.get("size", {})
    n_paths = len(set(PATH_RE.findall(text or "")))
    n_items = len(LIST_ITEM_RE.findall(text or ""))
    if (len(text or "") > size.get("long_prompt_chars", 2000)
            or n_paths >= size.get("many_paths", 6)
            or n_items >= size.get("multi_step_items", 4)):
        cap = int(size.get("max_tier_from_size", 5))
        if tier_id < cap:
            tier_id = min(tier_id + int(size.get("bump", 1)), cap)
            reasons.append("tâche volumineuse ou multi-étapes (%d chemins, %d étapes)" % (n_paths, n_items))
        if tier_id < 3 and kind_name not in ("explore",):
            tier_id = 3

    # 3b. strategy "escalate" (default, from the benchmark): start low, climb only on verified failure
    needed_tier = tier_id
    # Vague request: lower only when a failure can be verified (otherwise there is no safety net).
    if policy.get("strategy", "escalate") == "escalate" and (confidence != "low" or policy.get("_verifiable")):
        start = int(policy.get("start_tiers", {}).get(str(tier_id), tier_id))
        if start < tier_id:
            reasons.append("stratégie escalade : départ T%d (besoin estimé T%d), montée seulement si échec vérifié" % (start, tier_id))
            tier_id = start

    # 4. failure (user words or failing tests) -> next rung of the ladder
    fail = policy.get("failure", {})
    hit = _any(fail.get("patterns", []), norm) or ("tests en échec" if failed else None)
    if hit and previous_tier is not None:
        new = next_rung(policy, int(previous_tier))
        neutral = False
        if new > tier_id:
            tier_id = new
            reasons.append("échec vérifié (« %s ») : escalade d'un cran" % hit.strip())

    # 5. project profile floors and limits
    floor, preasons = _profile_floors(policy, norm)
    if floor > tier_id:
        tier_id = floor
        reasons.extend(preasons)
    limits = policy.get("limits", {})
    if limits.get("min_tier", 0) > tier_id:
        tier_id = int(limits["min_tier"])
        reasons.append("plancher min_tier du profil")

    # 6. explicit overrides
    forced_model = forced_effort = None
    m = ov.get("tier") and re.search(ov["tier"], norm)
    if m:
        tier_id = int(m.group(1))
        reasons.append("forcé par l'utilisateur : tr:t%d" % tier_id)
    cap = cfg.max_tier_for_model(policy, limits.get("max_model", "fable"))
    if tier_id > cap:
        reasons.append("plafonné par limits.max_model=%s" % limits.get("max_model"))
        tier_id = cap

    t = cfg.tier(policy, tier_id)
    model, effort = t["model"], t["effort"]
    m = ov.get("model") and re.search(ov["model"], norm)
    if m:
        forced_model = model = m.group(1)
        reasons.append("modèle forcé : tr:%s" % model)
    m = ov.get("effort") and re.search(ov["effort"], norm)
    if m:
        forced_effort = effort = m.group(1)
        reasons.append("effort forcé : tr:effort=%s" % effort)

    return {
        "off": False,
        "tier": t["id"],
        "tier_name": t["name"],
        "model": model,
        "model_id": policy["models"].get(model, {}).get("id", model),
        "effort": effort,
        "kind": kind_name,
        "confidence": confidence,
        "neutral": neutral,
        "needed_tier": needed_tier,
        "why": t.get("why", ""),
        "reasons": reasons,
        "forced_model": forced_model,
        "forced_effort": forced_effort,
        "context": context,
    }


def next_rung(policy, tier_id):
    ladder = policy.get("escalation_ladder", [0, 1, 2, 4, 5, 6])
    return next((t for t in ladder if t > tier_id), ladder[-1])


def effort_rank(effort):
    try:
        return EFFORTS.index((effort or "").lower())
    except ValueError:
        return None


# ----------------------------------------------------------------- referenced files ("Lis X.md et exécute-le")
# Only task/instruction documents: source files named in a prompt are what to modify, and their code would
# mislead the classifier (found in a real run: "add a field to inventory.py" started on Opus).
FILE_REF_RE = re.compile(r"[\w./\\-]+\.(?:md|markdown|txt|rst|org)\b", re.I)


def referenced_text(prompt, root, max_bytes=20000, max_files=3):
    """Content of project files named in the prompt (first max_bytes each), with their names and sizes."""
    import os
    out = []
    if not root:
        return "", []
    seen = []
    for ref in FILE_REF_RE.findall(prompt or ""):
        path = ref if os.path.isabs(ref) else os.path.join(root, ref)
        path = os.path.normpath(path)
        if path in seen or not os.path.isfile(path) or not path.startswith(os.path.normpath(root)):
            continue
        seen.append(path)
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                out.append(fh.read(max_bytes))
        except OSError:
            continue
        if len(seen) >= max_files:
            break
    return "\n".join(out), [(os.path.relpath(p, root), os.path.getsize(p)) for p in seen]


def classify_task(prompt, policy, root=None, previous_tier=None, context="main", failed=False):
    """classify() + the content of files the prompt points to. The prompt alone can hide the real task
    ("Lis PROMPT-14.md et exécute-le" launching a data-model migration): take the more demanding of the two."""
    d = classify(prompt, policy, previous_tier=previous_tier, context=context, failed=failed)
    if d.get("off") or d.get("forced_model") or d.get("forced_effort") or any("tr:t" in r or "sw:t" in r for r in d.get("reasons", [])):
        return d
    extra, files = referenced_text(prompt, root)
    if not extra:
        return d
    df = classify(extra, policy, previous_tier=previous_tier, context=context, failed=failed)
    if df.get("off"):
        return d
    names = ", ".join("%s (%d Ko)" % (n, max(1, s // 1024)) for n, s in files)
    if df["tier"] > d["tier"] or d.get("neutral") or d["kind"] == "explore":
        df = dict(df, neutral=False, reasons=["tâche lue dans %s" % names] + df["reasons"])
        return df
    return dict(d, reasons=d["reasons"] + ["fichier(s) cité(s) lus : %s" % names])
