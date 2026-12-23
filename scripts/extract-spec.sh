#!/usr/bin/env bash
# Publish the plan's normative sections and the RPC contract through a tool, not a copy
# (plan Phase 0; N29, P4, P7). The whole contract — what is read, what is written, how the
# JSON is shaped — is documented at the top of scripts/extract_spec.py, which does the work.
#
# Usage: scripts/extract-spec.sh            write every copy         (`make spec`)
#        scripts/extract-spec.sh --check    exit 1 when any is stale  (`make spec-check`, run by `make status`)
#                                           (both include kogany's doc/ copies of ycash6's spec and contracts
#                                           when the kogany tree serves the RPCs; EXTRACT_SPEC_KOGANY_DIR override)
#        scripts/extract-spec.sh --check-workspace   only the copies in this repo (the workspace CI, which has no clones)
#        scripts/extract-spec.sh --check-upgrade     the upgrade/vault line's copies in the main trees
#                                                    (`make spec-check-upgrade`; trees that do not exist are skipped)
#        scripts/extract-spec.sh --write-upgrade     write those copies: the upgrade plan's section 10 trust statement
#                                                    and section 15 as doc/yellowback-spec.md, and the upgrade contract
#                                                    (`make spec-upgrade`; same EXTRACT_SPEC_*_DIR overrides and skips)
#        scripts/extract-spec.sh --check-in-term     the upgrade/vault-in-term line's copies (`make spec-check-in-term`):
#                                                    default the four main trees (upgrade/vault, in-term since 2026-10-09); EXTRACT_SPEC_*_DIR override
#        scripts/extract-spec.sh --write-in-term     write them: the upgrade spec with the in-term plan's IT-8 promise and
#                                                    sections 3-4, the contract with its section 4.1 delta (`make spec-in-term`)
#        scripts/extract-spec.sh --check-quantum     the upgrade/quantum-vaults line's copies (`make spec-check-quantum`): the
#                                                    trees whose rpc doc states rpcversion 7; EXTRACT_SPEC_*_DIR override
#        scripts/extract-spec.sh --write-quantum     write them: the in-term spec, the contract with the quantum delta
#                                                    (docs/plans/yellowback-quantum-rpc-delta.md section 4.10) (`make spec-quantum`)
#        scripts/extract-spec.sh --check-fees        the fees line's copies (`make spec-check-fees`): the trees whose rpc doc
#                                                    states rpcversion 8 (D-Q-23/24/25); EXTRACT_SPEC_*_DIR override
#        scripts/extract-spec.sh --write-fees        write them: the in-term spec, the quantum contract with the fees delta
#                                                    (docs/plans/yellowback-quantum-fees-rpc-delta.md section 4.11) (`make spec-fees`)
#        scripts/extract-spec.sh --check-prefix      the prefix line's copies (`make spec-check-prefix`): the trees whose rpc doc
#                                                    states rpcversion 9 (D-9); EXTRACT_SPEC_*_DIR override
#        scripts/extract-spec.sh --write-prefix      write them: the fees contract with the D-9 delta
#                                                    (docs/plans/yellowback-pq-prefix-rpc-delta.md section 4.12) (`make spec-prefix`)
#        scripts/extract-spec.sh --check-beta3       the beta3 line's copies (`make spec-check-beta3`): the trees whose rpc doc
#                                                    states rpcversion 10 (B3-D5); EXTRACT_SPEC_*_DIR override
#        scripts/extract-spec.sh --write-beta3       write them: the prefix contract with the beta3 delta
#                                                    (docs/plans/beta3/rpc-contract-delta.md section 4.13) (`make spec-beta3`)
#        scripts/extract-spec.sh --check-beta4       the beta4 line's copies (`make spec-check-beta4`): the trees whose rpc doc
#                                                    states rpcversion 11 (tag v2, D-T9); EXTRACT_SPEC_*_DIR override
#        scripts/extract-spec.sh --write-beta4       write them: the beta3 contract with the beta4 delta
#                                                    (docs/plans/beta4/rpc-contract-delta.md section 4.14) (`make spec-beta4`)
#        scripts/extract-spec.sh --check-<line>      <line> = yugen, freemove, pqready, beta7: the trees whose rpc doc states rpcversion
#                                                    12, 13, 14 or 15 (`make spec-check-<line>`); EXTRACT_SPEC_*_DIR override
#        scripts/extract-spec.sh --write-<line>      write them: the line before's contract with that line's section of
#                                                    docs/plans/pqready/rpc-contract-delta.md (4.15 to 4.18) (`make spec-<line>`)
#
# Python is always the workspace venv (.venv, created by `make bootstrap`); python3 is the
# fallback only so a bare checkout can still run the check.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3)"
exec "$PY" "$ROOT/scripts/extract_spec.py" "${1:---write}"
