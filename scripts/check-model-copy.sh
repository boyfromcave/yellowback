#!/usr/bin/env bash
# Is ycash6's copy of the Falcon multisig model (contrib/pq-multisig-model/) still this repository's model?
#
#   scripts/check-model-copy.sh [BRANCH]
#
# Compared with upgrade/pqready of ycash6, or with BRANCH there if it exists and has the copy: a model change and its
# copy move together on branches of one name, and a branch from before the copy says nothing.
# Every file in the copy's SHA256SUMS must be scripts/NAME or scripts/data/NAME here, with that hash. Only public
# files are read, over HTTPS.
# No copy on upgrade/pqready: a notice and success until the branch has had one (ycash6 #250), an error from then on.
set -euo pipefail
cd "$(dirname "$0")/.."

url="${YCASH6_URL:-https://github.com/${REPO_YCASH6:-boyfromcave/ycash6}.git}"
live=upgrade/pqready
dir=contrib/pq-multisig-model
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git init -q "$tmp/ycash6"
y6() { git -C "$tmp/ycash6" "$@"; }
y6 remote add origin "$url"
y6 config remote.origin.promisor true
y6 config remote.origin.partialclonefilter blob:none

take() {  # BRANCH: fetch its tip; is the copy there?
  y6 fetch -q --depth 1 --filter=blob:none origin "+refs/heads/$1:refs/heads/tip"
  at="ycash6 $1 ($(y6 rev-parse --short tip))"
  [ -n "$(y6 ls-tree tip "$dir")" ]
}

branch="${1:-$live}"
found=false
if [ "$branch" != "$live" ] && [ -n "$(y6 ls-remote --heads origin "refs/heads/$branch")" ] && take "$branch"; then
  found=true
fi
if ! $found; then
  if take "$live"; then
    found=true
  else
    # The date is before #250. A commit of the branch since then that touches the directory: the copy was there.
    y6 fetch -q --shallow-since=2026-12-22 --filter=blob:none origin "+refs/heads/$live:refs/heads/tip"
    if [ -n "$(y6 log -1 --format=%h tip -- "$dir")" ]; then
      echo "::error::$at has lost $dir: the model's copy cannot be compared"
      exit 1
    fi
    echo "::notice::$at has no $dir yet; the model's copy is not compared"
    exit 0
  fi
fi
y6 show "tip:$dir/SHA256SUMS" > "$tmp/SHA256SUMS"

python3 - "$tmp/SHA256SUMS" "$at" <<'PY'
import hashlib
import pathlib
import sys

sums = dict(reversed(line.split()) for line in open(sys.argv[1]) if line.strip())
bad = 0
for name in sorted(set(sums) | {'pq_multisig.py', 'pq_addr_prefix.py'}):
    here = [p for p in (pathlib.Path('scripts') / name, pathlib.Path('scripts/data') / name) if p.is_file()]
    if name not in sums:
        problem = 'is not in the copy\'s SHA256SUMS'
    elif not here:
        problem = 'is in the copy and not in this repository'
    elif hashlib.sha256(here[0].read_bytes()).hexdigest() != sums[name]:
        problem = 'differs from the copy'
    else:
        print('%s: same as in %s' % (name, sys.argv[2]))
        continue
    bad = 1
    print('::error::%s %s in %s' % (name, problem, sys.argv[2]))
if bad:
    print('Copy the files to ycash6 as contrib/pq-multisig-model/README.md there says, and run its vector generator.')
sys.exit(bad)
PY
