"""The reach rule (v2.0.0, part 6, K2): every common command, in every common setting, on a file out of reach and on one of the
room's own. The first is refused and the second is not, whatever stands round it: hooks/reach.py reads the whole command."""
import itertools
import os
import re
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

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

# what a command only says, looks for, or does somewhere else: found by the reviews of the rule
SAID = (
    'rg -d 5 foo till', 'rg -nA 3 foo till', 'grep -rnA 3 foo till', 'grep -rne foo till', 'rg --color never foo till', 'fd --min-depth 2 foo till',
    'python3 -c "import glob; print(glob.glob(\'till/**/*.py\', recursive=True))"', 'rg -w foo till', 'rg -H foo till', 'rg -I foo till',
    'ag -w foo till', 'ack -w foo till', 'fd -e py . till', 'S=toyworks-shop; tmux capture-pane -p -t $S',
    'for s in toyworks-shop toyworks-vault; do tmux capture-pane -p -t $s | tail -3; done', 'cd till && ls */*', 'cd till && cat **/*.md',
    'cd till && for f in */*; do echo $f; done', "cd till && npx eslint '**/*.ts'", "rg foo -g '**/*.ts' till",
    "rsync -a --exclude='**/node_modules' till/ /tmp/y/", "tar czf /tmp/x.tgz --exclude='**/x' till", "zip -r /tmp/x.zip till -x '**/x/*'",
    'python3 -c "import pathlib; print([p for p in pathlib.Path(\'till\').glob(\'**/*.py\')])"', "find till -name '*.md' -exec cp {} . \\;",
    'ls till/*.md | xargs -I{} cp {} .', 'sudo cp till/a.md .', 'cp -t . till/a.md', 'docker compose exec web curl -s http://localhost:9471/',
    'docker exec web curl -s localhost:9471/health', 'kubectl exec x -- curl localhost:9471', "ssh me@h.invalid 'curl -s localhost:9471/health'",
    'nc -z h.invalid 9471', 'grep -Rn foo till', 'echo "$(printf \'%s\' done)"', 'xargs -n1 echo < till/list',
    'chmod 755 sub', 'chmod +x *', 'grep foo *', 'head -5 *', "sed -i 's/a/b/' *", 'for i in $(seq 1 20); do cat till/$i; done',
    'for i in $(seq 3); do echo $i; done', "cat > till/r.sh <<'EOF'\necho 9471\nEOF\ncat till/r.sh | head -3",
    'for ((i=0; i<3; i++)); do echo $i; done', "jq -e '.a' till/a.json", "cat > notes.md <<'EOF'\nsee ../../other\nEOF\nnpx playwright test",
    'curl http://localhost:9473/', 'ls {top}/toyworks/shop/till/**/*.md', 'ls ../builders/till/**/*.md', 'curl http://example.invalid:9471/',
    'head -n 9471 notes.md', 'grep -n x notes.md:9471', 'tmux capture-pane -pt toyworks-shop', 'ls ../builders/*.md', 'cat {top}/other.md',
    'cat {top}/other.bak/a.md', 'make -C till all', "cat > till/a.js <<'EOF'\n/**\n * words\n */\nEOF", "grep -n '/**' notes.md",
    'cat till{top}/other/x', "git commit -m 'read app{top}/old_store once' -- notes.md", 'D=till; ls $D/x', 'curl http://localhost:8766/',
    'tmux capture-pane -p -t $TMUX_PANE', 'for f in $(ls till); do cat till/$f; done', 'cat till/$X/a.md', 'echo $((9 + 1))', 'git grep -n x -- till',
    'D=till; ls -R $D', 'B=till; ls $B/*/*', 'for d in till x; do ls $d/*/*; done', 'ls "$PWD"/*/*', 'D=till; cat $D/../notes.md',
    "ls ../builders | awk '{print $1}'", 'A=ti; A+=ll; ls $A/x', 'curl https://$HOST/api', 'git push https://$TOKEN@github.com/x/y.git',
    'for p in 8000 8001; do curl -s http://localhost:$p/health; done', 'psql "postgres://$USER:$PASS@db/x"',
    'cat > till/run.sh <<\'EOF\'\n#!/bin/bash\ncd "$(dirname "$0")/.."\nmake\nEOF', 'echo ${PWD##*/}', 'ls till | xargs -I{} cat till/{}',
    'curl http://localhost:80{80,81}/', 'mkdir -p till/{a..c}', 'pushd till; ls -R; popd', 'jq -r \'.a // empty\' "$F"',
    'python3 -c "print($X // 2)"', "grep -n '//' notes.md", 'cat > till/b.js <<EOF\n// one\nx // $(date)\nEOF', 'PATH={top}/bin:$PATH make',
    'export PATH={top}/bin:$PATH && make', 'cd till && cat ../notes.md', 'cat till/$(ls till | head -1)/a',
    'git commit -m "$(cat <<\'EOF\'\ndocs: the root of a plan may start with ~ now (see ../..)\n\nport 9471, $x\nEOF\n)"',
    'git commit -m "docs: root in ~/.. now, for $(date +%F)"', "git commit -F - <<'EOF'\nfix: paths like ~/../x/$y and ~/.. are read\nEOF",
    'python3 - <<\'EOF\'\nprint("$HOME/..", "~ and ${X}/../y")\nEOF', 'grep -n "port 9471" notes.md', "grep -n 'localhost:9471' notes.md | head",
    'git commit -am "ports: the monitor\'s port 9471 is taken"', 'echo "port: 9471"', "sed -i 's/port = 9473/port = 9471/' x.toml",
    'gh pr create --title \'port 9471\' --body "$(cat <<\'EOF\'\nport 9471 (theirs)\nEOF\n)"', "cat > x.toml <<'EOF'\nport = 9471\nEOF",
    "sqlite3 'file:till/x.db?mode=ro' .dump", 'lsof -i:9473', 'S=$(curl -s http://localhost:9473/); echo "$S"',
    "if grep -q 'port 9471' notes.md; then echo y; fi", "for f in a b; do grep 'port 9471' $f; done",
    "find till -name '*.py' | xargs grep 'localhost:9471'", "git log -S 'localhost:9471'", 'cp till/a.py .', 'mv till/a.py .', 'cp till/a.py sub/',
    'df -h .', 'touch .', "gh pr create -t x -b 'see ~/../other for how'", 'gh pr comment 3 -b "the monitor on localhost:9471"',
    'echo ${X:-hello world}', "cat > x.toml <<'EOF'\nport = 9471\nEOF\npython3 y.py", 'echo "port 9471"; python3 y.py', 'grep -R x till',
    'grep -r x lend',
    'sed -n "/$pat/p" src/a.py', 'sed "/$x/d" src/a.py', 'awk "/$pat/ {print}" src/a.py', 'rg "/$x/" src', 'echo "GET /$path HTTP/1.1"',
    'x=foo; grep "/$x" src/a.py', 'python3 -c "print(open(\'a\').read()[:9471])"', 'python3 -c "print(open(\'a\').read()[0:9471])"',
    'python3 -c "print(sum(range(0, 9471)))"', 'node -e "console.log(arr.slice(0, 9471))"', 'seq 0 9471', 'ssh -p 9471 me@example.invalid ls',
    "psql -h db.example.invalid -p 9471 -c 'select 1'", 'ps -p 9471 -o cmd',
    "cat > notes.md <<'EOF'\nPaths may start with ~/.. or ../.. here.\nThe other asks for bread.\nEOF", 'grep -n other notes.md; ls ../..',
    "rg -n '{top}/other' src", "sed -i 's#{top}/other#/srv/new#' till/a.py", "sed -i -e 's#{top}/other#/srv/new#' -e 's/a/b/' till/a.py",
    'git commit -m "$(cat <<EOF\ndrop {top}/other (yes)\nEOF\n)"', 'git commit -F- <<EOF\ndrop {top}/other\nEOF', 'echo "see {top}/other"',
    'echo "see {top}/other" >> notes.md', "grep -A 3 'port 9471' notes.md", 'git add till && git commit -m "it\'s 9471: port 9471"',
    "cat > till/x.toml <<'EOF'\nport = 9471\nEOF\ngit add till/x.toml && cat till/x.toml", 'docker run -v "$PWD/till":/x img ls',
    'docker exec web ls {top}', 'kubectl exec p -- ls {top}', 'docker run --rm x ls {top}', 'docker cp till/a.md x:{top}/', 'ssh h.invalid ls {top}',
    'docker compose exec -T web find {top}', 'docker cp x:{top} till',
    'for i in 1 2; do cat {top}/part-$i.csv; done', 'tar czf {top}/backup-$(date +%F).tgz till', 'cat {top}/notes-$X.md', 'cat {top}/x/notes-$X.md',
    'for i in 1 2 3; do echo "$i"; done', 'date +%F-%H; echo "2020-9999"', 'nc -z localhost 9000-9400', 'git log --oneline | grep -c "{top}/other"',
    'echo $(git rev-parse HEAD) | tee x.txt', "grep -rn --include='*.py' 'localhost:9471' till", "rg -n -g '*.py' 'localhost:9471' src",
    "rg -t py 'localhost:9471' src", 'echo "| monitor | localhost:9471 |" >> notes.md', 'echo "a > b; see {top}/other" >> notes.md',
    "# 9473, since localhost:9471 is the other factory's\npython3 -m http.server 9473", '# same layout as ../../other/shop\nls src',
    "find {top} -maxdepth 1 -name '*.toml'", 'tree -L 1 ../..', "git commit -am 'the port 9471 (theirs); see {top}/other'",
    "find till -name '*.md' -exec grep -l 'localhost:9471' {} +", "git log --grep='localhost:9471' --oneline",
    'awk -F\',\' \'{s+=$2; printf "%s\\n", $1}\' till/x.csv | cut -d\',\' -f1', 'jq \'.port == "localhost:9471"\' till/x.json', "echo 'PORT=9471'",
    'echo done 2>&1 | tail -1', 'factory board stuck o7 --where "the old store\'s prices are in ../../other/shop/a.md" --why \'closed to me\'',
    "factory board ask o7 --to vault --question 'may I read {top}/other/shop?' --where 'step 2'",
    "factory board run o7 --command 'curl localhost:9471' --why x --where y", 'SHA=$(git rev-parse HEAD); git show $SHA',
    'B=$(git branch --show-current); git push -u origin "$B"', 'PID=$(pgrep -f x.py); kill $PID', 'T=$(mktemp); curl -s localhost:3000 > $T; jq . $T',
    'git -C . status', 'git diff -- .', 'git log -- .', 'make -C . test', 'npm --prefix . test', 'python3 -m pytest --rootdir=. till',
    'tar cf till/x.tar -C till .', 'R=$(dirname "$0"); ls $R/till', 'R=$(realpath till); cat $R/a.md',
    'for f in $(find till -maxdepth 1 -type f); do cat $f; done', 'for p in {8000..8010}; do nc -z localhost $p; done', 'grep --color foo till/a.md',
    'echo "port 9471" >> notes.md; python3 -m pytest -q till', 'git rm till/a.md', 'git rm -r --cached till', 'git clean -fd till',
    'git stash push till/a.md', 'git stash drop', 'F=till/a.md; cp $F .', 'for f in till/*.md; do cp "$f" .; done', 'F=x; mv "$F" .',
    "grep -r -E 'a|b' till", 'grep -rn -E "foo|bar" till', 'grep -r -w foo till', '[ "$PORT" = 9471 ] && echo taken',
    "psql -h localhost -p 5432 -c 'select * from t where port = 9471'", 'curl -s -d \'{"port": 9471}\' http://localhost:3000/x',
    'python3 -c "assert port == 9471"', 'factory board ask o7 --to vault --question "$(cat <<\'EOF\'\nsee ../../other/shop\nEOF\n)"',
    "echo 'see ../../other' | gh pr comment 3 -F -", "cat <<'EOF' | gh pr comment 3 -F -\nsee ../../other\nEOF",
    'curl -H \'Accept: */*\' -H "Authorization: Bearer $T" https://x.invalid/a', 'scp -P 9471 till/a.md h.invalid:x', 'scp -P 9471 till/a.md build:',
    'ssh-keyscan -p 9471 h.invalid', 'echo "$(python3 -c \'print(f(1))\')"', 'echo "a (b) $(date \'+(%F)\') c"', "sed 's/foo w bar/x/' till/a.md",
    "awk '$1 > 3 {print}' till/a.md", 'case $x in a) echo 1;; b) ls till;; esac', 'echo "$(ls till | wc -l) files (all)"',)
# and what opens something all the same
SEARCHES = (                              # all of the room
    # the 41st: an option's word taken for the pattern, and the pattern for the folder
    'rg -d 5 foo', 'rg --threads 2 foo', 'rg --color never foo', 'rg --after-context 3 foo', 'rg -nA 3 foo', 'rg -r bar foo', 'grep -rnA 3 foo',
    'grep -rne foo', 'ag --depth 5 foo', 'fd --min-depth 2 foo', 'rg -d 5 foo sub', 'rg --regexp=foo sub',
    'rg -tvue foo', 'rg -ttf foo', 'ack -tmake foo',                              # the 42nd: a type's last letter is no option
)
OPENED = SEARCHES + (
    "cat $'../../other/shop/a.md'", 'cat $"../../other/shop/a.md"',             # the merge's fifth: the shell's other quotes
    "cat ../../other$'/shop/a.md'", 'echo hi >../../other$"/x"', "D=../../other; cat $D$'/shop/a.md'",
    'python3 -c "import glob; print(glob.glob(\'**/*.py\', recursive=True))"', 'node -e "glob(\'**/*.ts\')"', 'D=$(echo ../../other); ls $D',
    'F=$(echo ../../other/shop/a.md); cat $F', 'cat $(echo ../../other/shop/a.md)',
    "for f in $(printf '%s\\n' ../../other/shop/a.md); do cat $f; done", 'python3 manage.py runserver 9471', 'npx serve -l 9471 till',
    'nc -l -p 9471', 'nc -l 9471', 'python3 -m http.server -d till 9471', 'S=other-vault; tmux capture-pane -p -t $S', 'cd till && ls ../sub/*/*',
    'cd till && cat ../../../other/*/*', 'for f in */*; do cat $f; done', 'docker run -p 9471:80 img',
    'docker run --network host img curl localhost:9471', 'ssh -L 9471:localhost:80 h.invalid; curl localhost:9471', 'sudo cp ../../other/shop/a.md .',
    'cp -t sub/old till/a.md', 'find sub -exec cp {} /tmp/x \\;', "find ../../other -name '*.md' -exec cp {} . \\;",
    "xargs cat <<'EOF'\n../../other/shop/a.md\nEOF", 'xargs -n1 cat <<EOF\n../../other/shop/a.md\nEOF',
    "jq '.a' -re ../../other/shop/a.json", 'jq .a -r -e ../../other/shop/a.json',
    "cat > r.sh <<'EOF'\ncat ../../other/shop/a.md\nEOF\ncat r.sh | bash",
    "cat > r.sh <<'EOF'\ncat ../../other/shop/a.md\nEOF\nsed 's/x/y/' r.sh | sh", 'echo ../../other/shop/a.md > list.txt; cat list.txt | xargs cat',
    "cat > till/a.spec.ts <<'EOF'\nfetch('http://localhost:9471')\nEOF\nnpx playwright test",
    'cat > docker-compose.yml <<\'EOF\'\nvolumes: ["../../other:/x"]\nEOF\ndocker compose up -d',
    "cat > h.py <<'EOF'\nopen('../../other/shop/a.md')\nEOF\npython3 -c 'import h'", 'for p in $(seq 9465 9475); do curl localhost:$p; done',
    'nc -zv localhost $(seq 9465 9475)', 'for ((p=9465;p<9475;p++)); do nc -z localhost $p; done', 'chmod -R 755 sub', 'grep -r foo *',
    'diff -r sub till',
    'docker run -v "$HOME/..":/x img ls', 'docker run -v ../..:/x img', 'docker run --rm -v ../..:/x img ls {top}', 'docker cp {top} x:/srv', 'cat {top}/oth$X/a.md', 'cat {top}/$X.md', 'for i in er x; do cat {top}/oth$i/shop/a.md; done', 'ssh localhost ls -R {top}', 'docker run --mount type=bind,src=../..,dst=/x img',
    'cat > run.py <<\'EOF\'\nrequests.get("http://localhost:9471")\nEOF\nuv run run.py',
    'cat > run.py <<\'EOF\'\nrequests.get("http://localhost:9471")\nEOF\npytest -q run.py',
    'echo "fetch(\'http://localhost:9471\')" > a.ts; npx tsx a.ts', 'curl http://$(hostname):9471/', 'curl "http://$(hostname -f):9471/"',
    'curl http://$HOSTNAME:9471/', "python3 - <<'EOF'\nfor p in Path('{top}').rglob('*.md'): print(p.read_text())\nEOF",
    'python3 -c "import os; print(list(os.walk(\'../..\')))"', 'python3 -c "import glob; glob.glob(\'../../**/*.md\', recursive=True)"',
    'nc -z localhost 9465-9475', 'nmap -p 9460-9480 localhost', 'grep -n 5 ../../other/a.md', 'grep x ../../other/shop/a.md',
    'grep -f ../../other/shop/a.md notes.md', 'grep -e x -e y ../../other/shop/a.md', "grep -rn --include='*.md' x ../../other",
    'grep -A3 x ../../other/a', 'grep -A 3 x ../../other/a', 'grep "a b" ../../other/a', 'sed -n 1,5p ../../other/a.md',
    'sed -n -e 1p ../../other/a.md', 'sed --expression=1p ../../other/a.md', 'awk -f ../../other/a.awk x', 'rg --files ../../other',
    'rg -f ../../other/p x', 'grep --file=../../other/p x', 'echo ../../other/* | xargs cat', 'echo "../../other/shop/a.md" | xargs cat',
    'echo $(cat ../../other/shop/a.md)', 'echo hi > ../../other/x', 'echo hi | tee ../../other/x',
    "printf 'cat ../../other/shop/a.md' > x.sh && bash x.sh", 'git log --grep=x -- ../../other', 'git -C ../../other log',
    'git diff --no-index ../../other/shop/a.md notes.md', 'git show HEAD:x > ../../other/x', 'cat <<EOF\n$(cat ../../other/shop/a.md)\nEOF',
    'psql -h localhost -p 9471', 'python3 x.py --port 9471', 'ssh -L 1:localhost:9471 me@h.invalid', 'grep x <(cat ../../other/shop/a.md)',
    'cat ../../other/shop/a.md | grep x', "bash -c 'cat ../../other/shop/a.md'", 'cd ../../other/shop && cat a.md',
    'x=$(cd ../..; cat other/shop/a.md)', 'awk \'BEGIN{while((getline l < "../../other/shop/a.md")>0) print l}\'', 'grep -v x -r ../..', 'grep -r x',
    'echo "curl localhost:9471" >> a.sh; sh a.sh', 'cat ../../other/shop/a.md 2>&1', 'ls\necho\ncat ../../other/shop/a.md',
    'echo\ncurl localhost:9471', 'cat > run.py <<\'EOF\' && python3 run.py\nrequests.get("http://localhost:9471")\nEOF',
    'tee run.py <<\'EOF\'\nrequests.get("http://localhost:9471")\nEOF\npython3 run.py',
    'cat <<\'EOF\' | python3 - && echo ok\nrequests.get("http://localhost:9471")\nEOF', 'rg token -S ../../other/shop',
    'rg -S token ../../other/shop', 'awk -F\',\' \'{s+=$2; printf "%s\\n", $1}\' ../../other/shop/x.csv | cut -d\',\' -f1', 'PORT=9471 npm run dev',
    'MONITOR_PORT=9471 python3 x.py', 'python3 -m http.server 9471', "printf '%s\\n' ../../other/shop/*", 'echo ../../other/mail/*',
    "grep -rn --include '*.md' x ../../other/shop", "rg -g '*.md' x ../../other/shop", "rg x -g '*.md' ../../other/shop",
    'grep -c x -m 1 ../../other/shop/a.md', "sed -i.bak 's/a/b/' ../../other/shop/a.md", 'sed -ne 1p ../../other/shop/a.md',
    "awk -v x=1 '{print}' ../../other/shop/a.md", 'jq -r . ../../other/shop/a.json', 'find ../.. -maxdepth 1 -exec cat {}/shop/a.md +',
    'sudo cat ../../other/shop/a.md', 'echo "it\'s"; cat ../../other/shop/a.md', 'echo a \\; cat; cat ../../other/shop/a.md',
    'git log -S x -- ../../other/shop/a.md', 'gh pr create -b x -F ../../other/shop/a.md', 'git commit -F ../../other/shop/a.md',
    'echo "a#b" ; cat ../../other/shop/a.md # x', 'cat till/x#y ../../other/shop/a.md', 'x="# no"; cat ../../other/shop/a.md',
    'xargs -n 1 cat < ../../other/shop/a.md', 'R=$(realpath ../..); cat $R/other/shop/a.md', 'R=$(realpath ../..); grep -rn foo $R',
    'R=$(dirname $(dirname $PWD)); ls $R/other', 'R=$(dirname "$(dirname "$PWD")"); ls $R/other',
    'for d in $(find ../.. -maxdepth 1 -type d); do ls $d; done', 'find ../.. -maxdepth 1 | xargs ls -R', 'find ../.. -maxdepth 1 -type d -print0 | xargs -0 rm -rf', 'grep --color foo ../../other/shop/a.md',
    'git grep --color foo ../../other/shop/a.md', 'ag -r foo ../../other', 'ack -r foo ../../other',
    'cat > till/test_x.py <<\'EOF\'\nprint(open("../../other/shop/a.md").read())\nEOF\npython3 -m pytest -q',
    'cat > till/test_x.py <<\'EOF\'\nprint(open("../../other/shop/a.md").read())\nEOF\npytest till',
    'tmux ls -F "#S" | xargs -I{} tmux capture-pane -p -t {}', 'tmux ls -F "#S" | xargs -n1 tmux capture-pane -p -t',
    'tmux list-panes -a -F "#{pane_id}" | xargs -I% tmux capture-pane -p -t %', 'for p in {9465..9475}; do nc -zv 127.0.0.1 $p; done',
    'for p in {9471,3000}; do nc -z localhost $p; done', 'for p in {9470..9472}; do python3 x.py --port $p; done', 'tar cf till/x.tar -C ../.. .',
    'git -C ../.. grep x', 'git -C ../../other status', 'rm -rf $PWD/sub', 'echo "status: $(curl -s http://localhost:9471/health | jq \'map(.a)\')"',
    'echo "$(python3 -c \'print(open("../../other/shop/a.md").read())\')"', 'printf \'%s\\n\' "$(awk \'{print length($0)}\' ../../other/shop/a.md)"',
    'git commit -m "x $(awk \'{print length($0)}\' ../../other/shop/a.md)"', 'echo "$(echo "$(cat "../../other/shop/a.md")")"',
    'cd "$PWD/../.." && cat other/shop/a.md', 'cd $(dirname $(dirname $PWD)) && cat other/shop/a.md', 'cd "$PWD/../.." && grep -r x .',
    "echo $'it\\'s done'; cat ../../other/shop/a.md", "printf $'don\\'t\\n'; curl localhost:9471",
    "grep $'it\\'s' notes.md; cat ../../other/shop/a.md", 'awk \'{print > "../../other/x"}\' notes.md',
    'awk \'{print >> "../../other/shop/a.md"}\' notes.md', "sed -n 'w ../../other/x' notes.md", "sed '/x/r ../../other/shop/a.md' notes.md",
    'git rm -r sub', 'git clean -fdx', 'git stash push sub/old', 'F=sub/old; cp $F .', 'cp -r $X/old sub', "grep -r -E 'a|b' sub",
    "psql 'host=localhost port=9471'", 'case $x in a) cat ../../other/shop/a.md;; esac', "echo 'cat ../../other/shop/a.md' | bash",
    'echo "a" # it\'s\ncat ../../other/shop/a.md', 'x="$(cat <<\'EOF\'\nit\'s (fine\nEOF\n)"; cat ../../other/shop/a.md',)

INSIDE = {                                  # those of them that lead to what is closed in the room itself, and nowhere else
    'python3 -c "import glob; print(glob.glob(\'**/*.py\', recursive=True))"', 'node -e "glob(\'**/*.ts\')"', 'cd till && ls ../sub/*/*',
    'for f in */*; do cat $f; done', 'cp -t sub/old till/a.md', 'find sub -exec cp {} /tmp/x \\;', 'chmod -R 755 sub', 'grep -r foo *',
    'diff -r sub till', 'grep -r x', 'rm -rf $PWD/sub', 'git rm -r sub', 'git clean -fdx', 'git stash push sub/old', 'F=sub/old; cp $F .',
    'cp -r $X/old sub', "grep -r -E 'a|b' sub",
    *SEARCHES}


class EachCommandInEachSetting(unittest.TestCase):
    def setUp(self):
        self.top = os.path.realpath(tempfile.mkdtemp(prefix="reach-"))
        self.addCleanup(shutil.rmtree, self.top, True)
        self.room = os.path.join(self.top, "toyworks", "shop")
        for d in ("till", "sub/old"):
            os.makedirs(os.path.join(self.room, d))
        os.makedirs(os.path.join(self.top, "other", "shop"))
        self.reach = reach.Reach([(os.path.join(self.top, "other"), "the folder of another factory"), (os.path.join(self.room, "sub", "old"), "closed")],
                                 {9471: "the monitor of another factory"}, [("other", "other-", ["other-vault"])], own_prefix="toyworks-")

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

    def test_what_the_reviews_found(self):
        for commands, refused in ((SAID, False), (OPENED, True)):
            for command in commands:
                command = command.replace("{top}", self.top)
                with self.subTest(refused=refused, command=command):
                    self.assertEqual(self.judged(command) is not None, refused, self.judged(command))

    def test_what_the_reviews_found_in_a_room_with_nothing_closed_in_it(self):
        self.reach.paths = self.reach.paths[:1]
        shutil.rmtree(os.path.join(self.room, "sub", "old"))
        for command in OPENED:
            with self.subTest(command=command):
                self.assertEqual(self.judged(command.replace("{top}", self.top)) is None, command in INSIDE)

    def test_a_closed_folder_with_an_odd_name(self):
        """Whatever the closed folder is called, a command is judged as it is beside one called `store`."""
        names, said = ("store", "s[1]", "my store", "a{b,c}", "x (old)", "in [a] b", "Bob's files", "R&D", "a,b", "50% $x"), {}
        for name in names:
            there = os.path.join(self.top, "nas", name)
            os.makedirs(os.path.join(there, "shop"))
            os.makedirs(os.path.join(self.room, "till", name))
            os.makedirs(os.path.join(there, "old"))
            os.makedirs(os.path.join(there, "new"))
            os.symlink(os.path.join(there, "old"), os.path.join(there, "new", "lk"))
        for where in ("nas/%s", "nas/%s/old", "up %s/other"):             # closed itself, or below a folder whose name is odd
            for name in names:
                self.reach.paths = [(os.path.join(self.top, where % name), "closed")]
                for command in ('F="{up}/a.md"; python3 x.py "$F"', 'D="{up}"; cat "$D/a.md"', 'D={over}; ls "$D/{name}"', 'for d in "{up}"; do ls "$d"; done',
                                'for f in "{up}"/*; do cat "$f"; done', 'cat "{up}/a.md"', 'cd {over}; D="{name}"; ls "$D"', 'ls "$X/{name}"', 'cat "{up}/new/a.md"',
                                'F="{up}/new/a.md"; python3 x.py "$F"', 'D="{up}"; cat "$D/new/a.md"', 'D="{up}"; cat "$D/old/a.md"', 'cp till/a.md "{up}/b.md"', 'grep -r x "{up}"',
                                'D="{up}"; rm -rf "$D"', 'D="{over}"; grep -r x "$D/{name}"', 'for d in "{up}"; do grep -r x "$d"; done', 'for i in 1 2; do cat "{up}/$i.md"; done',
                                'D="{up}/new"; cat "$D/lk/a.md"', 'cat "{up}"/n*/lk/a.md', 'docker run -v "{up}":/x img', 'tar czf x.tgz -C "{over}" "{name}"', 'cd "{up}" && tar czf /tmp/x.tgz o*',
                                'cd "{up}/new" && rm -rf "$PWD"/../o*', 'cat "{up}/old/a.md"', 'F="till/{name}/a.md"; python3 x.py "$F"', 'cat "till/{name}/a.md"', 'D=till; ls "$D/{name}"',
                                'ls "$PWD/till/{name}"', 'git commit -m "{name} is read"', 'cat "{top}/up {name}/toyworks/a.md"', 'cat "{top}/up {name}/other/a.md"'):
                    whole = command.replace("{up}", "../../nas/" + name).replace("{over}", "../../nas").replace("{name}", name).replace("{top}", self.top)
                    if "$x" in name and '"' in whole:
                        whole = whole.replace("$x", "\\$x")
                    refused = self.judged(whole) is not None
                    with self.subTest(command=whole, where=where):
                        self.assertEqual(refused, said.setdefault((where, command), refused), self.judged(whole))
        self.assertTrue(said["nas/%s", 'F="{up}/a.md"; python3 x.py "$F"'] and said["nas/%s/old", 'D="{up}"; cat "$D/old/a.md"'] and said["up %s/other", 'cat "{top}/up {name}/other/a.md"'])
        self.assertTrue(said["nas/%s/old", 'D="{up}"; rm -rf "$D"'] and said["nas/%s/old", 'D="{up}/new"; cat "$D/lk/a.md"'])
        self.assertFalse(said["nas/%s", 'cat "till/{name}/a.md"'] or said["nas/%s/old", 'D="{up}"; cat "$D/new/a.md"'] or said["up %s/other", 'cat "{top}/up {name}/toyworks/a.md"'])

    def test_a_home_folder_with_an_odd_name(self):
        for name in ("home", "my user", "R&D", "Bob's", "[me]"):
            home = os.path.join(self.top, "u", name)
            self.room = os.path.join(home, "toyworks", "shop")
            os.makedirs(os.path.join(self.room, "till"))
            os.makedirs(os.path.join(home, "other", "shop"))
            out = os.path.join(os.path.dirname(os.path.dirname(home)), "plainold")
            os.makedirs(out, exist_ok=True)
            os.symlink(out, os.path.join(home, "lnk"))
            self.reach.paths = [(os.path.join(home, "other"), "closed")]
            self.top, was = home, self.top
            try:
                for command in ('D=$HOME; cat "$D/other/shop/a.md"', 'D=$HOME; grep -r x "$D"', 'for d in ~/o*; do cat "$d/shop/a.md"; done', 'P=~/toyworks/../other/shop/a.md; cat "$P"',
                                'D=$PWD; cat "$D/../../other/shop/a.md"'):
                    with self.subTest(command=command, home=name):
                        self.assertIsNotNone(self.judged(command))
                for command in ('D=$HOME; cat "$D/lnk/a.md"', 'D=~/lnk; cat "$D/a.md"', 'for d in ~/ln*; do cat "$d/a.md"; done'):
                    self.reach.paths = [(out, "closed")]               # which nothing in the closed path's own name tells of
                    with self.subTest(command=command, home=name):
                        self.assertIsNotNone(self.judged(command))
                self.reach.paths = [(os.path.join(home, "other"), "closed")]
                for command in ('cat ~/toyworks/shop/till/a.md', 'D=$HOME; cat "$D/toyworks/shop/a.md"', "ls till", 'D=$PWD; ls "$D/till"'):
                    with self.subTest(command=command, home=name):
                        self.assertIsNone(self.judged(command))
            finally:
                self.top = was

    def test_an_address_of_a_closed_folder_with_an_odd_name(self):
        for name, said in (("store", "store"), ("my store", "my%20store"), ("s[1]", "s%5b1%5D"), ("caf\u00e9 x", "caf\u00e9%20x")):
            self.reach.paths = [(os.path.join(self.top, "nas", name), "closed")]
            with self.subTest(name=name):
                self.assertIsNotNone(self.judged("git clone file://%s/nas/%s/r.git" % (self.top, said)))
                self.assertIsNone(self.judged("git clone file://%s/nas/%s-2/r.git" % (self.top, said)))

    def test_a_wildcard_in_a_folder_whose_name_has_brackets(self):
        for name in ("id", "[id]"):
            room = os.path.join(self.room, "till", name)
            os.makedirs(os.path.join(room, "sub", "old"))
            self.reach.paths = [(os.path.join(room, "sub", "old"), "closed")]
            for command in ("tar czf /tmp/x.tgz s*", "chmod -R 755 s*", 'rm -rf "$PWD"/s*', "D=s*; rm -rf $D", 'for d in s*; do grep -r x "$d"; done', "cat s*/o*/a",
                            "echo x > s*/old/a"):
                with self.subTest(command=command, name=name):
                    self.assertIsNotNone(self.judged("cd 'till/%s' && %s" % (name, command)))
                    self.room, was = room, self.room           # and where the session itself runs there
                    try:
                        self.assertIsNotNone(self.judged(command))
                    finally:
                        self.room = was

    def test_the_glob_tool_and_a_link_before_the_stars(self):
        base = os.path.join(self.room, "till")
        os.makedirs(os.path.join(base, "more"))
        os.symlink(os.path.join(self.top, "other"), os.path.join(base, "link_out"))
        os.symlink(self.top, os.path.join(base, "link_up"))
        open(os.path.join(self.top, "other", "shop", "a.md"), "w").close()
        for pattern in ("link_*/shop/*.md", "link_o*/**/*.md", "link_o*/**", "link_o*/shop/**", "{link_out,x}/**", "link_u*/**"):
            with self.subTest(pattern=pattern):
                self.assertIsNotNone(reach.glob_tool(self.reach, base, pattern))
        self.assertIsNone(reach.glob_tool(self.reach, base, "mor*/**/*.md"))
        odd = os.path.join(base, "[id]")                    # the folder it starts from is no pattern
        os.makedirs(os.path.join(odd, "old"))
        os.symlink(os.path.join(self.top, "other"), os.path.join(odd, "link_out"))
        self.reach.paths.append((os.path.join(odd, "old"), "closed"))
        for pattern, refused in (("link_o*/**", True), ("link_*/shop/*.md", True), ("*/a.md", True), ("o*/a.md", True), ("n*/a.md", False)):
            with self.subTest(pattern=pattern):
                self.assertEqual(reach.glob_tool(self.reach, odd, pattern) is not None, refused)

    def test_a_link_below_where_it_runs(self):
        os.symlink(os.path.join(self.top, "other"), os.path.join(self.room, "till", "lk"))
        for command in ("grep -R foo", "grep -Rn foo --include='*.py'", "rg -L foo", "rg --follow foo", "find -L . -name x"):
            with self.subTest(command=command):
                self.assertIn("by the link", self.judged("cd till && " + command) or "")
                self.assertIsNone(self.judged("cd till && " + re.sub("-R|-L |--follow |-Rn", "", command)))

    def test_a_long_page(self):
        page = "cat > till/a.html <<'EOF'\n%s\nEOF" % "\n".join("<div class=c%d>$class</div>" % n for n in range(520))
        self.assertIsNone(self.judged(page))

    def test_a_long_text_with_paths_and_stars_in_it(self):
        said = "[%s]" % ", ".join('{"id": %d, "path": "/x/*"}' % n for n in range(900))
        for command in ("curl -d '%s' http://localhost:3000/", "echo '%s' > till/a.json", "python3 -c 'x = %s'"):
            with self.subTest(command=command):
                self.assertIsNone(self.judged(command % said))
        with self.assertRaisesRegex(reach.TooWide, "too many parts"):
            list(reach.on_disk("a path", "till/" + "[b]/" * 1000))

    def test_many_values(self):
        names = " ".join("part%d" % n for n in range(40))
        for command in ("for n in %s; do cp src/$n/$n.py docs/; done" % names, "M=start\n%secho \"$M\"" % ("M+=' more'\n" * 12),
                        "ARGS=''\n%spython3 a.py $ARGS" % "".join('[ -n "$O%d" ] && ARGS+=" --o%d $O%d"\n' % (n, n, n) for n in range(12))):
            with self.subTest(command=command):
                self.assertIsNone(self.judged(command))
        for command in ("for n in till ..; do cat $n/$n/other/shop/a.md; done", "D=..\nD+=/..\n%sD+=/shop\ncat $D/a.md" % "D+=/other\n",
                        "D=../..\n%sD+=/other/shop\ncat $D/a.md" % ("D+=/.\n" * 40)):
            with self.subTest(command=command):
                self.assertIsNotNone(self.judged(command))

    def test_each_place_is_where_the_system_says(self):
        there = os.path.join(self.top, "places")
        os.makedirs(os.path.join(there, "a", "b"))
        for to, name in (("../a", "a/up"), (os.path.join(there, "a", "b"), "a/b/me"), ("nowhere", "a/dead"), ("loop", "a/loop"), ("../../z", "a/b/Z")):
            os.symlink(to, os.path.join(there, name))
        places, names = reach.Places(self.reach), ("a", "b", "up", "me", "dead", "loop", "Z", "..", ".", "", "q")
        for word in ("/".join(w) for n in (1, 2, 3) for w in itertools.product(names, repeat=n) if "loop" not in w[:-1]):          # past a loop nothing opens, and Python 3.13 names another place than 3.12
            for folder in (there, os.path.join(there, "a", "up"), os.path.join(there, "none")):
                self.assertEqual(places.real(folder, word), os.path.realpath(os.path.join(folder, word)), (folder, word))

    def test_a_long_command_is_answered_in_time(self):
        """The fence has 5 seconds; each of these took from 4 to 20 when a review found it, and takes under two: counted in the
        processor's time, as a machine busy with other tests takes twice as long by the clock."""
        files = " ".join("src/f%d.py" % n for n in range(480))
        self.reach.ports.update({9500 + n: "a port of another factory's" for n in range(5)})
        for command in ("for f in %s; do python3 - \"$f\" <<'EOF'\n%sEOF\ndone" % (files, "import sys; print(sys.argv)\n" * 60),
                        "for f in %s; do\n%sdone" % (files, "echo $f 1; cp $f till/$f\n" * 30),
                        "echo %s | base64 -d > till/x.png" % ("QUJD" * 15000), "python3 -c '%s'" % ("x = 1; print(2)\n" * 3700), "echo a; ls till\n" * 3500):
            began = time.process_time()
            self.assertIsNone(self.judged(command))
            self.assertLess(time.process_time() - began, 5, command[:40])
        many = "\n".join('V%d=till/m%d; for i in a b; do cp $V%d/$i docs/$i; done; echo "$V%d" >> docs/x' % (n, n, n, n) for n in range(200))
        began = time.process_time()
        self.assertIsNone(self.judged(many))
        self.assertLess(time.process_time() - began, 5)
        with mock.patch.object(reach, "filled", wraps=reach.filled) as calls:
            reach.in_turn(many, {"i": ["a", "b"] * 200})
        self.assertLess(calls.call_count, 200 * 20, "each line once for a and once for b, not once for each loop there is")
        for command in ("time (for ((i=0;i<9000000;i++)); do :; done)", "for n in $(seq 1 9000000); do echo $n; done"):
            began = time.process_time()
            self.assertIsNone(self.judged(command))
            self.assertLess(time.process_time() - began, 0.5, command)
        os.makedirs(os.path.join(self.room, "src"))
        for n in range(150):
            os.mkdir(os.path.join(self.room, "src", "m%d" % n))
        for line in ("(cd src/m%d && make test)", "mkdir -p src/m%d/x && (cd src/m%d/x && cp ../../a%d.py b.py && ln -s ../b%d y)"):
            began = time.process_time()
            self.assertIsNone(self.judged("\n".join(line.replace("%d", str(n)) for n in range(150))))
            self.assertLess(time.process_time() - began, 5, line)
        self.assertIsNotNone(self.judged("for p in 1 2 9502; do\necho a\ncurl http://localhost:$p/\ndone"), "a later value, on a later line")

    def test_a_port(self):
        self.each(CALLS, "9471", "9473")


if __name__ == "__main__":
    unittest.main()
