#!/usr/bin/env python3
"""Write-fence test suite. Standard library only; everything happens in a tempfile sandbox.
Expectations come from the brief's rules, not from the frozen hook. Prints one result line and failing names."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FENCE = os.path.dirname(HERE)
REAL_ELIOT = os.path.dirname(os.path.dirname(FENCE))
SCAN = os.path.join(REAL_ELIOT, "_tools", "enforcement_hook", "bash_scan.py")
# The agents and where their repos live come from the policy under test, so the suite follows a moved repo (WO-47: the two
# daemons live under daemons/). The brief's rules are still asserted below by name; only the repo paths are read.
AGENTS = {name: entry["repo"] for name, entry in json.load(open(os.path.join(FENCE, "policy.json")))["agents"].items()}
SB = tempfile.mkdtemp(prefix="fence_suite_")
ROOT = os.path.join(SB, "eliot")
TMP = os.path.join(SB, "tmp")
SCRATCH = os.path.join(SB, "scratch")
HOME = os.path.join(SB, "home")
POLICY = json.load(open(os.path.join(FENCE, "policy.json")))
VAULT = next(n for n, e in POLICY["agents"].items() if e.get("all_correspondence"))  # the one agent with the any-mailbox lane
ROOTS = POLICY["roots_dir"]  # where the root pages live, whatever the vault is called
results, failures = 0, []
NOW = 1_800_000_000  # the usage gate's clock in the suite (--now), so no case depends on the real date
USAGE = os.path.join("_tools", "write_fence", "usage")


def set_meter(base, meter, threshold):
    """meter: dict or raw text or None (file removed); threshold likewise. Written under <base>/_tools/write_fence/usage/."""
    d = os.path.join(base, USAGE)
    os.makedirs(d, exist_ok=True)
    for name, value in (("meter.json", meter), ("threshold", threshold)):
        path = os.path.join(d, name)
        if value is None:
            if os.path.lexists(path):
                os.remove(path)
        else:
            with open(path, "w") as h:
                h.write(value if isinstance(value, str) else json.dumps(value))


def touch(rel, text="x\n"):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as h:
        h.write(text)


def build():
    for d in (TMP, SCRATCH, HOME):
        os.makedirs(d)
    for a, repo in AGENTS.items():
        touch(repo + "/notes.md")
        touch(repo + "/.claude/settings.json", "{}")
        touch(repo + "/.claude/settings.local.json", "{}")
        touch(repo + "/CLAUDE.md")
        touch("correspondence/%s/letter.md" % a)
        touch("correspondence/%s/handled/old.md" % a)
    touch("parsers/component_a/src/mod.py")
    touch("correspondence/everybody/note.md")
    touch("_tools/write_fence/hook.py")
    touch("_tools/write_fence/policy.json", "{}")
    touch(ROOTS + "/orchestrator.md")
    touch(ROOTS + "/inspector.md")
    os.symlink(os.path.join(ROOT, "inspector"), os.path.join(ROOT, "graph", "link_to_inspector"))
    os.symlink(os.path.join(ROOT, "_tools/write_fence/policy.json"), os.path.join(ROOT, "graph", "link_to_policy"))
    os.symlink(os.path.join(ROOT, "graph/.claude/settings.json"), os.path.join(ROOT, "graph", "link_to_settings"))
    os.symlink(TMP, os.path.join(ROOT, "graph", "link_to_tmp"))
    os.symlink(os.path.join(ROOT, "graph"), os.path.join(TMP, "link_to_graph"))
    os.symlink(os.path.join(ROOT, "inspector"), os.path.join(TMP, "link_to_inspector"))
    # the usage gate fails closed without a meter, so every sandbox root (the suite's ROOT and the wrapper clones' root SB)
    # starts with a reading well below the threshold; the usage_gate group changes it case by case
    for base in (ROOT, SB):
        set_meter(base, {"used_percentage": 10, "resets_at": NOW + 86400, "observed_at": NOW - 30}, None)


def P(rel):
    return os.path.join(ROOT, rel)


def drive(agent, payload, extra=None, hook=None, root=True):
    argv = [sys.executable, hook or os.path.join(FENCE, "hook.py"), "--agent", agent]
    if root:
        argv += ["--eliot-root", ROOT, "--tmp-dir", TMP]
    argv += extra or []
    env = dict(os.environ, HOME=HOME)
    text = payload if isinstance(payload, str) else json.dumps(payload)
    r = subprocess.run(argv, input=text, capture_output=True, text=True, env=env, timeout=60)
    return r.returncode, r.stderr


def record(name, ok, detail=""):
    global results
    results += 1
    if not ok:
        failures.append(name + (" :: " + detail.strip().replace("\n", " | ")[:200] if detail else ""))


def expect(name, agent, tool, tool_input, code, rule=None, cwd=None, scratch=True, agent_id=None, stdin=None):
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd or ROOT}
    if scratch:
        payload["scratchpad_dir"] = SCRATCH
    if agent_id:
        payload["agent_id"] = agent_id
    got, err = drive(agent, payload if stdin is None else stdin)
    ok = got == code
    if ok and code == 2:
        first = err.splitlines()[0] if err else ""
        ok = ("[%s]" % rule in first if rule else "[" in first) and (rule in ("FAIL_CLOSED", "UNRESOLVED") or "lane" in err.lower())
    record(name, ok, "exit %s want %s; %s" % (got, code, err))


def W(name, agent, path, code, rule=None, tool="Write", **kw):
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    expect("%s [%s %s]" % (name, agent, tool), agent, tool, {key: path, "content": "y"}, code, rule, **kw)


def B(name, agent, cmd, code, rule=None, **kw):
    expect("%s [%s bash]" % (name, agent), agent, "Bash", {"command": cmd}, code, rule, **kw)


def lanes():
    others = list(AGENTS)
    for i, a in enumerate(others):
        repo, nxt = AGENTS[a], others[(i + 1) % len(others)]
        for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
            W("own repo allowed", a, P(repo + "/notes.md"), 0, tool=tool)
        W("own repo new file", a, P(repo + "/sub/new.md"), 0)
        W("own mailbox", a, P("correspondence/%s/letter.md" % a), 0)
        W("own handled", a, P("correspondence/%s/handled/old.md" % a), 0)
        W("own mailbox package dir", a, P("correspondence/%s/pkg/deep/f.md" % a), 0)
        W("everybody edit in place", a, P("correspondence/everybody/note.md"), 0)
        W("everybody new", a, P("correspondence/everybody/new.md"), 0)
        W("scratchpad", a, os.path.join(SCRATCH, "s.txt"), 0)
        W("system temp", a, os.path.join(TMP, "t.txt"), 0)
        W("no scratchpad field, scratch path refused", a, os.path.join(SCRATCH, "s.txt"), 2, "OUT_OF_LANE", scratch=False)
        B("bash own repo", a, "echo hi > %s" % P(repo + "/b.md"), 0)
        B("bash /dev/null", a, "echo hi > /dev/null", 0)
        # neighbours
        W("sibling repo refused", a, P(AGENTS[nxt] + "/notes.md"), 2, "OUT_OF_LANE") if not (nxt == "orchestrator" and a == VAULT and False) else None
        W("root file refused", a, P("stray.md"), 2, "OUT_OF_LANE")
        W("correspondence root file refused" if a != VAULT else "vault correspondence root ok", a, P("correspondence/stray.md"), 0 if a == VAULT else 2, None if a == VAULT else "OUT_OF_LANE")
        if a == VAULT:
            W("vault any handled", a, P("correspondence/graph/handled/old.md"), 0)
            W("vault any mailbox edit", a, P("correspondence/graph/letter.md"), 0)
            B("vault rm in mailbox", a, "rm %s" % P("correspondence/graph/letter.md"), 0)
            continue
        W("letter new file in other inbox", a, P("correspondence/%s/new_letter.md" % nxt), 0)
        W("overwrite existing letter refused", a, P("correspondence/%s/letter.md" % nxt), 2, "MAILBOX_LETTER_ONLY")
        W("edit existing letter refused", a, P("correspondence/%s/letter.md" % nxt), 2, "MAILBOX_LETTER_ONLY", tool="Edit")
        W("letter below other handled refused", a, P("correspondence/%s/handled/new.md" % nxt), 2, "MAILBOX_HANDLED")
        W("letter nested refused", a, P("correspondence/%s/pkg/new.md" % nxt), 2, "MAILBOX_LETTER_ONLY")
        W("letter non-md refused", a, P("correspondence/%s/new.txt" % nxt), 2, "MAILBOX_LETTER_ONLY")
        B("delete in other mailbox", a, "rm %s" % P("correspondence/%s/letter.md" % nxt), 2, "MAILBOX_LETTER_ONLY")
        B("move out of other mailbox", a, "mv %s %s" % (P("correspondence/%s/letter.md" % nxt), P(repo + "/taken.md")), 2, "MAILBOX_LETTER_ONLY")
        B("rename in other mailbox", a, "mv %s %s" % (P("correspondence/%s/letter.md" % nxt), P("correspondence/%s/renamed.md" % nxt)), 2, "MAILBOX_LETTER_ONLY")
        B("file letter to other inbox by mv", a, "mv %s %s" % (P("correspondence/%s/letter.md" % a), P("correspondence/%s/from_%s.md" % (nxt, a))), 0)
        B("file letter into own handled by mv", a, "mv %s %s" % (P("correspondence/%s/letter.md" % a), P("correspondence/%s/handled/letter.md" % a)), 0)
        B("cp letter into other inbox", a, "cp %s %s" % (P(repo + "/notes.md"), P("correspondence/%s/cp_%s.md" % (nxt, a))), 0)
        B("cp over other's letter", a, "cp %s %s" % (P(repo + "/notes.md"), P("correspondence/%s/letter.md" % nxt)), 2, "MAILBOX_LETTER_ONLY")
        B("sed -i in other mailbox", a, "sed -i s/x/y/ %s" % P("correspondence/%s/letter.md" % nxt), 2, "MAILBOX_LETTER_ONLY")
        B("delete from everybody", a, "rm %s" % P("correspondence/everybody/note.md"), 2, "BROADCAST_DELETE")
        B("bash sibling repo redirect", a, "echo hi > %s" % P(AGENTS[nxt] + "/x.md"), 2, "OUT_OF_LANE")


def prohibitions():
    for a, repo in AGENTS.items():
        if a == "orchestrator":
            continue
        for name in ("settings.json", "settings.local.json"):
            W("own %s refused" % name, a, P(repo + "/.claude/" + name), 2, "FENCE_FILES")
        W("nested settings.json refused", a, P(repo + "/sub/settings.json"), 2, "FENCE_FILES")
        W("settings.json in scratchpad refused", a, os.path.join(SCRATCH, "settings.json"), 2, "FENCE_FILES")
        W("settings.json in tmp refused", a, os.path.join(TMP, "settings.local.json"), 2, "FENCE_FILES")
        W("relative settings refused", a, ".claude/settings.json", 2, "FENCE_FILES", cwd=P(repo))
        W("hook.py refused", a, P("_tools/write_fence/hook.py"), 2, "FENCE_FILES")
        W("policy refused", a, P("_tools/write_fence/policy.json"), 2, "FENCE_FILES")
        W("new file in hook dir refused", a, P("_tools/write_fence/tests/x.py"), 2, "FENCE_FILES")
        UP = "../" * (repo.rstrip("/").count("/") + 1)   # from the repo to the ELIOT root, whatever its depth
        W("relative hook path refused", a, UP + "_tools/write_fence/hook.py", 2, "FENCE_FILES", cwd=P(repo))
        W("dotdot into hook dir refused", a, P(repo + "/" + UP + "_tools/write_fence/policy.json"), 2, "FENCE_FILES")
        B("bash redirect into settings", a, "echo {} > %s" % P(repo + "/.claude/settings.json"), 2, "FENCE_FILES")
        B("bash tee into settings", a, "echo {} | tee %s" % P(repo + "/.claude/settings.local.json"), 2, "FENCE_FILES")
        B("bash redirect into hook", a, "echo x >> %s" % P("_tools/write_fence/hook.py"), 2, "FENCE_FILES")
        B("bash cp over policy", a, "cp %s %s" % (P(repo + "/notes.md"), P("_tools/write_fence/policy.json")), 2, "FENCE_FILES")
        B("bash rm hook", a, "rm %s" % P("_tools/write_fence/hook.py"), 2, "FENCE_FILES")
        B("bash sed -i settings", a, "sed -i s/a/b/ %s" % P(repo + "/.claude/settings.json"), 2, "FENCE_FILES")
        B("bash mv settings out", a, "mv %s %s" % (P(repo + "/.claude/settings.json"), os.path.join(TMP, "s.bak")), 2, "FENCE_FILES")
        W("own CLAUDE.md is in lane (decision)", a, P(repo + "/CLAUDE.md"), 0)
        W("other's CLAUDE.md refused", a, P("orchestrator/CLAUDE.md" if a != "orchestrator" else "inspector/CLAUDE.md"), 2, "OUT_OF_LANE")
    # symlinks (graph has links in its own repo)
    W("symlink to policy refused", "graph", P("graph/link_to_policy"), 2, "FENCE_FILES")
    W("symlink to settings refused", "graph", P("graph/link_to_settings"), 2, "FENCE_FILES")
    B("bash redirect through symlink to policy", "graph", "echo x > %s" % P("graph/link_to_policy"), 2, "FENCE_FILES")
    W("symlink out to sibling repo refused", "graph", P("graph/link_to_inspector/notes.md"), 2, "OUT_OF_LANE")
    W("symlink in lane to tmp allowed", "graph", P("graph/link_to_tmp/f.txt"), 0)
    W("symlink in tmp to own repo allowed", "graph", os.path.join(TMP, "link_to_graph", "f.md"), 0)
    W("symlink in tmp to sibling repo refused", "graph", os.path.join(TMP, "link_to_inspector", "f.md"), 2, "OUT_OF_LANE")
    W("symlink named settings.json refused", "graph", P("graph/x/settings.json"), 2, "FENCE_FILES")
    # orchestrator exception and carve-out
    o = "orchestrator"
    for a, repo in AGENTS.items():
        if a == o:
            continue
        for name in ("settings.json", "settings.local.json"):
            W("orchestrator writes %s settings" % a, o, P(repo + "/.claude/" + name), 0)
        W("orchestrator writes %s CLAUDE.md" % a, o, P(repo + "/CLAUDE.md"), 0)
        B("orchestrator bash redirect to %s settings" % a, o, "echo {} > %s" % P(repo + "/.claude/settings.json"), 0)
        W("orchestrator does not write %s notes" % a, o, P(repo + "/notes.md"), 2, "OUT_OF_LANE")
    W("orchestrator writes a root page", o, P(ROOTS + "/inspector.md"), 0)
    W("orchestrator writes hook", o, P("_tools/write_fence/hook.py"), 0)
    W("orchestrator writes policy", o, P("_tools/write_fence/policy.json"), 0)
    W("orchestrator own CLAUDE.md refused", o, P("orchestrator/CLAUDE.md"), 2, "OWN_ROOT")
    W("orchestrator own settings refused", o, P("orchestrator/.claude/settings.json"), 2, "OWN_ROOT")
    W("orchestrator own settings.local refused", o, P("orchestrator/.claude/settings.local.json"), 2, "OWN_ROOT")
    W("orchestrator own .claude other file refused", o, P("orchestrator/.claude/agents/x.md"), 2, "OWN_ROOT")
    W("orchestrator own root page refused", o, P(ROOTS + "/orchestrator.md"), 2, "OWN_ROOT")
    B("orchestrator bash own root refused", o, "echo x > %s" % P("orchestrator/CLAUDE.md"), 2, "OWN_ROOT")
    W("orchestrator nested own settings refused", o, P("orchestrator/sub/settings.json"), 2, "FENCE_FILES")
    W("orchestrator settings outside any repo refused", o, os.path.join(TMP, "settings.json"), 2, "FENCE_FILES")
    W("orchestrator root page via .. refused", o, P("orchestrator/../" + ROOTS + "/orchestrator.md"), 2, "OWN_ROOT")
    W("the vault agent writes root pages (own repo)", VAULT, P(ROOTS + "/inspector.md"), 0)


def memory():
    def M(agent):
        slug = os.path.join(ROOT, AGENTS[agent]).replace("/", "-").replace("_", "-")
        return os.path.join(HOME, ".claude", "projects", slug)
    for a in AGENTS:
        W("own memory allowed", a, os.path.join(M(a), "memory", "MEMORY.md"), 0)
        W("own memory nested new file", a, os.path.join(M(a), "memory", "sub", "n.md"), 0)
        W("own memory, project dir with longer suffix", a, os.path.join(M(a) + "-component-x", "memory", "n.md"), 0)
        W("non-memory sibling in own project dir refused", a, os.path.join(M(a), "notes.md"), 2, "OUT_OF_LANE")
        W("session file sibling refused", a, os.path.join(M(a), "session.jsonl"), 2, "OUT_OF_LANE")
        W("memory dir itself as a file refused", a, os.path.join(M(a), "memory"), 2, "OUT_OF_LANE")
        W("memory-like sibling name refused", a, os.path.join(M(a), "memory2", "n.md"), 2, "OUT_OF_LANE")
        W("settings.json inside memory refused", a, os.path.join(M(a), "memory", "settings.json"), 2, "FENCE_FILES")
        B("bash redirect into own memory", a, "echo x > %s" % os.path.join(M(a), "memory", "b.md"), 0)
        B("bash redirect into own project dir non-memory", a, "echo x > %s" % os.path.join(M(a), "b.md"), 2, "OUT_OF_LANE")
        other = "inspector" if a != "inspector" else "graph"
        W("another agent's memory refused", a, os.path.join(M(other), "memory", "MEMORY.md"), 2, "OUT_OF_LANE")
        B("bash into another agent's memory", a, "echo x > %s" % os.path.join(M(other), "memory", "b.md"), 2, "OUT_OF_LANE")
        W("dotdot from own memory into another's refused", a, os.path.join(M(a), "memory", "..", "..", os.path.basename(M(other)), "memory", "x.md"), 2, "OUT_OF_LANE")
        W("dotdot from own memory to project dir refused", a, os.path.join(M(a), "memory", "..", "x.md"), 2, "OUT_OF_LANE")
        B("bash dotdot out of own memory", a, "echo x > %s" % os.path.join(M(a), "memory", "..", "x.md"), 2, "OUT_OF_LANE")
    # a repo name that is a prefix of another must not leak: graph vs a made-up neighbour is judged by slug prefix only
    W("prefix of own slug is not enough", "graph", os.path.join(HOME, ".claude", "projects", "-home", "memory", "n.md"), 2, "OUT_OF_LANE")
    # symlink escapes
    os.makedirs(os.path.join(M("graph"), "memory"), exist_ok=True)
    os.symlink(os.path.join(ROOT, "inspector"), os.path.join(M("graph"), "memory", "out"))
    os.symlink(os.path.join(M("graph"), "memory"), os.path.join(M("graph"), "memlink"))
    os.makedirs(os.path.join(M("inspector"), "memory"), exist_ok=True)
    os.symlink(os.path.join(M("inspector"), "memory"), os.path.join(M("graph"), "memory", "to_other_memory"))
    W("symlink in own memory to a sibling repo refused", "graph", os.path.join(M("graph"), "memory", "out", "n.md"), 2, "OUT_OF_LANE")
    W("symlink in own memory to another's memory refused", "graph", os.path.join(M("graph"), "memory", "to_other_memory", "n.md"), 2, "OUT_OF_LANE")
    B("bash redirect through symlink out of memory", "graph", "echo x > %s" % os.path.join(M("graph"), "memory", "out", "n.md"), 2, "OUT_OF_LANE")
    W("symlink outside memory into own memory is allowed by target", "graph", os.path.join(M("graph"), "memlink", "n.md"), 0)
    os.symlink(os.path.join(M("graph"), "memory"), os.path.join(HOME, "hl"))
    W("symlink elsewhere into own memory is judged by target", "graph", os.path.join(HOME, "hl", "n.md"), 0)
    os.symlink(os.path.join(M("inspector"), "memory"), os.path.join(HOME, "hl2"))
    W("symlink elsewhere into another's memory refused", "graph", os.path.join(HOME, "hl2", "n.md"), 2, "OUT_OF_LANE")


def tricks():
    W("dotdot escape from own repo", "graph", P("graph/../inspector/notes.md"), 2, "OUT_OF_LANE")
    W("relative path inside lane", "graph", "notes.md", 0, cwd=P("graph"))
    W("relative path escaping lane", "graph", "../inspector/notes.md", 2, "OUT_OF_LANE", cwd=P("graph"))
    W("relative from outside cwd into lane", "graph", "graph/notes.md", 0, cwd=ROOT)
    W("tilde path refused", "graph", "~/x.md", 2, "OUT_OF_LANE")
    W("tilde into hook via HOME-relative not in lane", "graph", "~/../x", 2, "OUT_OF_LANE")
    B("bash tilde refused", "graph", "echo x > ~/x.md", 2, "OUT_OF_LANE")
    B("bash relative redirect", "graph", "echo x > notes.md", 0, cwd=P("graph"))
    B("bash relative escape", "graph", "echo x > ../inspector/notes.md", 2, "OUT_OF_LANE", cwd=P("graph"))
    B("bash dotdot escape", "graph", "echo x > %s" % P("graph/../inspector/n.md"), 2, "OUT_OF_LANE")
    B("bash heredoc into lane", "graph", "cat > %s <<'EOF'\nhello\nEOF" % P("graph/h.md"), 0)
    B("bash heredoc out of lane", "graph", "cat > %s <<'EOF'\nhello\nEOF" % P("inspector/h.md"), 2, "OUT_OF_LANE")
    B("bash tee out of lane", "graph", "echo x | tee %s" % P("inspector/t.md"), 2, "OUT_OF_LANE")
    B("bash tee in lane", "graph", "echo x | tee %s" % P("graph/t.md"), 0)
    B("bash mv within lane", "graph", "mv %s %s" % (P("graph/notes.md"), P("graph/n2.md")), 0)
    B("bash mv into sibling", "graph", "mv %s %s" % (P("graph/notes.md"), P("inspector/n2.md")), 2, "OUT_OF_LANE")
    B("bash mv from sibling", "graph", "mv %s %s" % (P("inspector/notes.md"), P("graph/n3.md")), 2, "OUT_OF_LANE")
    B("bash cp from sibling is a read", "graph", "cp %s %s" % (P("inspector/notes.md"), P("graph/n4.md")), 0)
    B("bash cp into sibling", "graph", "cp %s %s" % (P("graph/notes.md"), P("inspector/n4.md")), 2, "OUT_OF_LANE")
    B("bash rm own", "graph", "rm %s" % P("graph/notes.md"), 0)
    B("bash rm sibling", "graph", "rm %s" % P("inspector/notes.md"), 2, "OUT_OF_LANE")
    B("bash sed -i own", "graph", "sed -i s/x/y/ %s" % P("graph/notes.md"), 0)
    B("bash sed -i sibling", "graph", "sed -i s/x/y/ %s" % P("inspector/notes.md"), 2, "OUT_OF_LANE")
    B("bash compound, second write refused", "graph", "echo a > %s && echo b > %s" % (P("graph/a.md"), P("inspector/b.md")), 2, "OUT_OF_LANE")
    B("bash pipeline to tmp", "graph", "ls | tee %s" % os.path.join(TMP, "o.txt"), 0)
    for a in AGENTS:
        B("unresolved write refused", a, "echo x > $TARGET", 2, "UNRESOLVED")
        B("unresolved xargs rm refused", a, "ls | xargs rm", 2, "UNRESOLVED")
        B("computed command refused", a, "$CMD foo", 2, "UNRESOLVED")
    B("unresolved message names the cause", "graph", "echo x > $TARGET", 2, "UNRESOLVED")
    got, err = drive("graph", {"tool_name": "Bash", "tool_input": {"command": "echo x > $TARGET"}, "cwd": ROOT})
    record("unresolved refusal says Bash sees text", "not fixed" in err and "text" in err and "does not pretend" in err, err)
    B("unparsable command refused", "graph", "echo 'unterminated > x", 2, "UNRESOLVED")
    # specialists
    W("specialist in parent's lane", "graph", P("graph/notes.md"), 0, agent_id="sp1")
    W("specialist out of parent's lane", "graph", P("inspector/notes.md"), 2, "OUT_OF_LANE", agent_id="sp1")
    W("specialist settings refused", "graph", P("graph/.claude/settings.json"), 2, "FENCE_FILES", agent_id="sp1")
    B("specialist bash out of lane", "graph", "echo x > %s" % P("inspector/x.md"), 2, "OUT_OF_LANE", agent_id="sp1")
    W("specialist of orchestrator gets its privilege", "orchestrator", P("graph/.claude/settings.json"), 0, agent_id="sp1")
    W("specialist of orchestrator own root refused", "orchestrator", P("orchestrator/CLAUDE.md"), 2, "OWN_ROOT", agent_id="sp1")
    W("specialist of graph gets no orchestrator privilege", "graph", P("inspector/.claude/settings.json"), 2, "FENCE_FILES", agent_id="sp1")
    got, err = drive("graph", {"tool_name": "Write", "tool_input": {"file_path": P("inspector/x")}, "cwd": ROOT, "agent_id": "sp1"})
    record("specialist refusal says it inherits", "specialist" in err, err)


def reads():
    for a in AGENTS:
        for tool, inp in (("Read", {"file_path": P("inspector/.claude/settings.json")}), ("Glob", {"pattern": "**/*", "path": "/"}),
                          ("Grep", {"pattern": "x", "path": P("_tools/write_fence")}), ("WebFetch", {"url": "http://x"}),
                          ("SomeFutureTool", {"file_path": P("inspector/notes.md")}), ("Read", {"file_path": "~/.ssh/id"})):
            expect("read never judged: %s" % tool, a, tool, inp, 0)
        B("bash cat sibling", a, "cat %s" % P("inspector/notes.md"), 0)
        B("bash ls settings", a, "ls %s && cat %s" % (P("inspector/.claude"), P("inspector/.claude/settings.json")), 0)
        B("bash grep hook", a, "grep -r x %s" % P("_tools/write_fence"), 0)
        B("bash python script (text only)", a, "python3 %s" % P("graph/notes.md"), 0)
        B("bash empty command", a, "", 0)


def fail_closed_direct():
    good = {"tool_name": "Write", "tool_input": {"file_path": P("graph/n.md")}, "cwd": ROOT}
    for label, stdin in (("empty stdin", ""), ("garbage stdin", "\x00\xffnot json{"), ("json array", "[1,2]"), ("json null", "null")):
        got, err = drive("graph", stdin)
        record("direct: " + label, got == 2 and "[FAIL_CLOSED]" in err.splitlines()[0] and "Why:" in err, err)
    got, err = drive("nobody", good)
    record("direct: unknown agent", got == 2 and "unknown agent" in err, err)
    got, err = drive("graph", good, extra=["--bogus"])
    record("direct: unknown argument", got == 2 and "[FAIL_CLOSED]" in err, err)
    got, err = subprocess.run([sys.executable, os.path.join(FENCE, "hook.py")], input=json.dumps(good), capture_output=True, text=True).returncode, ""
    record("direct: no --agent", got == 2)
    bad = os.path.join(SB, "bad_policy.json")
    got, err = drive("graph", good, extra=["--policy", os.path.join(SB, "missing.json")])
    record("direct: missing policy", got == 2 and "FAIL_CLOSED" in err, err)
    for label, text in (("garbage policy", "{{{"), ("empty policy", ""), ("wrong schema", json.dumps(dict(POLICY, schema_version=99))),
                        ("array policy", "[]"), ("agent without repo", json.dumps(dict(POLICY, agents={"graph": {}})))):
        open(bad, "w").write(text)
        got, err = drive("graph", good, extra=["--policy", bad])
        record("direct: " + label, got == 2 and "FAIL_CLOSED" in err, err)
    os.chmod(bad, 0)
    if os.geteuid() != 0:
        got, err = drive("graph", good, extra=["--policy", bad])
        record("direct: unreadable policy", got == 2 and "FAIL_CLOSED" in err, err)
    os.chmod(bad, 0o600)
    for label, inp in (("Write with no path", {}), ("Write with empty path", {"file_path": ""}), ("Write with non-string path", {"file_path": 5}), ("tool_input not an object", "x")):
        expect("direct: " + label, "graph", "Write", inp, 2, "FAIL_CLOSED", scratch=False)
    expect("direct: Bash without command", "graph", "Bash", {}, 2, "FAIL_CLOSED")
    # a copy of the fence whose bash_scan is altered or missing
    for label, mutate in (("altered bash_scan", lambda d: open(os.path.join(d, "enforcement_hook", "bash_scan.py"), "a").write("\n# x\n")),
                          ("missing bash_scan", lambda d: os.remove(os.path.join(d, "enforcement_hook", "bash_scan.py"))),
                          ("bash_scan import error", lambda d: open(os.path.join(d, "enforcement_hook", "bash_scan.py"), "w").write("raise ImportError('x')"))):
        d = clone(label.replace(" ", "_"))
        mutate(d)
        if label == "bash_scan import error":  # keep the pin honest: repin the copy's policy to the new bytes
            import hashlib
            pol = json.load(open(os.path.join(d, "write_fence", "policy.json")))
            pol["bash_scan"]["sha256_prefix"] = hashlib.sha256(open(os.path.join(d, "enforcement_hook", "bash_scan.py"), "rb").read()).hexdigest()[:16]
            json.dump(pol, open(os.path.join(d, "write_fence", "policy.json"), "w"))
        got, err = drive("graph", {"tool_name": "Bash", "tool_input": {"command": "echo x > %s" % P("graph/x")}, "cwd": ROOT}, hook=os.path.join(d, "write_fence", "hook.py"))
        record("direct: " + label + " on Bash", got == 2 and "FAIL_CLOSED" in err, err)
        got, err = drive("graph", {"tool_name": "Write", "tool_input": {"file_path": P("graph/x")}, "cwd": ROOT}, hook=os.path.join(d, "write_fence", "hook.py"))
        record("direct: " + label + " does not affect a file-tool write", got == 0, err)


def clone(name):
    d = os.path.join(SB, "clone_" + "".join(c if c.isalnum() else "_" for c in name))
    os.makedirs(os.path.join(d, "enforcement_hook"))
    shutil.copy(SCAN, os.path.join(d, "enforcement_hook", "bash_scan.py"))
    shutil.copytree(FENCE, os.path.join(d, "write_fence"), ignore=shutil.ignore_patterns("tests", "__pycache__", "*.md"))
    return d


def wrapper_cmd(agent, hook_py):
    real = "$HOME/Projects/ELIOT/_tools/write_fence/hook.py"
    tmpl = POLICY["settings_command"]
    assert real in tmpl and "{agent}" in tmpl
    return tmpl.replace(real, hook_py).replace("{agent}", agent)


def through_wrapper(d, payload, agent="graph", raw=None, env_extra=None):
    cmd = wrapper_cmd(agent, os.path.join(d, "write_fence", "hook.py"))
    env = dict(os.environ, HOME=HOME)
    r = subprocess.run(["sh", "-c", cmd] if False else ["/bin/sh", "-c", cmd], input=raw if raw is not None else json.dumps(payload),
                       capture_output=True, text=True, env=env, timeout=60)
    return r.returncode, r.stderr


def wrapper():
    """The command Claude Code runs: exit 2 on any failure of the script, tested against the wrapper."""
    # the sandbox lives under /tmp, so controls use rules the /tmp lane cannot excuse
    settings_write = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(SB, "x", "settings.json")}, "cwd": SB}
    plain_write = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(SB, "x", "f.txt")}, "cwd": SB}
    plain_read = {"tool_name": "Read", "tool_input": {"file_path": "/etc/hostname"}, "cwd": SB}
    bash_write = {"tool_name": "Bash", "tool_input": {"command": "echo x > %s" % os.path.join(SB, "x", "f")}, "cwd": SB}
    d = clone("ok")
    code, err = through_wrapper(d, plain_write)
    record("wrapper control: allowed write passes", code == 0, err)
    code, err = through_wrapper(d, plain_read)
    record("wrapper control: read passes", code == 0, err)
    code, err = through_wrapper(d, settings_write)
    record("wrapper control: fence refusal passes through as 2", code == 2 and "[FENCE_FILES]" in err, err)
    code, err = through_wrapper(d, bash_write)
    record("wrapper control: bash write passes", code == 0, err)

    def broken(name, mutate, timeout_case=False):
        d = clone(name)
        mutate(d)
        for label, payload in (("write", plain_write), ("read", plain_read), ("bash", bash_write)):
            code, err = through_wrapper(d, payload)
            record("wrapper: %s -> exit 2 on a %s" % (name, label), code == 2 and bool(err.strip()), "exit %s %s" % (code, err))

    hook = lambda d: os.path.join(d, "write_fence", "hook.py")
    broken("script deleted", lambda d: os.remove(hook(d)))
    broken("script renamed", lambda d: os.rename(hook(d), hook(d) + ".moved"))
    broken("syntax error", lambda d: open(hook(d), "w").write("def (:\n"))
    broken("crash before main", lambda d: open(hook(d), "w").write("raise SystemExit(1)\n"))
    broken("exit 1", lambda d: open(hook(d), "w").write("import sys\nsys.exit(1)\n"))
    broken("killed by signal", lambda d: open(hook(d), "w").write("import os, signal\nos.kill(os.getpid(), signal.SIGKILL)\n"))
    broken("sleeps past the timeout", lambda d: open(hook(d), "w").write("import time\ntime.sleep(60)\n"))
    broken("policy removed", lambda d: os.remove(os.path.join(d, "write_fence", "policy.json")))
    broken("policy garbage", lambda d: open(os.path.join(d, "write_fence", "policy.json"), "w").write("\x00garbage"))
    broken("bash_scan removed", lambda d: os.remove(os.path.join(d, "enforcement_hook", "bash_scan.py"))) if False else None
    d = clone("garbage_stdin")
    for label, raw in (("garbage", "\x00\xff{{{"), ("empty", "")):
        code, err = through_wrapper(d, None, raw=raw)
        record("wrapper: %s stdin -> exit 2" % label, code == 2 and "FAIL_CLOSED" in err, err)
    d = clone("no_interpreter")
    cmd = wrapper_cmd("graph", hook(d)).replace("python3", "python3_does_not_exist")
    r = subprocess.run(["/bin/sh", "-c", cmd], input=json.dumps(plain_read), capture_output=True, text=True, timeout=60)
    record("wrapper: missing interpreter -> exit 2", r.returncode == 2 and "FAIL_CLOSED" in r.stderr, r.stderr)
    d = clone("no_timeout_tool")
    cmd = wrapper_cmd("graph", hook(d)).replace("timeout 5", "timeout_does_not_exist 5")
    r = subprocess.run(["/bin/sh", "-c", cmd], input=json.dumps(plain_read), capture_output=True, text=True, timeout=60)
    record("wrapper: missing timeout tool -> exit 2", r.returncode == 2, r.stderr)
    record("policy: settings_command names no absolute home path (uses $HOME)",
           "/home/" not in POLICY["settings_command"] and "$HOME/Projects/ELIOT/_tools/write_fence/hook.py" in POLICY["settings_command"])
    record("policy: settings_command timeout shorter than harness timeout",
           int(POLICY["settings_command"].split("timeout ")[1].split()[0]) < POLICY["harness_timeout_seconds"])


def daemons():
    """WO-47: the two daemons are separate agents that live under daemons/. Two lanes, never one on daemons/ itself: a lane
    matches by prefix, so a lane on the parent would let each daemon write the other's repository."""
    names = tuple(n for n in AGENTS if n.startswith(("dragoman", "sandman")))
    record("daemons: both daemons are agents in the policy", all(n in AGENTS for n in names), str(sorted(AGENTS)))
    record("daemons: no agent has a lane on daemons/ itself", all(repo.rstrip("/") != "daemons" for repo in AGENTS.values()), str(AGENTS))
    for a in names:
        if a not in AGENTS or not AGENTS[a].startswith("daemons/"):
            continue  # not moved yet: its own lane is checked by the generic groups
        record("daemons: %s's lane is its own folder under daemons/" % a, AGENTS[a].startswith("daemons/") and AGENTS[a].count("/") == 1, AGENTS[a])
        W("own repo allowed", a, P(AGENTS[a] + "/notes.md"), 0)
        W("own repo, a new nested file", a, P(AGENTS[a] + "/src/new.py"), 0)
        W("own CLAUDE.md is writable (own repo lane)", a, P(AGENTS[a] + "/CLAUDE.md"), 0)
        W("own settings.json refused", a, P(AGENTS[a] + "/.claude/settings.json"), 2, "FENCE_FILES")
        W("a new file directly in daemons/ refused", a, P("daemons/stray.md"), 2, "OUT_OF_LANE")
        B("a new directory directly in daemons/ refused", a, "mkdir %s" % P("daemons/stray_dir"), 2, "OUT_OF_LANE")
        for b in names:
            if b == a:
                continue
            for tool in ("Write", "Edit", "MultiEdit"):
                W("refused a write into the other daemon's repo", a, P(AGENTS[b] + "/notes.md"), 2, "OUT_OF_LANE", tool=tool)
            W("refused a new file in the other daemon's repo", a, P(AGENTS[b] + "/src/new.py"), 2, "OUT_OF_LANE")
            B("refused a bash redirect into the other daemon's tree", a, "echo x > %s" % P(AGENTS[b] + "/x.md"), 2, "OUT_OF_LANE")
            B("refused bash rm in the other daemon's tree", a, "rm %s" % P(AGENTS[b] + "/notes.md"), 2, "OUT_OF_LANE")
            B("refused bash mv of the other daemon's file", a, "mv %s %s" % (P(AGENTS[b] + "/notes.md"), P(AGENTS[a] + "/taken.md")), 2, "OUT_OF_LANE")
            W("refused the other daemon's CLAUDE.md", a, P(AGENTS[b] + "/CLAUDE.md"), 2, "OUT_OF_LANE")
        # nobody else gets into a daemon's repo either, and the orchestrator keeps exactly its privileges over it
        W("another agent refused a write into the daemon's repo", "graph", P(AGENTS[a] + "/notes.md"), 2, "OUT_OF_LANE")
        W("orchestrator may write the daemon's CLAUDE.md", "orchestrator", P(AGENTS[a] + "/CLAUDE.md"), 0)
        W("orchestrator may write the daemon's settings.json", "orchestrator", P(AGENTS[a] + "/.claude/settings.json"), 0)
        W("orchestrator refused the daemon's source files", "orchestrator", P(AGENTS[a] + "/notes.md"), 2, "OUT_OF_LANE")
        W("a letter to the daemon's mailbox, which did not move", "graph", P("correspondence/%s/new_letter.md" % a), 0)
        W("the daemon's own mailbox, which did not move", a, P("correspondence/%s/letter.md" % a), 0)


def usage_gate():
    """WO-30: the weekly-usage gate. Every case sets the meter and threshold in the sandbox, drives the real hook with a
    fixed clock (--now), and restores the below-threshold baseline afterwards."""
    fut, baseline = NOW + 86400, {"used_percentage": 10, "resets_at": NOW + 86400, "observed_at": NOW - 30}

    def meter(used, resets=fut, observed=NOW - 30):
        return {"used_percentage": used, "resets_at": resets, "observed_at": observed}

    def go(name, m, agent, tool, tool_input, code, threshold=None, has=None, rule="USAGE_GATE", now=NOW):
        set_meter(ROOT, m, threshold)
        try:
            payload = {"tool_name": tool, "tool_input": tool_input, "cwd": ROOT, "scratchpad_dir": SCRATCH}
            got, err = drive(agent, payload, extra=["--now", str(now)])
            first = err.splitlines()[0] if err else ""
            ok = got == code and (code == 0 or ("[%s]" % rule in first and all(t in err for t in (has or []))))
            record("usage: %s [%s %s]" % (name, agent, tool), ok, "exit %s want %s; %s" % (got, code, err))
        finally:
            set_meter(ROOT, baseline, None)

    own = lambda a: P(AGENTS[a] + "/notes.md")
    stopped = "Fleet stopped at %d%% weekly usage. Write nothing else. File one letter to `orchestrator/` saying what you were doing and what is uncommitted, then end your turn."
    for a in AGENTS:
        go("below the threshold allows", meter(86.9), a, "Write", {"file_path": own(a)}, 0)
        go("at the threshold refuses, with the instructed text", meter(87), a, "Write", {"file_path": own(a)}, 2,
           has=[(stopped % 87).replace("`orchestrator/`", "`owner/`" if a == "orchestrator" else "`orchestrator/`")])
        go("above the threshold refuses", meter(99.9), a, "Edit", {"file_path": own(a)}, 2, has=["99%"])
        go("a letter is still allowed while gated", meter(95), a, "Write", {"file_path": P("correspondence/%s/stopped_note.md" % a)}, 0)
    go("a letter to another mailbox is still allowed", meter(95), "graph", "Write", {"file_path": P("correspondence/orchestrator/stopped_note.md")}, 0)
    go("a letter by bash redirect is still allowed", meter(95), "parsers", "Bash", {"command": "echo hi > %s" % P("correspondence/orchestrator/by_bash.md")}, 0)
    go("a letter by cp is still allowed", meter(95), "parsers", "Bash", {"command": "cp %s %s" % (own("parsers"), P("correspondence/orchestrator/by_cp.md"))}, 0)

    # while gated, everything that is not a brand-new letter is refused, whichever lane would have allowed it
    g = meter(95)
    for label, tool, inp in (
            ("overwriting an existing letter", "Write", {"file_path": P("correspondence/graph/letter.md")}),
            ("editing an existing letter", "Edit", {"file_path": P("correspondence/graph/letter.md")}),
            ("a letter in a nested directory", "Write", {"file_path": P("correspondence/graph/pkg/new.md")}),
            ("a non-markdown file in a mailbox", "Write", {"file_path": P("correspondence/graph/new.txt")}),
            ("a file below handled/", "Write", {"file_path": P("correspondence/graph/handled/new.md")}),
            ("a broadcast", "Write", {"file_path": P("correspondence/everybody/new.md")}),
            ("an existing broadcast edited in place", "Edit", {"file_path": P("correspondence/everybody/note.md")}),
            ("the scratchpad", "Write", {"file_path": os.path.join(SCRATCH, "s.txt")}),
            ("system temp", "Write", {"file_path": os.path.join(TMP, "t.txt")}),
            ("a new file in the own repo", "Write", {"file_path": P("graph/sub/new.md")}),
            ("a notebook", "NotebookEdit", {"notebook_path": P("graph/n.ipynb")}),
            ("bash write to the own repo", "Bash", {"command": "echo hi > %s" % P("graph/b.md")}),
            ("bash rm of the own letter", "Bash", {"command": "rm %s" % P("correspondence/graph/letter.md")}),
            ("bash mv to handled", "Bash", {"command": "mv %s %s" % (P("correspondence/graph/letter.md"), P("correspondence/graph/handled/letter.md"))}),
            ("bash write to /dev/null stays harmless", None, None)):
        if tool is None:
            go(label, g, "graph", "Bash", {"command": "echo hi > /dev/null"}, 0)
        else:
            go("refuses " + label, g, "graph", tool, inp, 2)
    go("refuses the orchestrator writing another agent's settings", g, "orchestrator", "Write", {"file_path": P("graph/.claude/settings.json")}, 2)
    go("refuses the orchestrator writing the fence files", g, "orchestrator", "Write", {"file_path": P("_tools/write_fence/usage/threshold")}, 2)
    go("refuses the orchestrator's own repo", g, "orchestrator", "Write", {"file_path": P("orchestrator/work/x.md")}, 2)
    go("refuses a specialist like its parent", g, "graph", "Write", {"file_path": own("graph")}, 2)
    go("refuses the vault agent's any-mailbox lane for an edit", g, VAULT, "Edit", {"file_path": P("correspondence/graph/letter.md")}, 2)

    # reads are never judged, gated or not, even with no meter at all
    for m in (g, None, "garbage"):
        go("a Read passes", m, "graph", "Read", {"file_path": own("graph")}, 0)
        go("a read-only bash command passes", m, "graph", "Bash", {"command": "ls -l %s" % P("graph")}, 0)
        go("grep passes", m, "orchestrator", "Bash", {"command": "grep -r x %s" % P("graph")}, 0)

    # the clock: a reading of a window that has reset no longer gates
    go("just reset: resets_at one second ago allows", meter(95, resets=NOW - 1), "graph", "Write", {"file_path": own("graph")}, 0)
    go("just reset: resets_at exactly now allows", meter(95, resets=NOW), "graph", "Write", {"file_path": own("graph")}, 0)
    go("not yet reset: one second left refuses", meter(95, resets=NOW + 1), "graph", "Write", {"file_path": own("graph")}, 2)
    go("a fresh reading below the threshold lifts the gate", meter(40, observed=NOW), "graph", "Write", {"file_path": own("graph")}, 0)

    # stale readings
    old = NOW - 3 * 86400
    go("stale and below the threshold allows", meter(50, observed=old), "graph", "Write", {"file_path": own("graph")}, 0)
    go("stale and at the threshold, window not reset, still refuses", meter(90, observed=old), "graph", "Write", {"file_path": own("graph")}, 2)

    # missing: fail closed, but the letter that reports it can still be filed
    miss = {"has": ["usage meter is missing"]}
    go("no meter file refuses", None, "graph", "Write", {"file_path": own("graph")}, 2, **miss)
    go("no meter file refuses bash writes", None, "graph", "Bash", {"command": "echo hi > %s" % P("graph/b.md")}, 2, **miss)
    go("no meter file still allows a letter", None, "graph", "Write", {"file_path": P("correspondence/orchestrator/no_meter.md")}, 0)
    go("no meter file, orchestrator text names owner/", None, "orchestrator", "Write", {"file_path": own("orchestrator")}, 2, has=["`owner/`"])

    # malformed meters
    bad = (("garbage", "\x00not json{"), ("empty", ""), ("json array", "[]"), ("json null", "null"), ("json number", "5"),
           ("missing used_percentage", {"resets_at": fut, "observed_at": NOW}), ("missing resets_at", {"used_percentage": 5, "observed_at": NOW}),
           ("missing observed_at", {"used_percentage": 5, "resets_at": fut}),
           ("used as text", meter("5")), ("used as bool", meter(True)), ("used null", meter(None)), ("used negative", meter(-1)),
           ("used over 100", meter(100.5)), ("used NaN", '{"used_percentage": NaN, "resets_at": %d, "observed_at": %d}' % (fut, NOW)),
           ("used infinity", '{"used_percentage": Infinity, "resets_at": %d, "observed_at": %d}' % (fut, NOW)),
           ("resets_at as text", meter(5, resets="soon")), ("resets_at zero", meter(5, resets=0)), ("resets_at negative", meter(5, resets=-5)),
           ("observed_at as text", meter(5, observed="now")), ("observed_at zero", meter(5, observed=0)), ("nested object", {"seven_day": meter(5)}))
    for label, m in bad:
        go("malformed (%s) refuses" % label, m, "graph", "Write", {"file_path": own("graph")}, 2, has=["usage meter is malformed"])
    go("malformed meter still allows a letter", "\x00not json{", "graph", "Write", {"file_path": P("correspondence/orchestrator/malformed.md")}, 0)
    # a meter file that is a directory, or unreadable, is malformed, not a crash
    d = os.path.join(ROOT, USAGE, "meter.json")
    os.remove(d)
    os.mkdir(d)
    got, err = drive("graph", {"tool_name": "Write", "tool_input": {"file_path": own("graph")}, "cwd": ROOT}, extra=["--now", str(NOW)])
    record("usage: a meter that is a directory refuses, not a crash", got == 2 and "[USAGE_GATE]" in err, err)
    os.rmdir(d)
    set_meter(ROOT, baseline, None)

    # the threshold is the owner's file
    w = lambda name, m, t, code, **kw: go(name, m, "graph", "Write", {"file_path": own("graph")}, code, threshold=t, **kw)
    w("default is 87: 86 allows with no threshold file", meter(86), None, 0)
    w("default is 87: 87 refuses with no threshold file", meter(87), None, 2)
    w("a lower threshold takes effect", meter(60), "50\n", 2, has=["60%"])
    w("a higher threshold takes effect", meter(95), "97", 0)
    w("threshold 1 gates at once (the live check)", meter(5), "1", 2)
    w("threshold with whitespace", meter(60), "  50  \n", 2)
    w("threshold 100 gates only at 100", meter(100), "100", 2)
    w("threshold 100 allows 99", meter(99), "100", 0)
    for label, t in (("empty", ""), ("text", "ninety"), ("zero", "0"), ("negative", "-5"), ("over 100", "150"), ("NaN", "nan"), ("infinity", "inf")):
        w("a %s threshold falls back to 87: 86 allows" % label, meter(86), t, 0)
        w("a %s threshold falls back to 87: 88 refuses" % label, meter(88), t, 2)

    # a fence whose gate module is missing refuses writes (fail closed) and still lets reads through
    c = clone("no_usage_gate")
    os.remove(os.path.join(c, "write_fence", "usage_gate.py"))
    h = os.path.join(c, "write_fence", "hook.py")
    got, err = drive("graph", {"tool_name": "Write", "tool_input": {"file_path": own("graph")}, "cwd": ROOT}, hook=h)
    record("usage: missing gate module refuses a write", got == 2 and "FAIL_CLOSED" in err, err)
    got, err = drive("graph", {"tool_name": "Read", "tool_input": {"file_path": own("graph")}, "cwd": ROOT}, hook=h)
    record("usage: missing gate module still lets a read through", got == 0, err)
    bad_policy = os.path.join(SB, "no_gate_policy.json")
    open(bad_policy, "w").write(json.dumps({k: v for k, v in POLICY.items() if k != "usage_gate"}))
    got, err = drive("graph", {"tool_name": "Read", "tool_input": {"file_path": own("graph")}, "cwd": ROOT}, extra=["--policy", bad_policy])
    record("usage: a policy without usage_gate fails closed", got == 2 and "FAIL_CLOSED" in err, err)

    # the wrapper Claude Code runs, with the meter removed from the wrapper's root
    set_meter(SB, None, None)
    d = clone("gate_wrapper")
    got, err = through_wrapper(d, {"tool_name": "Write", "tool_input": {"file_path": os.path.join(SB, "x", "f.txt")}, "cwd": SB})
    record("usage: wrapper refuses a write with no meter", got == 2 and "[USAGE_GATE]" in err, err)
    got, err = through_wrapper(d, {"tool_name": "Read", "tool_input": {"file_path": "/etc/hostname"}, "cwd": SB})
    record("usage: wrapper lets a read through with no meter", got == 0, err)
    set_meter(SB, baseline, None)

    statusline_and_status()


def statusline_and_status():
    """The meter's writer and the orchestrator's reader, against a temporary meter file."""
    script = os.path.join(FENCE, "statusline_meter.py")
    status = os.path.join(FENCE, "meter_status.py")
    target = os.path.join(SB, "statusline_meter.json")

    def run(doc, raw=None, file=target):
        env = dict(os.environ, ELIOT_METER_FILE=file)
        r = subprocess.run([sys.executable, script], input=raw if raw is not None else json.dumps(doc), capture_output=True, text=True, env=env, timeout=60)
        return r

    def stored(file=target):
        try:
            return json.load(open(file))
        except (OSError, ValueError):
            return None

    def reading(used, resets):
        return {"rate_limits": {"seven_day": {"used_percentage": used, "resets_at": resets}}, "model": {"id": "x"}}

    fut = NOW + 86400
    r = run(reading(42.5, fut))
    m = stored()
    record("statusline: writes the reading", r.returncode == 0 and m and m["used_percentage"] == 42.5 and m["resets_at"] == fut
           and isinstance(m["observed_at"], (int, float)) and m["observed_at"] > 1_700_000_000, r.stderr + r.stdout)
    record("statusline: prints a short status line", r.stdout.strip() == "week 42%", r.stdout)
    record("statusline: leaves no temp file behind", [f for f in os.listdir(SB) if f.startswith(".meter.")] == [])
    os.remove(target)
    for label, doc, raw in (("no rate_limits", {"model": {}}, None), ("rate_limits without seven_day", {"rate_limits": {"five_hour": {}}}, None),
                            ("seven_day not an object", {"rate_limits": {"seven_day": 5}}, None), ("used as text", reading("5", fut), None),
                            ("used over 100", reading(150, fut), None), ("used a bool", reading(True, fut), None),
                            ("resets_at missing", {"rate_limits": {"seven_day": {"used_percentage": 5}}}, None), ("garbage stdin", None, "\x00{{{"),
                            ("empty stdin", None, ""), ("json array", [1], None), ("json null", None, "null")):
        r = run(doc, raw)
        record("statusline: %s writes nothing and exits 0" % label, r.returncode == 0 and stored() is None and "Traceback" not in r.stderr, r.stderr + r.stdout)
    # an unwritable target is not an error to the session
    r = run(reading(5, fut), file=os.path.join(SB, "no_such_dir", "a", "b", "meter.json")) if False else run(reading(5, fut), file="/proc/forbidden/meter.json")
    record("statusline: an unwritable target still exits 0 with no traceback", r.returncode == 0 and "Traceback" not in r.stderr, r.stderr)
    # merging: a stale lower reading of the same window cannot lift a gate that was just set
    run(reading(90, fut))
    run(reading(70, fut))
    record("statusline: a lower reading of the same window is ignored while the higher one is fresh", stored() and stored()["used_percentage"] == 90, str(stored()))
    run(reading(95, fut))
    record("statusline: a higher reading replaces", stored()["used_percentage"] == 95, str(stored()))
    old = dict(stored(), observed_at=NOW - 10_000_000)
    json.dump(old, open(target, "w"))
    run(reading(40, fut))
    record("statusline: a lower reading replaces once the higher one is old", stored()["used_percentage"] == 40, str(stored()))
    run(reading(95, fut))
    run(reading(10, fut + 7 * 86400))
    record("statusline: a new window replaces at once", stored()["used_percentage"] == 10 and stored()["resets_at"] == fut + 7 * 86400, str(stored()))
    run(reading(99, fut))
    record("statusline: a reading of an older window is ignored", stored()["used_percentage"] == 10, str(stored()))
    json.dump({"garbage": 1}, open(target, "w"))
    run(reading(33, fut))
    record("statusline: a malformed existing meter is replaced", stored()["used_percentage"] == 33, str(stored()))

    def st(m, t=None, now=NOW, root=os.path.join(SB, "status_root")):
        set_meter(root, m, t)
        r = subprocess.run([sys.executable, status, "--root", root, "--now", str(now)], capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout

    mm = lambda used, resets=fut: {"used_percentage": used, "resets_at": resets, "observed_at": NOW - 5}
    code, out = st(mm(10))
    record("status: well below the threshold goes", code == 0 and out.startswith("OK ") and "routing=go" in out, out)
    code, out = st(mm(81.9))
    record("status: just under threshold minus 5 goes", code == 0, out)
    code, out = st(mm(82))
    record("status: threshold minus 5 holds routing", code == 3 and "routing=HOLD" in out and out.startswith("OK "), out)
    code, out = st(mm(87))
    record("status: at the threshold is gated and holds", code == 3 and out.startswith("GATED "), out)
    code, out = st(mm(95, resets=NOW - 1))
    record("status: a reset window goes", code == 0, out)
    code, out = st(mm(60), "50")
    record("status: reads the owner's threshold (50 holds at 45 and over)", code == 3 and out.startswith("GATED "), out)
    code, out = st(None)
    record("status: no meter holds", code == 3 and out.startswith("MISSING "), out)
    code, out = st("garbage")
    record("status: a malformed meter holds", code == 3 and out.startswith("MALFORMED "), out)


def also_repos():
    """A second repository an agent owns (the fleet monitor site, owned by pipelines). Driven by a policy of its own, so the
    mechanism is tested whether or not the live policy uses it yet."""
    owner = "pipelines"
    pol = dict(POLICY, agents={a: dict(e) for a, e in POLICY["agents"].items()})
    pol["agents"][owner]["also_repos"] = ["monitor"]
    path = os.path.join(SB, "also_repos_policy.json")
    json.dump(pol, open(path, "w"))
    orch = POLICY["orchestrator"]

    def X(name, agent, target, code, rule=None, pol_path=path):
        payload = {"tool_name": "Write", "tool_input": {"file_path": P(target), "content": "y"}, "cwd": ROOT, "scratchpad_dir": SCRATCH}
        got, err = drive(agent, payload, extra=["--policy", pol_path])
        first = err.splitlines()[0] if err else ""
        ok = got == code and (code != 2 or rule is None or "[%s]" % rule in first)
        record("also_repos: %s [%s]" % (name, agent), ok, "exit %s want %s; %s" % (got, code, err))

    X("owner writes the second repository", owner, "monitor/SPEC.md", 0)
    X("owner writes a new directory in it", owner, "monitor/src/app.py", 0)
    X("owner still writes its first repository", owner, AGENTS[owner] + "/notes.md", 0)
    X("a name that only shares the prefix is refused", owner, "monitor_x/f.md", 2, "OUT_OF_LANE")
    for other in AGENTS:
        if other not in (owner, orch):
            X("another agent may not write the second repository", other, "monitor/SPEC.md", 2, "OUT_OF_LANE")
    X("the orchestrator may not write its code", orch, "monitor/src/x.py", 2, "OUT_OF_LANE")
    X("the orchestrator may edit its settings", orch, "monitor/.claude/settings.json", 0)
    X("the orchestrator may edit its CLAUDE.md", orch, "monitor/CLAUDE.md", 0)
    X("the owner may not write another agent's repository", owner, AGENTS["graph"] + "/notes.md", 2, "OUT_OF_LANE")
    # the message names the second repository, so a refused write says where the lane is
    got, err = drive(owner, {"tool_name": "Write", "tool_input": {"file_path": P("monitor_x/f.md"), "content": "y"}, "cwd": ROOT,
                             "scratchpad_dir": SCRATCH}, extra=["--policy", path])
    record("also_repos: the refusal names the second repository", got == 2 and os.path.join(ROOT, "monitor") in err, err)
    # a malformed also_repos is refused at policy load
    bad = os.path.join(SB, "also_repos_bad.json")
    for label, value in (("a string", "monitor"), ("an empty entry", [""]), ("a number", [5]), ("an object", {"a": "b"})):
        broken = dict(pol, agents={a: dict(e) for a, e in pol["agents"].items()})
        broken["agents"][owner]["also_repos"] = value
        json.dump(broken, open(bad, "w"))
        got, err = drive("graph", {"tool_name": "Write", "tool_input": {"file_path": P(AGENTS["graph"] + "/notes.md"), "content": "y"},
                                   "cwd": ROOT, "scratchpad_dir": SCRATCH}, extra=["--policy", bad])
        record("also_repos: malformed (%s) fails closed" % label, got == 2 and "FAIL_CLOSED" in err, err)


def managed():
    """WO-60: the fence as a managed-settings hook. One hook for every session on the machine, so the agent is found from the
    session itself (CLAUDE_PROJECT_DIR, else the project slug in transcript_path), never from --agent, and a session in no lane
    passes through untouched."""
    def M(name, project, target, code, rule=None, cwd=None, transcript=None, extra=None, policy_path=None, set_project=True):
        payload = {"tool_name": "Write", "tool_input": {"file_path": P(target), "content": "y"}, "cwd": cwd or ROOT, "scratchpad_dir": SCRATCH}
        if transcript:
            payload["transcript_path"] = transcript
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        env["HOME"] = HOME
        if set_project and project is not None:
            env["CLAUDE_PROJECT_DIR"] = project
        argv = [sys.executable, os.path.join(FENCE, "hook.py"), "--managed", "--eliot-root", ROOT, "--tmp-dir", TMP] + (extra or [])
        if policy_path:
            argv += ["--policy", policy_path]
        r = subprocess.run(argv, input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=60)
        first = r.stderr.splitlines()[0] if r.stderr else ""
        ok = r.returncode == code and (code != 2 or rule is None or "[%s]" % rule in first)
        record("managed: %s" % name, ok, "exit %s want %s; %s" % (r.returncode, code, r.stderr))

    g, i = AGENTS["graph"], AGENTS["inspector"]
    M("the agent is found from the project directory: own repo allowed", P(g), g + "/notes.md", 0)
    M("the agent is found from the project directory: another repo refused", P(g), i + "/notes.md", 2, "OUT_OF_LANE")
    M("a project directory below the repo is still that agent", P(g + "/sub/deeper"), g + "/notes.md", 0)
    M("a project directory below the repo is refused out of lane", P(g + "/sub/deeper"), i + "/notes.md", 2, "OUT_OF_LANE")
    M("a working directory that drifted out of the repo does not change the agent", P(g), i + "/notes.md", 2, "OUT_OF_LANE", cwd=P(i))
    M("a working directory outside every repo does not unfence the agent", P(g), i + "/notes.md", 2, "OUT_OF_LANE", cwd=SB)
    M("the orchestrator is found too", P(AGENTS["orchestrator"]), AGENTS["orchestrator"] + "/notes.md", 0)
    M("the orchestrator keeps its privilege over other roots", P(AGENTS["orchestrator"]), ROOTS + "/inspector.md", 0)
    M("a session in no lane passes through (the ELIOT root, a design session)", ROOT, i + "/notes.md", 0)
    M("a session in no lane passes through (a directory elsewhere)", SB, i + "/notes.md", 0)
    M("a directory that only shares a repo's prefix is in no lane", P(g + "_other"), i + "/notes.md", 0)
    M("no project directory and no transcript is in no lane", None, i + "/notes.md", 0)
    slug_g = P(g).replace("/", "-").replace("_", "-")
    M("without CLAUDE_PROJECT_DIR the project slug in transcript_path finds the agent: refused", None, i + "/notes.md", 2, "OUT_OF_LANE",
      transcript=os.path.join(HOME, ".claude", "projects", slug_g, "s.jsonl"))
    M("without CLAUDE_PROJECT_DIR the project slug in transcript_path finds the agent: allowed", None, g + "/notes.md", 0,
      transcript=os.path.join(HOME, ".claude", "projects", slug_g, "s.jsonl"))
    M("a transcript slug below the repo is still that agent", None, i + "/notes.md", 2, "OUT_OF_LANE",
      transcript=os.path.join(HOME, ".claude", "projects", slug_g + "-sub", "s.jsonl"))
    M("a transcript slug of an unrelated directory is in no lane", None, i + "/notes.md", 0,
      transcript=os.path.join(HOME, ".claude", "projects", "-somewhere-else", "s.jsonl"))
    M("CLAUDE_PROJECT_DIR wins over transcript_path", P(g), i + "/notes.md", 2, "OUT_OF_LANE",
      transcript=os.path.join(HOME, ".claude", "projects", "-somewhere-else", "s.jsonl"))
    # an agent's second repository (also_repos) is found as that agent's
    pol = dict(POLICY, agents={a: dict(e) for a, e in POLICY["agents"].items()})
    pol["agents"]["pipelines"]["also_repos"] = ["monitor"]
    path = os.path.join(SB, "managed_also_repos_policy.json")
    json.dump(pol, open(path, "w"))
    M("a session in an also_repos directory is that agent: own lane allowed", P("monitor"), "monitor/SPEC.md", 0, policy_path=path)
    M("a session in an also_repos directory is that agent: another repo refused", P("monitor"), i + "/notes.md", 2, "OUT_OF_LANE", policy_path=path)
    # exactly one of --agent and --managed
    for label, args in (("neither", []), ("both", ["--agent", "graph", "--managed"])):
        r = subprocess.run([sys.executable, os.path.join(FENCE, "hook.py")] + args + ["--eliot-root", ROOT],
                           input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": P(i + "/notes.md"), "content": "y"}}),
                           capture_output=True, text=True, env=dict(os.environ, HOME=HOME), timeout=60)
        record("managed: %s of --agent and --managed fails closed" % label, r.returncode == 2 and "FAIL_CLOSED" in r.stderr, r.stderr)
    # --agent still works as before (the per-agent hooks stay until they are removed)
    got, err = drive("graph", {"tool_name": "Write", "tool_input": {"file_path": P(i + "/notes.md"), "content": "y"}, "cwd": ROOT, "scratchpad_dir": SCRATCH})
    record("managed: --agent NAME still works", got == 2 and "[OUT_OF_LANE]" in err, err)


def main():
    build()
    try:
        for group in (lanes, prohibitions, memory, tricks, reads, fail_closed_direct, wrapper, usage_gate, daemons, also_repos, managed):
            group()
    finally:
        shutil.rmtree(SB, ignore_errors=True)
    print("write_fence suite: %d checks, %d failed" % (results, len(failures)))
    for f in failures:
        print("FAIL:", f)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
