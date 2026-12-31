# Toyworks: a factory to try the kit on

Toyworks is a factory of four agents (a vault, a planner, an inspector and one trade, `workshop`)
around two tiny repositories: `widgets` reads an invented catalog, and `gadgets` prices lists of parts.
Every name and number here is invented. Follow this page top to bottom. The `sh` blocks are exactly what
the kit's test `tests/test_toy_factory.py` runs, so they work as written.

You need Python 3.11+, git and tmux; Claude Code to start the agents; conda, which
the kit makes each trade's environment with. Run everything from your own shell, not from inside a Claude Code session:
the factory commands refuse to run inside one.

## 1. Install the command

`KIT` is where you cloned the kit. `install.sh` puts one command, `factory`, on your PATH: a link to the
kit's `bin/factory`, in `~/.local/bin` unless you say otherwise. Nothing else is installed.

```sh
"$KIT/install.sh"
export PATH="$HOME/.local/bin:$PATH"
```

The second line is only for a shell that doesn't already have `~/.local/bin` on its PATH; `install.sh`
tells you when it doesn't.

## 2. Copy the project out of the kit

The project is its own tree, never inside the kit.

```sh
cp -R "$KIT/examples/toy-factory" toyworks
cd toyworks
```

## 3. Make the two repositories

Each component is its own git repository inside its trade's folder.

```sh
for repo in workshop/widgets workshop/gadgets; do
  git -C "$repo" init -q -b main
  git -C "$repo" add .
  git -C "$repo" -c user.name=Owner -c user.email=owner@example.invalid commit -q -m "first commit"
  (cd "$repo" && python3 -m unittest -q)
done
```

## 4. Set up the factory

```sh
factory init --yes
```

Without `--yes`, `factory init` asks seven questions, each with its answer in brackets: Enter takes it.

| Question | Default |
| --- | --- |
| project name | this folder's name, `toyworks` |
| owner name (you) | `git config user.name`, else your login |
| owner mailbox | the owner name, lowercased |
| vault folder | `vault` |
| factory folder | `factory` |
| mail folder | `mail` |
| timezone | the machine's |

Then it prints the whole plan and asks `Create? [Y/n]`. It writes `factory/factory.toml`, the whole
configuration, and the three agents every factory has. Each agent gets a `CLAUDE.md` (one line importing its
overlay), a `.claude/settings.json` and a mailbox in `mail/`. Each also gets an overlay page in the vault,
`vault/_roots/<agent>.md`, which imports the kit's charter for its type. The vault lives in `vault/`; the
planner and the inspector in `factory/`. `factory init` never overwrites a file: run it again and it
makes only what is missing.

## 5. Add the trade

A trade is added with one command, run from its folder: the folder is the trade's, and its name is the
trade's name. The command also gives each repository under it a component page and writes the new agent into
`factory/factory.toml`. The vault gets a letter about it.

```sh
cd workshop
factory new trade --yes
factory new trade --yes --apply
factory status
cd ..
```

Without `--yes` it shows the name and the folder it took and asks before going on. Without `--apply` it is
a dry run: it prints every step and changes nothing. Every `factory` command finds the factory from any
folder inside the project.

Each repository is now a **space**, a table `[spaces.<name>]` in `factory/factory.toml`. The kit merges an order's work only once
the space's own tests pass on it, so say what runs them:

```sh
awk '{ print } /^\[spaces\./ { print "test = \"python3 -m pytest -q -p factory_req\"" }' factory/factory.toml > factory.toml.new
mv factory.toml.new factory/factory.toml
cat > versions.toml <<'END'
[libraries]
pytest = "8.4.2"
[rooms]
workshop = ["pytest"]
END
factory status
```

That is pytest with the kit's plugin, which keeps a suite green while a test waits for its code (`method/testing.md`).
`versions.toml` lists the libraries `workshop`'s first environment is built with; from then on the kit writes it.

Now fill in what is yours: what each overlay says the agent owns (`vault/_roots/*.md`), and the two
component pages (`workshop/*/CLAUDE.md`). The vault agent can do it for you once it runs.
Commit each page on its repository's branch: an order's copy is made from the branch, and `factory check` names a page that is not on it.

## 6. Put up the fence

The write fence keeps each agent in its own lane. It is a hook in Claude Code's **managed settings**, which
no agent can edit, so installing it needs `sudo`, from a release of the kit:

```text
factory apply kit vN        # vN: the newest release in the kit's CHANGELOG.md
```

That checks out the release, copies its hooks into `_tools/hooks/` (Toyworks' own fence, which stays at this
release until you apply another), and registers Toyworks in the machine's registry of factories,
`/usr/local/lib/code-factory/factories.json`. The managed settings get one entry, the same for every factory
on the machine: a small dispatcher that finds which factory a session belongs to from its project folder and
runs that factory's fence. A second factory on the same machine registers the same way and never changes
Toyworks' entry; two factories can't share a slug or nest one root in the other. The command shows every
change and asks before any (`docs/upgrade-toml.md`). Until the fence is installed, nothing stops an agent
writing outside its lane: try the agents only on a machine where that doesn't matter.

## 7. Start it

```text
factory up
factory attach vault        # the tmux session toyworks-vault
```

Each agent runs in its own tmux session, named after the project: `toyworks-vault`, `toyworks-workshop`
(`launcher.session_prefix` in `factory.toml`), so a second factory's `vault` never collides with this one. Give the factory its first goal as a letter to the vault, by the
protocol in `$KIT/mail/PROTOCOL.md` (the templates are in `$KIT/mail/templates/`), for example: "a
`widgets` function that lists every part lighter than a given weight". The vault writes it into the spec; the
kit starts the planner, which puts the task on the board with `workshop`'s work orders; the inspector accepts the
tests before the code, and calls the task done. `factory down` stops them all.
