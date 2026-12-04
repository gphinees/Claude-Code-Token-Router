"""Unit + integration tests (stdlib unittest). Run: python3 -m unittest discover -s tests -v"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

os.environ["SHIFTWISE_STRATEGY"] = "quality"  # ladder tests; escalate strategy tested separately
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from shiftwise_core import autopilot as ap  # noqa: E402
from shiftwise_core import classify as clf  # noqa: E402
from shiftwise_core import config as cfg  # noqa: E402

HOOK = os.path.join(ROOT, "scripts", "hook.py")


def run_hook(payload, project, **extra_env):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=project, **extra_env)
    env.pop("SHIFTWISE_DRIVER", None) if "SHIFTWISE_DRIVER" not in extra_env else None
    env.pop("CLAUDE_CODE_EFFORT_LEVEL", None)
    env.pop("ANTHROPIC_MODEL", None)
    out = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True,
                         text=True, env=env, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout) if out.stdout.strip() else None


def write_transcript(path, model="claude-sonnet-5-5", effort="high"):
    entries = [
        {"type": "user", "message": {"role": "user", "content": "Ajoute l'export CSV des factures dans l'admin"}},
        {"type": "assistant", "effort": effort, "message": {"model": model, "role": "assistant", "usage": {"input_tokens": 10, "cache_read_input_tokens": 20000}, "content": [
            {"type": "text", "text": "J'ai décidé d'utiliser le module csv de la bibliothèque standard plutôt que pandas, pour éviter une dépendance."},
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "/p/src/admin/export.py", "old_string": "a", "new_string": "b"}},
            {"type": "tool_use", "name": "Bash", "input": {"command": "pytest tests/test_export.py"}},
            {"type": "tool_use", "name": "TodoWrite", "input": {"todos": [
                {"content": "Écrire l'export", "status": "completed"},
                {"content": "Gérer les montants négatifs", "status": "in_progress"},
                {"content": "Documenter", "status": "pending"}]}},
        ]}},
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}},
        {"type": "user", "message": {"role": "user", "content": "Maintenant sécurise l'endpoint d'export (auth)"}},
    ]
    with open(path, "w") as fh:
        for e in entries:
            fh.write(json.dumps(e) + "\n")


class ClassifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = cfg.load_policy("/nonexistent-project")

    def tier(self, text, prev=None):
        return clf.classify(text, self.policy, previous_tier=prev)

    def test_ladder(self):
        cases = {
            "Corrige la faute de frappe dans le README": (0, "haiku", "low"),
            "Où est définie la fonction parse_config ?": (1, "haiku", "medium"),
            "Ajoute des tests unitaires pour utils/date.py": (2, "sonnet", "high"),
            "Implémente la pagination sur l'endpoint /users": (3, "opus", "medium"),
            "Il y a une race condition intermittente dans le worker": (4, "opus", "high"),
            "Fais une code review de ma PR": (4, "opus", "high"),
        }
        for text, (t, m, e) in cases.items():
            d = self.tier(text)
            self.assertEqual((d["tier"], d["model"], d["effort"]), (t, m, e), text)

    def test_frontier(self):
        d = self.tier("Construis de bout en bout une plateforme, en autonomie pendant plusieurs heures")
        self.assertEqual(d["model"], "fable")

    def test_risk_is_a_floor_and_stacks(self):
        self.assertEqual(self.tier("Ajoute un test pour le login")["tier"], 4)
        self.assertEqual(self.tier("Corrige la faille XSS du login en production")["tier"], 5)

    def test_unknown_defaults_to_standard(self):
        d = self.tier("Peux-tu t'occuper du ticket 4521 concernant l'affichage des rapports mensuels")
        self.assertEqual(d["tier"], 3)
        self.assertFalse(d["neutral"])

    def test_neutral_short_message(self):
        self.assertTrue(self.tier("merci, continue")["neutral"])

    def test_failure_escalates(self):
        self.assertEqual(self.tier("ça ne marche toujours pas, même erreur sur la page", prev=3)["tier"], 4)

    def test_overrides(self):
        d = self.tier("renomme la variable foo en bar tr:opus tr:effort=high")
        self.assertEqual((d["model"], d["effort"]), ("opus", "high"))
        self.assertTrue(self.tier("fais ça tr:off")["off"])
        self.assertEqual(self.tier("Corrige la faute de frappe tr:t5")["tier"], 5)

    def test_max_model_cap(self):
        policy = cfg.deep_merge(self.policy, {"limits": {"max_model": "opus"}})
        d = clf.classify("recherche approfondie sur l'état de l'art", policy)
        self.assertEqual((d["model"], d["tier"]), ("opus", 5))

    def test_profile_critical_path(self):
        policy = dict(self.policy, _profile={"critical": {"paths": ["src/billing/"], "floor_tier": 4}})
        self.assertEqual(clf.classify("renomme la variable x dans src/billing/core.py", policy)["tier"], 4)

    def test_model_rank(self):
        self.assertEqual(cfg.model_rank(self.policy, "claude-opus-5-5"), 2)
        self.assertEqual(cfg.model_rank(self.policy, "sonnet[1m]"), 1)
        self.assertIsNone(cfg.model_rank(self.policy, "default"))


class AutopilotPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = cfg.load_policy("/nonexistent-project")

    def dec(self, text):
        return clf.classify(text, self.policy)

    def test_upgrade_is_immediate(self):
        p = ap.plan(self.policy, {"model": "sonnet", "effort": "high"}, self.dec("Conçois l'architecture du module"), [], 50000)
        self.assertEqual((p["switch"], p["model"], p["effort"], p["direction"]), (True, "opus", "high", "up"))
        self.assertTrue(p["model_change"])
        self.assertTrue(ap.wants_authored_handoff(self.policy, p, 5))
        self.assertFalse(ap.wants_authored_handoff(self.policy, p, 1))

    def test_effort_only_upgrade(self):
        p = ap.plan(self.policy, {"model": "opus", "effort": "medium"}, self.dec("race condition intermittente"), [], 0)
        self.assertEqual((p["switch"], p["model"], p["effort"], p["model_change"]), (True, "opus", "high", False))

    def test_downgrade_needs_streak_and_small_context(self):
        light = self.dec("Où est définie la fonction parse_config ?")
        cur = {"model": "opus", "effort": "high"}
        hist = [{"model": light["model"], "effort": light["effort"]}]
        self.assertFalse(ap.plan(self.policy, cur, light, hist, 1000)["switch"])
        hist2 = hist * 2
        p = ap.plan(self.policy, cur, light, hist2, 1000)
        self.assertEqual((p["switch"], p["model"], p["direction"]), (True, "haiku", "down"))
        self.assertFalse(ap.plan(self.policy, cur, light, hist2, 200000)["switch"])

    def test_neutral_keeps(self):
        p = ap.plan(self.policy, {"model": "opus", "effort": "high"}, self.dec("ok merci"), [], 0)
        self.assertFalse(p["switch"])


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = self.tmp.name
        self.transcript = os.path.join(self.project, "t.jsonl")
        write_transcript(self.transcript)
        self.base = {"session_id": "s1", "cwd": self.project, "transcript_path": self.transcript}

    def tearDown(self):
        self.tmp.cleanup()

    def test_session_start_context(self):
        out = run_hook(dict(self.base, hook_event_name="SessionStart", source="startup"), self.project)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("shiftwise:scout", ctx)
        self.assertIn("setup-profile", ctx)

    def set_profile(self, policy):
        os.makedirs(os.path.join(self.project, ".claude"), exist_ok=True)
        with open(os.path.join(self.project, ".claude", "shiftwise.json"), "w") as fh:
            json.dump({"policy": policy}, fh)

    def test_upgrade_delegates_autonomously_by_default(self):
        out = run_hook(dict(self.base, hook_event_name="UserPromptSubmit",
                            prompt="Implémente la pagination de l'endpoint /users"), self.project)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Mode autonome", ctx)
        self.assertIn("tr:t3", ctx)
        self.assertNotIn("/model", ctx)
        # delegation instruction is repeated for every prompt that needs it
        out2 = run_hook(dict(self.base, hook_event_name="UserPromptSubmit",
                             prompt="Implémente aussi le tri de l'endpoint /users"), self.project)
        self.assertIn("Mode autonome", out2["hookSpecificOutput"]["additionalContext"])

    def test_driver_mode_is_silent(self):
        out = run_hook(dict(self.base, hook_event_name="UserPromptSubmit",
                            prompt="Conçois l'architecture du module de facturation"), self.project, SHIFTWISE_DRIVER="1")
        self.assertIsNone(out)

    def test_delegated_brief_tag_routes_subagent(self):
        ti = {"description": "Pagination", "prompt": "Ajoute la pagination à /users. tr:t3", "subagent_type": "general-purpose"}
        new = run_hook(dict(self.base, hook_event_name="PreToolUse", tool_name="Agent", tool_input=ti), self.project)["hookSpecificOutput"]["updatedInput"]
        self.assertEqual((new["model"], new["effort"]), ("opus", "medium"))

    def test_upgrade_recommendation_pause(self):
        self.set_profile({"main_session": {"on_upgrade": "pause"}})
        out = run_hook(dict(self.base, hook_event_name="UserPromptSubmit",
                            prompt="Conçois l'architecture du module de facturation"), self.project)
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("/model opus", ctx)
        self.assertIn("shiftwise:handoff", ctx)
        # not repeated on the next similar prompt
        out2 = run_hook(dict(self.base, hook_event_name="UserPromptSubmit",
                             prompt="Conçois l'architecture du module de facturation, version 2"), self.project)
        self.assertIsNone(out2)

    def test_no_output_when_model_fits(self):
        out = run_hook(dict(self.base, hook_event_name="UserPromptSubmit",
                            prompt="Ajoute des tests unitaires pour utils/date.py"), self.project)
        self.assertIsNone(out)

    def test_neutral_prompt_silent(self):
        self.assertIsNone(run_hook(dict(self.base, hook_event_name="UserPromptSubmit", prompt="ok merci"), self.project))

    def test_effort_only_suggestion(self):
        self.set_profile({"main_session": {"on_upgrade": "advise"}})
        write_transcript(self.transcript, model="claude-opus-5-5", effort="medium")
        out = run_hook(dict(self.base, hook_event_name="UserPromptSubmit",
                            prompt="Il y a une race condition intermittente dans le worker"), self.project)
        self.assertIn("/effort high", out["hookSpecificOutput"]["additionalContext"])

    def test_subagent_routing_and_handoff(self):
        ti = {"description": "Find config loader", "prompt": "Find where the config loader is defined and list its callers.",
              "subagent_type": "Explore"}
        out = run_hook(dict(self.base, hook_event_name="PreToolUse", tool_name="Agent", tool_input=ti,
                            effort={"level": "high"}), self.project)
        hso = out["hookSpecificOutput"]
        self.assertEqual(hso["permissionDecision"], "allow")
        new = hso["updatedInput"]
        self.assertEqual((new["model"], new["effort"]), ("haiku", "medium"))
        self.assertEqual(new["subagent_type"], "Explore")
        self.assertIn("Contexte de passation", new["prompt"])
        hdir = os.path.join(self.project, ".shiftwise", "handoffs")
        self.assertTrue(any("subagent-Explore" in f for f in os.listdir(hdir)))

    def test_plugin_agent_bounds(self):
        ti = {"description": "Search", "prompt": "Find where the security checks live", "subagent_type": "shiftwise:scout"}
        new = run_hook(dict(self.base, hook_event_name="PreToolUse", tool_name="Agent", tool_input=ti), self.project)["hookSpecificOutput"]["updatedInput"]
        self.assertEqual(new["model"], "sonnet")  # tier 1 + max_escalation 1 despite the risk floor 4

    def test_explicit_model_respected_unless_risky(self):
        ti = {"description": "Summarize", "prompt": "Summarize the README", "subagent_type": "general-purpose", "model": "sonnet"}
        new = run_hook(dict(self.base, hook_event_name="PreToolUse", tool_name="Agent", tool_input=ti), self.project)["hookSpecificOutput"]["updatedInput"]
        self.assertEqual(new["model"], "sonnet")
        ti = {"description": "Fix auth", "prompt": "Fix the JWT validation bug", "subagent_type": "general-purpose", "model": "haiku"}
        new = run_hook(dict(self.base, hook_event_name="PreToolUse", tool_name="Agent", tool_input=ti), self.project)["hookSpecificOutput"]["updatedInput"]
        self.assertEqual(new["model"], "opus")

    def test_fork_skipped(self):
        ti = {"description": "x", "prompt": "y", "subagent_type": "fork"}
        self.assertIsNone(run_hook(dict(self.base, hook_event_name="PreToolUse", tool_name="Agent", tool_input=ti), self.project))

    def test_handoff_before_model_switch_and_pointer_after(self):
        payload = dict(self.base, hook_event_name="PreModelSwitch", from_model="claude-sonnet-5-5",
                       to_model="claude-opus-5-5", requested_model="opus", source="command",
                       context_tokens=20010, estimated_cache_write_usd=0.1)
        self.assertIsNone(run_hook(payload, self.project))
        hdir = os.path.join(self.project, ".shiftwise", "handoffs")
        docs = [f for f in os.listdir(hdir) if f.endswith("-switch.md")]
        self.assertEqual(len(docs), 1)
        with open(os.path.join(hdir, docs[0]), encoding="utf-8") as fh:
            doc = fh.read()
        for needle in ("Ajoute l'export CSV", "module csv", "src/admin/export.py", "Gérer les montants négatifs",
                       "pytest tests/test_export.py", "claude-opus-5-5"):
            self.assertIn(needle, doc)
        out = run_hook(dict(payload, hook_event_name="PostModelSwitch"), self.project)
        self.assertIn(docs[0], out["hookSpecificOutput"]["additionalContext"])

    def test_require_authored_asks(self):
        os.makedirs(os.path.join(self.project, ".claude"), exist_ok=True)
        with open(os.path.join(self.project, ".claude", "shiftwise.json"), "w") as fh:
            json.dump({"policy": {"handoff": {"require_authored": True}}}, fh)
        out = run_hook(dict(self.base, hook_event_name="PreModelSwitch", from_model="claude-sonnet-5-5",
                            to_model="claude-opus-5-5", source="command"), self.project)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_fail_open_on_garbage(self):
        out = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertEqual(out.stdout, "")


if __name__ == "__main__":
    unittest.main()


class SaversAndEscalationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["CLAUDE_PROJECT_DIR"] = self.tmp.name

    def tearDown(self):
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        self.tmp.cleanup()

    def test_escalate_starts_low_and_climbs(self):
        p = cfg.deep_merge(cfg.load_policy("/x"), {})
        p["strategy"] = "escalate"
        d = clf.classify("Il y a une race condition intermittente dans le worker", p)
        self.assertEqual((d["tier"], d["needed_tier"], d["model"]), (2, 4, "sonnet"))
        d2 = clf.classify("corrige la suite", p, previous_tier=d["tier"], failed=True)
        self.assertEqual((d2["tier"], d2["model"], d2["effort"]), (4, "opus", "high"))
        self.assertEqual(clf.next_rung(p, 1), 2)

    def test_test_result_and_compaction(self):
        from shiftwise_core import savers, state as st
        data = {"session_id": "s", "cwd": self.tmp.name, "hook_event_name": "PostToolUse",
                "tool_input": {"command": "python3 -m pytest -q"}, "tool_response": {"stdout": "1 failed, 3 passed"}}
        self.assertTrue(savers.record_test_result(data, self.tmp.name))
        self.assertTrue(st.load("s", self.tmp.name)["last_test"]["failed"])
        self.assertIsNone(savers.record_test_result(dict(data, tool_input={"command": "ls"}), self.tmp.name))
        self.assertIn("pipefail", savers.compact_command("pytest -q", "/c.py"))
        self.assertIsNone(savers.compact_command("pytest -q | tail", "/c.py"))

    def test_map_and_memory(self):
        from shiftwise_core import savers
        with open(os.path.join(self.tmp.name, "a.py"), "w") as fh:
            fh.write("def f(x):\n    return x\n\nclass K:\n    def m(self):\n        pass\n")
        path, n = savers.build_map(self.tmp.name)
        txt = open(path, encoding="utf-8").read()
        self.assertIn("f(x):1", txt)
        self.assertIn("class K:4 [m]", txt)
        self.assertFalse(savers.map_is_stale(self.tmp.name))
        t = os.path.join(self.tmp.name, "t.jsonl")
        write_transcript(t)
        _p, added = savers.update_memory(t, self.tmp.name)
        self.assertEqual(added, 1)
        self.assertEqual(savers.update_memory(t, self.tmp.name)[1], 0)
        self.assertIn("module csv", savers.memory_tail(self.tmp.name))


class LearningTests(unittest.TestCase):
    def test_learned_start(self):
        with tempfile.TemporaryDirectory() as d:
            p = cfg.load_policy("/x")
            self.assertEqual(ap.learned_start(p, "bugfix", 1, d), (1, None))
            for _ in range(2):
                ap.record_outcome("bugfix", 1, 2, True, d)
            self.assertEqual(ap.learned_start(p, "bugfix", 1, d)[0], 2)
            for _ in range(6):
                ap.record_outcome("design", 4, 4, True, d)
            self.assertEqual(ap.learned_start(p, "design", 4, d)[0], 2)


class RealProjectFeedbackTests(unittest.TestCase):
    """Regressions from the first real-project report (Odoo CRM, lot 14)."""

    def test_referenced_file_drives_classification(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "LOT-14.md"), "w") as fh:
                fh.write("Refonte du modèle de données, migration des données en production, droits d'accès.")
            p = cfg.load_policy(d)
            p["strategy"] = "escalate"
            dd = clf.classify_task("Lis LOT-14.md et exécute-le", p, d)
            self.assertGreaterEqual(dd["tier"], 4)
            self.assertTrue(any("LOT-14.md" in r for r in dd["reasons"]))

    def test_vague_prompt_not_lowered(self):
        p = cfg.load_policy("/x")
        p["strategy"] = "escalate"
        self.assertEqual(clf.classify("Peux-tu t'occuper du ticket 4521 concernant les rapports mensuels", p)["tier"], 3)

    def test_test_detection_and_auto_profile(self):
        from shiftwise_core import project
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "addons", "crm", "tests"))
            open(os.path.join(d, "addons", "crm", "__manifest__.py"), "w").close()
            open(os.path.join(d, "addons", "crm", "tests", "test_a.py"), "w").close()
            self.assertTrue(project.has_tests(d))
            self.assertIsNone(project.detect_test_command(d))
            os.environ.pop("SHIFTWISE_PROFILE", None)
            self.assertEqual(cfg.load_policy(d)["_active_profile"], "quality")
            with open(os.path.join(d, "Makefile"), "w") as fh:
                fh.write("test:\n\tpython -m pytest\n")
            self.assertEqual(project.detect_test_command(d), "make test")
            self.assertEqual(cfg.load_policy(d)["_active_profile"], "economy")

    def test_progress_parsing(self):
        from shiftwise_core import savers
        self.assertEqual(savers.test_progress("SHIFTWISE_PROGRESS 7/9"), (7, 9))
        self.assertEqual(savers.test_progress("2 failed, 18 passed"), (18, 20))
        self.assertIsNone(savers.test_progress("boom"))

    def test_profile_template_exists(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, "templates", "shiftwise.json")))
