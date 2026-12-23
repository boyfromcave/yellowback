# The Yugen, PQREADY and beta7 RPC contract steps — RPC contract delta (`rpcversion` 12 to 15)

**Revision 2 (2026-12-23; revision 1: 2026-12-12).** The machine-readable form of four `rpcversion` steps for the contract generator
(`scripts/extract-spec.sh`; `make spec-yugen` / `make spec-check-yugen`, `make spec-freemove` /
`make spec-check-freemove`, `make spec-pqready` / `make spec-check-pqready`, `make spec-beta7` / `make spec-check-beta7`). They layer on the beta4 line's delta
([`../beta4/rpc-contract-delta.md`](../beta4/rpc-contract-delta.md) §4.14, `rpcversion` 11) exactly as that one
layers on the beta3 delta: the generator reads only the sections `### 4.15` to `### 4.18` below, one
per step, each on the one before. A node tree whose `doc/yellowback-rpc.md` states `rpcversion` 11 stays on the
beta4 line, untouched, unless its node reports 12 to 15 (`YELLOWBACK_RPC_VERSION`; the bridge in
`scripts/extract_spec.py`, for a node whose CI still requires the title 11).

Steps 12 and 13 were taken on the Yugen line (ycash6 and kogany `upgrade/yugen`) while the generator stopped at 11,
so the nodes' contract copies were edited by hand there; this file records them so that the copies are generated
again. Step 14 is the PQREADY coinbase rule ([`pqready-plan.md`](pqready-plan.md), PQ-D16). Step 15 is
6.25.0-beta7 ([`beta7-plan.md`](../beta7/beta7-plan.md)).

**No `yed_*` field changes shape in any of the four steps.** The `yed_*` contract is the beta4 line's with
`yed_getinfo.rpcversion` 12, 13, 14 or 15. Each step is taken by decision, as `3`, `4` and `10` were
(`doc/yellowback-rpc.md`, "`rpcversion` rule"): the changes are to stock calls and to the `yugen_*` calls, and the
number tells a client that the node it talks to has all of them.

**What each number means (ycash6 and kogany; ycash-dd when it reports the number).** Sources: ycash6
`doc/yugen-node.md` decision Y-6 and `doc/pqready.md` ("`rpcversion` is 14").

| `rpcversion` | Calls | Change |
|---|---|---|
| 12 | the `yugen_*` calls | the Yugen RPCs, first released at 12 (`YUGEN_RPC_VERSION` equals `yed_getinfo.rpcversion`) |
| 13 | `yugen_getinfo`; `getcoinbasetemplatefor` | free movement: `yugen_getinfo` gains `pool_cap_zat` and `pool_cap_next_zat`; `getcoinbasetemplatefor`'s `fund` no longer includes the Yugen record run (`yugenrun`, `yugenwithheld`) |
| 14 | `getblocktemplate`, `getcoinbasetemplatefor`, `getblockchaininfo.upgrades` | the PQREADY coinbase rule: `"pqcoinbase": {"step", "step1height", "step2height"}` on a network with a step 1 height; the `PQReady` entry in `upgrades`; from step 2 `getcoinbasetemplatefor` refuses `p2pkh`, `p2sh` and `sapling` with the existing error (code -5) and the reason appended, among others (`getcoinbasetemplatefor`'s `"fund": 0, "fundrule": "none"` from step 2, `getblocksubsidy.founders` 0, the `pq-coinbase-miner-address` refusals, a post-quantum `-mineraddress`; the full list is ycash6 `doc/yellowback-rpc.md`). No `yed_*`, `vault_*`, `set_*` or `yugen_*` result changes shape. The peer protocol version stays 270200 |
| 15 | `getblockchaininfo` and other stock calls | the post-quantum features of 6.25.0-beta7. 15 says that the node has `getblockchaininfo.pqfeatures`, not that it has a feature; the full list is in ycash6 `doc/yellowback-rpc.md`. `saplingNoDeposit` replaces `saplingWithdrawOnly` |

ycash-dd has no Yugen. When it reports 14 it carries the PQREADY additions of step 14 and none of the Yugen calls of
12 and 13; its `yed_*` contract is the same, since none of the four steps changes a `yed_*` shape.

### 4.15 RPC contract delta (`rpcversion` 12)

The beta4 line's contract with the delta below.

#### `yed_getinfo`

```json
{
  "rpcversion": 12
}
```

### 4.16 RPC contract delta (`rpcversion` 13)

The `rpcversion` 12 contract (§4.15 applied) with the delta below.

#### `yed_getinfo`

```json
{
  "rpcversion": 13
}
```

### 4.17 RPC contract delta (`rpcversion` 14)

The `rpcversion` 13 contract (§4.16 applied) with the delta below.

#### `yed_getinfo`

```json
{
  "rpcversion": 14
}
```

### 4.18 RPC contract delta (`rpcversion` 15)

The `rpcversion` 14 contract (§4.17 applied) with the delta below.

#### `yed_getinfo`

```json
{
  "rpcversion": 15
}
```
