"""generated_record.py -- v17.7 (K4): the kit's record of every generated file installed. Standard library only.

<tools_dir>/fleet/generated-files.jsonl, outside every agent's lanes (no agent writes tools_dir): one JSON line per
install, appended by `factory table install` (bin/factorytable.py), never edited. A new install to the same path adds a
line; the last line for a path is its state, the earlier ones its history.

    {"at", "repository", "path", "file", "source_page", "source_version", "source_digest"}

Read by the write fence (an installed file is closed to every agent; when the record cannot be read the fence fails
closed), by `factory table check` and by `factory check vault` (a changed table, K6).
"""
import json
import os

NAME = "generated-files.jsonl"
FIELDS = ("at", "repository", "path", "file", "source_page", "source_version", "source_digest")


class Unreadable(Exception):
    """The record is there and cannot be read: whoever needs it must not guess."""


def path(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "fleet", NAME)


def rows(config):
    """-> every row, oldest first; [] when there is no record. Raises Unreadable."""
    try:
        with open(path(config), encoding="utf-8") as handle:
            text = handle.read()
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError) as e:
        raise Unreadable("%s: %s" % (path(config), e))
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            raise Unreadable("%s:%d is not a JSON line" % (path(config), n))
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) for k in FIELDS):
            raise Unreadable("%s:%d lacks a field" % (path(config), n))
        out.append(row)
    return out


def current(config, copies=True):
    """-> {installed path: its last row}. Raises Unreadable. v2.0.0 (part 3): what stands in an order's own copy is recorded there, and
    where it stands in the space once the kit has merged it (bin/merging.py); a copy that is gone holds nothing. copies: False, none of them."""
    import order_copies
    out = {}
    for row in rows(config):
        if order_copies.under(row["path"], order_copies.top(config)) and not (copies and os.path.isdir(row["repository"])):
            continue
        out[row["path"]] = row
    return out


def append(config, row):
    p = path(config)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    line = json.dumps({k: row[k] for k in FIELDS}, ensure_ascii=False) + "\n"
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    with os.fdopen(fd, "a", encoding="utf-8") as handle:
        handle.write(line)
