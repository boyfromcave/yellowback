#!/usr/bin/env bash
# Is ycash6's copy of the Falcon multisig model (contrib/pq-multisig-model/) still this repository's model?
#
#   scripts/check-model-copy.sh [REF]        REF: a branch or tag of ycash6 (default upgrade/pqready)
#
# Every file in the copy's SHA256SUMS must be scripts/NAME or scripts/data/NAME here, with that hash. Only public
# files are read, over HTTPS. Without the directory on REF there is nothing to compare: a notice, and success.
set -euo pipefail
cd "$(dirname "$0")/.."

repo="https://github.com/${REPO_YCASH6:-boyfromcave/ycash6}.git"
ref="${1:-upgrade/pqready}"
dir=contrib/pq-multisig-model
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

git clone -q --depth 1 --filter=blob:none --no-checkout --branch "$ref" "$repo" "$tmp/ycash6"
at="ycash6 $ref ($(git -C "$tmp/ycash6" rev-parse --short HEAD))"
if [ -z "$(git -C "$tmp/ycash6" ls-tree HEAD "$dir")" ]; then
  echo "::notice::$at has no $dir yet; the model's copy is not compared"
  exit 0
fi
git -C "$tmp/ycash6" show "HEAD:$dir/SHA256SUMS" > "$tmp/SHA256SUMS"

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
