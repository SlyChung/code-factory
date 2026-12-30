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

# run at the top of a room that has a closed folder in it
EVERYDAY = (
    'git status --short', 'git add -A till && git commit -m "x: it\'s done"', 'git add .', "git commit -am 'wip'", 'git diff HEAD~1 --stat',
    'git log --oneline -5', 'git checkout -b topic', 'git checkout -- .', 'git switch main', 'git push origin HEAD', 'git stash list',
    'git rebase origin/main', 'git merge --no-ff topic', 'git worktree list', 'git ls-files | wc -l', 'git show HEAD:till/a.md',
    'git blame till/a.md', 'git branch -a | grep topic', 'python3 -m pytest till -q', "python3 -m pytest till -k 'a and not b' --maxfail=1",
    'python3 till/x.py --out /tmp/z', 'python3 -m unittest discover -s till', 'pip list | grep -i foo', 'npm ci && npm run build',
    'npm test -- --watch=false', 'npx tsc --noEmit', 'make test', 'make -j4', 'cargo test', 'go test ./till/...', 'node till/x.js', 'ls', 'ls -la',
    'ls -la till sub', 'pwd; ls *', 'mkdir -p build/x', 'cp till/a.md build/', 'rm -f x.log', 'echo "$PATH"', 'env | grep FOO',
    'export FOO=bar; python3 x.py', 'which python3', 'curl -sS https://api.example.invalid/v1 | jq .', 'curl http://localhost:3000/health',
    'ps aux | grep python', 'df -h', 'du -sh till', "date '+%Y-%m-%d'", 'sleep 2; tail -n 20 x.log',
    'cat notes.md | sort | uniq -c | sort -rn | head', 'wc -l till/*.md', 'for f in till/*.md; do echo "== $f"; head -3 "$f"; done',
    'while read l; do echo "$l"; done < till/a.md', 'if [ -f till/a.md ]; then cat till/a.md; fi', '[ -d build ] || mkdir build', 'test -e x && rm x',
    'VERSION=$(cat till/VERSION); echo "v$VERSION"', 'N=$((1+2)); echo $N', 'python3 -c "import sys; print(sys.version)"', "python3 - <<'EOF'",
    'import json', "print(json.dumps({'a': 1/2}))", 'EOF', "cat > till/x.py <<'EOF'", 'import os', 'print(os.path.join("a", "..", "b"))', 'EOF',
    "cat till/a.md | sed 's/^/> /' | head", "sed -n '/^## /p' till/a.md", 'grep -rn "TODO" till | awk -F: \'{print $1}\' | sort -u',
    "find till -name '*.py' -newer till/a.md -print", 'find till -type f -exec wc -l {} +', 'xargs -a till/list.txt ls',
    'diff <(sort till/a) <(sort till/b)', 'tar czf /tmp/z.tgz till', 'timeout 60 python3 till/x.py > x.log 2>&1 &',
    'nohup python3 till/serve.py --port 3000 >/dev/null 2>&1 &', 'kill %1', 'trap \'rm -f "$T"\' EXIT', 'set -euo pipefail; make test',
    "sqlite3 till/x.db 'select count(*) from t where a/b > 2'", "psql -h localhost -p 5432 -c 'select 1'", 'docker compose up -d',
    'black --check till', 'mypy till', 'tmux capture-pane -p -t toy-shop', 'factory board next', 'factory mail send vault --subject "x" --text "y"',
    'echo \'{"a": "../b"}\' > till/x.json', 'gh pr list', "gh api repos/o/r/pulls/3 -q '.title'", 'gh pr view 3 --json title -q .title',
    'printf \'%s\n\' "$FOO" >> notes.md', 'R=$(git rev-parse --show-toplevel); ls "$R/till"', 'cd till && ls -la && cd ..',
    'cd "$(git rev-parse --show-toplevel)" && git status', 'for i in {1..5}; do echo $i; done', 'for i in $(seq 3); do python3 till/x.py $i; done',
    "awk '{s+=$1} END {print s/NR}' till/a.md", 'python3 -c "print(10/3, 8//2)"', "perl -pe 's/a\\/b/c/' till/a.md", 'echo "a/b/c" | cut -d/ -f2',
    'IFS=/ read a b <<< "x/y"; echo $a', 'openssl rand -hex 8', 'ln -sf ../till/a.md build/a.md', 'chmod +x till/run.sh && ./till/run.sh',
    'history | tail', 'source .venv/bin/activate && python3 -V', '/usr/bin/env python3 till/x.py', 'ls /usr/lib | head', 'cat /etc/os-release',
    'ls ~/.config', 'ls ~', 'cd ~ && ls',)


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

    def test_the_kit_in_another_factory_s_folder(self):
        kit = os.path.join(self.top, "other", "kit")
        os.makedirs(kit)
        self.reach.mine = [kit]
        for command in ("ls @", "cd @; git log", "ls @|head", "(cd @)", "A=@; ls $A/bin", "PYTHONPATH=@:x python3 a.py", "ls '@'"):
            with self.subTest(command=command):
                self.assertIsNone(self.judged(command.replace("@", kit)))
                self.assertIsNotNone(self.judged(command.replace("@", os.path.dirname(kit) + "/shop")))

    def test_a_day_s_work_beside_a_closed_folder(self):
        for command in EVERYDAY:
            with self.subTest(command=command):
                self.assertIsNone(self.judged(command))
        for command in ("grep -r x .", "rm -rf sub", "git clean -fdx", "cat sub/old/a", "tar czf /tmp/z.tgz ."):
            with self.subTest(command=command):
                self.assertIsNotNone(self.judged(command))

    def test_a_port(self):
        self.each(CALLS, "9471", "9473")


if __name__ == "__main__":
    unittest.main()
