# Decision record: mining rewards move to post-quantum transparent addresses, in two steps

**Decisions PQ-D3..PQ-D6, PQ-D11, PQ-D12 and PQ-D22 of the [PQREADY plan](pqready-plan.md). Taken by the
Yellowback lead architect, 2026-12-12; amended the same day (§1.2).** Written for the Ycash developers and the reviewers of the consensus
change. It records the decision, the options that were weighed, the evidence, what is given up,
what is still open and what would reverse it. It is not the specification: the byte-level rule is
written in the PQREADY specification (plan chunk S-1) and reviewed at the consensus review gate.

Sapling is safe today. Nothing in this record says otherwise. The decision is about where newly
mined coins rest and how they move once post-quantum addresses exist, so that miners have a
post-quantum path for their rewards from the first day those addresses are valid.

## 1. The decision

**The end rule, plainly: a coinbase may pay only post-quantum addresses.** It is reached in two
steps. Step 1 allows it and frees it from forced shielding; step 2, at a separately set, later
height, requires it. The span between the two heights is the **grace period**.

1. **No mining to Yugen will be built.** Not a Yugen destination in `z_shieldcoinbase`, not a
   Yugen coinbase, and not a requirement of any upgrade. (PQ-D3)
2. **Coinbase moves to post-quantum transparent addresses in two steps.**
   - **Step 1, at the step-1 height (own parameter per network; PQREADY activation where none
     is already active) (allow).** A coinbase output paid to the post-quantum
     pay-to-key-hash script, with any registered signature scheme, is valid, and a coin created
     by such an output is **exempt from the rule that coinbase must be shielded before it is
     spent**. Coinbase maturity (100 blocks) is unchanged. Legacy transparent coinbase and Sapling
     coinbase stay valid and stay under today's rule. (PQ-D4)
   - **Step 2, at a later, separately set height (require).** Every value-carrying coinbase
     output must be such a post-quantum output. Sapling coinbase ends. Zero-value data outputs
     (the Yellowback coinbase price tags) stay allowed. There are **no exceptions**: the
     miner payout, any prover fee payout that is a coinbase output, and any voluntary
     development-fund payment are all bound (PQ-D11, PQ-D12). Coinbase created before the step 2
     height keeps the old rule until that height; **from step 2, earlier coinbase that is still
     unspent is released from forced shielding** and spends like any transparent coin once
     mature. (PQ-D5 as amended, §1.2)
3. **The rule names the scheme registry and a short list of script shapes, not schemes.** A newly
   registered signature scheme qualifies without a change to the coinbase rule. A new script
   shape becomes coinbase-eligible only by being added to the list of coinbase-eligible shapes in
   the upgrade that introduces the shape. At PQREADY the list has one entry: the post-quantum
   pay-to-key-hash script. (PQ-D6)
4. **The grace period is part of the rule, and it has two purposes.** It lets pools and miners
   get ready, and it preserves the history of the existing testnets, the fast testnet above all.
   The step 1 height and the step 2 height are **separate consensus parameters, per network**. A
   network with no height set for step 2 never enforces step 2. On every existing testnet the
   step 2 height is set above the chain's tip at the time it is set, so every block already
   mined stays valid. (PQ-D22)

### 1.1 Why no past block becomes invalid

- **Step 1 only loosens a rule.** It makes one more kind of spend valid (a mature post-quantum
  coinbase coin spent to a transparent output). Every block and transaction valid before it is
  valid after it. That includes post-quantum coinbase coins that were shielded under the old
  rule: shielding stays allowed, it is only no longer required for them.
- **Step 2 tightens one rule and loosens another, and only from its height.** It tightens what a
  coinbase may pay; it releases earlier coinbase from forced shielding, which can make no past
  block invalid. Blocks below the height are not examined by it. With the height above the tip, the legacy, Sapling and post-quantum coinbases
  already on a chain all stay valid, and the chain validates from genesis.
- This statement is about the coinbase rule. Whether the *signature* rules keep an existing
  testnet valid when PQREADY and VAULT share a height or follow one another is a separate
  decision (PQ-D9 of the plan; **decided 2026-12-12**: a real slot, the fast testnet keeps PQREADY at 510,400).

The plan makes this testable: a full reindex of the fast-testnet chain on all three node lines
(plan requirement R-13, chunk T-5).

### 1.2 Amendments of 2026-12-12

Decided by the lead architect after the mapping reports, the same day as the decision.

- **Step 1 has its own height parameter per network.** It is PQREADY's activation height on a
  network where PQREADY is not yet active, and a height above the tip on a chain where the
  post-quantum rules are already active (the fast testnet), so that binaries already running
  there are not forked off by a relaxation applying from a past height. The earlier wording was
  "Step 1, at PQREADY activation".
- **Step 2 releases earlier coinbase.** The earlier wording was "Coinbase created before the
  step 2 height keeps the old rule: it is shielded before it is spent". The reason is the plan's
  PQ-D13: Sapling becomes withdraw-only at a height of its own, never below the step 2 height,
  and a coin that still needed a shielded hop then would have nowhere to go. With the release,
  no coinbase coin depends on a Sapling deposit after step 2 (plan §4.3).
- **No exceptions at step 2** (PQ-D11, PQ-D12). Provers and the development fund need
  post-quantum payout addresses before step 2; bundler and prover payout registration must
  accept them and, from step 2, require them.

## 2. The rule today

- **ycashd (both C++ lines).** A transaction that spends a coinbase coin must wait 100 blocks
  (`COINBASE_MATURITY`, `ref/ycash/src/consensus/consensus.h:32`) and must have no transparent
  output: `ref/ycash/src/main.cpp:2396-2411`, reject reason
  `bad-txns-coinbase-spend-has-transparent-outputs`. The rule is switched by
  `fCoinbaseMustBeShielded` (`ref/ycash/src/consensus/params.h:244`): true on mainnet and testnet,
  false on regtest (`ref/ycash/src/chainparams.cpp:90`, `:342`, `:553`). The test is
  `!tx.vout.empty()`: it does not look at the script of the coin being spent or of the outputs.
  The same code is at `src/main.cpp:3049-3065` in ycash6 `origin/upgrade/yugen` (`f1585c409`).
- **kogany.** `coinbase_spend_restriction`, `crates/zakura-chain/src/transaction.rs:586-598`
  (`origin/upgrade/yugen`, `0fd9a4e87`): the same rule, tested as `self.outputs().is_empty()`.
- **What a miner can be paid to today.** A legacy transparent address; a Sapling address since
  Heartwood; and, once Vault is active, a post-quantum address
  (`getcoinbasetemplatefor`, on all three node lines). A post-quantum coinbase coin is treated
  like any other transparent coinbase coin: it can only be spent into a shielded pool.
- **Yugen.** A coinbase is never a Yugen transaction (`bad-yugen-coinbase`, ycash6
  `src/main.cpp:1389-1394`; rule CB-2, `doc/yugen-node.md` decision N-D14). A bundle's deposit of
  a coinbase coin is skipped; "Coinbase coins deposit by a leaf, where the shielding rule applies
  unchanged" (`doc/yugen-node.md` decision N-D13).

So today a miner paid at a post-quantum address has a post-quantum coin only while it rests. To
spend it, the whole amount must first pass through Sapling.

## 3. Evidence

### 3.1 Where mainnet miners are paid

Source: *Ycash mainnet: where miners' coinbase rewards were paid, heights 570,000 to 3,133,261*
(`reports/mainnet-coinbase-address-types-2026-12-12.md`, internal, measured 2026-12-12 from a
synced mainnet ycashd). Every block in the range was read.

| Fact | Value |
|---|---|
| Blocks scanned | 2,563,262 (heights 570,000 to 3,133,261, no gaps) |
| Miner paid to transparent outputs only | 2,562,998 blocks, **99.990%** |
| Miner paid to a shielded (Sapling) output only | **262** blocks, 0.010% |
| Both kinds in one coinbase | 0 |
| No miner payout (heights 852,321 and 853,002) | 2 |
| Heartwood (shielded coinbase possible from) | height 1,100,003; first shielded payout seen at 1,102,711 |
| Distinct miner addresses, last 100,000 blocks | **32**; the top ten take **99.81%** of blocks with a transparent payout |
| How transparent coinbase was spent (random sample) | **2,000 of 2,000** spent, each by a transaction with no transparent output and at least one Sapling output |
| Blocks paying a bare public key (pay-to-pubkey) | **207,171**, heights 2,715,734 to 3,133,260, 322,927.15 YEC |

What the numbers say:

- **Miners already choose transparent payout.** Shielded coinbase has been available since
  Heartwood and was used for 262 blocks. In the last 100,000 blocks it is 52 (0.052%).
- **Private mining is not what the shielding rule delivers in practice.** The payout address is
  public in 99.990% of blocks. The rule then adds one forced hop into Sapling.
- **The set of parties who must change a payout address is small.** 32 addresses in the last
  100,000 blocks, ten of them 99.81%. Outreach is to a handful of pools and solo miners.
- **A large recent share of rewards rests in pay-to-pubkey outputs**, where the public key is on
  the chain from the moment of payout. A post-quantum payout address is the direct improvement
  for exactly these miners.

Limits of the measurement, as the report states them: a shielded output's recipient is not
visible; the spend check is a 2,000-output sample of the first miner output per block; the
pay-to-pubkey classification was confirmed by re-reading 300 of the 207,171 blocks.

### 3.2 How upstream Zcash (Zakura) treats post-quantum coinbase

Source: *Zakura v1.9.3 (NU8 testnet, "Bonsai" post-quantum transparent outputs) compared with
kogany and ycash6* (`reports/zakura-nu8-bonsai-comparison-2026-12-11.md`, internal), §5 and
§12.3-12.4. Summary of what those sections establish from upstream code:

- From NU8 a coinbase may pay a post-quantum ("Bonsai") output directly.
- That output is **not** exempt from shield-first. It can be spent only by a transaction with no
  transparent and no post-quantum outputs, after the same 100-block maturity.
- From NU8 the only pool that accepts new value is Ironwood, which reuses Orchard's proof system
  (elliptic-curve). The report found no post-quantum shielded destination in the upstream code.
- The report's own summary: upstream keeps one uniform shield-first rule and gives up
  post-quantum continuity for mining rewards.

Ycash takes the other side of that trade (§5, option D). This is a deliberate divergence from
upstream on a consensus rule. The report lists the coinbase rule helper as a merge collision
(its §7, row C8); a future Zakura sync must keep the Ycash rule. The kogany work package of the
plan carries that as an acceptance criterion.

§12.4 of the same report also records that a leaf deposit of a coinbase coin into Yugen is
allowed by the rules on both ycash6 and kogany and is **exercised by no test** on either line.
That matters to the constraint in §8.

## 4. Why mining to Yugen was rejected (PQ-D3)

The lead architect's reasons, each checked against ycash6 `origin/upgrade/yugen` (`f1585c409`)
where a document or the code states it:

1. **A coinbase can only enter Yugen by one transfer that the wallet proves itself.** A coinbase
   is never a Yugen transaction (CB-2, N-D14), and a bundle's deposit of a coinbase coin is
   skipped (N-D13), so the cheap, shared path (a bundle) is closed to coinbase by design. What is
   left is a leaf deposit: one transaction per deposit, proved by the depositor. Confirmed in
   `doc/yugen-node.md` (N-D13, N-D14).
2. **Transaction size.** A leaf carries its proofs in the transaction; "One leaf (≤ 1,556,000
   bytes) fits a block" (`doc/yugen-node.md`, N-D3). A miner or pool that moved every reward into
   Yugen would take a large share of block space for it. Confirmed as a size bound; the typical
   size of a coinbase deposit leaf was not measured for this record.
3. **It would put always-on services in the path of a miner being paid.** Paying a Yugen address
   needs a prover, and resolving a short Yugen address needs two mailbox hosts
   (`doc/release-notes/release-notes-6.23.0-beta4.md`, "Resolving a short address needs two
   mailbox hosts"). The node's own rule is that "the chain's liveness and validity never depend
   on bundling" and that provers and the bundler are "optional fee earners"
   (`doc/yugen-node.md`, "Bundling is optional"). Making the mining reward path depend on a
   bundler, a prover or a mailbox would work against that rule. The mailbox dependency is
   confirmed in the release notes, not in `doc/yugen-node.md`; the bundler and prover dependency
   for a *direct* Yugen coinbase is a consequence of CB-2 (it would have to be lifted and a proof
   made for every block template), not a statement found in the document.
4. **The data.** Miners do not use the shielded coinbase they already have (§3.1). Building a
   second, heavier one answers a demand the chain does not show.

Yugen stays fully open to miners as to everyone else: a coin that is free to move (a
post-quantum coinbase coin after step 1) deposits into Yugen like any other coin.

## 5. Options considered

| | Option | What it does | For | Against |
|---|---|---|---|---|
| A | Keep the rule, add a Yugen destination | Coinbase still must be shielded; `z_shieldcoinbase` gains Yugen, so the forced hop can be post-quantum | No change to the consensus rule; shielded inflow continues | Rejected by §4: leaf-only entry, size, service dependency. Miners who never use Yugen still pass through Sapling. Conflicts with Sapling becoming withdraw-only at YUGEN |
| B | Drop the shielding rule for all coinbase | Any coinbase coin spends anywhere after maturity | Simplest rule; no forced hop for anyone | Removes the hop without giving miners any reason to move to post-quantum addresses; legacy coinbase coins, pay-to-pubkey among them, would circulate as they are. Changes the rule for coins already mined |
| C | Exempt post-quantum coinbase only (allow) | Step 1 alone | Opt-in; nothing breaks for a miner who does nothing; gives an end-to-end post-quantum path from reward to spend | New rewards may keep going to legacy addresses indefinitely |
| **D** | **Require post-quantum coinbase (chosen, as C then D)** | Step 1, then step 2 at a later height | Every new reward is post-quantum from step 2; miners get a period in which both work; one uniform rule afterwards | Ends Sapling coinbase and the forced inflow to Sapling; pools must change payout addresses and handle larger spends (§7) |

**Chosen: D, reached through C.** Step 1 is option C. Step 2 is option D. They are two rules at
two heights so that step 2 can be set, or not set, on its own evidence.

## 6. Reasons

1. **A post-quantum path from reward to spend.** After step 1 a miner can be paid to a
   post-quantum address and spend from it without passing through an elliptic-curve pool. Under
   today's rule, and under upstream's rule, that path does not exist (§2, §3.2).
2. **The forced hop buys little.** 99.990% of payouts are transparent, and the sample shows the
   hop being made exactly as the rule demands and no more (§3.1). The hop costs miners a
   transaction and tells an observer nothing they did not know from the coinbase.
3. **It fits the YUGEN step.** Sapling becomes withdraw-only in the Yugen step, at a height of
   its own that is never below the step 2 height. A rule that forces new coins
   into Sapling cannot stand beside that; a rule that needs no shielded hop can.
4. **Two steps, with a grace period between them, protect miners and history.** Nothing a miner
   does today becomes invalid at PQREADY. Step 2 is set only after the gates in the plan (§10
   there), pool outreach among them, and always above the tip of the network it is set on, so
   no mined block is lost (PQ-D22).
5. **Forward-compatible by construction.** The rule asks the registry "is this a registered
   scheme" and a short list "is this an eligible shape". A third signature scheme needs no
   coinbase rule change; a new shape is added consciously, in the upgrade that brings it.
6. **Smallest footprint that does it** (§10).

## 7. What is given up

1. **Private mining at the protocol level from step 2.** A miner can no longer be paid directly
   into a shielded pool. In practice this was 262 blocks of 2,563,262. A miner who wants privacy
   moves the reward into Yugen after maturity, as any holder can.
2. **The forced inflow to Sapling.** Every mined coin currently passes through Sapling once. That
   stops for post-quantum coinbase at step 1 and for all new coinbase at step 2. Whatever benefit
   the shielded pool drew from that inflow is given up.
3. **Parity with upstream's coinbase rule.** Zcash keeps shield-first for post-quantum coinbase.
   kogany carries a Ycash-specific rule where it carried upstream's, and each upstream sync has
   one more consensus conflict to resolve by hand.
4. **Small coinbase spends.** Spending a post-quantum input costs more bytes than a legacy one
   (§8, third question).
5. **Rule uniformity for a while.** Between step 1 and the spending of the last pre-step-2 legacy
   coinbase coin, two coinbase spend rules are live, chosen by the coin's script and height.

## 8. Open questions

| # | Question | Why it matters | Plan decision |
|---|---|---|---|
| 1 | Do **prover fee payouts** fall under step 2? Yugen's record run pays provers as "plain outputs of an ordinary coinbase" (N-D14), and they carry value | If yes, every prover needs a post-quantum payout address and the record run's payee format must allow it. If no, the rule needs a named exception, which is consensus surface | PQ-D11. **Decided 2026-12-12 (PQ-D11): yes, no exception.** What remains is sizing the work (plan V-4) |
| 2 | Do **voluntary development-fund outputs** fall under step 2? The fund mandate ended at 2,275,000; 649,645 of 858,262 later blocks still paid the scheduled address (§3.1 source) | If yes, the fund needs a post-quantum address before step 2 or those payments stop. If no, a second exception | PQ-D12. **Decided 2026-12-12 (PQ-D12): yes, no exception** |
| 3 | **The cost of spending post-quantum inputs.** FN-DSA-512: public key 897 bytes + signature 666 bytes per input. SLH-DSA-SHA2-128s: public key 32 bytes + signature 7,856 bytes per input | A pool that consolidates 100 coinbase coins carries about 156,300 bytes of key and signature data with FN-DSA-512 and about 788,800 bytes with SLH-DSA-SHA2-128s. Fee rules, the wallet's input limit and pool payout practice must be checked against real pool behaviour | PQ-D17 (outreach), plan chunk T-3 |
| 4 | **Pool outreach.** Which pools and solo miners are behind the 32 recent addresses, and what do they need to switch | Step 2 has no height until they can follow it | PQ-D17 |
| 5 | **Legacy coinbase after Sapling becomes withdraw-only.** Coinbase created before step 2 keeps the old rule and must be shielded. If YUGEN closes Sapling to deposits, the only place left to shield it is a Yugen leaf deposit, which no test exercises today (§3.2) | The two rules must not strand a coin. A design constraint to resolve, not solved here | PQ-D13. **Decided in direction 2026-12-12 (PQ-D13):** resolved through step 2: withdraw-only is never below the step 2 height, and step 2 releases earlier coinbase (§1.2) |
| 6 | **Which coins the exemption covers.** Post-quantum coinbase coins already exist on the testnets (paid under Vault). Does the exemption apply by the spend's height alone, or also by the coin's height? | Decides whether existing testnet coins change rule, and the exact form of the check | PQ-D18. **Decided 2026-12-12 (PQ-D18): by the spend's height alone**; any post-quantum coinbase coin, whenever mined, spends without shielding from step 1 |
| 7 | **The registry as code.** Today the registered schemes are the two values the script template accepts (`OP_1`, `OP_2`; ycash6 `src/script/standard.cpp` `MatchPayToPQKeyHash`), with FN-DSA-512 also gated by a height | The decision says "any registered scheme". The specification must name the one predicate the coinbase rule calls, the same on all three lines | plan chunk S-1 |

## 9. The four-part check (AGENTS.md rule 4)

> DigiByte does **X** in file **Y** using mechanism **M**.
> The Ycash equivalent is **Z**, which lacks **M**.
> So the adaptation is **W**.

**DigiByte has no analogue of this rule.** DigiByte has no shielded pool and therefore no
"coinbase must be shielded" rule; its only coinbase spend rule is maturity
(`ref/digibyte/src/consensus/tx_verify.cpp:185`, `COINBASE_MATURITY` / `COINBASE_MATURITY_2`,
`ref/digibyte/src/consensus/consensus.h:20-21`). DigiDollar adds nothing here. Nothing is ported
from DigiByte for this decision, and no row of `docs/mapping.md` applies. The reference is
Zcash's own rule as Ycash v4.5.0 carries it, so the check is filled in against that:

- **X / Y / M.** Zcash, and Ycash at the pin, require a coinbase coin to be spent only by a
  transaction with no transparent output, in `ref/ycash/src/main.cpp:2396-2411` (`CheckInputs`),
  using mechanism M: a per-network flag (`fCoinbaseMustBeShielded`,
  `ref/ycash/src/consensus/params.h:244`) and a test on the spending transaction's `vout` alone
  (`!tx.vout.empty()`). M knows nothing about the script of the coin being spent, and nothing
  about the coinbase transaction's own outputs beyond the Heartwood rules for shielded ones.
- **Z.** On the PQREADY line the equivalent place is the same `CheckInputs` block (ycash6
  `src/main.cpp:3049-3065` at `f1585c409`) and, in kogany, `coinbase_spend_restriction`
  (`crates/zakura-chain/src/transaction.rs:586-598` at `0fd9a4e87`). Z lacks any notion of a
  coinbase coin that is exempt by its script, and any rule on what a coinbase may pay.
- **W.** Two additions, no change to the existing test:
  - *Step 1 (spend side).* In the coinbase branch of `CheckInputs`, the shielding test is skipped
    for a coin whose script is a coinbase-eligible shape with a registered scheme, from the
    step-1 height. The coin's script is already in the coins view, so no new state is read.
    Maturity is untouched.
  - *Step 2 (creation side).* In the contextual check of a coinbase transaction, from the step 2
    height: every output with a non-zero value must be a coinbase-eligible shape with a
    registered scheme, and the coinbase carries no Sapling output. Zero-value outputs are not
    examined by this rule. And, as amended (§1.2), on the spend side: from the step 2 height the
    shielding test no longer applies to any coinbase coin.
  - The same two additions in kogany, in the same change set (the shared-defect rule).

Honest limits of W as written here: the exact predicate, the reject reasons, the treatment of
coins by height (§8 question 6) and the record-run and fund outputs, which have no exception
(§8 questions 1 and 2, decided), are for
the specification and the review gate. This record fixes the shape, not the bytes.

## 10. The tier and the in-tier ladder

**Why a consensus rule and not wallet or pool policy.**

- *Step 1 cannot be policy.* The shielding rule is a consensus rule. A wallet, a pool or a miner
  cannot exempt a coin from it; a node that relaxed it alone would build blocks the network
  rejects. Lifting it for one class of coin is a relaxation of validity, so it needs a network
  upgrade. PQREADY is that upgrade, and it exists anyway for the two signature schemes.
- *Step 2 as policy would be a default, not a rule.* A pool default or a `getblocktemplate`
  default would move most rewards and guarantee nothing: any miner could still mint a legacy or
  Sapling coinbase. The decision is that every new reward is post-quantum, which only every full
  node checking it can deliver. It also has to be consensus for the Sapling half: "Sapling
  coinbase ends" removes something that is valid today.
- *A cheaper tier does not exist for either step.* Step 2 alone is a tightening and could in
  principle be miner-enforced. The Foundation's requirement for this line is that rules are
  checked by every full node, not enforced by miners (AGENTS.md prime directive), and step 2 sits
  on an upgrade line already.

**Which rung of the ladder** (template over opcode over transaction field; per-coin state over
global state):

| Rung | Used? | Note |
|---|---|---|
| Script template | **Yes, an existing one** | The rule matches the post-quantum pay-to-key-hash template the upgrade already defines. No new template |
| Opcode | No | `OP_CHECKPQSIG` (0xc2) is used as it is; nothing is added for coinbase |
| Transaction field | No | No new field, no version change |
| State | None new | Step 1 reads the coin's existing script and coinbase flag. Step 2 reads the coinbase transaction and the block height |
| Parameters | Two, per network | The step-1 height (PQREADY's activation height where PQREADY is not yet active) and the step 2 height. Step 2 unset means never enforced (PQ-D22) |

What was given up for the smaller footprint: a single uniform rule from one height (option B is
fewer lines), and a general "eligible coinbase script" mechanism (rejected in favour of a list
with one entry that grows only by upgrade).

## 11. What would reverse it

- **The grace period's shape is revisited** if a single height for both steps is ever wanted on
  a *new* network with no history and no miners to bring along; on any network with history the
  two separate parameters stand.
- **Step 2 is not set**, or is withdrawn before its height, if pool outreach shows that miners
  carrying a material share of blocks cannot pay to or spend from post-quantum addresses, or if
  the measured cost of spending post-quantum inputs (§8 question 3) makes ordinary pool payouts
  impractical. Step 1 stands on its own in that case (option C).
- **Step 2 is redesigned** if the no-exception rule for prover and fund outputs (§8 questions 1
  and 2) proves unworkable, so that a list of exceptions would be needed that defeats the "one
  short rule" reason.
- **The whole decision is reopened** if a defect is found in either signature scheme's
  implementation or parameters before activation that leaves no registered scheme fit to carry
  all new issuance; or if the constraint in §8 question 5 cannot be met without stranding coins.
- **"No mining to Yugen" is reopened** if entry to Yugen changes so that a coinbase coin can be
  deposited without a per-deposit wallet-proved transfer and without an always-on service, and
  miners ask for it. The mainnet data would have to change first.
- **Parity with upstream is reconsidered** if Zcash ships a post-quantum shielded destination and
  an exemption or path of its own that Ycash could share at lower maintenance cost.

## 12. Sources

- `reports/mainnet-coinbase-address-types-2026-12-12.md` (internal measurement, §3.1).
- `reports/zakura-nu8-bonsai-comparison-2026-12-11.md`, §5, §7 row C8, §12.3-12.4 (internal).
- `ref/ycash` at v4.5.0 (`624c12814`): `src/main.cpp:2396-2411`, `src/consensus/params.h:244`,
  `src/consensus/consensus.h:32`, `src/chainparams.cpp:90`, `:342`, `:553`.
- `ref/digibyte` at v9.26.5: `src/consensus/tx_verify.cpp:185`, `src/consensus/consensus.h:20-21`.
- ycash6 `origin/upgrade/yugen` at `f1585c409`: `src/main.cpp:1389-1394`, `:3049-3065`;
  `src/script/standard.cpp` (`MatchPayToPQKeyHash`); `doc/yugen-node.md` decisions N-D3, N-D13,
  N-D14 and "Bundling is optional"; `doc/release-notes/release-notes-6.23.0-beta4.md`.
- kogany `origin/upgrade/yugen` at `0fd9a4e87`: `crates/zakura-chain/src/transaction.rs:586-598`.
- `docs/plans/yellowback-quantum-spec.md` (key and signature sizes: 32 / 897 and 7,856 / 666).
