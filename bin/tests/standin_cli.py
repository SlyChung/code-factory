#!/usr/bin/env python3
"""A stand-in for the CLI's input, run in a real tmux pane (v20.3, K1). It draws the box as the CLI draws it (a rule,
the prompt `❯ ` and the text, a rule, a footer; an empty box shows a faint hint whose first letter is the reverse-video
cursor) and behaves as the fault does:

  paste      an Enter arriving within --paste-ms of the last text is a new line in the box, not a submission
  clear      `/clear` submitted begins a new session after --clear-ms; input arriving meanwhile is dropped; at the new
             session the SessionStart hook (--hook, a shell command given the hook's JSON on stdin) runs
  Ctrl+U     deletes from the end of the box to its line's start; on an empty line, the line break before it
  never      --never: Enter is taken as a new line always (a session that never submits)
  collapse   --collapse N: a box holding over N characters is drawn as the CLI draws a long paste, `[Pasted text #1]`
  name       --name NAME: the box's top rule carries the session's name at its right end, as `claude -n` draws it
             (v20.4, K1)
  unreadable --unreadable: the box is drawn with rules the kit cannot read (`━`), as a CLI release might draw it
  turn hook  --turn-hook CMD: each submission begins a turn, which the command is told of at once (record.py given a
             PostToolUse: the session's own sign that a turn started, v20.4 K2)

Each submission is one JSON line in --log: {"t", "text"}; each new session {"t", "session"}.
"""
import argparse
import json
import os
import select
import subprocess
import sys
import termios
import time
import tty

RULE = "─" * 60
HINT = "Try a prompt"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--log", required=True)
    p.add_argument("--paste-ms", type=float, default=150)
    p.add_argument("--clear-ms", type=float, default=800)
    p.add_argument("--hook", default="")
    p.add_argument("--never", action="store_true")
    p.add_argument("--collapse", type=int, default=0)
    p.add_argument("--name", default="")
    p.add_argument("--unreadable", action="store_true")
    p.add_argument("--turn-hook", default="")
    a = p.parse_args()
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    tty.setraw(fd)
    out = sys.stdout
    state = {"box": "", "last_text": 0.0, "clearing_until": 0.0, "transcript": [], "session": 1}

    def log(entry):
        with open(a.log, "a", encoding="utf-8") as h:
            h.write(json.dumps(dict(entry, t=time.time())) + "\n")

    def draw():
        rows = ["\x1b[2J\x1b[H"]
        for ln in state["transcript"][-8:]:
            rows.append(ln + "\r\n")
        rule = "━" * 60 if a.unreadable else RULE
        top = (rule[:-len(a.name) - 3] + " %s " % a.name + rule[:1]) if a.name else rule
        rows.append("\r\n" + top + "\r\n")
        if False:
            pass
        else:
            lines = state["box"].split("\n")
            if a.collapse and len(state["box"]) > a.collapse:
                lines = ["[Pasted text #1 +%d lines]" % (len(lines) - 1) if len(lines) > 1 else "[Pasted text #1]"]
            if state["box"] == "":
                rows.append("❯\xa0\x1b[7m%s\x1b[0;2m%s\x1b[0m\r\n" % (HINT[0], HINT[1:]))
            else:
                rows.append("❯\xa0" + lines[0] + ("\x1b[7m \x1b[0m" if len(lines) == 1 else "") + "\r\n")
                for i, ln in enumerate(lines[1:], 1):
                    rows.append("  " + ln + ("\x1b[7m \x1b[0m" if i == len(lines) - 1 else "") + "\r\n")
        rows.append(rule + "\r\n")
        rows.append("  \x1b[2m? for shortcuts\x1b[0m\r\n")
        out.write("".join(rows))
        out.flush()

    def submit():
        text = state["box"]
        state["box"] = ""
        if not text.strip():
            return
        log({"text": text})
        if a.turn_hook and text.split("\n")[0].split(" ")[0] != "/clear":
            subprocess.run(a.turn_hook, shell=True, input=json.dumps(
                {"hook_event_name": "PostToolUse", "tool_name": "Read"}).encode(), capture_output=True)
        state["transcript"].append("> " + text.replace("\n", " / "))
        if text.split("\n")[0].split(" ")[0] == "/clear":
            state["clearing_until"] = time.time() + a.clear_ms / 1000.0
            state["pending_session"] = True

    try:
        draw()
        while True:
            now = time.time()
            if state.get("pending_session") and now >= state["clearing_until"]:
                state["pending_session"] = False
                state["session"] += 1
                state["transcript"] = []
                log({"session": state["session"]})
                if a.hook:
                    subprocess.run(a.hook, shell=True, input=json.dumps(
                        {"hook_event_name": "SessionStart", "source": "clear"}).encode(), capture_output=True)
                draw()
            r, _, _ = select.select([fd], [], [], 0.05)
            if not r:
                continue
            data = os.read(fd, 4096)
            if not data:
                break
            now = time.time()
            if now < state["clearing_until"]:
                continue                          # dropped, as input sent while the CLI clears
            text = data.decode("utf-8", "replace")
            i = 0
            while i < len(text):
                ch = text[i]
                i += 1
                if ch == "\x1b":                  # an escape sequence: read past it
                    while i < len(text) and not text[i].isalpha() and text[i] != "~":
                        i += 1
                    i += 1
                    continue
                if ch in ("\r", "\n"):
                    if a.never or time.time() - state["last_text"] < a.paste_ms / 1000.0:
                        state["box"] += "\n"
                    else:
                        submit()
                elif ch == "\x15":                # Ctrl+U
                    b = state["box"]
                    if b.endswith("\n"):
                        state["box"] = b[:-1]
                    else:
                        state["box"] = b[:b.rfind("\n") + 1] if "\n" in b else ""
                elif ch == "\x03":
                    state["box"] = ""
                elif ch >= " " and ch != "\x7f":
                    state["box"] += ch
                    state["last_text"] = time.time()
            draw()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


if __name__ == "__main__":
    main()
