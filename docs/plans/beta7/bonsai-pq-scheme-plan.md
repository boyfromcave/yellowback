# Bonsai as a third post-quantum signature scheme for PQREADY addresses (beta7 plan)

> **Status, 2026-12-23: approved for beta7 and superseded as an instruction by [`sections/bonsai.md`](sections/bonsai.md).** Fast testnet only, from
> 510,400; no mainnet height. This file is kept as the design record. `sections/bonsai.md` §3 lists what changed, among it §4.2, §4.6, §4.7, BZ-4, BZ-9, BZ-12 and BZ-13.

Date: 2026-12-15. Revision 1. Status when written: **proposal, nothing started**. No code, branch, push or pull
request was made for this plan. Tasks and acceptance criteria only; no time or effort estimates.

First mention: Ycash Yellowback (YED). In this plan YED is the unit and Yellowback is the system.

Evidence labels: **[code]** read in code at the stated commit; **[docs]** stated in a document
only; **[web]** read from a web page through a summarising fetch (quotes are as returned, not
re-read in the page source); **[inferred]** follows from code read, not stated or tested;
**[derived]** arithmetic by this plan from cited numbers. Design labels, as the project requires:
**Published** (taken as published), **Adapted** (a published design changed for Ycash),
**Original (the Ycash developers)**.

## 0. Summary

1. **What is proposed.** Bonsai (ZPQ-B2SB-160) becomes scheme byte `0x03` of the existing
   `OP_CHECKPQSIG` (0xc2) registry, beside SLH-DSA-SHA2-128s (`0x01`) and FN-DSA-512 (`0x02`), with
   plain-YEC addresses `sqb…` / `tqb…` / `rqb…`.
2. **Key consensus finding.** No new network upgrade and no new branch ID are needed. Bonsai fits
   the existing PQREADY rules as a registry entry behind its own height parameter and its own
   script flag, exactly as FN-DSA-512 already sits behind `pqFalconHeight` and bit 12. It is still
   a **hard fork against the released 6.25.0-beta6 binaries**, which reject scheme `0x03`, so it
   needs an activation height, a peer-version minimum at that height and a coordinated release.
3. **The trap.** `pq::IsKnownScheme` is read by consensus code outside the interpreter (vault
   templates, coinbase price tags, fee payees, the coinbase rule). Widening it globally would
   change the validity of blocks **below** the Bonsai height on the fast testnet. The registry
   must become height-aware at each consensus call site, or stay `{1, 2}` there (§4.3).
4. **Recommendation.** Build it in beta7, activate it on regtest, devnet and the fast testnet,
   and set **no mainnet height** until the gates of §8.6 pass (first among them a published
   external audit of the scheme at the pinned revision). Plain addresses only: no Bonsai vault
   owners, no Bonsai YED holders, no `ybb…` addresses in beta7 (the version bytes are reserved).
5. **Decisions needed:** BZ-1 to BZ-16 (§10).

## 1. What changed since the earlier study

Earlier work: the project's own comparison of Zcash NU8 and Bonsai with Ycash (2026-12-11), whose advice then was not to adopt Bonsai or the version 7 transaction,
and a review of the PQREADY slot (2026-12-12). Neither is published.

| Item | 2026-12-11 | 2026-12-15 | Evidence |
|---|---|---|---|
| Zakura release | v1.9.3 (`99d73e90c`) | v1.10.1 prepared (`f4df2a7e4`), 15 commits past v1.9.3 | scratch clone `up/zakura`, `git log v1.9.3..HEAD` [code] |
| NU8 on Zcash | Testnet 4,726,000; no Mainnet height | Testnet unchanged; **Mainnet height 3,685,000**, "expected around 03:15 UTC on December 17, 2026" | `crates/zakura-chain/src/parameters/constants.rs:83,117`; `CHANGELOG.md` 1.10.0 [code + docs] |
| Bonsai library | `zpq-blake2-160` 0.4.0-rc.2 | **0.4.0** (2026-12-14), "the same scheme, signing API and test vectors as 0.4.0-rc.3"; restores keys and verifies signatures from rc.2 and rc.3 | Bonsai `CHANGELOG.md` 0.4.0; Zakura `Cargo.lock:4190-4193` [code + docs] |
| Wire-format churn | three incompatible changes in one week | none since rc.2 (2026-12-09) | Bonsai `CHANGELOG.md` [docs] |
| Specification | repository documents only | ZIP 273 "Post-Quantum Transparent Protocol" (Draft, created 2026-12-05) and ZIP 274 "Bonsai" (Draft, created 2026-12-07) | zips.z.cash/zip-0273, zip-0274 [web] |
| Audit | none claimed | ZIP 274: "An external audit of this scheme is in progress, and deployment depends on its outcome." Bonsai README still: the hash choices and parameter block "require review". Zakura supply chain: "This version awaits a dedicated package review." | [web]; Bonsai `README.md`; Zakura `qa/supply-chain/config.toml:638-641` [docs] |
| Fees on Zcash | one action per 160 input bytes | one action per **800** post-quantum input bytes; a single-key spend 4,000 zatoshis, was 20,000 | Zakura `zip317.rs:33-35`; `CHANGELOG.md` 1.10.0 [code + docs] |
| Miner payout | consensus only | released: `mining.miner_address` takes a Bonsai receiver | `CHANGELOG.md` 1.10.0 [docs] |
| Hardware signing | test firmware in the Bonsai repository | "The Bonsai Ledger signer now lives in the Zcash Ledger app" | Bonsai `CHANGELOG.md` rc.3 [docs] |
| Ycash | PQREADY in review | **PQREADY released**: ycashd v6.25.0-beta6 (`0378051b2`), koganyd v1.9.0-ycash.beta6 (`ff4bff8bc`, common fork `b4ab34e0`); `rpcversion` 14 | tags; ycash6 `src/rpc/yellowback.cpp:62`; kogany `crates/kogany-rpc/src/yed/mod.rs:54` [code] |
| Fast testnet | PQREADY 510,400 | PQREADY 510,400 (active), step 1 527,008, step 2 535,072, W 536,224, peer minimum 270300 from step 1 | ycash6 `src/chainparams.cpp:685-706`; `src/version.h:28` [code] |

Two corrections to the brief. (a) Bonsai is past "deployed on NU8 testnet": upstream has
scheduled it for **Zcash Mainnet**, two days after this plan's date; it is not active on Mainnet
yet. (b) The next `rpcversion` is **15**, not 12: the three node lines say 14 since PQREADY.

Not established: whether the external audit has reported; who performs it; whether the Mainnet
activation holds. The first is the single most important input to the mainnet gate (§8.6).

## 2. What Bonsai is

### 2.1 Construction (Published; Bonsai `docs/spec.md`, ZIP 274)

Bonsai (ZPQ-B2SB-160) is a stateless hash-based signature: "a 160-bit-secure variant of SLH-DSA
(standardized in FIPS 205)" with three changes (`docs/spec.md:3-12`):

- **WOTS+C** in place of WOTS+ checksum chains: a fixed digit sum (232 over 53 base-8 digits)
  reached by grinding a 4-byte counter. Source: Hülsing, Kudinov, Ronen, Yogev, "SPHINCS+C",
  NIST fourth PQC standardization conference, 2022.
- **Retuned parameters**: 20-byte nodes; FORS 18 trees of height 10; three XMSS layers of heights
  16, 8, 8; BLAKE2s-256 for chains, leaves, parents and digits, BLAKE2b-512 for public-key
  compression and the two-stage message digest (`docs/spec.md:208-226`).
- **Hypertree pruning** (regular keys): a regular signer builds 512, 128, 128 leaves per layer
  and derives the missing right siblings from its secret; a custody signer builds everything.
  Both modes use one verifier (`docs/spec.md` §1.4; `README.md`).

The message is bound as in FIPS 205 pure SLH-DSA, `M' = 0x00 || len(ctx) || ctx || M`, context 0
to 255 bytes (`docs/spec.md` §1.1, §8).

### 2.2 Sizes and costs

| | Bonsai | SLH-DSA-SHA2-128s (scheme 1) | FN-DSA-512 (scheme 2) |
|---|---|---|---|
| Basis | hash functions only (BLAKE2s/BLAKE2b) | hash functions only (SHA-2) | NTRU lattices |
| Standard | none; ZIP 274 Draft | FIPS 205 | Falcon padded-512, FIPS 206 track |
| Claimed strength | 160-bit classical preimage target; **no NIST category claimed**; generic Grover ≈ 2^80 sequential | NIST category 1 | NIST category 1 |
| Public key / signature | 40 / 7,812 B | 32 / 7,856 B | 897 / 666 B |
| Ycash scriptSig (pushes, counts, hashtype) | **7,902 B** [derived] | 7,938 B | 1,577 B |
| Verification work | 654 BLAKE2s + 33 BLAKE2b compressions (32-byte message); 62 µs on one core of an Apple M4 Max | ≈ 250 µs (our measurement Q6) | ≈ 21–27 µs (Q6) |
| Signing, server | ≈ 15 ms regular, ≈ 24 ms custody (M4 Max) | not measured here | not measured here |
| Signing, Ledger Nano S Plus | 8.4 s median, 9.5 s p90; key setup 9.6 s | ≈ 332 s (ZIP 274's figure) | not available; needs floating point |
| Signatures per key | **2^21 regular, 2^28 custody**; the signer is stateless and does not count | 2^64 | no limit |
| Signer memory | ≈ 22 KB regular, ≈ 2.6 MB custody | small | small |

Sources: Bonsai `README.md`, `docs/spec.md:208-226,377-400`, `docs/hsm.md:46-66`,
`docs/measurements.md`, `docs/security.md` (signing lifetime); ZIP 274 [web]; ycash6
`src/crypto/pq/scheme.h:20-30`, `scheme.cpp`; yew `core/src/pq.rs:319`; Q6 figures
`docs/plans/yellowback-quantum-spec.md:23-26`. The scriptSig figure: 7,813 bytes (signature plus
hashtype) in 15 chunks of 520 and one of 13 (15 × 523 + 14), one count byte, a 41-byte key push,
one count byte. **The three verification times are from different machines and must not be
compared until measured on one** (task T-9).

### 2.3 Security status, in plain terms

- **No proof covers the whole scheme** (`docs/security.md`, "What is and is not proven"): the
  table there lists, per component, the closest published proof (SPHINCS+, ePrint 2019/1086;
  Hülsing and Kudinov, ePrint 2022/346; SPHINCS+C) and the gap. For the regular-mode derived
  siblings the closest proof is "None".
- **Signing budget.** A key that signs past its budget loses security gradually: a regular key at
  2^24 signatures is at about 141.6 bits, at 2^28 about 94 bits (`docs/security.md`, table). No
  verifier can see the count.
- **Smallest-counter rule.** Each one-time key must release exactly one digit set. A faulty or
  dishonest signer that uses a second counter produces signatures that still verify; with two
  digit sets a forgery of that one-time key costs about 2^62 hash trials (`docs/security.md`,
  "Assumptions and limits"). `is_canonical` lets a wallet check its own signature; "It is not a
  consensus rule" (`README.md`).
- **Fault injection and power analysis** concern signing devices (ePrint 2018/102, 2018/674,
  2023/042; Kannwischer et al., COSADE 2018; all cited in `docs/security.md`). Verifiers handle
  public data only.
- **Not a goal:** the BUFF properties (ePrint 2020/1525). A dishonest key owner can make one
  signature valid for two messages at about 2^106 work. A transparent output does not need them.
- **Maturity.** The repository's first commit is dated 2026-12-01; 0.4.0 is two weeks younger
  than our own PQREADY code. The three earlier incompatible revisions share key and signature
  lengths: "Equal wire lengths do not identify a scheme" (`docs/security.md`).
- **Related standard-track work** named by Bonsai itself: NIST SP 800-230 initial public draft
  (April 2026), six SLH-DSA parameter sets limited to 2^24 signatures [docs: `docs/security.md`
  "Related work"; not read at NIST by this plan]; Kudinov and Nick, ePrint 2025/2203.

### 2.4 Implementation and licence

- Reference: `valargroup/bonsai`, crate `zpq-blake2-160` **0.4.0**, Apache-2.0; address, chain
  and tree routines adapted from RustCrypto `slh-dsa` (Apache-2.0 or MIT) (`docs/credits.md`,
  `Cargo.toml:2-23`). `#![no_std]`, `#![forbid(unsafe_code)]` (`src/lib.rs:6-7`); the verifier
  "never panics, allocates nothing" (`src/verify.rs:10-13`). Dependencies: `blake2` 0.10.6,
  `zeroize` (signer only). Non-test source is about 1,900 lines; the verifier is 60.
- A second, independent verifier in Python ships in `host/verify.py`. There is **no C
  implementation**.
- Vectors: `vectors/kat.json`, 36 cases (honest, negative, both modes, context boundaries, two
  cases signing a 32-byte digest under context `ZcashT`), plus ten fixture signatures.
- Ycash is MIT. Linking an Apache-2.0 crate is compatible; its licence text ships with the
  binaries. No Zcash, Bitcoin or Bonsai notice is altered.

### 2.5 How Zcash uses it (Published; ZIP 273, Zakura)

Transparent only, in a **new transaction version** (v7, ZIP 248, version group `0x8787A320`),
under the NU8 branch ID `0x42e13092`. A post-quantum output is not a script: it is
`value || format || scheme || commitment` (42 bytes; format 0, scheme 1 = Bonsai) in a separate
list, the commitment being BLAKE2b-256 over a hidden script. Spending reveals the script, which
runs in a separate evaluator with `OP_CHECKPQSIG` **0xba**, `OP_CHECKPQSIGVERIFY` 0xbb,
`OP_CHECKPQSIGADD` 0xbc; implicit `SIGHASH_ALL`; signing context `ZcashT`; at most 20 checks per
input, each paid for by input bytes. The address is a unified address with typecode `0x04`,
HRP `tu`. There is no post-quantum shielded pool. Evidence: prior report §4.2 and §5.1;
`up/common` `crates/zcash_script/src/pq.rs:128-162`, `crates/zcash_transparent/src/pq/output.rs:49,76`;
Zakura `crates/zakura-chain/src/transparent/pq.rs:4-65` [code].

## 3. Is a third scheme worth it? (decision record BZ-1)

### 3.1 What Bonsai would give Ycash

1. **A hash-based scheme a hardware wallet can sign with.** SLH-DSA-SHA2-128s takes minutes on a
   Ledger by ZIP 274's figure; FN-DSA-512 signing needs floating-point arithmetic. Today Ycash has
   no post-quantum scheme that fits a hardware wallet. This is the strongest argument.
2. **Shared tooling with Zcash.** The primitive is the one Zcash exchanges, HSM vendors and the
   Ledger application implement (`docs/hsm.md`). Ycash would reuse the primitive, not the
   transaction format, so a Ycash application is still needed, but its signing core exists.
3. **Cheaper verification than SLH-DSA at the same size**, if the 62 µs figure holds on our
   hardware.

### 3.2 What it costs

1. A third consensus primitive **forever**: once one coin rests at a Bonsai address the verifier
   can never be removed.
2. A scheme with no completed audit, no whole-scheme proof, no NIST category and a per-key signing
   budget that only wallets can enforce.
3. Work in three node lines and eleven client repositories (§5), and one more thing every future
   upgrade must carry.

### 3.3 Options

| Option | Benefit | Cost and risk |
|---|---|---|
| A. Keep two schemes; decline Bonsai | No new consensus surface | No hardware-wallet path; diverges from where Zcash tooling goes |
| B. Defer: decide after the Bonsai audit is published and Zcash Mainnet has run it | Decide on evidence | Nothing built or tested when the evidence arrives; the fast testnet learns nothing |
| C. **Build now, testnet only; mainnet behind gates** | Tested code on three lines when the audit lands; the fast testnet exercises wallets and pools; no mainnet exposure | Engineering spent before the audit; a library revision after the audit means a re-pin and re-test |
| D. Build and set a mainnet height with PQREADY | Earliest hardware-wallet support | Ycash mainnet coins behind an unaudited primitive |
| E. Replace SLH-DSA-SHA2-128s with Bonsai | Two schemes, not three | Impossible on the fast testnet without stranding coins; gives up the only FIPS-final scheme |
| F. A different third scheme: ML-DSA-44 (FIPS 204), or an SP 800-230 limited-signature SLH-DSA set when final | Standardised | ML-DSA is a lattice scheme (same family risk as FN-DSA) and not shown to fit a Ledger; SP 800-230 is a draft with no pinned implementation here |

### 3.4 Recommendation and reasons

**Option C.** Reasons: (1) the consensus footprint is one registry entry behind its own height,
which can stay unset on mainnet at no cost (§4.1), so building commits nothing; (2) PQREADY has no
mainnet height yet, so Bonsai can still join mainnet "from day one" of PQREADY or later, as the
gates allow; (3) the fast testnet already runs PQREADY, pools and wallets, and is the cheapest
place to learn what a signing budget and an eight-kilobyte signature do to them; (4) the
hardware-wallet gap is real and no standard scheme closes it today.

This narrows, and does not reverse, recommendation 1 of the 2026-12-11 report ("do not adopt
Bonsai or the v7 transaction format"): v7, the typed output list, the separate evaluator and the
`0xba`–`0xbc` opcodes are still not adopted. Only the signature primitive is.

**What would reverse it.** Toward A or B: the audit reports a break or forces a wire-format
change; Zcash delays or withdraws Bonsai on Mainnet; SP 800-230 is finalised with a set that signs
on a hardware wallet in acceptable time and has an implementation we can pin; our own measurement
shows no verification advantage and no hardware-wallet plan exists for Ycash. Toward D: nothing
short of a published clean audit plus the other gates of §8.6.

## 4. Consensus design

### 4.1 The rule (Adapted from the FN-DSA-512 gating, quantum plan D-Q-2 and §4.8; the Ycash developers)

- **Scheme byte** `pq::SCHEME_BONSAI = 0x03`. Public key 40 bytes, signature 7,812 bytes.
  Upstream's own number for Bonsai is `(format 0, scheme 1)` in a different registry; the two
  must never be mixed in code or documents.
- **Script**: the existing `TX_PQPKH` shape, `0x20 <keyHash:32> OP_3 OP_CHECKPQSIG`, 35 bytes.
  `keyHash = SHA256(0x03 || pk)`, the registry's existing rule
  (ycash6 `src/crypto/pq/scheme.cpp`, `KeyHash`).
- **scriptSig**: the existing layout `sig_1..sig_16 16 pk_1 1` with canonical 520-byte chunks and
  the hashtype as the signature's last byte (ycash6 `src/script/interpreter.cpp:1101-1146`). No
  interpreter rule changes: the sizes come from `PubKeySize` / `SigSize`.
- **Message**: the 32 bytes of the ZIP-243 signature hash under the epoch's branch ID, as for
  schemes 1 and 2 (`interpreter.cpp:1148-1152`). No new sighash.
- **Context** (BZ-5): a fixed Ycash constant, proposed ASCII `YcashT` (6 bytes), not empty and
  not `ZcashT`. Scheme 1 uses the empty context (`scheme.cpp`, `slh_verify … &no_ctx, 0`); for
  Bonsai a distinct context makes a signature made for Zcash structurally invalid on Ycash even
  for a key used on both chains, and `2 + 6 + 32` bytes still fit the one-block first digest stage
  (limit 68, Bonsai `CHANGELOG.md` rc.2). **Original (the Ycash developers)**; the mechanism is
  FIPS 205's.
- **Activation**: a new consensus parameter `pqBonsaiHeight` (default: no activation) and script
  flag `SCRIPT_VERIFY_PQ_BONSAI = 1 << 14`, set only beside `SCRIPT_VERIFY_PQ` and only from
  `pqBonsaiHeight` with PQREADY active. Bit 14 is free on both codebases: ycash6
  `src/script/interpreter.h:45-114` uses bits 0–13; the common fork
  `crates/zcash_script/src/interpreter.rs:162-226` the same. Without the flag, scheme 3 is
  `SCRIPT_ERR_PQ_SCHEME`, which is what 6.25.0-beta6 returns today
  (`interpreter.cpp:1093-1094`).
- **One executed `OP_CHECKPQSIG` per script evaluation** (R-B1) and 0 consensus sigops (F-5) stay
  as they are.

### 4.2 Scheme byte or new network upgrade? (BZ-2)

**A scheme byte in the existing opcode, behind its own height. No new branch ID.**

Why a branch ID is not needed: the transaction format is unchanged (v4), the signature hash is
unchanged, no epoch state (history tree, value pools) changes. A branch ID exists to change what a
signature commits to; nothing here does.

Why it is nevertheless a hard fork: the registry is fail-closed. A released node evaluates
`OP_3 OP_CHECKPQSIG` to a script error (`interpreter.cpp:1093`), so the first block with a Bonsai
spend splits 6.25.0-beta6 nodes from newer ones. It cannot be done as a soft fork.

Precedents inside the PQREADY epoch, all height-gated without a branch ID:
`pqFalconHeight` with `SCRIPT_VERIFY_PQ_FALCON` (ycash6 `src/consensus/params.h:243-250`,
`src/main.cpp:901-912`); the coinbase steps `nPQCoinbaseHeight`, `nPQCoinbaseOnlyHeight`
(`params.h:253-274`); Sapling withdraw-only `nSaplingWithdrawOnlyHeight` (`params.h:277-287`);
and the peer cut `nPQCoinbaseProtocolVersion` = 270300 (`params.h:290-298`, `src/version.h:28`).

What a new upgrade slot would add, and why it is declined: replay separation and an automatic
mempool flush at the boundary, at the price of a branch ID in `librustzcash6`, the common fork and
every signing client before any block can be built (the F1 ordering constraint, PQREADY plan
§5.1), for a rule that changes no signature hash. Recorded as given up: old nodes are not cut off
by the epoch mechanism, so the peer-version minimum (§4.6) must do it.

Schedule rules (start-up refusals, both C++ lines and kogany, same texts): `pqBonsaiHeight` is
never below PQREADY's height; on a network with a step 2 height it is at or above it (keeps §4.3's
coinbase reasoning simple; BZ-4); regtest takes `-pqbonsaiheight=<h>` and `-pqbonsai` as
`-pqfalconheight` and `-pqfalcon` do (ycash6 `src/init.cpp:581-582`); kogany takes
`activation_heights.pq_bonsai_height`.

### 4.3 The registry is read outside the interpreter (the critical detail)

`pq::IsKnownScheme` today means "1 or 2" at **every** height
(`scheme.cpp`). Consensus reads it in these places (ycash6 `0378051b2`; kogany equivalents in
parentheses):

| # | Site | Rule it feeds | If the registry simply grew to {1,2,3} | Design |
|---|---|---|---|---|
| R1 | `src/script/interpreter.cpp:1093` (common fork `crates/zcash_script/src/vault.rs:305-311`) | scheme admitted | harmless with the flag check | known = {1,2,3}; 3 needs the Bonsai flag |
| R2 | `src/main.cpp:854-859` `IsPQCoinbaseScript` (kogany `crates/zakura-chain/src/transparent/pq_coinbase.rs:62`) | step 1 exemption, step 2 requirement, `bad-cb-pq-scheme-inactive` (`main.cpp:1275-1288`) | **splits below the Bonsai height**: between step 1 and step 2 a beta6 node accepts a coinbase paying an `OP_3` script as an ordinary output; a widened node would refuse it as an inactive scheme | height-aware: an `OP_3` script is a post-quantum coinbase script only where Bonsai is active at the height being validated; below it the script is what beta6 says it is |
| R3 | `src/vault/template.cpp:91,158` (kogany `crates/kogany-vault/src/template.rs:43,110,346`) | which outputs are vaults and intents | **splits vault state**: an output with an `OP_3` owner is a vault to new nodes and not to old ones, at any height | **unchanged, {1,2}**: no Bonsai vault owner in beta7 (BZ-7) |
| R4 | `src/yellowback/tag.cpp:59,76,124` (kogany `crates/kogany-yellowback/src/codecs/tag.rs:81,111`) | version-2 coinbase price tags, fee payees | changes tag validity below the height | **unchanged, {1,2}** in beta7; see open question Q-2 |
| R5 | `src/yellowback/script.cpp:130-137` `HolderAllowed` | YED holders are FN-DSA-512 where Falcon is active | none (compares with 2) | unchanged (BZ-7) |
| R6 | `src/script/standard.cpp:67-70,338,345`; `src/policy/policy.cpp:209-378` (kogany `ycash_standard.rs:429`) | relay policy | policy only | standard from the Bonsai height |
| R7 | `src/valuepools.cpp:210`; `src/script/script.cpp:270-274` (kogany `crates/zakura-state/src/transparent_pools.rs`) | value pools by type, insight address index | stored totals would no longer match a recount of old blocks | classify by the coin's creation height (BZ-12) |

Rule for the implementation: `pq::IsKnownScheme` keeps its present meaning and value set. A
second predicate carries scheme 3 and takes the activation fact from its caller. Every call site
in the table is changed, or deliberately left, in a commit that names its row. A test asserts that
a chain built by 6.25.0-beta6 rules below the Bonsai height validates identically on the new
binary (T-5). This is the in-tier minimum: R3, R4 and R5 are left untouched.

Outputs to an `OP_3` script created below the height are valid outputs today (non-standard,
unspendable until activation) and become spendable by their key at activation. That is the same
situation scheme 2 has before `pqFalconHeight` and needs no rule.

### 4.4 Rule 4: the four-part check and the ladder

> Zakura does **Bonsai verification of a transparent spend** in
> `zcash_transparent/src/pq/output.rs` and `zcash_script/src/pq.rs` using **a v7 transaction, a
> typed post-quantum output list with a hidden script, a separate evaluator with opcodes
> 0xba–0xbc, implicit SIGHASH_ALL, the ZIP 248 digest and the NU8 branch ID**.
> The Ycash equivalent is **`OP_CHECKPQSIG` 0xc2 in the v4 legacy interpreter over the ZIP-243
> signature hash, with a `TX_PQPKH` script**, which lacks **every one of those mechanisms**.
> So the adaptation is **to take the signature primitive alone (`zpq_blake2_160::verify`) as
> registry entry 0x03, with Ycash's key hash, chunked pushes, hashtype byte, signature hash and
> context, activated by a height parameter and a script flag**.

Nothing from upstream's `pq.rs` evaluator is ported. Opcodes 0xba–0xbf stay unassigned (rule 3).

Ladder: a registry value inside an existing script template is the lowest rung there is; no
opcode, no transaction field, no per-vault or global state, nothing in the module. A cheaper tier
(soft fork) is impossible because the registry is fail-closed. The tier is PQREADY's.

### 4.5 Limits, cost and policy

- Sizes: scriptSig 7,902 bytes, under `MAX_STANDARD_PQ_SCRIPTSIG` 9,000 (ycash6
  `src/policy/policy.h:49`) and `MAX_SCRIPT_SIZE` 10,000 (`src/script/script.h:29`). An input is
  about 7,945 bytes [derived]; `MAX_PQ_INPUTS_PER_TX` 100 (`src/wallet/asyncrpcoperation_common.h:103`)
  gives a transaction near 795 KB, as SLH-DSA does today.
- Policy sigops: 20 per `OP_CHECKPQSIG`, unchanged (`src/policy/policy.h:152-160`).
- Fees: the existing per-kilobyte post-quantum rate (`DEFAULT_PQ_FEE_USD_PER_KB_MICRO` 20,000,
  `policy.h:195`) applies by size; a Bonsai input costs what an SLH-DSA input costs. Zcash's
  800-byte discount is **not** adopted (BZ-11): it would be a fee-policy change on three lines
  for a testnet-only scheme.
- Worst-case block verification [derived, to be measured, T-9]: a verification needs the
  signature on the stack, so honest spends are bounded near 250 per 2 MB block for either hash
  scheme. The adversarial case of quantum spec R-A1 (signatures staged in earlier non-standard
  outputs, about 41 bytes per spending input, one executed check per evaluation under R-B1) is
  bounded by inputs per block times one verification; Bonsai at 62 µs sits between FN-DSA-512 and
  SLH-DSA-SHA2-128s, so it does not raise the existing worst case, which is SLH-DSA's.
- Signature cache: entries already carry the scheme byte (`src/script/sigcache.cpp:34-39`).
- Mempool at the boundary: the tip re-check that evicts spends failing at the next height's flags
  exists for scheme 2 (`src/vault/node.cpp:264,333`); it must cover scheme 3 in both directions
  (activation and a reorganisation below the height).

### 4.6 Peers

A constant `PQ_BONSAI_PROTOCOL_VERSION` (proposed 270400) and a per-network minimum from
`pqBonsaiHeight`, built as `nPQCoinbaseProtocolVersion` is (`params.h:290-298`). kogany takes
ycashd's value, as for 270300 (kogany `crates/zakura-network/src/ycash.rs`). Mainnet keeps 0
until a mainnet height exists.

### 4.7 Coinbase steps, W, vaults, YED, Yugen

- **Step 1 and step 2** (PQ-D4, PQ-D5, PQ-D6: "a new script shape joins a short list … in the
  upgrade that introduces it"). No new shape: `TX_PQPKH` with `OP_3` is eligible from the Bonsai
  height by row R2. `getcoinbasetemplatefor`, `getblocktemplate` and the miner refuse an `sqb…`
  payout below the height with the existing scheme-inactive message
  (`src/rpc/mining.cpp:1202-1211`, `src/miner.cpp:101-128`). The node wallet's own mining key
  stays FN-DSA-512 (PQ-D28).
- **W (Sapling withdraw-only)**: no interaction.
- **Vault owners and YED holders**: none in beta7 (R3, R5; BZ-7). A vault owner signs rarely, so
  the budget would suit it, but a Bonsai owner changes the vault template rule on three lines,
  Hawkeye's owner parser and policy, and the bridge's recovery path, for an unaudited primitive
  guarding collateral. The YED address version bytes are reserved now so they cannot be taken
  (§5.1).
- **Yugen**: a leaf deposit spends a transparent coin through the ordinary script path
  (prior report §12.4), so a Bonsai coin deposits into Yugen from the Bonsai height with no Yugen
  rule change [inferred]. Yugen's in-pool schemes are unchanged. To verify (T-12): that no Yugen
  component (`contrib/yugen-leafverify`, `contrib/yugen-sendbuild`, the bundler, yewd's Yugen
  signer) enumerates transparent schemes as `{1, 2}`; and that prover payouts to an `sqb…`
  address pass step 2 through R2.

## 5. Work by repository

Line being built: `upgrade/pqready` in every repository since the 6.25.0-beta6 release (PQREADY
plan PQ-D21). The workspace `AGENTS.md` in this checkout still names `upgrade/vault` and
`rpcversion` 11; W-1 below corrects what Bonsai touches. Agents work in `wt/<name>` on branches
cut from `upgrade/pqready`.

### 5.1 Addresses (workspace; **Original (the Ycash developers)**, method of D-9)

Candidate 3-byte Base58Check versions, the lowest of 29 for each prefix, as D-9 chose:

| Network | Plain YEC | Version | YED (reserved, not produced in beta7) | Version |
|---|---|---|---|---|
| main | `sqb…` | `4D DC 8C` | `ybb…` | `56 AE 66` |
| test | `tqb…` | `4F 64 A1` | `ytb…` | `57 21 52` |
| regtest | `rqb…` | `4C 54 77` | `yrb…` | `57 13 CD` |

Checked on a scratch copy of `scripts/pq_addr_prefix.py` with the six rows added: each proved for
all key hashes at 53 characters, 10,002 samples each, and disjoint from the 15 existing Base58
families per network. The script's "all twelve versions distinct" line counts twelve and must be
generalised. `b` is in the Base58 alphabet. `ybb…` does not collide with the 35-character ECC
YED form `yb…` (different length and version). Yugen's `yq…` addresses are a different family.

### 5.2 Node lines

| Repository | Files and modules | Notes |
|---|---|---|
| **ycash6** | `src/crypto/pq/scheme.{h,cpp}` (constant, sizes, `Verify` case), `sign.{h,cpp}` (key generation, signing, counter, `is_canonical`); `src/rust/` (bridge to the crate), `Cargo.toml`, `Cargo.lock`, `qa/supply-chain/*`; `src/script/interpreter.{h,cpp}` (flag bit 14, one condition beside line 1096), `script_error.*` unchanged; `src/consensus/params.h`, `src/chainparams.{h,cpp}` (`pqBonsaiHeight`, regtest setter, protocol version); `src/main.{h,cpp}` (`IsPQBonsaiActive`, `GetVaultScriptFlags`, R2); `src/init.cpp` (options, schedule refusals); `src/version.h`; `src/script/standard.cpp`, `src/policy/policy.cpp` (R6); `src/valuepools.cpp`, `src/script/script.cpp` (R7); `src/key_io.cpp:25-40` (versions); `src/pqkey.{h,cpp}` (60-byte seed, mode); `src/wallet/{wallet,rpcwallet,rpcdump,crypter}`; `src/rpc/{misc,mining,yellowback,vault}.cpp`; `src/miner.cpp`; `src/vault/node.cpp` (tip re-check); `src/fuzzing/PQScript`; `doc/pqready.md`, `doc/pool-operators-pq-payouts.md`, `doc/mining-software-pq-addresses.md`, RPC contract copies | `libzcash_script` already links the Rust library (`src/Makefile.am:881`), so a Rust verifier reaches every consumer |
| **kogany** | `crates/kogany-pq/src/lib.rs:43-107` (`Scheme::Bonsai`), `Cargo.toml` (crate dependency; no C for this scheme); `crates/zakura-script/src/ycash.rs:141-153` (flag); `crates/zakura-chain/src/parameters/network_upgrade.rs`, `network/testnet.rs` (`pq_bonsai_height`), `parameters/ycash.rs`; `crates/zakura-chain/src/transparent/pq_coinbase.rs` (R2); `crates/zakura-consensus/src/transaction/check/ycash_standard.rs` (R6); `crates/zakura-state/src/transparent_pools.rs` (R7); `crates/kogany-yellowback/src/codecs/address.rs:59-72`; `crates/zakura-network/src/ycash.rs`; `crates/zakura-rpc/src/methods/types/{validate_address,z_validate_address,ycash,transparent_pools}.rs`, `get_block_template/ycash.rs`; `crates/kogany-rpc/src/coinbase_for.rs`, `yed/{mod,params}.rs` (`YED_RPC_VERSION` 15); `crates/zakura-chain/examples/kogany_vault_params.rs` (parity dump) | kogany holds no wallet; signing is yewd's |
| **zakura-common-ycash** | `crates/zcash_script/src/vault.rs:39-76,305-311` (constant, sizes, flag check), `interpreter.rs:221-226` (`PqBonsai = 1 << 14`), `vault/tests.rs:253-256` (flag values pinned) | Upstream's `SigHashAllOnly = 1 << 10` hazard (prior report C1) now needs bit **15 or higher** on any future sync |
| **ycash-dd** | As ycash6 for parameters, flag, addresses, R2, R6; verification itself is BZ-9 | Rust 1.63 (`depends/packages/native_rust.mk:6`), edition 2018: the crate needs 1.87 and cannot be built there. ycash-dd carries no Yugen and no W (PQ-D15) and is not a live fast-testnet node |
| **librustzcash6** | none expected: no branch ID, no transaction format, no address kind it encodes [inferred; verify in T-12] | |

### 5.3 RPC surface (both C++ lines and kogany where it serves the call)

- `getnewaddress "pqbonsai"` (and `"" "pqbonsai"`), beside `"pq"` and `"pqslh"`
  (ycash6 `src/wallet/rpcwallet.cpp:230-296`). `"pq"` keeps its meaning (FN-DSA-512 where
  active, else SLH-DSA): Bonsai is never the default (BZ-6). Refused below the Bonsai height of
  the next block, as Falcon is.
- `validateaddress`, `z_validateaddress`, `listaddresses`, `listunspent`, the transaction views:
  `pqscheme` 3, `pqschemename` `"Bonsai"` (`src/rpc/misc.cpp:170-197,321-364`;
  `rpcwallet.cpp:754-758,823-824`).
- `z_importpqkey`, `dumpwallet`, `importwallet`: `3:<mode>:<index>:<seed hex>` with a 60-byte seed
  (`K` 40 bytes, public seed 20 bytes) (`src/wallet/rpcdump.cpp:417-475,727`). The mode
  (regular or custody) is part of the key: the two give different public keys for one seed.
- Balances by type: no new type. Bonsai coins count under `pq`
  (`qa/rpc-tests/wallet_balance_by_type.py`, `value_pools_by_type.py`); verify nothing splits by
  scheme (T-12).
- `yed_getinfo.params.pq.plainAddressVersion` gains key `"3"`
  (`src/rpc/yellowback.cpp:858`); `pqAddressVersion` (YED) does not, while BZ-7 stands.
- `getblocktemplate` / `getcoinbasetemplatefor`: `sqb…` accepted from the height; a `pqbonsai`
  object or field reporting the height, as `pqcoinbase` reports the steps (BZ-13).
- New wallet call or field: a key's signature count and budget (§6.3).
- **`rpcversion` 14 → 15** on all three lines together; every client accepts 15 (BZ-13).

### 5.4 Clients

| Repository | Work |
|---|---|
| **yew** (core, web, app, yewd) | `core/src/pq.rs` (scheme 3: key generation from `DerivePQSeed`, signing, verify, `pq_sig_pushes` size 7,902), `core/Cargo.toml` (the crate with `sign`), `core/src/keys.rs`, `store.rs` (per-key signature counter, persisted before a signature is released), `coins.rs`, `sync.rs`, `build/{pq_send,any_to_any,sapling_pq,yec_send}.rs`, `gate.rs`; `web/core-wasm/src/{lib,dto}.rs`, `web/src/prefixes.ts`, receive and home screens; `app/lib/screens/{receive,send,keys,home}.dart`; `yewd/signer/src/lib.rs`, `yewd/wallet/src/{rpc,send,zsend}.rs`, `yewd/facade/src/ycashd_rpc.json`; `yewd/README.md` (also still stale at lines 395, 398, 467, prior report). The crate is pure Rust and `no_std`, so the WASM build needs none of the C sysroot scheme 2 needs (`core/pq-c/wasm-sysroot`) |
| **lightwalletd-dd** | `frontend/yellowback_addr.go:15-48` (versions keyed by scheme: add 3), `common/yellowback.go` (accept `rpcversion` 15; an unknown key `"3"` must not break parsing), `frontend/sendfee.go` (size of a Bonsai input) |
| **yecwallet-dd** | `src/yellowbackcontroller.cpp`, `src/mainwindow.cpp`, `src/connection.cpp`: an address type choice "Bonsai (hardware-wallet friendly)", scheme name in address lists, the signature-count warning; shown only where the node reports the scheme active (the activation-gated UI decision of 2026-12-14, `wt/beta7-list.md`) |
| **yolo** | `src/pq.rs:32-117` (accept `sqb/tqb/rqb`, scheme 3, the inactive-scheme refusal text), `src/rpc.rs`, `src/template.rs`. A pool's own `--payout` address signs once per reward coin: a pool should use a custody-mode key or stay on FN-DSA-512 (documentation) |
| **x402-ycash** | `packages/ycash` address and script codecs, `light/src/spend.rs`: accept paying **to** `sqb…`; a Bonsai-funded payer is not offered in beta7 (BZ-14): an agent that signs per request is the worst fit for a signing budget |
| **hawkeye** | `crates/hawkeye-core/src/pq.rs:10-19`, `address.rs`, vectors: recognise scheme 3 in plain addresses only; lock policy stays scheme 1 (its plan §4.1); accept `rpcversion` 15 |
| **chain-viz** | `src/pq.rs`, `src/classify.rs`, `src/pools.rs`, `ui/panels/*`: label and count scheme 3 |
| **inzyght** (private fork, `upgrade/yugen`) | address recognition and labels for `sqb…`; depends on R7's insight index; no licence yet, so nothing is published |
| **yb-calibration** | no constant changes. If BZ-11 ever adopts a discount, the fee calibration reruns |
| **ycash-infra**, the private operations repository | images at the new pins; the faucet's address check |
| **kogany-site, ycash-team-site** | one plain-language line when the fast testnet has it, facts from release notes only, no jargon, no alarm |
| **workspace** (W-1) | `docs/plans/yellowback-quantum-spec.md` §2.1, §4.1 (the scheme, the context, the prefixes); `docs/mapping.md` §2 and §24 rows (Zakura's PQ evaluator against our registry; the two different scheme numberings; the fail-closed registry); `scripts/pq_addr_prefix.py`; `AGENTS.md` rule 6 (the `b` letter) and the `rpcversion` paragraph; `releases/` train file |

### 5.5 Wallet behaviour (all wallets)

- Bonsai is opt-in and named by purpose: for hardware wallets and cold keys. FN-DSA-512 stays the
  default for everyday receiving.
- One address per payment remains the advice; it also makes the budget irrelevant for ordinary
  users.
- Sending **to** an `sqb…` address is refused below the Bonsai height (the coin would be
  unspendable until activation).

## 6. Dependencies and engineering constraints

### 6.1 Library choice (BZ-8, BZ-9)

| Option | For | Against |
|---|---|---|
| L1. The upstream crate `zpq-blake2-160 = "=0.4.0"` on ycash6 (through `src/rust`) and kogany | The code Zcash runs and the audit covers; `no_std`, no `unsafe`; 60-line verifier | New dependency `blake2` (RustCrypto) on both lines, absent from both lock files today; a supply-chain entry is needed |
| L2. Our own C verifier, vendored three times like schemes 1 and 2 (`kogany-pq/csrc/SHA256SUMS` pattern) | One byte-identical source on three lines, builds on ycash-dd | New cryptographic code written by us for an unaudited scheme; the audit would not cover it |
| L3. L1, plus a C or Python verifier used only as a differential test oracle | Independent second implementation without putting it in consensus | Extra code to keep |

Recommendation: **L1 for consensus, L3 for testing** (the oracle starts from Bonsai's own
`host/verify.py`). Pin by exact version and lock-file checksum
(`07ca987b8fa532bd7443a30e8fd5043617cf4ccbb2111ecf0e9137f13d100308`, Zakura `Cargo.lock:4193`);
verifier built with default features off; the signer feature only in wallet code.

ycash-dd (BZ-9): recommended **constants, addresses, parameter and refusal only**: ycash-dd knows
scheme 3, refuses it at consensus, and refuses to start on a network whose `pqBonsaiHeight` is
set, as it does for what it cannot validate on the Yugen line. All three lines then agree on every
chain ycash-dd can follow. The alternative is L2 for ycash-dd alone or a toolchain move from Rust
1.63, both larger than the line's role (PQ-D15) justifies.

### 6.2 Constant time and side channels

- Verification reads public data only; no constant-time requirement. It must not allocate or
  abort on a consensus path: the crate's verifier does neither (`src/verify.rs:10-13`).
- Signing is deterministic. In server wallets (ycashd, yewd) sign twice and compare before
  release, the known defence against a faulted computation (ePrint 2023/042), and run
  `is_canonical` on the result. Cost: one extra signature of about 15 ms.
- Secrets: the crate wipes its inputs and derived secrets (`CHANGELOG.md` rc.2, rc.3); our key
  store wipes as for schemes 1 and 2.
- No floating point, unlike FN-DSA-512 signing.

### 6.3 The signing budget (**Original (the Ycash developers)**, enforcing a Published requirement)

- A per-key counter, incremented and persisted **before** a signature leaves the signer; a warning
  at half the budget; a hard refusal at the budget (2^21 regular, 2^28 custody).
- After a restore from seed, the counter starts from the number of spent inputs of that key hash
  found on chain, plus a margin. This is a lower bound only: unbroadcast signatures and other
  copies of the seed are not seen. The wallet says so.
- Default mode (BZ-10): regular in YEW and YecWallet-driven keys; custody selectable in ycashd and
  yewd for pool and exchange keys (2.6 MB held per loaded key; setup about 2.4 s on one core).

### 6.4 Build, reproducibility, WASM

- ycash6: the crate and `blake2` enter `Cargo.lock` and the vendored set; `qa/supply-chain`
  records our own review of the pinned version (non-test source about 1,900 lines).
- kogany: workspace dependency at the same exact version; `deny.toml` and the supply-chain file
  updated; the toolchain (1.100.0, `rust-toolchain.toml`) exceeds the crate's 1.87.
- yew: `core` builds for native, iOS, Android and `wasm32`; signing time and regular-key setup
  measured in a browser and on a mid-range phone (T-9).
- One version everywhere: a check in the release train that ycash6, kogany and yew pin the same
  crate version and checksum.

### 6.5 Performance budgets

To be set from T-9, on one machine, for all three schemes: single verification; a block of
maximum honest Bonsai spends; the adversarial staged-signature block of quantum spec R-A1.
Acceptance in §8, B3.

## 7. Testing

- **T-1 Primitive vectors.** All 36 cases of Bonsai `vectors/kat.json` and the ten fixture
  signatures pass through the primitive on ycash6, kogany and yew core, with each case's own
  context, including the negative cases and `second-counter-in-layer-0` (valid, must be
  accepted). `vectors/SHA256SUMS` recorded.
- **T-2 Cross-check with Zakura.** The primitive-level cases of the common crates'
  `pq_vectors.rs` that do not depend on v7 verify identically. Transaction-level vectors are not
  comparable (different format and digest) and are not attempted.
- **T-3 Ycash vectors.** `yellowback_pq_vectors.json` and `pq_conformance.json` gain scheme 3:
  seed, mode, public key, key hash, the six addresses, script, signature hash, signature,
  scriptSig. Bonsai signing is deterministic, so every implementation must reproduce the
  **signature bytes**, which scheme 2 cannot offer. Consumed by ycash6, ycash-dd (encoding only
  under BZ-9), kogany, yew, lightwalletd-dd, hawkeye, yolo, x402-ycash.
- **T-4 Script tests.** Per line: valid spend; each failure of `interpreter.cpp` steps 1–7 for
  scheme 3 (wrong size, non-canonical chunking, wrong key hash, bad signature pushes false,
  second executed check); the flag off gives `SCRIPT_ERR_PQ_SCHEME`.
- **T-5 History equality.** A chain built under 6.25.0-beta6 rules that contains, below the
  Bonsai height, `OP_3` outputs in ordinary transactions and in coinbases on both sides of step 1
  and step 2, an `OP_3`-owner vault-shaped output and a version-2 tag naming scheme 3, validates
  block for block the same on the old and the new binary, on ycash6 and kogany. This is the test
  for §4.3.
- **T-6 Cross-line consensus.** `qa/yellowback-cross-line.manifest`, `pqready_mixed.py` and the
  kogany mixed harness gain: a ycashd and a koganyd on one regtest chain across the Bonsai height,
  each mining blocks with Bonsai spends the other accepts; the parameter parity dump
  (`qa/yellowback-vault-params.py`, `kogany_vault_params.rs`) includes `pqBonsaiHeight` and the
  protocol version; refusal texts byte-equal. ycash-dd joins with the height unset and must
  refuse scheme 3 everywhere.
- **T-7 Boundary.** Mempool acceptance at height − 1 for the next block; eviction on a
  reorganisation below the height; a coinbase paying `sqb…` at height − 1 (refused by template
  builders, treated per R2 by consensus) and at the height.
- **T-8 Fuzzing.** `src/fuzzing/PQScript` and the kogany fuzz target take scheme 3; a
  differential target feeds mutated signatures to the crate and to the oracle of L3.
- **T-9 Measurements.** One machine, three schemes: verification time, block cases of §6.5,
  signing and setup on server, phone and browser.
- **T-10 Wallet.** Key derivation and restore reproduce addresses; the counter survives restart
  and refuses at the budget (with a test budget); restore initialises it from chain; sign-twice
  and `is_canonical` reject an injected fault.
- **T-11 Devnet and roles.** The devnet takes a Bonsai height; the role walk and a pool run with
  a custody-mode `rqb…` miner address; the upgrade walk crosses the height.
- **T-12 Verification tasks** named above: Yugen components, librustzcash6, balances by type,
  the price-tag question Q-2.
- **Fast-testnet rollout order.** (1) Release ycashd and koganyd with the fast-testnet Bonsai
  height compiled in, above the tip and above W, and the peer minimum; (2) pool host, explorer
  node, lightwalletd, faucet and bundler hosts upgraded and confirmed at the new version before
  the height; (3) wallets (YecWallet, YEW, yewd); (4) at the height: one Bonsai receive, spend,
  coinbase payout and Yugen deposit, each seen by both node lines; (5) confirm no peer below the
  minimum remains.
- **External review.** Two needs, kept apart: (a) the scheme, which is upstream's audit and a
  mainnet gate; (b) our integration, which goes through the consensus review gate (every changed
  line under the consensus paths reviewed by two people independent of the author, the four-part
  check in the pull request) and, before any mainnet height, an external reviewer's read of the
  registry gating of §4.3.

## 8. Phases: tasks and acceptance criteria

**B0. Decisions and records.**
Tasks: the lead architect rules on BZ-1 to BZ-16; a decision record for BZ-1 and BZ-2 is filed
beside this plan.
Acceptance: every BZ has a ruling or an explicit deferral; the records state options,
trade-offs, reasons and what would reverse them.

**B1. Specification and vectors.**
Tasks: quantum spec amendment (scheme 3, context, sizes, §4.3's table as normative text);
prefix table proved by the committed script; `docs/mapping.md` rows; T-3 vector file generated by
one implementation and checked by the oracle.
Acceptance: `make spec-check` passes; `scripts/pq_addr_prefix.py prove` exits 0 with eighteen
rows; the vectors verify under Bonsai's own Python verifier with the Ycash context.

**B2. Primitive on each line, not reachable from consensus.**
Tasks: the dependency, the bridge, `Verify` for scheme 3 behind a registry predicate nothing
calls yet; supply-chain entries; T-1, T-2.
Acceptance: T-1 and T-2 green on ycash6, kogany and yew core; a build of each line with the
scheme compiled in produces identical validation results on the existing test suites; the crate
version and checksum are equal across repositories.

**B3. Consensus gating.**
Tasks: parameter, flag, schedule rules, rows R1, R2, R6, R7 on ycash6, kogany and the common
fork in one change set (the shared-defect rule); ycash-dd per BZ-9; peer minimum; T-4 to T-9.
Acceptance: T-4, T-5, T-6, T-7 green; rows R3, R4, R5 show a zero diff; two independent reviews
per line recorded; the measured worst-case block does not exceed the SLH-DSA worst case measured
in the same run; with the height unset, every existing consensus test passes unchanged.

**B4. Node wallet and RPC.**
Tasks: §5.3; the counter and its restore; sign-twice; documentation for pools and miners;
`rpcversion` 15.
Acceptance: T-10 green; the RPC contract files and their tests updated on all three lines;
`getnewaddress pqbonsai` is refused below the height and works at it; a Bonsai key dumped and
imported reproduces its address and mode.

**B5. Clients.**
Tasks: §5.4 in dependency order: yew core, then yewd, web and app; lightwalletd-dd; yolo;
YecWallet; hawkeye, chain-viz, x402-ycash, explorer.
Acceptance: each client passes T-3; each accepts `rpcversion` 15; YEW web signs a Bonsai spend
in a browser within the budget set in T-9; yolo pays a miner at an `rqb…` address on regtest
against both node lines.

**B6. Devnet and cross-line soak.**
Tasks: T-11; a mixed ycashd and koganyd regtest network left running across the height with
random Bonsai, SLH-DSA and FN-DSA spends.
Acceptance: no divergence; the role walk passes; the full test tier on both C++ lines and the
kogany suites are green on the integration branch before any tag.

**B7. Fast testnet.**
Tasks: the lead architect sets the height (BZ-4); the rollout order of §7; a release train file.
Acceptance: the five checks of rollout step 4 pass on both node lines; the explorer shows `tqb…`
addresses; no peer below the minimum; a note in the release notes states plainly that Bonsai is
testnet-only and why.

**8.6 Mainnet gates (not part of beta7; nothing here sets a mainnet height).**
G-1 a published external audit of Bonsai covering the pinned wire format, with no open finding
that affects verification. G-2 no wire-format change since the pin, or a re-pin with B2–B6
repeated. G-3 Zcash Mainnet has run Bonsai spends without a scheme defect for a period the lead
architect names. G-4 an external reviewer has read §4.3's gating as built. G-5 T-9 repeated on
the release binaries. G-6 the lead architect's written decision, with the mainnet value of
`pqBonsaiHeight` relative to PQREADY (BZ-3).

## 9. Risks and open questions

| # | Risk | Mitigation |
|---|---|---|
| K-1 | The audit breaks the scheme or changes the wire format after we ship to the fast testnet | Testnet only; exact pin; the height parameter can be left unset in the next release; coins at `tqb…` addresses are test coins |
| K-2 | A widened registry changes validity below the height (§4.3) | T-5; rows left untouched are asserted by diff |
| K-3 | ycashd and koganyd disagree on a Bonsai signature | One crate, one version, one checksum on both; T-6 |
| K-4 | A wallet exceeds a key's budget, or two copies of a seed sign independently | §6.3; plain wording in wallets; custody mode for servers |
| K-5 | A faulty signer leaks a second digit set | Sign twice, `is_canonical` |
| K-6 | Nodes on 6.25.0-beta6 remain at the height and follow a stale chain | Peer minimum; rollout step 5 |
| K-7 | Confusion between upstream's numbering and opcodes (scheme 1, 0xba) and ours (scheme 3, 0xc2) in a future sync | Mapping rows; the value-pinning tests of the prior report's recommendation 7 gain the Bonsai constants and bit 14 |
| K-8 | A third scheme dilutes review attention on the two standard ones | Bonsai touches no line of their verifiers; R3–R5 untouched |
| K-9 | Public wording overstates Bonsai | Site standard: triple-checked facts, "testnet", no security claim beyond upstream's own |
| K-10 | "160-bit" is read as stronger than category 1 | Documents say: no category is claimed by its authors |

Open questions.

- **Q-1.** Has the Bonsai audit reported, and against which revision? (Input to G-1.)
- **Q-2.** A miner paid at a Bonsai address cannot be named as the payee of a version-2 price tag
  while R4 stays `{1, 2}`. Is a tag's payout key required to match the coinbase payee, and is a
  Bonsai-paid miner then unable to attest? To be read in `src/yellowback/tag.cpp` and the tag
  rules before B3; if so, the choice is "Bonsai miners attest with a second key" or a
  height-gated R4 (a Yellowback module rule, both C++ lines and kogany together).
- **Q-3.** Does any explorer or index need a reindex if `OP_3` outputs exist below the height on
  the fast testnet? (Follows BZ-12.)
- **Q-4.** Is there to be a Ycash hardware-wallet application at all? Without one, benefit 1 of
  §3.1 is potential only.
- **Q-5.** Does NIST SP 800-230 reach a final text with a hardware-signable set before the
  mainnet gates could pass?

## 10. Decisions for the lead architect

| # | Decision | Recommendation |
|---|---|---|
| BZ-1 | Add Bonsai as a third scheme? | Yes, option C of §3: build in beta7, fast testnet only, mainnet behind §8.6 |
| BZ-2 | Scheme byte behind a height, or a new upgrade with a branch ID? | Scheme byte `0x03`, parameter `pqBonsaiHeight`, flag bit 14; no branch ID |
| BZ-3 | Mainnet value of `pqBonsaiHeight` | Unset. Decide at G-6 between "with PQREADY", "with Vault's height" (one flag day fewer) and "its own height" |
| BZ-4 | Fast-testnet height | Above the tip and above W (536,224) at release; the number is set at B7 |
| BZ-5 | Signing context | ASCII `YcashT`; not empty, not `ZcashT` |
| BZ-6 | Is Bonsai ever a default address type? | No. `getnewaddress pq` unchanged; Bonsai only by name |
| BZ-7 | Bonsai vault owners and YED holders; `ybb…` addresses | Not in beta7. Reserve the three YED versions; revisit after G-1 |
| BZ-8 | Library | The upstream crate at `=0.4.0` on ycash6 and kogany; an independent verifier as test oracle only |
| BZ-9 | ycash-dd | Constants, addresses, parameter and refusal; no verifier; refuses a network that sets the height |
| BZ-10 | Key mode defaults | Regular in YEW and YecWallet; custody selectable in ycashd and yewd; the mode is stored with the key |
| BZ-11 | Fee treatment | Unchanged per-kilobyte rate; no Zcash-style discount |
| BZ-12 | Value-pool and index classification of `OP_3` outputs | By the coin's creation height; no reindex |
| BZ-13 | `rpcversion` and reporting | 15 on all three lines together; a `pqbonsai` height in `getblocktemplate` and `getcoinbasetemplatefor` |
| BZ-14 | x402-ycash | Pay-to only in beta7; no Bonsai-funded payer |
| BZ-15 | Names | Scheme name `Bonsai` in RPC and wallets (`ZPQ-B2SB-160` in the specification); address type keyword `pqbonsai`; scheme letter `b` |
| BZ-16 | External review of our integration before mainnet | Yes, scoped to §4.3 and the registry gating (gate G-4) |

## 11. Sources

Code, at the commits named: ycash6 `0378051b2` (tag v6.25.0-beta6); kogany `ff4bff8bc` (tag
v1.9.0-ycash.beta6); zakura-common-ycash `b4ab34e0`; ycash-dd `origin/upgrade/pqready`
`4f25f8fb5`; yew `origin/upgrade/pqready` `82d84bd`; lightwalletd-dd `562c5bf`; yecwallet-dd
`0c866b9`; yolo `b99dd67`; x402-ycash `68b111e`; chain-viz `700951a`; hawkeye `d5b63c8`.
Upstream, read-only scratch clones: `zakura-core/zakura` `f4df2a7e4`; `zakura-core/common`
`fd65a951`; `valargroup/bonsai` `59e9370` (0.4.0).

Documents: FIPS 205 (SLH-DSA); FIPS 204 (ML-DSA); NIST SP 800-230 initial public draft, as cited
by Bonsai; ZIP 273 and ZIP 274 (Drafts), ZIP 248, ZIP 316, ZIP 317, ZIP 374 at zips.z.cash;
Bernstein et al., SPHINCS+, ePrint 2019/1086; Hülsing and Kudinov, ePrint 2022/346; Hülsing,
Kudinov, Ronen, Yogev, SPHINCS+C (NIST PQC conference 2022); Cremers et al., BUFF, ePrint
2020/1525; Luykx, Mennink, Neves, ePrint 2016/827; Castelnovi, Martinelli, Prest, ePrint
2018/102; Genêt et al., ePrint 2018/674; Genêt, ePrint 2023/042; Kannwischer et al., COSADE
2018; Kudinov and Nick, ePrint 2025/2203; RFC 7693 (BLAKE2). The papers are cited as Bonsai's
documents cite them; none was re-read for this plan except where a number is quoted from Bonsai's
own text.

Project documents: the two reports named in §1; `docs/plans/yellowback-quantum-plan.md`,
`yellowback-quantum-spec.md`; the PQREADY plan (`docs/plans/pqready/pqready-plan.md`, workspace
commit `0690271`), decisions PQ-D4 to PQ-D6, PQ-D14, PQ-D15, PQ-D21, PQ-D26, PQ-D28.

## 12. What this plan did not do

Nothing was built or run except the address-prefix script on a scratch copy. Verification times
were not measured. The Bonsai specification was read in sections 1, 2, 6, 7, 8 and 9, not in
full; `src/sign.rs` and `src/hash.rs` were not read. The ZIPs were read through a summarising
fetch. The Yugen components, `librustzcash6`, the price-tag rule (Q-2) and the balance-by-type
code were not traced; each is a named verification task. Upstream's audit status beyond the three
quoted sentences is unknown.
