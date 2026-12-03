#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 8: the run log kept the whole argv of every `factory board` command, so
`edit`'s new line and, from v19.2, the text of `ask`, `answer`, `stuck` and `rule` went there whole, and no free-text
field had a size.

Now a free-text field (a title, a requirement's sentence, an edited line, a question, an answer, what was tried, a
result, a denial's notes, a gap's text) is refused past `board.text_words` (300) words, saying so, and the run log
keeps a summary of the command: its words and IDs, each free text replaced by its word count.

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

ORDER, QUESTION = "wo-%d" % 3, "q-%d" % 1
SECRETISH = "the vault keeps its private aside here"       # stands for any text a person would not put in a log


class RunLog(C.Board):
    def setUp(self):
        super().setUp()
        b, v = self.board, self.vault
        b.add_order(v, "clock-t2", "builders", now=W.NOW, number=ORDER)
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
        got = self.logged("edit", "clock-t2", "Some prose the vault wrote about the task, kept as it is.", SECRETISH)
        self.assertEqual(got, ["edit", "clock-t2", "<12 words>", "<7 words>"])

    def test_the_status_commands_log_ids_and_a_count(self):
        self.assertEqual(self.logged("ask", ORDER, "keeper", SECRETISH, where=".", session=False),
                         ["ask", ORDER, "keeper", "<7 words>"])
        self.assertEqual(self.logged("answer", QUESTION, SECRETISH, where=".", session=False),
                         ["answer", QUESTION, "<7 words>"])
        self.board.change(self.vault, ORDER, {"status": "picked"}, who="kit", now=W.NOW)
        self.assertEqual(self.logged("stuck", ORDER, SECRETISH, where=".", session=False),
                         ["stuck", ORDER, "<7 words>"])

    def test_titles_and_gaps_keep_their_options(self):
        self.assertEqual(self.logged("add", "task", "clock-t5", "clock-g1", "The", "store", "--rank", "4", "--chore"),
                         ["add", "task", "clock-t5", "clock-g1", "--rank", "4", "--chore", "<2 words>"])
        self.assertEqual(self.logged("gap", "add", "1", "spec", SECRETISH, "--holds", "clock-t2"),
                         ["gap", "add", "1", "spec", "--holds", "clock-t2", "<7 words>"])

    def test_a_command_with_no_free_text_is_logged_whole(self):
        self.assertEqual(self.logged("set", "clock-t2", "rank=3"), ["set", "clock-t2", "rank=3"])

    def test_a_refused_command_is_summarised_too(self):
        r = self.run_board("ask", ORDER, "keeper", SECRETISH, where="vault")       # not the vault's
        self.assertEqual(r.returncode, 2)
        got, line = self.last_logged()
        self.assertNotIn("private aside", line)
        self.assertEqual(got, ["ask", ORDER, "keeper", "<7 words>"])

    def test_a_text_past_the_cap_is_refused(self):
        long = " ".join(["word"] * 301)
        r = self.run_board("ask", ORDER, "keeper", long, where=".", session=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("301 words, over board.text_words (300)", r.stderr)
        self.assertEqual(self.board.load(self.vault).questions, {})
        r = self.run_board("edit", "clock-t2", "Some prose the vault wrote about the task, kept as it is.", long)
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
