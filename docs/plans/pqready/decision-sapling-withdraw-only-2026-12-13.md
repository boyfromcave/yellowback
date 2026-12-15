# Decision record: Sapling withdraw-only at a height of its own

**Decision PQ-D13 of the [PQREADY plan](pqready-plan.md), with PQ-D8 as amended. Taken in direction by the
Yellowback lead architect on 2026-12-12; its details decided on 2026-12-13 (§1.1).** Written for the Ycash
developers and the reviewers of the consensus change. It records the decision, the options that were weighed,
the evidence, what is given up, what is still open and what would reverse it. It is not the specification: the
byte-level rule is the cross-line contract in ycash6's `doc/yugen-node.md` ("Sapling withdraw-only"), and the
change passes the consensus review gate. Three independent reviews were performed on the ycash6 change (#227),
and a review of its fix commits.

Sapling is safe today. Nothing in this record says otherwise. Withdraw-only is not a response to a known
weakness in Sapling: it stops new value entering the older pool once Yugen, the post-quantum shielded pool,
is available, while every coin already in Sapling can still leave it.

The plan's notation is used throughout: **B** is the step 2 height of the coinbase rule (every value-carrying
coinbase output post-quantum, [the coinbase record](decision-coinbase-to-pq-2026-12-12.md)), **Y** the Yugen
activation height and **W** the Sapling-withdraw-only height.

## 1. The decision

1. **Sapling withdraw-only has a height of its own, W, per network.** It belongs to the Yugen step in scope
   (PQ-D8) but it is not tied to Yugen's activation. It is unset on every network until a release sets it.
2. **The rule.** At a height at or above W, a transaction whose Sapling value balance (`valueBalanceSapling`,
   Sapling spends minus Sapling outputs, the field as serialised) is negative is invalid, with the reject
   reason `bad-txns-sapling-withdraw-only`. Every transaction in a block is examined, the coinbase included.
   A value balance of zero or above is valid: Sapling spends, withdrawals to transparent and post-quantum
   addresses, Sapling change and Sapling-to-Sapling payments continue.
3. **W ≥ B on every network.** A schedule with W set and B unset, or W below B, is refused at start-up.
4. **From B, coinbase created earlier that is still unspent is released from forced shielding** (PQ-D5 as
   amended). With W ≥ B no coinbase coin, old or new, depends on a Sapling deposit when deposits end.

### 1.1 The decisions of 2026-12-13

- **W ≥ step 2** is confirmed as built (item 3 above): the start-up refusal on every line.
- **W ≥ Y**, as a start-up refusal. A schedule with W set and Y unset, or W below Y, is refused at start-up.
  **W = Y and W = B are allowed.** This settles the question the plan had left to the specification (S-1):
  "may equal" the Yugen height now reads "not below".
- **Keyed on W only, with no branch ID.** No network upgrade, branch ID or epoch enters the test. In
  particular kogany does not key it on upstream Zakura's NU8, which Ycash does not activate.
- **The order waiver.** The plan said N-6 (Sapling withdraw-only in the nodes) does not open before this
  record and the map M-4 are written. The lead architect waived that order: the ycash6 change was built
  first, and M-4 and this record are written after the code. The waiver covers that order only; the
  acceptance of N-6 is unchanged.

## 2. The rule as built

On ycash6 (#227, head `5734790ee`; the plan's M-4 map has every site with `file:line`):

- the check sits at the top level of `ContextualCheckTransaction` (`src/main.cpp:1309-1319`), so it runs for
  blocks at the block's height, for the mempool at the next block's height, and for the Yugen bundler's
  pre-check;
- the block refusal scores 100 and the mempool refusal 10 (`dosLevelConstricting`): once invalid at W, a
  deposit stays invalid;
- when the block before W connects, the mempool drops every deposit and its descendants, with a log line
  that is always on; a reorg forward across W does the same;
- the start-up order (`src/init.cpp:1743-1779`) and a guard on a changed or missing recorded W
  (`:2622-2657`), which names `-reindex`;
- `getblockchaininfo.saplingWithdrawOnly {height, nextblock}`, present only on a network that sets W;
  `rpcversion` stays 14 (no existing field changes);
- the wallet refuses, by name and before any proof, each send that would add value to Sapling, keeps change
  out of Sapling where the Sapling notes spent do not cover it, and stops the Sprout-to-Sapling migration
  from W.

On kogany (#79, open) the same check sits beside the Sprout and Orchard pool checks, keyed on W, with the
same reject string and a mempool score of 10; it pins ycash6's shared test vectors byte for byte.

## 3. Evidence

- **Two conflicts** (plan §4.3, from the kogany map §3d). (1) A legacy coinbase coin may only be spent into
  Sapling; once Sapling takes no deposits, and a Yugen deposit refuses coinbase coins, it would have no valid
  spend. (2) A Sapling coinbase is itself a deposit into Sapling. Both close when W ≥ B: from B no new
  coinbase pays Sapling, and no coinbase coin needs a shielded hop.
- **Sign of the value balance.** In both codebases the serialised `valueBalanceSapling` is spends minus
  outputs, so a negative value is a deposit. kogany also has a chain-value-pool delta with the opposite
  sign; the contract names the serialised field so the two lines cannot read it differently. A transaction
  with no Sapling part has a value balance of zero, because an older check refuses anything else.
- **No other way into Sapling.** Sprout deposits are closed since Canopy, there is no Orchard on these lines,
  and a Yugen transaction carries no Sapling part, so Yugen-to-Sapling goes through transparent and is
  caught there.
- **Tests on ycash6 at the fix commits:** the gtest suite (9/9, including the sign boundary, a deposit
  removed with its child, and the shared vectors); the functional test (wallet refusals; Sapling to Sapling,
  to transparent with a real Sapling change note, and to post-quantum; a legacy coinbase coin from before B
  spent to a transparent output after W; three bundled deposits into Yugen after W; a reorg across W); and
  the start-up test (each refused schedule, W = Y and W = B allowed, the guard in both directions).
- **Upstream reference.** Later upstream Zakura carries the same form (ZIP 219, `disabled_add_to_sapling_pool`,
  keyed on NU8) with a companion that refuses any Sapling output in a coinbase. It is not in kogany's pin.
  Ycash takes only the value-balance check; the coinbase half is already covered from B by the coinbase rule
  (`bad-cb-pq-only-shielded-output`).

## 4. Options considered

**For the conflicts** (plan §4.3, before the decision of 2026-12-12):

| Option | What it is | Trade-offs |
|---|---|---|
| **A. Order the heights, release at step 2** (taken, with C's own height) | W ≥ B; from B earlier coinbase is released from forced shielding | Amends PQ-D5. Withdraw-only waits for step 2, and step 2 waits for the pool gates. Forced shielding ends for every coinbase coin at B |
| B. A Sapling deposit carve-out for coinbase | Withdraw-only exempts transactions spending only coinbase, and the coinbase itself until step 2 | Sapling is then never truly withdraw-only; a named exception in a consensus rule, with no end date |
| C. Withdraw-only later than Yugen, with a period to move coins | W has its own height after B plus a period | Coins not moved in time are stranded unless A or B is added anyway; one more consensus height |
| D. Let Yugen deposits take coinbase coins | Change Yugen's deposit rules | Closes conflict 1 only; changes a decided Yugen rule |

**For W against Y** (2026-12-13):

| Option | Trade-offs |
|---|---|
| **W ≥ Y, refused at start-up** (taken) | Below Y Sapling is the only shielded destination (Sprout closed since Canopy, no Orchard), so W < Y would leave users with no shielded pool to deposit into. Costs nothing on the fast testnet, where Yugen is already active. On mainnet Sapling cannot be closed to deposits before Yugen is live |
| W unconstrained against Y | Allows closing Sapling to deposits early, for instance in answer to a Sapling soundness fault. But withdraw-only does not answer that case: counterfeit value would leave through withdrawals, which this rule allows. The turnstile is the defence there |
| Leave it to the specification | Risks a kogany build that accepts a schedule ycashd refuses. Not a chain split, but the release-train check would fail late |

**For the key** (2026-12-13):

| Option | Trade-offs |
|---|---|
| **A height, no branch ID** (taken) | One more consensus parameter and no new upgrade. Every node must carry the height before W, so it ships in a mandatory release well before W. A node that upgrades after W must run a full `-reindex` |
| A network upgrade with its own branch ID | Old nodes would separate cleanly at W, but a branch ID changes the signature hash for every transaction and every wallet, light client and signer must learn it, for a rule that adds no field and changes no signature. Far larger change footprint |
| Upstream's key (NU8) | Ycash does not activate NU8, so the rule would never fire on kogany while ycashd enforced it: a chain split at the first deposit at or above W |

## 5. Reasons

- It closes both conflicts with no exception list in a consensus rule.
- It is the smallest consensus footprint that does: one test on an existing field, one height, no new
  transaction field, no state, no branch ID (AGENTS.md prime directive: the smaller footprint).
- It matches the form upstream later adopted, so the code reads the same as the reference.
- W ≥ Y keeps a shielded destination open at every height on every network.
- Every coin in Sapling can still leave it; nothing already shielded is trapped.

## 6. What is given up

- PQ-D5 is amended: forced shielding ends for every coinbase coin at B, a larger relaxation than step 1.
- Between Y and W Sapling still takes deposits on any network where they differ; pages that describe Yugen
  say "from the withdraw-only height", not "from Yugen".
- Without a branch ID, W acts as a soft fork for nodes that do not carry it: an old node accepts a block at or
  above W that holds a deposit and keeps relaying deposits, and an upgraded peer scores each one. The
  remedy is operational: W ships in a mandatory release well before the height.
- A node first started on a release with W after its chain has passed W rebuilds its chain state
  (`-reindex` on ycashd; on kogany, delete the state cache and sync again).
- Clients that offer shielding into Sapling (YecWallet, YEW) must hide it from W; until they do, the node
  refuses such sends by name.
- Withdraw-only now waits for step 2, and step 2 waits for the pool gates.

## 7. Open

- **Decided later on 2026-12-13 by the lead architect:**
  - the fast testnet's heights: step 1 525,856, step 2 533,920, W 535,072 (deployment target 2026-12-14
    16:00 UTC);
  - the minimum peer protocol version is 270300 on the fast testnet only, from step 1 (525,856), so that
    nodes older than 6.25 drop off before they could split on spends of post-quantum coinbase freed from
    shielding (first set from step 2, moved to step 1 the same day; ycash6 #230, ycash-dd #243, kogany #81);
    mainnet is unchanged;
  - ycash-dd carries the fast-testnet step heights too (#243) but no W, as it has no Yugen;
  - the release is held for W: 6.25.0-beta6 ships the step heights and W together;
  - the fast-testnet pool's post-quantum payout address is generated in the pool wallet during the
    deployment.
- Mainnet W: none is set.
- kogany #79 (open): its reviews, its stranding test and the mixed ycashd and koganyd run (plan N-6).
- The client follow-ups: YecWallet and YEW hide shielding into Sapling from W (plan §15 RC-16). W ships in this
  release, so until then those actions fail from W with the node's named refusal.

## 8. The four-part check (AGENTS.md rule 4)

> Upstream Zakura (later than kogany's pin) stops new value entering Sapling in
> `crates/zakura-consensus/src/transaction/check.rs` (`disabled_add_to_sapling_pool`, ZIP 219) using
> **a network upgrade, NU8**, as the switch, together with a coinbase rule that refuses Sapling outputs.
> The Ycash equivalent is `ContextualCheckTransaction` on ycashd and the same `check.rs` on kogany, which
> **lack NU8**: Ycash's upgrade order is PQREADY, VAULT, YUGEN, and NU8 is never activated.
> So the adaptation is **the same value-balance test keyed on a height of its own, W, ordered at or above
> step 2 and the Yugen height and refused at start-up otherwise; the coinbase half is not ported, because
> the PQREADY coinbase rule already refuses any Sapling output in a coinbase from step 2.**

**The tier and the in-tier rung.** The tier is the network upgrade the PQREADY plan already is (AGENTS.md
prime directive). Within it the rule takes the lowest rung that works: a check on an existing transaction
field, with no opcode, no new transaction field, no per-vault or global state and no branch ID. A wallet-only
refusal (no consensus change) does not do, because any other wallet or a raw transaction could still deposit.

## 9. What would reverse it

- Pools that cannot meet step 2 while withdraw-only is wanted sooner: then a coinbase carve-out (option B)
  would have to be reopened.
- A finding that releasing old coinbase at step 2 breaks a rule another component relies on.
- A need to close Sapling to deposits before Yugen is live on a network: the W ≥ Y refusal is node-local
  schedule validation, not consensus, and a later release can relax it without a fork.
- Evidence that the soft-fork exposure of a height without a branch ID cannot be handled by a mandatory
  release (for instance a large share of hash power that does not upgrade): then a branch ID would be
  weighed again.

## 10. Sources

- The [PQREADY plan](pqready-plan.md): §4.3 (the conflicts and the decision), §8 M-4 (the map), N-6, §15.
- The [coinbase decision record](decision-coinbase-to-pq-2026-12-12.md): PQ-D5 as amended.
- ycash6 `doc/yugen-node.md`, "Sapling withdraw-only", at #227's head: the cross-line contract.
- ZIP 219 and upstream Zakura's `disabled_add_to_sapling_pool` (zakura-core commit `e9ef67982`).
- Three independent reviews performed on the ycash6 change (#227), and a review of its fix commits (internal reports).
