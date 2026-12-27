#!/usr/bin/env bash
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
#
# Data directory upgrade and downgrade, beta6 <-> beta7 (beta7 TR-9; docs/plans/beta7/sections/test-and-release.md).
#
#   scripts/datadir-updown.sh ycashd SEED WORK [insight]   steps 1-4 on a copy of a stopped beta6 ycashd directory
#   scripts/datadir-updown.sh kogany SEED WORK [insight]   steps 1-4 on a copy of a stopped beta6 koganyd directory
#   scripts/datadir-updown.sh wallet SEED WORK             step 5: a Bonsai key and a multisig record, beta7 -> beta6 -> beta7
#   scripts/datadir-updown.sh fresh-ycashd SEED WORK       step 6: a directory made by beta7 (-reindex of SEED's block files)
#   scripts/datadir-updown.sh fresh-kogany WORK            step 6: a state made by beta7 (synced from PEER)
#   scripts/datadir-updown.sh regtest WORK                 step 7: the regtest tests in Y6_TREE, with the real beta6 binaries
#
# SEED is a stopped fast-testnet directory past 536,224 made by 6.25.0-beta6 / v1.9.0-ycash.beta6: for ycashd the
# -datadir (ycash.conf beside testnet-yb-fast/), for koganyd the directory of kogany.toml and state/. It is copied
# (cp -c) to WORK and never started itself. A directory with a live node in it, or one under ~/ycash-mainnet, is refused.
#
# Environment:
#   Y6_OLD, Y6_NEW     ycashd 6.25.0-beta6 and beta7 (ycash-cli beside each)
#   K_OLD, K_NEW       koganyd v1.9.0-ycash.beta6 and beta7
#   PEER_RPC, PEER_COOKIE   the RPC (HOST:PORT) and .cookie of a ycashd with the address index on the same network,
#                      the tip and index reference; it is only read
#   STEP               blocks synced in steps 2 and 3 (default 50)
#   Y6_TREE            for regtest: the ycash6 tree whose qa/rpc-tests run (ZCASHD defaults to Y6_NEW)
#   TIMEOUT            seconds to wait for one sync (default 3600)
#   KOGANY_BONSAI=0    regtest: leave koganyd out of pq_bonsai_update.py (a build without Bonsai)
#   KOGANY_REQUIRE=1   regtest: a skipped koganyd leg is a failure
#
# Each check prints PASS or FAIL; the exit status is 1 if any check failed, 2 for a refused input.

set -u
STEP=${STEP:-50}
TIMEOUT=${TIMEOUT:-3600}
FAILS=0
HERE=$(cd "$(dirname "$0")" && pwd)

pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; FAILS=$((FAILS + 1)); }
refuse() { echo "REFUSED  $*" >&2; exit 2; }
check() { local what=$1; shift; if "$@"; then pass "$what"; else fail "$what"; fi; }
need() { for v in "$@"; do [ -n "${!v:-}" ] || refuse "$v is not set"; done; }

guard_dir() {   # never a live node's directory, never mainnet
    local d; d=$(cd "$1" 2>/dev/null && pwd -P) || refuse "$1 does not exist"
    case "$d" in "$HOME/ycash-mainnet"*|"$(cd ~ && pwd -P)/ycash-mainnet"*) refuse "$d is the mainnet directory";; esac
    if lsof +D "$d" 2>/dev/null | awk 'NR>1 {print $1}' | grep -qE 'ycashd|koganyd'; then
        refuse "$d is in use by a running node; stop it, or copy a stopped one"
    fi
}

copy_seed() {   # SEED WORK
    guard_dir "$1"
    [ -e "$2" ] && refuse "$2 exists; give a new directory"
    mkdir -p "$(dirname "$2")"
    cp -cR "$1" "$2" 2>/dev/null || cp -R "$1" "$2"
    find "$2" \( -name .lock -o -name '*.pid' -o -name LOCK.tr9 \) -delete 2>/dev/null
}

# ---- ycashd ------------------------------------------------------------------------------------------------

LDBKEYS=""
ldbkeys_build() {   # a reader of the block index flags (LevelDB), built once
    [ -n "$LDBKEYS" ] && return
    local dir=${TMPDIR:-/tmp}/datadir-updown-ldbkeys.$$ inc lib
    mkdir -p "$dir"
    inc=$(brew --prefix leveldb 2>/dev/null)/include; lib=$(brew --prefix leveldb 2>/dev/null)/lib
    cat > "$dir/k.cc" <<'EOF'
#include <leveldb/db.h>
#include <cstdio>
#include <string>
// k <index dir> <name>...: the value of each key ('F', name) of a ycashd block index, as a little-endian int
int main(int argc, char** argv) {
    leveldb::DB* db; leveldb::Options o; o.create_if_missing = false;
    leveldb::Status s = leveldb::DB::Open(o, argv[1], &db);
    if (!s.ok()) { fprintf(stderr, "%s\n", s.ToString().c_str()); return 2; }
    for (int i = 2; i < argc; i++) {
        std::string n = argv[i], k(1, 'F'), v; k += (char)n.size(); k += n;
        if (db->Get(leveldb::ReadOptions(), k, &v).ok()) {
            long h = 0; for (size_t j = 0; j < 4 && j < v.size(); j++) h |= (long)(unsigned char)v[j] << (8 * j);
            printf("%s=%ld\n", n.c_str(), h);
        } else printf("%s=absent\n", n.c_str());
    }
    delete db; return 0;
}
EOF
    c++ -std=c++17 -O1 -I"$inc" -L"$lib" -o "$dir/k" "$dir/k.cc" -lleveldb ||
        refuse "cannot build the LevelDB key reader (brew install leveldb)"
    LDBKEYS=$dir/k
}

ykeys() {   # DATADIR -> "old=<v> new=<v>" of the Sapling no-deposit height record (txdb.cpp, M.1.2)
    ldbkeys_build
    local idx; idx=$(echo "$1"/testnet-yb-fast/blocks/index)
    "$LDBKEYS" "$idx" saplingwithdrawonlyheight saplingnodepositheight |
        sed 's/saplingwithdrawonlyheight/old/; s/saplingnodepositheight/new/' | paste -sd' ' -
}

ycli() { "$(dirname "$YBIN")/ycash-cli" -datadir="$YDIR" "$@"; }

ystart() {   # BIN DATADIR [args]: start and wait for RPC; 1 if the node exits
    YBIN=$1; YDIR=$2; shift 2
    "$YBIN" -datadir="$YDIR" -daemon "$@" >/dev/null || return 1
    for _ in $(seq 1 600); do
        ycli getblockcount >/dev/null 2>&1 && return 0
        pgrep -f -- "-datadir=$YDIR" >/dev/null || return 1
        sleep 1
    done
    return 1
}

ystop() {
    ycli stop >/dev/null 2>&1
    for _ in $(seq 1 300); do pgrep -f -- "-datadir=$YDIR" >/dev/null || return 0; sleep 1; done
    return 1
}

peer() {   # METHOD [JSON params]: a call to the reference node
    curl -s --user "$(cat "$PEER_COOKIE")" -H 'content-type: text/plain' \
        --data "{\"jsonrpc\":\"1.0\",\"id\":1,\"method\":\"$1\",\"params\":${2:-[]}}" "http://$PEER_RPC/" | jq -c .result
}

ysync() {   # N: wait for N more blocks; prints the height reached
    local h0 h; h0=$(ycli getblockcount)
    for _ in $(seq 1 "$TIMEOUT"); do
        h=$(ycli getblockcount 2>/dev/null) || return 1
        [ "$h" -ge $((h0 + $1)) ] && { echo "$h"; return 0; }
        sleep 1
    done
    return 1
}

ytip() {   # wait until the node's best block is the reference's
    for _ in $(seq 1 "$TIMEOUT"); do
        [ "\"$(ycli getbestblockhash 2>/dev/null)\"" = "$(peer getbestblockhash)" ] && return 0
        sleep 2
    done
    return 1
}

no_reindex_asked() {   # LOG: the node never asked for -reindex
    ! grep -qiE 'restart with -reindex|you need to rebuild the database' "$1"
}

sample_addresses() {   # CLI-callable -> up to 60 addresses paid in the last 400 blocks (transparent and post-quantum)
    local tip; tip=$("$@" getblockcount)
    for h in $(seq $((tip - 400)) 8 "$tip"); do
        "$@" getblock "$("$@" getblockhash "$h")" 2 | jq -r '.tx[].vout[].scriptPubKey.addresses[]?'
    done | sort -u | head -60
}

compare_index() {   # ADDRESS FILE: the node's address index equals the reference's at the same tip
    local a ok=0 mine theirs
    [ -s "$1" ] || { echo "    no addresses to compare"; return 1; }
    while read -r a; do
        for call in getaddressbalance getaddressdeltas getaddressutxos; do
            mine=$(ycli "$call" "{\"addresses\":[\"$a\"]}" | jq -cS .)
            theirs=$(peer "$call" "[{\"addresses\":[\"$a\"]}]" | jq -cS .)
            [ "$mine" = "$theirs" ] || { echo "    $call $a differs: $mine / $theirs"; ok=1; }
        done
    done < "$1"
    return $ok
}

leg_ycashd() {   # SEED WORK [insight]
    need Y6_OLD Y6_NEW PEER_RPC PEER_COOKIE
    local seed=$1 work=$2 insight=${3:-} k0 k0v k h log
    copy_seed "$seed" "$work"
    log=$work/testnet-yb-fast/debug.log
    k0=$(ykeys "$work")
    echo "== ycashd ${insight:-plain} on a copy of $seed: $k0"
    case "$k0" in old=absent*) refuse "$seed has no Sapling withdraw-only record: not a beta6 directory past 536,224";; esac
    echo "-- step 2: beta7, $STEP blocks, stop, start"
    check "beta7 starts on the beta6 directory without -reindex" ystart "$Y6_NEW" "$work"
    h=$(ycli getblockcount)
    check "the seed is past 536,224 (height $h)" [ "${h:-0}" -gt 536224 ]
    h=$(ysync "$STEP") && pass "beta7 synced $STEP blocks (height $h)" || fail "beta7 synced $STEP blocks"
    ystop
    k=$(ykeys "$work")
    k0v=${k0#old=}; k0v=${k0v%% *}
    check "old key unchanged and new key present ($k)" [ "$k" = "old=$k0v new=$k0v" ]
    check "beta7 starts again" ystart "$Y6_NEW" "$work"
    ystop
    echo "-- step 3: beta6 on the same directory, $STEP blocks, stop"
    check "beta6 starts on the directory beta7 used, without -reindex" ystart "$Y6_OLD" "$work"
    h=$(ysync "$STEP") && pass "beta6 synced $STEP blocks (height $h)" || fail "beta6 synced $STEP blocks"
    ystop
    check "the keys after beta6 ($(ykeys "$work"))" [ "$(ykeys "$work")" = "old=$k0v new=$k0v" ]
    echo "-- step 4: beta7 again, to the network's tip"
    check "beta7 starts again" ystart "$Y6_NEW" "$work"
    check "beta7 ends on the network's tip ($(peer getblockcount))" ytip
    if [ -n "$insight" ]; then
        sample_addresses ycli > "$work/addresses.txt"
        ytip
        check "address index equals the reference's for $(wc -l < "$work/addresses.txt" | tr -d ' ') addresses" \
            compare_index "$work/addresses.txt"
    fi
    ystop
    check "no start asked for -reindex" no_reindex_asked "$log"
}

leg_wallet() {   # SEED WORK: step 5
    need Y6_OLD Y6_NEW
    local seed=$1 work=$2 bal0 bal rec0 rec bonsai addrs made log
    copy_seed "$seed" "$work"
    log=$work/testnet-yb-fast/debug.log
    echo "== wallet on a copy of $seed"
    ystart "$Y6_NEW" "$work" || { fail "beta7 starts"; return; }
    # the key text of pq_bonsai_vectors.json hd-0 (ycash6 src/test/data), network independent
    bonsai=$(ycli z_importpqkey '3:0:0:e04b63564201d469ccf1e971527e2893d1d49393f27c91f7b2bc1016093a6afb5efa6af6dced0642c4c628b449871dc2dfb3b6a000d0dd82e1d1c8e0' false | jq -r .address)
    check "beta7 imports a Bonsai key ($bonsai)" test -n "$bonsai" -a "$bonsai" != null
    addrs=$(for _ in 1 2 3; do ycli pqmultisig_newkey | jq -r .address; done | jq -R . | jq -sc .)
    made=$(ycli pqmultisig_create 2 "$addrs")
    ycli pqmultisig_import "$(echo "$made" | jq -c .record)" tr9 >/dev/null
    rec0=$(ycli pqmultisig_list | jq -cS .)
    check "beta7 holds the multisig record" [ "$(echo "$rec0" | jq length)" = 1 ]
    bal0=$(ycli z_gettotalbalance | jq -cS .)
    ystop
    echo "-- beta6 opens the wallet"
    check "beta6 starts with the wallet" ystart "$Y6_OLD" "$work"
    bal=$(ycli z_gettotalbalance | jq -cS .)
    check "beta6: the balance unchanged ($bal)" [ "$bal" = "$bal0" ]
    check "beta6: the multisig co-signer keys are still its own" \
        [ "$(echo "$addrs" | jq -r '.[]' | while read -r a; do ycli validateaddress "$a" | jq -r .ismine; done | sort -u)" = true ]
    ystop
    echo "-- beta7 again finds the records"
    check "beta7 starts again" ystart "$Y6_NEW" "$work"
    rec=$(ycli pqmultisig_list | jq -cS .)
    check "beta7: the same multisig record" [ "$rec" = "$rec0" ]
    check "beta7: the Bonsai key is its own" [ "$(ycli validateaddress "$bonsai" | jq -r .ismine)" = true ]
    bal=$(ycli z_gettotalbalance | jq -cS .)
    check "beta7: the balance unchanged" [ "$bal" = "$bal0" ]
    ystop
    check "no start asked for -reindex" no_reindex_asked "$log"
}

leg_fresh_ycashd() {   # SEED WORK: step 6
    need Y6_OLD Y6_NEW
    local seed=$1 work=$2 k
    guard_dir "$seed"
    [ -e "$work" ] && refuse "$work exists"
    mkdir -p "$work/testnet-yb-fast/blocks"
    grep -vE '^(insightexplorer|txindex|experimentalfeatures)=' "$seed/ycash.conf" | sed 's/^connect=.*/connect=0/' > "$work/ycash.conf"
    cp -c "$seed"/testnet-yb-fast/blocks/blk*.dat "$work/testnet-yb-fast/blocks/"
    echo "== a directory made by beta7 (-reindex of the block files of $seed)"
    ystart "$Y6_NEW" "$work" -reindex || { fail "beta7 makes the directory"; return; }
    for _ in $(seq 1 "$TIMEOUT"); do [ "$(ycli getblockcount)" -gt 536300 ] && break; sleep 5; done
    check "beta7 made it past 536,224 ($(ycli getblockcount))" [ "$(ycli getblockcount)" -gt 536300 ]
    ystop
    k=$(ykeys "$work")
    check "only the new key ($k)" test "${k%% *}" = old=absent -a "${k#* }" != new=absent
    local pid t
    "$Y6_OLD" -datadir="$work" -connect=0 > "$work/beta6.out" 2>&1 &
    pid=$!
    for t in $(seq 1 120); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    if kill -0 "$pid" 2>/dev/null; then
        kill "$pid"; wait "$pid" 2>/dev/null
        fail "beta6 still runs after 120 s: it did not refuse the directory"
        return
    fi
    wait "$pid" 2>/dev/null
    check "beta6 REFUSES it: $(grep -ao 'has no record of the Sapling withdraw-only height' "$work/beta6.out" "$work/testnet-yb-fast/debug.log" | head -1)" \
        grep -aq 'has no record of the Sapling withdraw-only height' "$work/testnet-yb-fast/debug.log"
}

# ---- koganyd -----------------------------------------------------------------------------------------------

kcall() {   # METHOD [JSON params]
    curl -s --user "$(cat "$KDIR/rpc/.cookie")" -H 'content-type: application/json' \
        --data "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"$1\",\"params\":${2:-[]}}" "http://$KRPC/" | jq -c .result
}

kprep() {   # DIR: point the config at DIR, no stop height
    KDIR=$1
    local from; from=$(grep -m1 '^cache_dir' "$KDIR/kogany.toml" | sed 's/.*"\(.*\)\/[a-z]*"/\1/')
    sed -i '' "s|$from|$KDIR|g; /^debug_stop_at_height/d" "$KDIR/kogany.toml"
    KRPC=$(awk '/^\[rpc\]/{r=1} r&&/^listen_addr/{gsub(/"/,"",$3); print $3; exit}' "$KDIR/kogany.toml")
}

kstart() {   # BIN
    KBIN=$1
    (cd "$KDIR" && exec "$KBIN" -c kogany.toml start >> koganyd.log 2>&1) &
    KPID=$!
    for _ in $(seq 1 600); do
        [ -f "$KDIR/rpc/.cookie" ] && [ "$(kcall getblockcount)" != "" ] && [ "$(kcall getblockcount)" != null ] && return 0
        kill -0 "$KPID" 2>/dev/null || return 1
        sleep 1
    done
    return 1
}

kstop() {
    kill -INT "$KPID" 2>/dev/null
    for _ in $(seq 1 300); do kill -0 "$KPID" 2>/dev/null || return 0; sleep 1; done
    return 1
}

ksync() {   # N
    local h0 h; h0=$(kcall getblockcount)
    for _ in $(seq 1 "$TIMEOUT"); do
        h=$(kcall getblockcount); [ "$h" != null ] && [ "$h" -ge $((h0 + $1)) ] && { echo "$h"; return 0; }
        kill -0 "$KPID" 2>/dev/null || return 1
        sleep 1
    done
    return 1
}

ktip() {
    for _ in $(seq 1 "$TIMEOUT"); do
        [ "$(kcall getbestblockhash)" = "$(peer getbestblockhash)" ] && return 0
        kill -0 "$KPID" 2>/dev/null || return 1
        sleep 2
    done
    return 1
}

kstate() { find "$KDIR/state/state" -maxdepth 3 -name testnet -type d | head -1; }

kcompare_index() {   # ADDRESS FILE
    local a ok=0 mine theirs
    [ -s "$1" ] || { echo "    no addresses to compare"; return 1; }
    while read -r a; do
        mine=$(kcall getaddressbalance "[{\"addresses\":[\"$a\"]}]" | jq -cS '{balance,received}')
        theirs=$(peer getaddressbalance "[{\"addresses\":[\"$a\"]}]" | jq -cS '{balance,received}')
        [ "$mine" = "$theirs" ] || { echo "    getaddressbalance $a differs: $mine / $theirs"; ok=1; }
    done < "$1"
    return $ok
}

leg_kogany() {   # SEED WORK [insight]
    need K_OLD K_NEW PEER_RPC PEER_COOKIE
    local seed=$1 work=$2 insight=${3:-} st v0 v h0f
    copy_seed "$seed" "$work"
    kprep "$work"
    st=$(kstate); [ -n "$st" ] || refuse "$seed has no testnet state"
    v0=$(cat "$st/version"); cp "$st/ycash-pq-coinbase-heights" "$work/heights.beta6" 2>/dev/null ||
        refuse "$seed has no ycash-pq-coinbase-heights: not a beta6 state"
    echo "== koganyd ${insight:-plain} on a copy of $seed: state $v0, heights $(tr '\n' ' ' < "$work/heights.beta6")"
    echo "-- step 2"
    check "beta7 starts on the beta6 state" kstart "$K_NEW"
    h=$(ksync "$STEP") && pass "beta7 synced $STEP blocks ($h)" || fail "beta7 synced $STEP blocks"
    kstop
    st=$(kstate); v=$(cat "$st/version")
    check "state format $v0 -> $v: same major, beta6 opens it" [ "${v%%.*}" = "${v0%%.*}" ]
    check "ycash-pq-coinbase-heights unchanged" cmp -s "$st/ycash-pq-coinbase-heights" "$work/heights.beta6"
    check "beta7 starts again" kstart "$K_NEW"; kstop
    echo "-- step 3"
    check "beta6 starts on the state beta7 used" kstart "$K_OLD"
    h=$(ksync "$STEP") && pass "beta6 synced $STEP blocks ($h)" || fail "beta6 synced $STEP blocks"
    kstop
    echo "-- step 4"
    check "beta7 starts again" kstart "$K_NEW"
    check "beta7 ends on the network's tip ($(peer getblockcount))" ktip
    if [ -n "$insight" ]; then
        sample_addresses kcall_cli > "$work/addresses.txt"
        ktip
        check "address balances equal the reference's for $(wc -l < "$work/addresses.txt" | tr -d ' ') addresses" \
            kcompare_index "$work/addresses.txt"
    fi
    kstop
    check "no start asked for a rebuild" ! grep -qiE 'delete.*(state|database)|incompatible.*state' "$work/koganyd.log"
}

kcall_cli() {   # ycash-cli shaped wrapper for sample_addresses: METHOD ARGS...
    local m=$1; shift
    local a p=""
    for a in "$@"; do
        if [[ "$a" =~ ^[0-9]+$ ]]; then p="$p,$a"; else p="$p,\"$a\""; fi
    done
    p=${p#,}
    kcall "$m" "[$p]" | jq -r 'if type=="string" then . else . end'
}

leg_fresh_kogany() {   # WORK: step 6
    need K_OLD K_NEW
    local work=$1 seedcfg=${KOGANY_CONFIG:-}
    [ -n "$seedcfg" ] || refuse "KOGANY_CONFIG (a kogany.toml for the network) is not set"
    [ -e "$work" ] && refuse "$work exists"
    mkdir -p "$work"; cp "$seedcfg" "$work/kogany.toml"; kprep "$work"
    echo "== a state made by beta7"
    kstart "$K_NEW" || { fail "beta7 starts on an empty state"; return; }
    for _ in $(seq 1 "$TIMEOUT"); do h=$(kcall getblockcount); [ "$h" != null ] && [ "$h" -gt 536300 ] && break; sleep 5; done
    check "beta7 made it past 536,224 ($(kcall getblockcount))" [ "$(kcall getblockcount)" -gt 536300 ]
    kstop
    if kstart "$K_OLD"; then
        echo "NOTE  beta6 koganyd opens a state made by beta7 (M.1.3: the record file is the same), tip $(kcall getblockcount)"
        kstop
    else
        echo "NOTE  beta6 koganyd refuses a state made by beta7: $(tail -3 "$work/koganyd.log")"
    fi
}

# ---- step 7 ------------------------------------------------------------------------------------------------

leg_regtest() {   # WORK
    need Y6_OLD Y6_NEW Y6_TREE
    local work=$1 t kb7
    for t in pq_bonsai_update.py pq_multisig_update.py pq_datadir_roundtrip.py; do
        [ -f "$Y6_TREE/qa/rpc-tests/$t" ] || { fail "$t is not in $Y6_TREE"; continue; }
        mkdir -p "$work/$t"
        echo "== $t"
        kb7=${K_NEW:-}
        if [ "$t" = pq_bonsai_update.py ] && [ "${KOGANY_BONSAI:-1}" = 0 ]; then
            kb7=""; echo "SKIPPED koganyd leg of $t: KOGANY_BONSAI=0 (the koganyd build has no Bonsai)"
        fi
        if (cd "$Y6_TREE/qa/rpc-tests" && YCASHD_BETA6=$Y6_OLD ZCASHD=${ZCASHD:-$Y6_NEW} \
                KOGANY_BETA6_BIN=${K_OLD:-} KOGANY_BETA7_BIN=$kb7 PQ_CROSS_LINE_REQUIRE=${KOGANY_REQUIRE:-0} \
                python3 "$t" --tmpdir="$work/$t" --portseed=$((RANDOM % 200 + 300))) > "$work/$t.log" 2>&1; then
            pass "$t ($(grep -cE '^SKIPPED' "$work/$t.log") legs skipped)"
        else
            fail "$t: $(tail -5 "$work/$t.log" | tr '\n' ' ')"
        fi
    done
}

cmd=${1:-}; shift || true
case "$cmd" in
    ycashd) leg_ycashd "$@";;
    kogany) leg_kogany "$@";;
    wallet) leg_wallet "$@";;
    fresh-ycashd) leg_fresh_ycashd "$@";;
    fresh-kogany) leg_fresh_kogany "$@";;
    regtest) leg_regtest "$@";;
    *) sed -n '6,30p' "$0"; exit 2;;
esac
echo "$( [ "$FAILS" = 0 ] && echo 'RESULT PASS' || echo "RESULT FAIL ($FAILS)")"
[ "$FAILS" = 0 ]
