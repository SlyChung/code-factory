"""mcpsettings.py -- the review of #40, item 1: `factory mcp settings [--from <mailroom.json>]`, the owner's.

The old hand-installed service kept what factory.toml did not: its address, the names a tunnel serves it under, its
file roots, its timezone and its project's name in mailroom.json, its secret in its environment file. This reads the old
settings file and prints the `[mcp]` table to paste in place of `[mailroom]`, and what is not a setting there: the
secret line for the secret file and the timezone; and (v19) the project's old name as `name`, so the chats keep calling
it as before. It writes nothing.
"""
import argparse
import json
import os


def lib():
    import fleetlib
    return fleetlib


def _toml(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "[%s]" % ", ".join(_toml(v) for v in value)
    return json.dumps(str(value))


def table(config, old, project, name=None):
    """The lines of the [mcp] table: the old file's address and names, the project's file roots, the old table's keys."""
    m = config.mcp
    lines = ["[mcp]", "host = %s" % _toml(old.get("host", m["host"])), "port = %s" % _toml(old.get("port", m["port"])),
             "public_hosts = %s" % _toml(old.get("public_hosts", m["public_hosts"]))]
    for key in ("senders", "poke_skip", "vault_exclude"):
        lines.append("%s = %s" % (key, _toml(m[key])))
    if name != config.slug:          # v19 (K1): the chats keep calling it by the name they use
        lines.append("name = %s" % _toml(name))
    roots = dict(m["file_roots"])
    roots.update({k: str(v) for k, v in (project.get("file_roots") or {}).items()})
    if roots:
        lines.append("file_roots = {%s}" % ", ".join("%s = %s" % (k, _toml(v)) for k, v in sorted(roots.items())))
    return lines


def mcp_body(argv, ctx):
    parser = argparse.ArgumentParser(prog="factory mcp", description="The factory's MCP server: the owner's.")
    sub = parser.add_subparsers(dest="action", required=True)
    settings = sub.add_parser("settings", help="print the [mcp] table from the old mailroom.json; writes nothing")
    settings.add_argument("--from", dest="source", default=os.environ.get("MAILROOM_CONFIG", "mailroom.json"))
    args = parser.parse_args(argv)
    config = lib().config()
    path = os.path.abspath(os.path.expanduser(args.source))
    try:
        with open(path, encoding="utf-8") as h:
            old = json.load(h)
    except (OSError, ValueError) as problem:
        lib().refuse("cannot read the old settings file %s (%s): name it with --from" % (path, type(problem).__name__))
    projects = old.get("projects") or {}
    mine = [(name, p) for name, p in projects.items() if isinstance(p, dict)
            and os.path.realpath(os.path.expanduser(str(p.get("factory", "")))) == os.path.realpath(config.path)]
    if not mine and len(projects) == 1:
        mine = list(projects.items())
    if not mine:
        lib().refuse("%s serves no project whose factory is %s" % (path, config.path))
    name, project = mine[0]
    print("# In %s, in place of the [mailroom] table:" % config.path)
    print()
    print("\n".join(table(config, old, project, name)))
    print()
    secret = config.at_root(config.mcp["secret_file"])
    print("# The secret: the line MAILROOM_SECRET=... from the old service's environment file, renamed, in")
    print("# %s (0600, never committed):" % secret)
    print("#   FACTORY_MCP_SECRET=<the same value>")
    if old.get("timezone") and old["timezone"] != config.timezone:
        print("# The old file dated letters in %s; the server now uses project.timezone (%s)." % (old["timezone"],
                                                                                                   config.timezone))
    if name != config.slug:
        print("# The project keeps its name, %r (name =): the chats call it as before." % name)
