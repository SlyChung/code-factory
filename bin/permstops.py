"""permstops.py -- v18.5 (K4): a refused or waiting session, read for Health, the console and the owner's notice.

hooks/permission_record/record.py writes two owner files below <tools_dir>/watch/: permission-refusals.jsonl, a line
{t, agent, tool} for each tool call auto mode's classifier refused, and at-prompt.json, {agent: since} for each session
waiting at a permission prompt. No agent reads either (the read hook's OWNER_FILE). What this module gives back is
names, counts and times: never a tool's input.
"""
import json
import os
import time

REFUSALS = os.path.join("watch", "permission-refusals.jsonl")
PROMPTS = os.path.join("watch", "at-prompt.json")


def paths(config):
    tools = config.at_root(config.layout["tools_dir"])
    return os.path.join(tools, REFUSALS), os.path.join(tools, PROMPTS)


def day_of(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def clock(t):
    return time.strftime("%H:%M", time.localtime(t))


def refused_today(refusals, now):
    """{agent: [times]} of today's refusals."""
    out = {}
    try:
        with open(refusals, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if (isinstance(e, dict) and isinstance(e.get("t"), (int, float)) and isinstance(e.get("agent"), str)
                        and day_of(e["t"]) == day_of(now)):
                    out.setdefault(e["agent"], []).append(e["t"])
    except OSError:
        pass
    return out


def waiting(prompts):
    """{agent: since} of the sessions waiting at a permission prompt."""
    try:
        with open(prompts, encoding="utf-8") as handle:
            d = json.load(handle)
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    return {a: t for a, t in d.items() if isinstance(a, str) and isinstance(t, (int, float))}


def plural(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


def health_at(refusals, prompts, now):
    """Health's lines, one per agent with a refusal today or a prompt waiting: [{agent, tone, text}], by agent. A
    waiting session is stopped (red); refusals alone are amber. Nothing for an agent with neither."""
    refused, wait = refused_today(refusals, now), waiting(prompts)
    out = []
    for agent in sorted(set(refused) | set(wait)):
        parts = []
        if refused.get(agent):
            parts.append("%s today, the last at %s" % (plural(len(refused[agent]), "permission refusal",
                                                              "permission refusals"), clock(max(refused[agent]))))
        if agent in wait:
            parts.append("waiting at a permission prompt since %s" % clock(wait[agent]))
        out.append({"agent": agent, "tone": "red" if agent in wait else "amber",
                    "text": "%s: %s" % (agent, " · ".join(parts))})
    return out


def counts_at(refusals, prompts, now):
    """{waiting, refused, prompts}: the sessions waiting at a prompt, today's refusals, and the prompts themselves."""
    wait = waiting(prompts)
    return {"waiting": len(wait), "refused": sum(len(v) for v in refused_today(refusals, now).values()),
            "prompts": wait}


def counts(config, now):
    return counts_at(*paths(config), now)


def console_line(c):
    """The console's line, or None when there is nothing to count."""
    parts = []
    if c["waiting"]:
        parts.append("%s waiting at a permission prompt" % plural(c["waiting"], "session", "sessions"))
    if c["refused"]:
        parts.append("%s today" % plural(c["refused"], "permission refusal", "permission refusals"))
    return " · ".join(parts) or None


def notice_line(c):
    """The owner's notice: counts only, never an agent's name."""
    return "permission: %s waiting at a prompt, %s today" % (plural(c["waiting"], "session", "sessions"),
                                                            plural(c["refused"], "refusal", "refusals"))
