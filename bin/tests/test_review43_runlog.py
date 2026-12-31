#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 8: the run log kept the whole argv of every `factory board` command, so
`edit`'s new line and, from v19.2, the text of `ask`, `answer`, `stuck` and `rule` went there whole, and no free-text
field had a size.

Now a free-text field (a title, a requirement's sentence, an edited line, a question, an answer, what was tried, a
result, a denial's notes, a gap's text) is refused past `board.text_words` (300) words, saying so, and the run log
keeps a summary of the command: its words and IDs, each free text replaced by its word count. v19.2's forms too: each
text field (--question, --where, --why, a run's --command ...) is counted in place, the IDs kept.

    python3 -m unittest discover -s bin/tests -p 'test_review43_runlog.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as C  # noqa: E402

ORDER, QUESTION = "wo3", "q1"
SECRETISH = "the vault keeps its private aside here"       # stands for any text a person would not put in a log


class RunLog(C.Board):
    def setUp(self):
        super().setUp()
        b, v = self.board, self.vault
        b.add_order(v, "p1-t2-builders", "builders", now=W.NOW, number=ORDER)
        b.settle(v, now=W.NOW)
        b.pick(v, ORDER, who="builders", now=W.NOW)

    def last_logged(self):
        config = self.config()
        with open(config.at_root(config.ops["run_log"]), encoding="utf-8") as h:
            line = h.read().splitlines()[-1]
        return json.loads(line.split("\t")[2]), line

    def logged(self, *args, where="vault", session=True):
        r = self.run_board(*args, where=where, session=session)
        self.assertEqual(r.returncode, 0, r.stderr)
        args_logged, line = self.last_logged()
        self.assertNotIn("private aside", line)
        return args_logged

    def test_edit_logs_its_lines_as_word_counts(self):
        got = self.logged("edit", "p1-t2-builders", "Some prose the vault wrote about the task, kept as it is.", SECRETISH)
        self.assertEqual(got, ["edit", "p1-t2-builders", "<12 words>", "<7 words>"])

    def test_the_reason_a_task_is_closed_with_is_a_count_and_has_a_size(self):
        self.assertEqual(self.board.log_args(["set", "p1-t9-builders", "state=done", "why=" + SECRETISH]),
                         ["set", "p1-t9-builders", "state=done", "why=", "<7 words>"])
        self.assertEqual(self.board.log_args(["set", "p1-t9-builders", "rank=3"]), ["set", "p1-t9-builders", "rank=3"])
        with self.assertRaises(self.board.Refused):
            self.board.check_text(["set", "p1-t9-builders", "state=done", "why=" + "word " * 400], 300)

    def test_the_status_commands_log_ids_and_a_count(self):
        # v19.2: ask and stuck are forms; each text field is logged as its word count, in place
        self.assertEqual(self.logged("ask", ORDER, "--to", "keeper", "--question", SECRETISH, "--where", SECRETISH,
                                     where=".", session=False),
                         ["ask", ORDER, "--to", "keeper", "--question", "<7 words>", "--where", "<7 words>"])
        self.assertEqual(self.logged("answer", QUESTION, SECRETISH, where=".", session=False),
                         ["answer", QUESTION, "<7 words>"])
        self.board.change(self.vault, ORDER, {"status": "picked"}, who="kit", now=W.NOW)
        self.assertEqual(self.logged("stuck", ORDER, "--where", SECRETISH, "--why", SECRETISH, where=".", session=False),
                         ["stuck", ORDER, "--where", "<7 words>", "--why", "<7 words>"])

    def test_v19_2_s_forms_keep_their_ids_and_count_their_text(self):
        import board
        got = board.log_args(["wait", ORDER, "--on", "q2", "--where", SECRETISH])
        self.assertEqual(got, ["wait", ORDER, "--on", "q2", "--where", "<7 words>"])
        got = board.log_args(["run", ORDER, "--command", "make check", "--why", SECRETISH, "--where", "here",
                              "--cwd", "repo", "--user", "kit", "--changes", "nothing", "--undo", "nothing",
                              "--batch", "no", "--expect", SECRETISH])
        self.assertEqual(got, ["run", ORDER, "--command", "<2 words>", "--why", "<7 words>", "--where", "<1 words>",
                               "--cwd", "repo", "--user", "kit", "--changes", "<1 words>", "--undo", "<1 words>",
                               "--batch", "no", "--expect", "<7 words>"])
        got = board.log_args(["add", "order", "p1-t2-builders", "store-the-piece", "--after", ORDER, "--text", SECRETISH])
        self.assertEqual(got, ["add", "order", "p1-t2-builders", "store-the-piece", "--after", ORDER, "--text", "<7 words>"])

    def test_titles_and_gaps_keep_their_options(self):
        # v19.3 (K1): `add task` is the planner's now
        self.assertEqual(self.logged("add", "task", "p1-clock1", "The", "store", "--rank", "4", "--component", "store", "--chore",
                                     where="planner"),
                         ["add", "task", "p1-clock1", "--rank", "4", "--component", "store", "--chore", "<2 words>"])
        self.assertEqual(self.logged("gap", "add", "1", "scope", SECRETISH, "--holds", "p1-t2-builders"),
                         ["gap", "add", "1", "scope", "--holds", "p1-t2-builders", "<7 words>"])

    def test_a_command_with_no_free_text_is_logged_whole(self):
        self.assertEqual(self.logged("set", "p1-t2-builders", "rank=3"), ["set", "p1-t2-builders", "rank=3"])

    def test_a_refused_command_is_summarised_too(self):
        r = self.run_board("run", ORDER, "--command", "make check", "--why", SECRETISH, where="vault")
        self.assertEqual(r.returncode, 2)                                          # v19.2: a run is not the vault's
        got, line = self.last_logged()
        self.assertNotIn("private aside", line)
        self.assertEqual(got, ["run", ORDER, "--command", "<2 words>", "--why", "<7 words>"])

    def test_a_text_past_the_cap_is_refused(self):
        long = " ".join(["word"] * 301)
        r = self.run_board("ask", ORDER, "--to", "keeper", "--question", long, "--where", ".", where=".", session=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("301 words, over board.text_words (300)", r.stderr)
        self.assertEqual(self.board.load(self.vault).questions, {})
        r = self.run_board("edit", "p1-t2-builders", "Some prose the vault wrote about the task, kept as it is.", long)
        self.assertEqual(r.returncode, 2)
        self.assertIn("board.text_words", r.stderr)

    def test_the_setting(self):
        self.assertEqual(self.config().board["text_words"], 300)
        import factory_config
        self.write_config('\n[board]\ntext_words = 0\n')
        with self.assertRaises(factory_config.ConfigError) as e:
            self.config()
        self.assertIn("text_words", str(e.exception))


if __name__ == "__main__":
    unittest.main()
