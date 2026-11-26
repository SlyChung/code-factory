# Contributing

Issues are welcome: a bug, something the docs say that is not so, or a question about how a part works. Please
include the release (`CHANGELOG.md`) and what you ran.

**Talk before a pull request.** The kit runs one factory and changes by briefs the owner writes, so open an issue
first and say what you would change and why. A pull request nobody asked for may be closed even when it is good.
A weakness in the fence, the hooks or the dashboard goes through [SECURITY.md](SECURITY.md), not an issue.

## The rules a change meets

They are in [CLAUDE.md](CLAUDE.md), which is also what a Claude Code session working here reads first. In short:

- **Tests first.** Every change in behaviour comes with a test that fails on the code before it. Every hook and every
  command has tests.
- **Real counts.** Run every suite (the README's Tests section) as an ordinary user, not root, and report the real
  exit codes and counts, naming every skip. Red is not committed.
- **Generic means generic.** No project's name, path, person, host or address goes in the kit's folders; anything
  project-specific is a setting in `factory.toml`. `tests/test_agents.py` checks the folders against the
  deny-list.
- **Small commits** that name their paths, one dated line for each finished step in `docs/build/PROGRESS.md`, and a
  `CHANGELOG.md` entry for a release.
- **Caps:** a charter under 1,500 words; a method page or the mail protocol under 2,000.

The kit's own tools need Python 3.11+ and the standard library only. What runs inside a project's repositories
(`testing/`) stays on Python 3.10.

By contributing you agree that your contribution is licensed under the [MIT licence](LICENSE).
