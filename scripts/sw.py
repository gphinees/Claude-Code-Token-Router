#!/usr/bin/env python3
"""sw: Claude Code on autopilot (main-session model + effort switched automatically).

Runs `claude` in stream-json mode and, before each of your requests:
  1. classifies it (same policy as the hooks),
  2. if needed, asks the outgoing model for a written handoff (large contexts),
  3. switches model (control request `set_model`) and effort
     (`apply_flag_settings` -> effortLevel); the plugin's PreModelSwitch hook
     writes the automatic handoff document before the switch takes effect,
  4. sends the request. Tool permissions are asked here, in the terminal.

Usage: sw [--model M] [--effort E] [--yes-edits | --allow-all] [-p PROMPT | --prompt-file F] [--json] [-- extra claude args]
In-session commands: /status, /cost, /pin <model> [effort], /auto, /quit (other /commands go to Claude).
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import uuid

try:
    import readline  # noqa: F401  (history and line editing for input())
except ImportError:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shiftwise_core import autopilot as ap  # noqa: E402
from shiftwise_core import classify as clf  # noqa: E402
from shiftwise_core import config as cfg  # noqa: E402
from shiftwise_core import savers  # noqa: E402
from shiftwise_core import state as st  # noqa: E402

DIM, BOLD, CYAN, YEL, RED, RST = ("\033[2m", "\033[1m", "\033[36m", "\033[33m", "\033[31m", "\033[0m") if sys.stdout.isatty() else ("",) * 6
READ_ONLY_TOOLS = {"Read", "Grep", "Glob", "LS", "TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet",
                   "Agent", "Task", "Skill", "ToolSearch", "WebSearch"}
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


JSON_MODE = False


def say(msg, color=DIM):
    out = sys.stderr if JSON_MODE else sys.stdout  # --json: stdout carries only the final JSON report
    out.write("%s%s%s\n" % (color, msg, RST))
    out.flush()


def find_claude():
    """claude may not be on PATH (WSL `bash -c`, cron, CI): try the usual install locations too."""
    cand = [os.environ.get("SW_CLAUDE_BIN"), shutil.which("claude")]
    home = os.path.expanduser("~")
    cand += [os.path.join(home, ".local", "bin", "claude"), os.path.join(home, ".claude", "local", "claude"),
             os.path.join(home, ".npm-global", "bin", "claude"), "/usr/local/bin/claude", "/opt/homebrew/bin/claude"]
    for c in cand:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    try:
        out = subprocess.run(["bash", "-lc", "command -v claude"], capture_output=True, text=True, timeout=10).stdout.strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


class Driver:
    def __init__(self, args, extra):
        self.args, self.extra = args, extra
        self.policy = cfg.load_policy(os.getcwd())
        self.proc = None
        self.model = None
        self.effort = None
        self.pinned = False
        self.history = []
        self.last_tier = None
        self.context_tokens = 0
        self.always_allow = set(READ_ONLY_TOOLS)
        if args.yes_edits:
            self.always_allow |= EDIT_TOOLS
        self.allow_all = args.allow_all
        self.session_id = None
        self.prompts_sent = 0
        self._streamed = False
        self.limited = False
        self.queue = None
        if args.prompt or args.prompt_file:
            self.queue = list(args.prompt or [])
            if args.prompt_file:
                with open(args.prompt_file, encoding="utf-8") as fh:
                    self.queue.append(fh.read().strip())
        self.protocol_ok = True
        self.switches = []
        self.last_result = {}

    # ------------------------------------------------------------------ process
    def start(self, model, effort):
        claude = find_claude()
        if not claude:
            sys.exit("claude introuvable dans le PATH")
        cmd = [claude, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
               "--permission-prompt-tool", "stdio", "--include-partial-messages",
               "--model", model, "--effort", effort] + self.extra
        env = dict(os.environ, SHIFTWISE_DRIVER="1")
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, env=env)
        self.model, self.effort = model, effort

    def send(self, obj):
        self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def control(self, request):
        rid = "tr-" + uuid.uuid4().hex[:8]
        self.send({"type": "control_request", "request_id": rid, "request": request})
        return self.pump(until_control=rid)

    # ------------------------------------------------------------------ event loop
    def pump(self, until_control=None):
        """Read events until a turn result (or the given control response). Returns the payload."""
        for line in self.proc.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            kind = ev.get("type")
            if kind == "control_response":
                resp = ev.get("response", {})
                if until_control and resp.get("request_id") == until_control:
                    if resp.get("subtype") == "error":
                        say("  ! contrôle refusé : %s" % resp.get("error"), RED)
                    return resp
            elif kind == "control_request":
                self.on_control_request(ev)
            elif kind == "system" and ev.get("subtype") == "init":
                self.session_id = ev.get("session_id")
            elif kind == "stream_event" and ev.get("parent_tool_use_id") is None:
                delta = (ev.get("event") or {}).get("delta") or {}
                if delta.get("type") == "text_delta":
                    if not self._streamed:
                        sys.stdout.write("\n")
                    self._streamed = True
                    sys.stdout.write(delta.get("text", ""))
                    sys.stdout.flush()
            elif kind == "assistant":
                self.on_assistant(ev)
            elif kind == "result":
                self.last_result = ev
                if ev.get("is_error") and "limit" in str(ev.get("result", "")).lower():
                    self.limited = True
                    say("  ! limite d'usage du compte atteinte : pas de vérification ni de montée automatique.", RED)
                cost = ev.get("total_cost_usd")
                say("  ─ fin du tour · %s / %s · coût cumulé %s" % (self.model, self.effort,
                                                                     "%.4f $" % cost if cost is not None else "?"))
                if not until_control:
                    return ev
        say("Claude Code s'est arrêté.", RED)
        sys.exit(self.proc.wait())

    def on_assistant(self, ev):
        msg = ev.get("message") or {}
        sub = ev.get("parent_tool_use_id") is not None
        if not sub:
            usage = msg.get("usage") or {}
            ctx = sum(int(usage.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            self.context_tokens = ctx or self.context_tokens
        for block in msg.get("content") or []:
            if block.get("type") == "text" and block.get("text", "").strip():
                if sub:
                    continue
                if self._streamed:  # already shown token by token
                    sys.stdout.write("\n")
                    self._streamed = False
                    continue
                sys.stdout.write("\n" + block["text"].strip() + "\n")
            elif block.get("type") == "tool_use":
                inp = block.get("input") or {}
                detail = inp.get("file_path") or inp.get("command") or inp.get("pattern") or inp.get("description") or ""
                if block.get("name") in ("Agent", "Task"):
                    detail = "%s — %s" % (inp.get("subagent_type", "?"), inp.get("description", ""))
                say("%s  • %s %s" % ("    " if sub else "", block.get("name"), str(detail).splitlines()[0][:110] if detail else ""))
        sys.stdout.flush()

    def on_control_request(self, ev):
        req, rid = ev.get("request") or {}, ev.get("request_id")
        if req.get("subtype") != "can_use_tool":
            self.send({"type": "control_response", "response": {"subtype": "error", "request_id": rid,
                                                                 "error": "unsupported by sw"}})
            return
        tool, inp = req.get("tool_name"), req.get("input") or {}
        target = os.path.abspath(inp.get("file_path") or "")
        if self.allow_all or tool in self.always_allow:
            ok = True
        elif not sys.stdin.isatty():
            ok = False  # nobody to ask (scripted run): refuse rather than guess
        elif tool in EDIT_TOOLS and target.startswith(os.path.join(os.getcwd(), ".shiftwise") + os.sep):
            ok = True  # handoff documents written by the plugin's own skill
        else:
            detail = inp.get("command") or inp.get("file_path") or json.dumps(inp, ensure_ascii=False)[:200]
            ans = self.ask("%s? Autoriser %s : %s  [o]ui / [n]on / [t]oujours pour %s > %s" % (YEL, tool, detail, tool, RST))
            ok = ans in ("o", "oui", "y", "yes", "t", "toujours", "a")
            if ans in ("t", "toujours", "a"):
                self.always_allow.add(tool)
        resp = {"behavior": "allow", "updatedInput": inp} if ok else {"behavior": "deny", "message": "Refusé par l'utilisateur."}
        self.send({"type": "control_response", "response": {"subtype": "success", "request_id": rid, "response": resp}})

    @staticmethod
    def ask(prompt):
        try:
            return input(prompt).strip().lower()
        except EOFError:
            return "n"

    # ------------------------------------------------------------------ routing
    def label(self, alias, effort):
        return "%s / %s" % (self.policy["models"].get(alias, {}).get("label", alias), effort)

    def route(self, prompt):
        d = clf.classify_task(prompt, self.policy, os.getcwd(), previous_tier=self.last_tier)
        d = self.apply_learning(d)
        if not d.get("neutral") and not d.get("off"):
            self.last_kind = d.get("kind")
        if self.pinned or d.get("off"):
            return
        p = ap.plan(self.policy, {"model": self.model, "effort": self.effort}, d, self.history, self.context_tokens)
        if not d.get("neutral"):
            self.history.append({"model": d["model"], "effort": d["effort"], "tier": d["tier"]})
            del self.history[:-10]
            self.last_tier = d["tier"]
        st.log_event("autopilot", {"tier": d.get("tier"), "model": p["model"], "effort": p["effort"],
                                   "switch": p["switch"], "reason": p["reason"]}, os.getcwd())
        if not p["switch"]:
            return
        say("  ⇄ shiftwise : %s → %s  (T%s « %s » ; %s)" % (self.label(self.model, self.effort),
                                                             self.label(p["model"], p["effort"]),
                                                             d.get("tier"), d.get("tier_name"), p["reason"]), CYAN)
        if ap.wants_authored_handoff(self.policy, p, self.prompts_sent):
            say("  ✎ passation rédigée par %s avant le changement…" % self.model, CYAN)
            self.send_user("[shiftwise autopilot] Le modèle de la session va passer à %s. Rédige maintenant la "
                           "passation avec le skill shiftwise:handoff, sans rien faire d'autre. Le changement de modèle est "
                           "automatique : ne donne aucune commande /model ou /effort à l'utilisateur. Arrête-toi ensuite."
                           % self.label(p["model"], p["effort"]))
            self.pump()
        self.switches.append({"prompt": self.prompts_sent + 1, "from": [self.model, self.effort],
                              "to": [p["model"], p["effort"]], "direction": p["direction"]})
        if not self.protocol_ok:
            return
        if p["model"] != self.model:
            r = self.control({"subtype": "set_model", "model": p["model"]})
            if r.get("subtype") == "success":
                self.model = p["model"]
            else:
                self.protocol_ok = False
                say("  ! Cette version de Claude Code refuse le changement de modèle en cours de session : "
                    "routage de la session désactivé (les sous-agents restent routés par le plugin).", RED)
                return
        if p["effort"] != self.effort:
            r = self.control({"subtype": "apply_flag_settings", "settings": {"effortLevel": p["effort"]}})
            if r.get("subtype") == "success":
                self.effort = p["effort"]

    def apply_learning(self, d):
        if d.get("off") or d.get("neutral") or d.get("forced_model") or not self.policy.get("autopilot", {}).get("learn", True):
            return d
        if any("tr:t" in r or "échec" in r for r in d.get("reasons", [])):
            return d
        tier, why = ap.learned_start(self.policy, d.get("kind"), d["tier"], os.getcwd())
        if why:
            t = cfg.tier(self.policy, tier)
            d = dict(d, tier=tier, tier_name=t["name"], model=t["model"], effort=t["effort"], reasons=d["reasons"] + [why])
        self.request_start = tier
        return d

    def last_ok(self):
        if not self.session_id:
            return True
        return not (st.load(self.session_id, os.getcwd()).get("last_test") or {}).get("failed")

    def close_request(self, ok):
        if getattr(self, "request_start", None) is None or getattr(self, "last_kind", "") in ("explore",):
            return
        ap.record_outcome(self.last_kind, self.request_start, self.last_tier if self.last_tier is not None else self.request_start, ok, os.getcwd())
        self.request_start = None

    def verify(self):
        """Run the project's tests locally after a code-change turn (0 model tokens). Returns failure output or None."""
        ap_cfg = self.policy.get("autopilot", {})
        if (not ap_cfg.get("verify", True) or getattr(self, "last_kind", "") in ("explore",) or not self.session_id
                or self.limited):
            return None
        cmd = ap_cfg.get("test_command") or savers.detect_test_command(os.getcwd())
        if not cmd:
            return None
        ok, out = savers.run_tests(os.getcwd(), cmd)
        s = st.load(self.session_id, os.getcwd())
        s["last_test"] = {"failed": not ok, "ts": __import__("time").time(), "cmd": cmd, "by": "sw"}
        st.save(s, os.getcwd())
        short = cmd if len(cmd) <= 40 else cmd[:37] + "…"
        self.last_verification = {"command": cmd, "passed": ok}
        say("  ✓ tests locaux OK (%s)" % short if ok else "  ✗ tests locaux en échec (%s)" % short, CYAN if ok else YEL)
        return None if ok else out

    def auto_escalate(self):
        """Verified failure (tests still failing at the end of the turn) -> next rung, retry automatically."""
        limit = int(self.policy.get("autopilot", {}).get("max_auto_escalations", 2))
        failure = self.verify()
        prev = savers.test_progress(failure) if failure else None
        finish_used = False
        for _ in range(limit + 1):
            if not self.session_id or self.pinned or getattr(self, "last_kind", "") in ("explore",):
                return  # read-only questions: a failing test is the answer, not a reason to escalate
            s = st.load(self.session_id, os.getcwd())
            lt = s.get("last_test") or {}
            if not lt.get("failed") or lt.get("ts", 0) <= getattr(self, "_turn_start", 0):
                return
            # Nearly done (>= 80 % of checks pass, or progress since the previous run): one "finish" turn on the
            # same model before escalating, which would reload the whole context on a more expensive one.
            prog = savers.test_progress(failure) if failure else None
            nearly = prog and prog[1] and prog[0] / prog[1] >= float(self.policy.get("autopilot", {}).get("finish_ratio", 0.8))
            improving = prog and prev and prog[0] > prev[0]
            if not finish_used and (nearly or improving):
                finish_used = True
                say("  ↻ shiftwise : %d/%d vérifications OK → on termine avec le même modèle avant de monter" % prog, CYAN)
                self._turn_start = __import__("time").time()
                self.send_user("[shiftwise] Presque terminé (%d/%d vérifications passent). Termine le travail restant avec "
                               "le même soin, puis relance les tests.\nSortie des tests :\n```\n%s\n```" % (prog[0], prog[1], failure))
                self.pump()
                prev, failure = prog, self.verify()
                continue
            prev = prog or prev
            new = clf.next_rung(self.policy, self.last_tier if self.last_tier is not None else 1)
            t = cfg.tier(self.policy, new)
            if (t["model"], t["effort"]) == (self.model, self.effort):
                return
            say("  ↑ shiftwise : tests en échec → %s (montée automatique)" % self.label(t["model"], t["effort"]), CYAN)
            self.switches.append({"prompt": self.prompts_sent, "from": [self.model, self.effort], "to": [t["model"], t["effort"]], "direction": "up-auto"})
            if t["model"] != self.model and self.control({"subtype": "set_model", "model": t["model"]}).get("subtype") == "success":
                self.model = t["model"]
            if t["effort"] != self.effort and self.control({"subtype": "apply_flag_settings", "settings": {"effortLevel": t["effort"]}}).get("subtype") == "success":
                self.effort = t["effort"]
            self.last_tier = new
            self._turn_start = __import__("time").time()
            self.send_user("[shiftwise] Les tests échouent encore. Reprends la tâche avec ce modèle plus capable, corrige la cause "
                           "et relance les tests." + ("\nSortie des tests :\n```\n%s\n```" % failure if failure else ""))
            self.pump()
            failure = self.verify()

    def send_user(self, text):
        self._turn_start = __import__("time").time()
        self.send({"type": "user", "message": {"role": "user", "content": text}})

    def cost_breakdown(self):
        """Real cost of the session and the same tokens priced as Opus 5.5 (list prices, USD / MTok)."""
        opus = {"in": 4.0, "w5": 5.0, "w1": 8.0, "r": 0.2, "out": 20.0}
        real, as_opus, per_model = 0.0, 0.0, {}
        for mid, u in (self.last_result.get("modelUsage") or {}).items():
            c = u.get("costUSD") or 0.0
            real += c
            per_model[mid] = c
            w1 = u.get("cacheCreationEphemeral1hInputTokens") or 0
            w5 = (u.get("cacheCreationInputTokens") or 0) - w1
            as_opus += ((u.get("inputTokens") or 0) * opus["in"] + w5 * opus["w5"] + w1 * opus["w1"]
                        + (u.get("cacheReadInputTokens") or 0) * opus["r"] + (u.get("outputTokens") or 0) * opus["out"]) / 1e6
        return real, as_opus, per_model

    def log_costs(self):
        real, as_opus, per_model = self.cost_breakdown()
        if real <= 0:
            return
        st.log_event("session-cost", {"session_id": self.session_id, "cost_usd": round(real, 5),
                                      "opus_equivalent_usd": round(as_opus, 5), "per_model": per_model,
                                      "prompts": self.prompts_sent, "switches": len(self.switches)}, os.getcwd())

    def summary(self):
        real, as_opus, per_model = self.cost_breakdown()
        return {"cost_usd": self.last_result.get("total_cost_usd"), "model_usage": self.last_result.get("modelUsage"),
                "models": {m: round(c, 5) for m, c in per_model.items()}, "switches": self.switches,
                "prompts": self.prompts_sent, "verification": getattr(self, "last_verification", None),
                "opus_token_equivalent_usd": round(as_opus, 5), "usage_limit_hit": self.limited,
                "session_id": self.session_id}

    def write_summary(self):
        self.log_costs()
        data = self.summary()
        path = os.environ.get("SW_SUMMARY") or getattr(self.args, "summary_file", None)
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1)
        if JSON_MODE:
            sys.stdout.write(json.dumps(data, ensure_ascii=False) + "\n")
            sys.stdout.flush()

    # ------------------------------------------------------------------ REPL
    def local_command(self, line):
        parts = line.split()
        if parts[0] == "/quit":
            self.proc.stdin.close()
            self.proc.wait()
            self.write_summary()
            sys.exit(0)
        if parts[0] == "/cost":
            real, as_opus, per_model = self.cost_breakdown()
            lo, hi = 0.65 * as_opus, as_opus  # bench: Opus needed ~35 % fewer tokens than Haiku for the same tasks
            say("coût réel %.4f $ · estimation sur Opus : %.4f à %.4f $ · économie estimée %s" % (
                real, lo, hi, "%.0f à %.0f %%" % (100 * (1 - real / lo), 100 * (1 - real / hi)) if lo else "?"), CYAN)
            say("  (fourchette : mêmes tokens facturés au prix d'Opus, jusqu'à −35 % de tokens qu'Opus aurait pu consommer ;"
                " pour une vraie comparaison A/B, rejouer le lot avec bench/run.py)", CYAN)
            for mid, c in sorted(per_model.items(), key=lambda kv: -kv[1]):
                say("  %s : %.4f $" % (mid, c), CYAN)
            return True
        if parts[0] == "/status":
            say("modèle %s · effort %s · contexte ~%s tokens · %s" % (self.model, self.effort, self.context_tokens,
                                                                       "épinglé" if self.pinned else "automatique"), CYAN)
            return True
        if parts[0] == "/auto":
            self.pinned = False
            say("routage automatique réactivé", CYAN)
            return True
        if parts[0] == "/pin" and len(parts) >= 2:
            self.pinned = True
            self.control({"subtype": "set_model", "model": parts[1]})
            self.model = parts[1]
            if len(parts) >= 3:
                self.control({"subtype": "apply_flag_settings", "settings": {"effortLevel": parts[2]}})
                self.effort = parts[2]
            say("épinglé sur %s / %s (/auto pour revenir)" % (self.model, self.effort), CYAN)
            return True
        return False

    def read_prompt(self):
        if self.queue is not None:  # non-interactive (-p / --prompt-file): run the given request(s), then exit
            return self.queue.pop(0) if self.queue else None
        try:
            lines = [input("%s› %s" % (BOLD, RST))]
            while lines[-1].endswith("\\"):
                lines[-1] = lines[-1][:-1]
                lines.append(input("  "))
            return "\n".join(lines).strip()
        except (EOFError, KeyboardInterrupt):
            return None

    def run(self):
        say("sw — pilote automatique shiftwise (modèle et effort choisis à chaque demande). /quit pour sortir.", CYAN)
        first = self.read_prompt()
        while first is not None and not first:
            first = self.read_prompt()
        if first is None:
            return 0
        if self.args.model:
            self.pinned = True
            model, effort = self.args.model, self.args.effort or "medium"
        else:
            d = self.apply_learning(clf.classify_task(first, self.policy, os.getcwd()))
            if d.get("off") or d.get("neutral"):
                t = cfg.tier(self.policy, self.policy.get("default_tier", 3))
                model, effort = t["model"], t["effort"]
            else:
                model, effort = d["model"], d["effort"]
                self.last_kind = d.get("kind")
                self.history.append({"model": model, "effort": effort, "tier": d["tier"]})
                self.last_tier = d["tier"]
                say("  ⇢ shiftwise : démarrage sur %s (T%d « %s »)" % (self.label(model, effort), d["tier"], d["tier_name"]), CYAN)
        self.start(model, self.args.effort or effort)
        prompt = first
        while True:
            if not (prompt.startswith("/") and self.local_command(prompt)):
                if not prompt.startswith("/"):
                    self.route(prompt)
                self.send_user(prompt)
                self.prompts_sent += 1
                try:
                    self.pump()
                    self.auto_escalate()
                    self.close_request(self.last_ok())
                except KeyboardInterrupt:
                    self.control({"subtype": "interrupt"})
                    say("  interrompu", YEL)
                prompt = self.read_prompt()
                if prompt is None:
                    self.proc.stdin.close()
                    code = self.proc.wait()
                    self.write_summary()
                    return code
                while not prompt:
                    prompt = self.read_prompt() or ""
                continue
                try:
                    self.pump()
                except KeyboardInterrupt:
                    self.control({"subtype": "interrupt"})
                    say("  interrompu", YEL)
            prompt = self.read_prompt()
            if prompt is None:
                self.proc.stdin.close()
                code = self.proc.wait()
                self.write_summary()
                return code
            while not prompt:
                prompt = self.read_prompt() or ""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="épingle un modèle (désactive le routage automatique)")
    parser.add_argument("--effort", help="effort de départ")
    parser.add_argument("--yes-edits", action="store_true", help="autorise Edit/Write sans demander")
    parser.add_argument("--allow-all", action="store_true", help="autorise tous les outils sans demander (autonomie totale ; à réserver à un environnement isolé)")
    parser.add_argument("-p", "--prompt", action="append", help="mode non interactif : traite cette demande (répétable) puis s'arrête")
    parser.add_argument("--prompt-file", help="mode non interactif : le contenu du fichier est une demande (multiligne permis)")
    parser.add_argument("--json", action="store_true", help="à la fin, écrit un rapport JSON sur stdout (coût, modèles, montées, vérification)")
    parser.add_argument("--summary-file", help="écrit le rapport JSON final dans ce fichier")
    args, extra = parser.parse_known_args()
    if extra[:1] == ["--"]:
        extra = extra[1:]
    signal.signal(signal.SIGPIPE, signal.SIG_DFL) if hasattr(signal, "SIGPIPE") else None
    global JSON_MODE
    JSON_MODE = bool(args.json)
    return Driver(args, extra).run()


if __name__ == "__main__":
    sys.exit(main())
