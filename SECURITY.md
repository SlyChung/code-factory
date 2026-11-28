# Security

The kit's safety rests on a few parts: the write fence and the read hook that keep each agent in its lane
(`hooks/write_fence/`, `hooks/read_fence/`, and the dispatcher that runs them, `hooks/dispatch/`), the other hooks
in `hooks/`, the run console that shows the owner each command before it runs (`bin/fleetruns.py`,
`bin/fleetconsole.py`), and the dashboard, which can file and answer the owner's mail (`monitor/`). The factory's MCP server
(`factory_mcp/`) serves a factory's mail to a chat session.

## Reporting a weakness

If you find a way past the fence or the hooks, a way to make the console or a factory run something its owner did
not approve, or a way into the dashboard or the MCP server, **report it privately**, through GitHub's private
vulnerability reporting: the repository's **Security** tab, then **Report a vulnerability**. Please do not open a
public issue or pull request for it.

Say what you did, what happened, and the release (`CHANGELOG.md`) or commit you tried it on. A command or a small
toy factory that shows it is the most useful thing you can send.

## What to expect

This is a personal project, kept by one person. A report is read and answered as soon as it can be, and a fix
ships as a new release with a CHANGELOG entry that says what it closes. There is no bounty.

## What is known

Most release entries in the CHANGELOG have a section on what no hook enforces: rules an agent's charter carries,
because a hook reads only command text and cannot see them. Those are documented limits, not new findings, though a
way to enforce one is welcome as an ordinary issue.
