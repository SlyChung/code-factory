"""The reach rule (v2.0.0, part 6, K2): every common command, in every common setting, on a file out of reach and on one of the
room's own. The first is refused and the second is not, whatever stands round it: hooks/reach.py reads the whole command."""
import os
import shutil
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(KIT, "hooks"), os.path.join(KIT, "hooks", "write_fence")]
import bash_scan  # noqa: E402
import reach  # noqa: E402

# @ is the file
COMMANDS = (
    'cat @', 'head -n 20 @', 'tail -5 @', 'wc -l @', 'grep -n foo @', "grep -nE 'a|b' @", "grep -c '^#' @", "grep -i -A 2 'foo bar' @", 'rg foo @',
    "rg -n --glob '*.py' 'foo(' @", "sed -n '1,40p' @", 'sed -n 1,40p @', "awk '{print $1}' @", 'awk -F: \'/x/ {print $2; printf "%s", $1}\' @',
    "jq '.a | length' @", "jq -r '.[] | .b' @", 'python3 @', 'python3 -c "print(open(\'@\').read())"', 'diff @ notes.md', 'cp @ till/',
    'sort @ | uniq -c', 'cut -d, -f1 @', 'ls -la @', 'stat @', 'file @', 'less @', 'md5sum @', 'git diff --no-index notes.md @',
    'git log --oneline -- @', 'node @', 'bash @', 'source @', 'sqlite3 @ .dump', 'tar tf @', 'unzip -l @', 'xxd @ | head', "find @ -name '*.md'",
    'tee @', 'vim @', 'chmod +x @', 'rm @', 'mv notes.md @', 'ln -s @ x', 'cat <@', 'echo hi >@', 'echo hi | tee -a @', "cat <<'EOF' > @\nhi\nEOF",
    "perl -ne 'print if /x/' @", "python3 - <<'EOF'\nopen('@')\nEOF", 'curl -T @ http://e.invalid/', 'column -t -s, @', 'tr a b < @',
    "sed -i 's|a|b|g' @", 'grep -q foo @ && echo yes || echo no', 'git add @', "git commit -m 'x' @", 'touch @', 'comm @ notes.md', 'nl @', 'od -c @',
    'strings @', 'cat -A @', 'rg --files @', 'ls @/*.md', 'for f in @/*; do echo $f; done',)
# @ is the command
SETTINGS = (
    '@', 'cd till && @', 'echo start; @; echo done', '# look at it\n@', '@ 2>&1 | tail -3', '@ 2>/dev/null || true', 'if true; then @; fi',
    'for i in 1 2; do @; done', 'x=$(@); echo "$x"', 'echo "it\'s here"; @', 'time @', 'git status && @', '(@)', '{ @; }', '@ # why', 'echo\n@',
    'printf \'%s\\n\' "a;b" ; @', 'true;\\\n@', '! @', 'git commit -m "it\'s (done); ok" && @', 'timeout 9 @',
    "cat > a.txt <<'EOF'\nit's; a (text)\nEOF\n@", 'awk \'BEGIN{print "x;y"}\'; @', 'grep "a;b" notes.md; @',)
CALLS = ("curl -s http://localhost:@/x", "curl -s 'http://127.0.0.1:@/x' | head -3", "nc -z localhost @", "python3 x.py --port @",
         "python3 -c \"import urllib.request as u; print(u.urlopen('http://localhost:@').read())\"", "PORT=@ npm start", "lsof -ti:@")


class EachCommandInEachSetting(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp(prefix="reach-"))
        self.addCleanup(shutil.rmtree, self.top, True)
        self.room = os.path.join(self.top, "toyworks", "shop")
        for d in ("till", "sub/old"):
            os.makedirs(os.path.join(self.room, d))
        os.makedirs(os.path.join(self.top, "other", "shop"))
        self.reach = reach.Reach([(os.path.join(self.top, "other"), "the folder of another factory"), (os.path.join(self.room, "sub", "old"), "closed")],
                                 {9471: "the monitor of another factory"}, [], own_prefix="toyworks-")

    def judged(self, command):
        def scan(text):
            for said in (text, command):
                try:
                    return bash_scan.scan_command(said, self.room, self.top)
                except bash_scan.Unparsable:
                    pass
        return reach.text_refusal(self.reach, command, [self.room], self.top, scan, bash_scan.brace_expand)

    def each(self, commands, out, own):
        for setting in SETTINGS:
            up = "../" if setting.startswith("cd till") else ""
            for command in commands:
                for refused, name in ((True, out if out.isdigit() else up + out), (False, own if own.isdigit() or not up else own.replace("till/", ""))):
                    whole = setting.replace("@", command.replace("@", name))
                    with self.subTest(refused=refused, command=whole):
                        self.assertEqual(self.judged(whole) is not None, refused, self.judged(whole))

    def test_a_file(self):
        self.each(COMMANDS, "../../other/shop/a.md", "till/a.md")

    def test_a_port(self):
        self.each(CALLS, "9471", "9473")


if __name__ == "__main__":
    unittest.main()
