# Toyworks: a factory to try the kit on

Toyworks is a factory of four agents (a vault, an orchestrator, an inspector and one trade, `workshop`)
around two tiny repositories: `widgets` reads an invented catalog, and `gadgets` prices lists of parts.
Every name and number here is invented. Follow this page top to bottom. The `sh` blocks are exactly what
the kit's test `tests/test_toy_factory.py` runs, so they work as written.

You need Python 3.11+, git and tmux; Claude Code to start the agents; conda only if an agent declares an
environment (these two don't). Run everything from your own shell, not from inside a Claude Code session:
the factory commands refuse to run inside one.

## 1. Copy it out of the kit

The factory is its own tree, beside the kit, never inside it. `KIT` is where you cloned the kit.

```sh
cp -R "$KIT/examples/toy-factory" toyworks
cd toyworks
export FACTORY_TOML="$PWD/factory.toml"
```

`factory.toml` is the whole configuration: the project, the owner (you), where the vault and the mail
live, and one table per agent. `root = "."` means the folder holding the file.

## 2. Make the two repositories

Each component is its own git repository inside its trade's folder.

```sh
for repo in workshop/widgets workshop/gadgets; do
  git -C "$repo" init -q
  git -C "$repo" add .
  git -C "$repo" -c user.name=Owner -c user.email=owner@example.invalid commit -q -m "first commit"
  (cd "$repo" && python3 -m unittest -q)
done
```

## 3. Render the agents

`factory-init` writes each agent's `CLAUDE.md` (one line importing its overlay), its
`.claude/settings.json`, its mailbox and its overlay page in the vault (`vault/_roots/<agent>.md`, which
imports the kit's charter for its type). It is a dry run until `--apply`, and it never overwrites a file.

```sh
"$KIT/bin/factory-init"
"$KIT/bin/factory-init" --apply
```

## 4. Add the trade

A trade is added with one command, which also gives each repository under it a component page and writes
the new agent into `factory.toml`. The vault and the orchestrator each get a letter about it.

```sh
"$KIT/bin/fleet-agent-new" trade workshop --dir workshop
"$KIT/bin/fleet-agent-new" trade workshop --dir workshop --apply
"$KIT/bin/factory-up" status
```

Now fill in what is yours: what each overlay says the agent owns (`vault/_roots/*.md`), and the two
component pages (`workshop/*/CLAUDE.md`). The vault agent can do it for you once it runs.

## 5. Put up the fence

The write fence keeps each agent in its own lane. It is a hook in Claude Code's **managed settings**, which
no agent can edit, so installing it needs `sudo`, once, from a release of the kit:

```text
"$KIT/bin/fleet-apply" kit vN        # vN: the newest release in the kit's CHANGELOG.md
```

That checks out the release, shows the managed settings it will install and asks before anything changes
(`docs/upgrade-toml.md`). Until the fence is installed, nothing stops an agent writing outside its lane: try
the agents only on a machine where that doesn't matter.

## 6. Start it

```text
"$KIT/bin/factory-up" up
tmux attach -t vault
```

Each agent runs in its own tmux session. Give the factory its first goal as a letter to the vault, by the
protocol in `$KIT/mail/PROTOCOL.md` (the templates are in `$KIT/mail/templates/`), for example: "a
`widgets` function that lists every part lighter than a given weight, with tests". The vault turns it into
a task for the orchestrator, the orchestrator into a work order for `workshop`, and the inspector samples
what merges. `"$KIT/bin/factory-up" down` stops them all.
