# PQREADY plan: three upgrades, PQREADY → VAULT → YUGEN

**Revision 1 (2026-12-12). Draft for the Yellowback lead architect; nothing is implemented.**
Written for the Ycash developers and the reviewers of a consensus change. The plan splits what the
`upgrade/vault` and `upgrade/yugen` lines carry today into three network upgrades that activate in
order, and adds one new rule: mining rewards move to post-quantum transparent addresses in two
steps ([the decision record](decision-coinbase-to-pq-2026-12-12.md)). Its status block (§2) is
the record once work starts. Items are numbered **PQ-D\*** (decisions, §3), **R-\***
(requirements, §6) and by chunk letter (work packages, §8).

Three mapping reports are being written and are inputs to this plan. Where the plan needs their
content it says **TO BE FILLED FROM THE MAP** and names the report; nothing in those places is a
guess.

| Input | Path (workspace tree, internal) | State |
|---|---|---|
| ycash6 map | `reports/pqready-split-ycash6-map-2026-12-12.md` | in progress |
| kogany map | `reports/pqready-split-kogany-map-2026-12-12.md` | in progress |
| Clients inventory | `reports/pqready-split-clients-inventory-2026-12-12.md` | in progress |

## 1. Goal and non-goals

**Goal.** Ycash gains post-quantum signatures and addresses as an upgrade of its own, PQREADY,
that can be reviewed, tested and activated without the vault primitive or the Yugen pool. VAULT
and YUGEN follow as separate upgrades, each reviewable on its own. One branch, `upgrade/pqready`,
in each repository carries all three.

Sapling is safe today. PQREADY is preparation: it gives every holder and every miner a
post-quantum place to keep and move coins well before anyone needs one.

**PQREADY is done when:**

1. A node on `upgrade/pqready` with only PQREADY active validates and builds post-quantum
   spends and both coinbase steps, and refuses every vault and every Yugen transaction, on all
   three node lines, with the three lines agreeing block for block.
2. VAULT and YUGEN activate after it on the same branch with the rules they have today, plus the
   changes named in §4.
3. The gates of §10 are passed before any mainnet height is set.

**Non-goals.**

- No mining to Yugen (PQ-D3).
- No change to either signature scheme, to the address formats or prefixes, or to
  `OP_CHECKPQSIG`'s byte (0xc2). They move between upgrades; they are not redesigned.
- No change to the vault primitive, the set opcodes, the YED module's rules or Yugen's rules
  beyond what §4 names.
- No tidying of consensus code while moving gates (AGENTS.md rule 7).
- No mainnet activation height in this plan. Heights are set by a gate-passing release (§10).
- No new shielded pool rule in PQREADY. Sapling is untouched until YUGEN.

## 2. Execution status (authoritative; update as work lands)

Legend: `[ ]` not started, `[~]` in progress, `[x]` merged, `[-]` dropped by the lead architect.

| Chunk | What | dd | y6 | kogany + common fork | librustzcash6 | clients / infra / workspace |
|---|---|---|---|---|---|---|
| M-1 | ycash6 map | n/a | [~] | n/a | n/a | — |
| M-2 | kogany map | n/a | n/a | [~] | n/a | — |
| M-3 | Clients inventory | n/a | n/a | n/a | n/a | [~] |
| D-0 | Open decisions PQ-D9..PQ-D21 taken | — | — | — | — | [ ] |
| S-1 | PQREADY specification (rules, coinbase steps, registry predicate) | — | — | — | — | [ ] |
| B-1 | Branch `upgrade/pqready` cut in each repository | [ ] | [ ] | [ ] | [ ] | [ ] |
| N-1 | Upgrade PQREADY: branch ID, ordering, activation plumbing | [ ] | [ ] | [ ] | [ ] | — |
| N-2 | Signature schemes and addresses gated on PQREADY | [ ] | [ ] | [ ] | n/a | — |
| N-3 | Coinbase step 1 (allow, exempt) | [ ] | [ ] | [ ] | n/a | — |
| N-4 | Coinbase step 2 (require), height unset | [ ] | [ ] | [ ] | n/a | — |
| N-5 | VAULT regated after PQREADY; activated, not armed | [ ] | [ ] | [ ] | [ ] | — |
| N-6 | YUGEN regated after VAULT; Sapling withdraw-only; non-stranding constraint | n/a (PQ-D15) | [ ] | [ ] | [ ] | — |
| N-7 | Mining RPCs and wallet under the new coinbase rules | [ ] | [ ] | [ ] | n/a | — |
| C-1 | Clients (per the inventory) | n/a | n/a | n/a | n/a | [ ] |
| T-1 | Tests: unit, functional, cross-line parity | [ ] | [ ] | [ ] | [ ] | [ ] |
| T-2 | Devnet and qualification harness | — | — | — | — | [ ] |
| T-3 | Cost of post-quantum coinbase spends, measured | — | [ ] | — | — | [ ] |
| T-4 | CI | [ ] | [ ] | [ ] | [ ] | [ ] |
| T-5 | Full reindex of the fast-testnet chain | [ ] | [ ] | [ ] | — | — |
| W-1 | Docs, `docs/mapping.md`, AGENTS.md amendments, `repos.yaml` | — | — | — | — | [ ] |
| X-1 | Testnet migration | — | — | — | — | [ ] |
| P-1 | Pool outreach | — | — | — | — | [ ] |
| G | Gates before any mainnet height (§10) | [ ] | [ ] | [ ] | — | [ ] |

### 2.1 Run log

Rulings and decisions taken during the run, in order. Each is also written into the chunk it
changes.

*(empty)*

## 3. Decisions

Each decision that changes a consensus rule or a design gets a decision record (options
considered, trade-offs, reasons, what would reverse it) in this directory before its chunk opens.

| # | Decision | State | Record |
|---|---|---|---|
| PQ-D1 | Three upgrades in order, PQREADY → VAULT → YUGEN, on one branch `upgrade/pqready` cut from `upgrade/yugen` in each repository | **decided** 2026-12-12 (the brief for this plan) | this plan §4; a full record is owed (W-1) |
| PQ-D2 | PQREADY's scope: the two signature schemes (`OP_CHECKPQSIG` 0xc2), the post-quantum addresses, the two-step coinbase rule | **decided** 2026-12-12 (the brief for this plan) | this plan §4 |
| PQ-D3 | No mining to Yugen: no Yugen destination in `z_shieldcoinbase`, not a requirement | **decided** 2026-12-12 | [coinbase record](decision-coinbase-to-pq-2026-12-12.md) §4 |
| PQ-D4 | Coinbase step 1, at PQREADY activation: a coinbase output to the post-quantum pay-to-key-hash script with any registered scheme is valid and exempt from shield-before-spend; legacy and Sapling coinbase stay valid under today's rule | **decided** 2026-12-12 | coinbase record §1 |
| PQ-D5 | Coinbase step 2, at a later separately set height: every value-carrying coinbase output is such an output; Sapling coinbase ends; zero-value data outputs stay allowed; coinbase created before the height keeps the old rule | **decided** 2026-12-12 | coinbase record §1 |
| PQ-D6 | The coinbase rule refers to the scheme registry; a new script shape joins a short list of coinbase-eligible shapes in the upgrade that introduces it | **decided** 2026-12-12 | coinbase record §1 |
| PQ-D7 | VAULT's scope: the vault primitive, the set opcodes, the YED module; activated but not armed | **decided** 2026-12-12 (the brief for this plan); what "armed" means and what arms it is PQ-D19 | this plan §4 |
| PQ-D8 | YUGEN's scope: as today, plus Sapling withdraw-only | **decided** 2026-12-12 (the brief for this plan); the constraint it creates is PQ-D13 | this plan §4 |
| PQ-D9 | Activation shape for PQREADY and VAULT on existing testnets: the same height, or one after the other (the ycash6 map is testing both). Separate from PQ-D22, which is about the two coinbase heights | **open** | §7 |
| PQ-D10 | How and when the step 2 height is set, and whether it sits before, at or after VAULT and YUGEN | **open** | §10 |
| PQ-D11 | Do Yugen prover fee payouts (the coinbase record run) fall under step 2 | **open** | coinbase record §8 q.1 |
| PQ-D12 | Do voluntary development-fund outputs fall under step 2 | **open** | coinbase record §8 q.2 |
| PQ-D13 | Legacy coinbase created before step 2 must still be shieldable once Sapling is withdraw-only: how the two rules avoid stranding it | **open** (a design constraint, §4.3) | — |
| PQ-D14 | PQREADY's branch ID, its place in the upgrade order on each line, and what becomes of the scheme-admission height (`pqFalconHeight`) | **open** | §5 |
| PQ-D15 | The base branch where a repository has no `upgrade/yugen` (ycash-dd, chain-viz, hawkeye, ycash-infra and others), and whether ycash-dd carries YUGEN at all | **open** | §8 B-1 |
| PQ-D16 | Release line version numbers and the `rpcversion` step for `upgrade/pqready` | **open** | §8 N-7 |
| PQ-D17 | Pool outreach: who is contacted, what commitment is sought before step 2 has a height | **open** | §8 P-1 |
| PQ-D18 | Which coins the step 1 exemption covers: by the spend's height alone, or also by the coin's height (post-quantum coinbase coins already exist on the testnets) | **open** | coinbase record §8 q.6 |
| PQ-D19 | "Activated but not armed" for VAULT: the exact meaning for the primitive, the wYEC template and the YED module, and the act that arms each | **open** | — |
| PQ-D20 | kogany's coinbase rule diverges from upstream Zakura's (shield-first for post-quantum coinbase): how each upstream sync is checked for it | **open** | coinbase record §3.2 |
| PQ-D22 | The grace period: the span between the step 1 and step 2 heights exists to let pools get ready **and** to preserve fast-testnet history; the two heights are separate consensus parameters per network; a network with no step 2 height never enforces step 2; on an existing testnet the step 2 height is set above the tip | **decided** 2026-12-12 | coinbase record §1 item 4, §1.1 |
| PQ-D21 | What happens to the `upgrade/vault` and `upgrade/yugen` branches and their release trains once `upgrade/pqready` exists | **open** | §8 W-1 |

## 4. The three upgrades and what moves

Today (ycash6 `origin/upgrade/yugen`, `f1585c409`, `src/consensus/params.h`): `UPGRADE_VAULT`
carries the vault primitive, the set opcodes, the YED module **and** the post-quantum schemes,
which "ride" it (FN-DSA-512 additionally behind `pqFalconHeight`); `UPGRADE_YUGEN` "requires Vault
active at or below its height". kogany orders its upgrades `Canopy, Shadow, Vault, Yugen, Nu5…`.

| Upgrade | Carries | Moves from | New in this plan |
|---|---|---|---|
| **PQREADY** | SLH-DSA-SHA2-128s and FN-DSA-512 under `OP_CHECKPQSIG` (0xc2); the post-quantum pay-to-key-hash script and its addresses (`sqf…` / `sqs…` and the testnet and regtest forms); coinbase step 1; the definition of coinbase step 2 with its own height | the post-quantum parts of `UPGRADE_VAULT` | the upgrade itself; both coinbase steps; the registry predicate |
| **VAULT** | The vault primitive (`OP_CHECKSETSIG` 0xc0, `OP_CHECKSETDORMANT` 0xc1, `OP_CHECKSEQUENCEVERIFY` 0xb2, signer sets, templates), the wYEC template, the YED module and its addresses (`ybf…` / `ybs…`); **activated but not armed** | `UPGRADE_VAULT`, less the post-quantum parts | the "not armed" state (PQ-D19) |
| **YUGEN** | The Yugen pool as today | `UPGRADE_YUGEN` | Sapling withdraw-only; the non-stranding constraint (§4.3) |

### 4.1 What "moves" means

A rule that moves keeps its bytes and its tests and changes only the upgrade that switches it on.
The line-by-line list of gates that move, per file:

- ycash6: **TO BE FILLED FROM THE MAP** (`reports/pqready-split-ycash6-map-2026-12-12.md`).
- kogany and the common fork: **TO BE FILLED FROM THE MAP**
  (`reports/pqready-split-kogany-map-2026-12-12.md`).
- ycash-dd: derived from the ycash6 map through `docs/mapping.md` §19 once that map exists
  (chunk S-1); no separate map is being written.

### 4.2 Dependencies between the three

- VAULT needs PQREADY: vault owners are post-quantum keys, and YED addresses carry a scheme.
- YUGEN needs VAULT today by a stated rule. Whether that requirement is kept, or becomes
  "requires PQREADY": **TO BE FILLED FROM THE MAP** (both node maps), then a decision if the
  maps show a real dependency either way.
- Any other place where a PQREADY-only node would need vault or Yugen code to validate a block:
  **TO BE FILLED FROM THE MAP** (both node maps).

### 4.3 A design constraint to resolve (PQ-D13)

Coinbase created before the step 2 height keeps the old rule: it must be shielded before it is
spent. YUGEN makes Sapling withdraw-only. If both are in force, a legacy coinbase coin's only
shielded destination is Yugen, by a leaf deposit, a path that no test exercises today on either
line. **The two rules must not strand a coin.** This plan states the constraint and does not
choose the solution. The solution is a decision record of its own, and N-6 does not open
before it.

## 5. Upgrade identity (PQ-D14)

Open, and needed before N-1:

- PQREADY's consensus branch ID. Vault is `0x6d5b7a31` and Yugen `0x59474e30`; both stay unless
  PQ-D9 or the maps give a reason to change one.
- Where PQREADY sits in each line's upgrade list. It must come before Vault. On the C++ lines
  `CurrentEpoch()` takes the highest active index, so the position decides which branch ID
  signs when two upgrades share a height.
- Whether the scheme-admission height (`pqFalconHeight`) stays a separate parameter or is folded
  into PQREADY's height.
- The effect on `librustzcash6` and the common fork (`NetworkUpgrade`, `BranchId`):
  **TO BE FILLED FROM THE MAP** (ycash6 and kogany maps).

## 6. Requirements

| # | Requirement |
|---|---|
| R-1 | With only PQREADY active, every vault act, every set opcode, every `YED` module rule and every Yugen transaction is refused exactly as before any of them existed |
| R-2 | The post-quantum rules under PQREADY are byte-for-byte the rules that ride `UPGRADE_VAULT` today. A signature valid there is valid here and the reverse, apart from the branch ID it commits to |
| R-3 | Coinbase step 1 and step 2 are as the decision record states them. Step 2 has its own height, unset on every public network until its gates pass |
| R-13 | **The mining rule and its grace period.** The end rule is that a coinbase may pay only post-quantum addresses. Step 1 (at PQREADY activation) allows it and exempts it from forced shielding; step 2 (a separately set, later height) requires it; the span between is the grace period. The two heights are separate consensus parameters per network, and a network with no step 2 height never enforces step 2. On every existing testnet, the fast testnet above all, the step 2 height is set above the chain's tip, so every block already mined (legacy, Sapling and post-quantum coinbase, and post-quantum coinbase that was shielded under the old rule) stays valid and the chain validates from genesis with a reindex on all three node lines. Step 1 only loosens a rule and invalidates no past block (PQ-D22) |
| R-4 | The coinbase rule calls one registry predicate and one list of eligible shapes. The predicate is the same on all three node lines |
| R-5 | With PQREADY, VAULT and YUGEN all active, the chain accepts and refuses the same blocks as `upgrade/yugen` does today, except for the differences this plan names (coinbase steps, Sapling withdraw-only, "not armed") |
| R-6 | No coin is stranded by the combination of the coinbase rules and Sapling withdraw-only (PQ-D13) |
| R-7 | One change on every node line: ycash-dd, ycash6 and kogany, with `librustzcash6` and the common fork in the same change set where they implement the layer (§9) |
| R-8 | Every consensus change passes the consensus review gate (§9) |
| R-9 | A miner who finds a block is rewarded in full, at any address kind valid at that height. No rule in this plan lets a pool pay less |
| R-10 | Clients reach the node only through the interfaces AGENTS.md rule 2 names. PQREADY adds no private interface |
| R-11 | The smallest consensus footprint that meets R-1..R-6: an existing template before an opcode, an opcode before a transaction field, no new state where existing state answers the question. What was given up is recorded |
| R-12 | No activation height on any public network is set by this plan |

## 7. The activation shape (PQ-D9, open)

Two shapes are under study.

**Shape 1: same height on existing testnets.** On each testnet that already has Vault active,
PQREADY is given the height Vault already has (and YUGEN keeps its own). The existing chains
stay valid; nothing is reset. PQREADY-alone and the PQREADY-to-VAULT boundary are exercised only
on regtest, the devnet and any new network.

**Shape 2: one after the other.** PQREADY, VAULT and YUGEN activate at three distinct heights on
a network where none is active yet. Each boundary is crossed on a public testnet. Existing
testnets cannot take this shape without a reset or a new network.

The two are not exclusive across networks. Mainnet has no height in either. This decision is
about the PQREADY and VAULT heights only. The two coinbase heights are settled separately
(PQ-D22): they are always two parameters, and step 2 is always above an existing chain's tip.

**Criteria for choosing** (each answered in the decision record for PQ-D9):

| # | Criterion | Evidence needed |
|---|---|---|
| 1 | Are the existing testnet chains still valid block for block under shape 1, including transactions that committed to the Vault branch ID at heights where PQREADY is also newly active? | **TO BE FILLED FROM THE MAP** (ycash6 and kogany maps: branch ID use in sighash and in block validation) |
| 2 | Does shape 1 leave any PQREADY-only rule (R-1) untested on a public network, and is regtest plus devnet coverage enough for a consensus reviewer? | T-1 and T-2 coverage list |
| 3 | What does each shape cost the testnet operators and users: resets, resyncs, snapshot bundles, explorer and wallet state? | X-1; **TO BE FILLED FROM THE MAP** (clients inventory) |
| 4 | Which shape matches what mainnet will do? Mainnet will cross each boundary for the first time; a shape that never rehearses a boundary on a public network leaves that rehearsal to mainnet | lead architect |
| 5 | Can clients tell the three upgrades apart at one shared height (what they sign for, what they display)? | **TO BE FILLED FROM THE MAP** (clients inventory) |
| 6 | Does kogany's upgrade handling allow two upgrades at one height? | **TO BE FILLED FROM THE MAP** (kogany map) |
| 7 | Where does the step 2 height sit in each shape (PQ-D10)? | decision |

## 8. Work packages

Size classes: small, medium, large. Acceptance criteria are what a reviewer checks. A chunk whose
size depends on a map says so.

### M. Maps (in progress)

- **M-1 ycash6 map, M-2 kogany map, M-3 clients inventory.**
  *Acceptance:* each report lists, with `file:line` at a named commit, every place that reads
  the Vault or Yugen upgrade, classified as post-quantum, vault, Yugen or shared; names every
  dependency that crosses a new boundary; and states what it did not establish. The clients
  inventory lists, per repository, what reads a branch ID, an upgrade name, an `rpcversion` or a
  coinbase shape.

### S. Specification

- **S-1 PQREADY specification** (medium). The rules that move, the two coinbase steps at byte
  level, the registry predicate, the reject reasons, the test vector list; the ycash-dd gate
  list derived from the ycash6 map.
  *Acceptance:* every open question of the coinbase record §8 is either answered by a decision
  or marked as blocking a named chunk; the four-part check and the in-tier ladder answer are in
  the document; `make spec` (or the line's generator) carries it into the node trees; two
  independent reviews.

### B. Branches

- **B-1 Cut `upgrade/pqready`** (small). From `upgrade/yugen` in each repository that has one.
  Repositories without one (PQ-D15): the base is decided first.
  *Acceptance:* the branch exists in each repository at a recorded commit; `repos.yaml` and
  `make status` are changed only when the lead architect moves the branches of record (W-1);
  `upgrade/vault` and `upgrade/yugen` are untouched.

### N. Node lines: ycash-dd, ycash6, kogany + zakura-common-ycash, librustzcash6

The reference order is ycash-dd → ycash6 → kogany unless a line lacks the feature. Each N chunk
is one change set across the lines (§9).

- **N-1 The upgrade** (size: **TO BE FILLED FROM THE MAP**). PQREADY as a network upgrade:
  branch ID, position, `-nuparams` activation on regtest and devnet, `NetworkUpgrade` /
  `BranchId` in `librustzcash6` and the common fork, pins updated in `ycash6/Cargo.toml` and
  kogany's `[patch.crates-io]`.
  *Acceptance:* a regtest node activates PQREADY alone; `getblockchaininfo` reports it on all
  three lines with the same branch ID; no public network has a height; consensus review gate.

- **N-2 Schemes and addresses on PQREADY** (size: **TO BE FILLED FROM THE MAP**). The gates on
  `OP_CHECKPQSIG`, the post-quantum script template, standardness, address encoding and the
  wallet move from Vault to PQREADY.
  *Acceptance:* R-1 and R-2 hold in tests; the existing post-quantum unit, fuzz and functional
  tests pass with PQREADY alone; with all three active they pass unchanged; no line under
  `src/script/` changes beyond the gate (rule 7); consensus review gate.

- **N-3 Coinbase step 1** (small to medium). The spend-side exemption.
  *Acceptance:* on a network with the shielding rule on, a mature post-quantum coinbase coin
  spends to a transparent output, each scheme; a legacy coinbase coin still cannot; an immature
  one of either kind cannot; before PQREADY nothing changes; the coin-height question (PQ-D18)
  is implemented as decided and tested on both sides of the height; the three lines agree on a
  shared vector set; consensus review gate.

- **N-4 Coinbase step 2** (small to medium). The creation-side rule and its height.
  *Acceptance:* from the height, a coinbase with a value-carrying legacy output, or with a
  Sapling output, is refused; one with post-quantum outputs and zero-value data outputs (a
  price tag among them) is accepted; a coinbase coin created below the height still obeys the
  old spend rule; PQ-D11 and PQ-D12 are implemented as decided, each with a test; the step 2
  height is a consensus parameter of its own on each network, separate from the PQREADY height;
  a network with it unset never enforces step 2, at any height (tested); setting it at or below
  PQREADY's height is refused at start-up; the height is unset on every public network and the
  release workflow refuses to guess one; consensus review gate.

- **N-5 VAULT after PQREADY** (size: **TO BE FILLED FROM THE MAP**). The vault gates keep
  `UPGRADE_VAULT`; what they shared with the post-quantum rules is separated; "not armed" is
  implemented as PQ-D19 decides.
  *Acceptance:* the vault and YED suites pass with PQREADY and VAULT active; R-1 holds between
  the two heights; the YED golden vector is unchanged or its change is reviewed as a rule
  change; an unarmed network refuses what PQ-D19 says it refuses; consensus review gate.

- **N-6 YUGEN after VAULT** (size: **TO BE FILLED FROM THE MAP**). Yugen regated; Sapling
  withdraw-only; the PQ-D13 solution.
  *Acceptance:* does not open before PQ-D13 has a decision record; the Yugen suites pass with
  all three active; a Sapling deposit is refused from the YUGEN height and a withdrawal is
  accepted; the stranding test passes: a legacy coinbase coin created before step 2 is moved to
  a spendable form after YUGEN, on a network with the shielding rule on, on ycash6 and kogany;
  consensus review gate. ycash-dd's part depends on PQ-D15.

- **N-7 Mining RPCs and the node wallet** (medium). `getblocktemplate`,
  `getcoinbasetemplatefor`, the miner address options, `z_shieldcoinbase`, `z_sendmany` from a
  post-quantum coinbase coin, under step 1 and step 2. The `rpcversion` step (PQ-D16).
  *Acceptance:* after step 1 a wallet spends a mature post-quantum coinbase coin with an
  ordinary send; after step 2 a template built for a legacy or Sapling miner address is refused
  with a clear error, never built wrong; the RPC contract copies are regenerated; no `yed_*`
  shape changes without the version step.

### C. Clients

- **C-1 Clients** (size and split per repository: **TO BE FILLED FROM THE MAP**, clients
  inventory). YecWallet, lightwalletd, YEW and yewd, yolo, chain-viz, x402-ycash, hawkeye,
  ycash-infra, the explorer, the two sites.
  *Acceptance, common to all:* each client signs or verifies for the branch ID active at the
  height it acts at; accepts the new `rpcversion`; is tested against each node line; reaches
  the node only through its documented interface (R-10).
  *Acceptance, pool (yolo):* pays a post-quantum miner in full under step 1; refuses to start,
  or refuses the job, for a payout address that step 2 makes invalid, with a message that says
  why; needs no node change of its own.
  *Acceptance, wallets:* show a post-quantum coinbase coin as spendable after maturity under
  step 1; never offer a miner a payout address kind that step 2 has ended.

### T. Tests, devnet, CI

- **T-1 Tests** (large). Unit, functional and cross-line parity for every N chunk; the boundary
  matrix: nothing active, PQREADY only, PQREADY + VAULT, all three, and each coinbase step on
  each side of its height.
  *Acceptance:* the matrix runs on all three lines; a shared vector file is consumed by all
  three; every functional run fails on a skipped test; the leaf deposit of a coinbase coin under
  the shielding rule has a test on ycash6 and kogany.
- **T-2 Devnet and qualification harness** (medium). The devnet activates the three upgrades in
  either shape of §7; the harness in the workspace `qualify/` covers `upgrade/pqready`.
  *Acceptance:* one command brings up a network in each shape; the role walk mines to each
  address kind and crosses each boundary.
- **T-3 Cost of post-quantum coinbase spends** (small). Measured, not estimated: a pool-style
  consolidation of coinbase coins with each scheme (FN-DSA-512: 897-byte key + 666-byte
  signature per input; SLH-DSA-SHA2-128s: 32 + 7,856), the fee under the current fee rules, the
  wallet's input limit.
  *Acceptance:* a short report with transaction sizes and fees from a devnet run; it feeds P-1
  and the step 2 gate.
- **T-4 CI** (small to medium). The integration branch runs CI on push; PR runs as today; one
  full tier on the integration branch after batched merges, never per PR.
  *Acceptance:* `upgrade/pqready` has the tiers `upgrade/yugen` has; the consensus-delta report
  prints for it; no job waits or polls on a billed runner.

- **T-5 Full reindex of the fast-testnet chain** (small). With PQREADY active
  where PQ-D9 puts it and the step 2 height set above the tip, the existing fast-testnet chain
  is validated from genesis.
  *Acceptance:* a full reindex of the fast-testnet chain passes on ycash-dd, ycash6 and kogany
  and ends at the same tip hash on all three; the chain used contains legacy, Sapling and
  post-quantum coinbases and at least one post-quantum coinbase coin shielded under the old
  rule, each named by height in the result; the same run with the step 2 height unset passes;
  the same is done for each other existing testnet before it migrates. The run is niced and
  local, not on a billed runner.

### W. Workspace documents

- **W-1 Docs and working rules** (medium).
  *Acceptance:* `docs/mapping.md` gains a section for the split, with a row for each mismatch
  found, cited at the pins; `docs/plans/README.md` lists this plan; the decision records for
  PQ-D1 and for every open decision as it is taken are in this directory; `repos.yaml` moves
  branches of record only on the lead architect's word; **AGENTS.md amendments are proposed in
  this plan and applied when the first implementation chunk opens, not before**:

  | AGENTS.md today | Proposed amendment |
  |---|---|
  | Rule 2: `upgrade/vault` is the line being built | `upgrade/pqready` becomes the line being built; `upgrade/vault` and `upgrade/yugen` as PQ-D21 decides |
  | Rule 3: new opcodes "are gated on the Vault branch ID (`UPGRADE_VAULT`)" | `OP_CHECKPQSIG` is gated on PQREADY; the set opcodes and `OP_CHECKSEQUENCEVERIFY` stay on VAULT; never 0xbb–0xbf stands |
  | "Both lines carry the same branch ID (`0x6d5b7a31`)" | three branch IDs, the same on every line |
  | Client rules: "the new branch ID `0x6d5b7a31` for signing or verifying" | the branch ID active at the height, of three |
  | Release line numbering | as PQ-D16 decides |
  | Rule 4, rule 7, rule 8, the consensus review gate, the shared-defect rule | stand, unchanged |

### X. Testnet migration

- **X-1 Testnets** (medium to large, depends on PQ-D9). The public testnets move to
  `upgrade/pqready` binaries in the chosen shape.
  *Acceptance:* a written runbook before any node is touched; on each existing testnet the
  step 2 height, when it is set, is above that chain's tip at the time, and T-5 has passed for
  that chain; every node line stays in
  consensus across the move, checked by tip hash on each line; pools, explorer, light-wallet
  server and hosted wallet work after it; if the shape needs a reset or a new network, the
  runbook says what users lose and how they are told; snapshot bundles are republished if the
  chain changes.

### P. Pool outreach

- **P-1 Pool outreach** (medium; scope per PQ-D17). The measurement found 32 distinct miner
  payout addresses in the last 100,000 blocks, the top ten at 99.81%.
  *Acceptance:* a plain, positive note for miners and pools (what changes at step 1: nothing
  unless they choose; what changes at step 2; how to make a post-quantum payout address; what
  a spend costs, from T-3); a record of which operators were reached and what each needs,
  without naming any operator in a public repository unless they agree; the open questions of
  the coinbase record that touch pools (PQ-D11, PQ-D12, input cost) are answered with their
  input; the result is an input to the step 2 gate.

## 9. Review and the shared-defect rule

**The consensus review gate.** Every changed line under `src/consensus/`, `src/script/`,
`main.cpp` and `src/primitives/` on the C++ lines, and the corresponding consensus crates in
kogany and the common fork, is reviewed by two people independent of the author. The PR body
carries the four-part check (AGENTS.md rule 4) and the in-tier ladder answer: which rung, and why
a lower one will not do. A consensus PR without them is rejected at the gate. Where DigiByte has
no analogue, as for the coinbase rule, the PR says so and fills the check against the Ycash or
Zcash rule it changes.

| Chunk | Why | Reviews |
|---|---|---|
| S-1 | Defines the rules the others implement | Two independent |
| N-1, N-2 | Which upgrade switches signature validity on | Two independent, four-part check |
| N-3, N-4 | Which coinbase transactions and coinbase spends are valid | Two independent, four-part check, vectors read line by line |
| N-5, N-6 | Regating of the vault rules, the YED module and Yugen; Sapling withdraw-only | Two independent, four-part check |
| N-7 | Builds the transaction that pays miners | One independent plus the coordinator's own, the exact-amount tests read line by line |
| C-1 (signing paths) | A client that signs for the wrong branch ID loses nothing but fails; one that verifies wrongly can accept a bad payment | One independent per repository |

**The shared-defect rule.** A rule change is one change on every node line. An N chunk is
merged on ycash-dd, ycash6 and kogany together, with `librustzcash6` and the common fork in the
same change set where they implement the layer, and it is not done until the cross-line parity
tests (T-1) pass on the merged tips. A defect found on one line during this plan is checked on
the others before its fix merges anywhere.

## 10. Gates before any mainnet height

None of the three upgrades, and not step 2, gets a mainnet height until every gate that applies
to it is passed and recorded in §2. The heights are set by the gate-passing release, as on the
vault line.

| # | Gate | Applies to |
|---|---|---|
| G-1 | All decisions the upgrade depends on are taken and have decision records | each |
| G-2 | Every consensus chunk of the upgrade passed the consensus review gate on every line | each |
| G-3 | The boundary matrix (T-1) is green on all three lines at the release commits, and one full test tier ran on each integration branch | each |
| G-4 | The upgrade's boundary was crossed on a public testnet with all three node lines in consensus, or the PQ-D9 record says why regtest and devnet coverage stands in for it | each |
| G-5 | An external review of the post-quantum signature integration, findings closed or accepted in writing by the lead architect | PQREADY |
| G-6 | Node operators and the listed exchanges have upgraded, to the adoption bar the vault plan uses | each |
| G-7 | The vault line's own gates (the upgrade plan and the hardening plan) | VAULT and arming |
| G-8 | Yugen's own gates, and the PQ-D13 stranding test green on ycash6 and kogany | YUGEN |
| G-9 | Pool outreach (P-1) done; operators mining a stated share of recent blocks have confirmed they can pay to and spend from post-quantum addresses; T-3 shows ordinary payouts are practical | step 2 |
| G-12 | The step 2 height is above the tip of the network it is set on, and the grace period it leaves is the one agreed with pools (P-1) | step 2 |
| G-10 | PQ-D11 and PQ-D12 decided and implemented; a post-quantum address exists for every party a step 2 coinbase must still be able to pay | step 2 |
| G-11 | Release notes and the miner note are final, plain and positive; no page says or implies that Sapling is unsafe today | each |

The share in G-9 and the adoption bar in G-6 are numbers the lead architect sets (PQ-D10,
PQ-D17).

## 11. Risks

| Risk | What limits it |
|---|---|
| A gate is moved wrongly and a rule switches on with the wrong upgrade | R-1 and R-2 as tests; the boundary matrix; two reviews per moved gate |
| The three lines disagree at a boundary | One change set per rule; shared vectors; parity tests on merged tips |
| An upstream Zakura sync restores shield-first for post-quantum coinbase in kogany | PQ-D20; a parity test that fails if it happens |
| Step 2 is set before pools can follow, or at a height that cuts off mined blocks | G-9, G-12; the height is unset by default, unset means never enforced, and the release workflow refuses to invent it; T-5 |
| Coins stranded between the coinbase rules and Sapling withdraw-only | PQ-D13 blocks N-6; G-8 |
| Existing testnets fork or stall during migration | X-1 runbook; tip-hash checks per line |
| The maps find a dependency that makes a clean PQREADY-only node expensive | The maps come first; the split's scope is re-read against them before S-1 closes |

## 12. Inputs and references

- [Decision record: coinbase to post-quantum addresses](decision-coinbase-to-pq-2026-12-12.md).
- The three map reports named at the top (inputs, in progress).
- `reports/mainnet-coinbase-address-types-2026-12-12.md` and
  `reports/zakura-nu8-bonsai-comparison-2026-12-11.md` (internal).
- [`../yellowback-upgrade-plan.md`](../yellowback-upgrade-plan.md): the vault upgrade, its
  status block, the consensus review gate (§7 G-9, §9) and the tier statement (§10).
- [`../yellowback-quantum-plan.md`](../yellowback-quantum-plan.md) and
  [`../yellowback-quantum-spec.md`](../yellowback-quantum-spec.md): the two schemes and the
  addresses as built.
- [`../beta3/beta3-plan.md`](../beta3/beta3-plan.md): the run format this plan reuses.
- ycash6 `doc/yugen-node.md` on `upgrade/yugen`: Yugen's node decisions.
