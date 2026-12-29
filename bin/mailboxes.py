"""mailboxes.py -- v18.7 (K2): `factory mailbox new <name> [--apply]`, the owner's.

A new mailbox for a chat that talks to the factory through its MCP server: the mailbox and its handled/, the name
allowed to sign ([mcp] senders, and poke_skip when that is written out, since a chat is never poked), and what the
owner tells the new chat. A dry run unless --apply. It is never an MCP tool: a session cannot make itself a mailbox.
"""
import argparse
import fnmatch
import os
import re
import sys

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")


def lib():
    import fleetlib
    return fleetlib


def section_bounds(lines, names=("mcp", "mailroom")):
    """(header index, end index) of the first of the tables named, or None."""
    for i, line in enumerate(lines):
        if line.strip() in ["[%s]" % n for n in names]:
            end = i + 1
            while end < len(lines) and not lines[end].lstrip().startswith("["):
                end += 1
            return i, end
    return None


def with_name(text, key, values):
    """factory.toml's text with `key = [...]` in the [mcp] (or [mailroom]) table set to values: its one line replaced,
    or a line added after the header. Everything else in the file is left as it was."""
    lines = text.split("\n")
    bounds = section_bounds(lines)
    if bounds is None:
        raise ValueError("no [mcp] table")
    start, end = bounds
    new = "%s = [%s]" % (key, ", ".join('"%s"' % v for v in values))
    for i in range(start + 1, end):
        if re.match(r"^\s*%s\s*=" % re.escape(key), lines[i]):
            if "]" not in lines[i]:
                raise ValueError("%s is written over several lines: add %r to it by hand" % (key, values[-1]))
            lines[i] = new
            return "\n".join(lines)
    lines.insert(start + 1, new)
    return "\n".join(lines)


def mailbox_body(argv, ctx):
    parser = argparse.ArgumentParser(prog="factory mailbox", description="A new mailbox for a chat: the owner's.")
    sub = parser.add_subparsers(dest="action", required=True)
    new = sub.add_parser("new", help="the mailbox, its handled/, and the name allowed to sign")
    new.add_argument("name")
    new.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    import factory_config
    import mailnames
    import fleetagent
    config = lib().config()
    name = args.name
    if not NAME_RE.match(name):
        lib().refuse("%r is not a mailbox name: lowercase letters, digits and _, starting with a letter or digit" % name)
    if not mailnames.SENDER_RE.fullmatch(name):
        lib().refuse("%s reads as a number of the board's (t2, wo7, q4): no letter could be signed with it; name it otherwise" % name)
    if name in config.agents:
        lib().refuse("%s is an agent's name: a chat gets a mailbox of its own" % name)
    if name == config.layout["runs"]:
        lib().refuse("%s is the run-request queue: not a chat's mailbox" % name)
    box = os.path.join(config.correspondence, name)
    if os.path.lexists(box):
        lib().refuse("%s is taken: %s exists" % (name, box))
    if name in (config.mailbox(stem) for stem in config.agents) or name == config.owner_mailbox:
        lib().refuse("%s is taken: it is a mailbox the factory already reads" % name)
    m = config.mcp
    if not m["enabled"]:
        lib().refuse("the factory runs no MCP server ([mcp] in factory.toml): a chat reaches the factory through it")
    steps = [("make %s and its handled/" % box,
              lambda: os.makedirs(os.path.join(box, "handled")),
              lambda: None if os.path.isdir(os.path.join(box, "handled")) else "not made")]
    allowed = [p for p in m["senders"] if fnmatch.fnmatchcase(name, p)]
    if allowed:
        steps.append(("%s may sign already ([mcp] senders: %s): factory.toml unchanged" % (name, allowed[0]),
                      lambda: None, lambda: None))
    else:
        with open(config.path, encoding="utf-8") as h:
            text = h.read()
        lines = text.split("\n")
        bounds = section_bounds(lines)
        explicit = bounds is not None and any(re.match(r"^\s*poke_skip\s*=", l) for l in lines[bounds[0] + 1:bounds[1]])
        try:
            text = with_name(text, "senders", list(m["senders"]) + [name])
            if explicit:
                text = with_name(text, "poke_skip", list(m["poke_skip"]) + [name])
        except ValueError as problem:
            lib().refuse(str(problem))

        def write(text=text):
            with open(config.path, "w", encoding="utf-8") as h:
                h.write(text)

        def check():
            got = factory_config.load(config.path).mcp
            return None if name in got["senders"] and (not explicit or name in got["poke_skip"]) else "not allowed to sign"
        steps.append(("%s added to [mcp] senders%s in factory.toml" % (name, " and poke_skip" if explicit else ""),
                      write, check))
    print("mailbox new %s" % name)
    fleetagent.run_steps(steps, args.apply)
    if args.apply:
        print()
        print("Tell the new chat, once its connector reaches this factory's MCP server:")
        print("  You are %s. Sign every letter as %s; your mailbox is %s (list_mail, mailbox=%s)." % (name, name, name, name))
        print("  Call status first. Letters follow mail/PROTOCOL.md; a reply goes to the sender's mailbox.")
