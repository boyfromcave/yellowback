# Mainnet activation sequence: PQREADY, then Vault, then Yugen

Decision record. Status: **agreed in principle** by the Yellowback lead architect (2026-12-14);
the open questions in §5 are decided before the first mainnet release that sets a height.

Citations are to ycash6 `upgrade/pqready` at `469c0f1dc3` (the merge of ycash6 #231); ycash-dd and
kogany carry the same heights (cross-line audit, `qa/yellowback-cross-line.manifest`).

## 1. The decision

Ycash activates its three network upgrades on mainnet **one at a time, each in its own release**:

| Release | Sets on mainnet | What it turns on |
|---|---|---|
| 1. PQREADY | PQREADY height (branch ID `0x50515231`) | Post-quantum signatures: SLH-DSA (SHA2-128s) and Falcon (FN-DSA-512) via `OP_CHECKPQSIG` |
| 2. Vault | Vault height (branch ID `0x6d5b7a31`) and the attestor set | The vault lock/unlock primitive and the Yellowback (YED) rule module |
| 3. Yugen | Yugen height | The post-quantum shielded pool |

Every release before its own sets no new height: a node built from it runs mainnet exactly as
today.

## 2. What is true today (beta6, 6.25.0-beta6 / koganyd v1.9.0-ycash.beta6)

**Mainnet and the slow testnet: nothing is set.** PQREADY, Vault, Yugen, both coinbase steps, the
peer minimum and Sapling withdraw-only (W) are all `NO_ACTIVATION_HEIGHT`
(`src/chainparams.cpp:154-173`; `qa/yellowback-vault-params.py extract`). Running beta6 on mainnet
activates nothing.

**The fast testnet: everything is set**, so the whole stack is exercised there first:

| Parameter | Fast-testnet height |
|---|---|
| PQREADY | 510,400 |
| Vault | 510,400 |
| Yugen | 513,488 |
| Coinbase step 1, and the peer minimum (protocol 270300) | 525,856 |
| Coinbase step 2 | 533,920 |
| Sapling withdraw-only (W) | 535,072 |

PQREADY shares Vault's height on the fast testnet only for history: that chain activated Vault
before PQREADY existed, and any lower PQREADY height would rewrite it (`src/chainparams.cpp:682`).

## 3. Why one upgrade per release

**Options considered**

| Option | For | Against |
|---|---|---|
| **A. One release per upgrade (chosen)** | Each consensus change is reviewed, deployed and observed on its own; a defect is attributable to one upgrade; PQREADY's value (quantum-safe signatures) ships without waiting for Vault's attestor set or Yugen's proofs | Three coordinated node rollouts; three protocol-version steps (§5.1) |
| B. PQREADY and Vault together, Yugen later | One fewer rollout; matches the fast testnet's shape | Vault's gate (attestor set, plan P8) holds back post-quantum signatures, which do not depend on it |
| C. All three together | One rollout | Largest single consensus change; any blocker in one holds back all |

**Why A:** the prime directive is minimal change per step. PQREADY is the smallest and least
coupled of the three; it is also a prerequisite for the others, because Vault owners and Yugen use
post-quantum keys. Shipping it first gives the network time with post-quantum keys before value
depends on them.

**What would reverse it:** a finding that PQREADY alone is unsafe without Vault, or a mainnet
deadline that cannot absorb three rollouts; either moves to option B.

## 4. What each release must carry

**Release 1, PQREADY**
- The PQREADY height. Falcon has no height of its own on mainnet: `pqFalconHeight = 0`
  (`src/chainparams.cpp:168`), so Falcon switches on with PQREADY; SLH-DSA likewise.
- A PQREADY protocol version above 270200, so peers that missed the upgrade are disconnected at
  its height (§5.1).
- A decision on the post-quantum coinbase steps (§5.2).

**Release 2, Vault**
- The Vault height, strictly above PQREADY's.
- The attestor set and the gate evidence (upgrade plan P8).
- A protocol version above PQREADY's.

**Release 3, Yugen**
- The Yugen height, above Vault's.
- A protocol version above Vault's.
- A decision on Sapling withdraw-only (§5.2).

## 5. Open questions (decide before release 1)

1. **Protocol-version ladder.** PQREADY, Vault and Yugen all carry protocol version 270200 today
   (`src/chainparams.cpp:154-155`: "a ladder that rises per upgrade is an open decision"). With
   separate releases, each needs its own, rising version; otherwise a node that missed an upgrade
   stays connected past its height and follows a dead chain. Proposed: one step per upgrade, as the
   fast testnet's coinbase rule already does (270300).
2. **Where the coinbase steps and W go.** They are separate heights, not part of PQREADY:
   - Coinbase step 1 / step 2 (miners paid to post-quantum addresses, then required): proposed with
     or soon after release 1, since they only need PQREADY's signatures.
   - Sapling withdraw-only (W): proposed with release 3, because it moves funds out of Sapling and
     Yugen is where they go.
   - **W is optional, and "not yet" means unset, never a placeholder height.** Yugen does not
     depend on W; the dependency runs one way only (`src/init.cpp:1768-1775`: W requires step 2 and
     Yugen active at or below it). If Yugen activates without withdraw-only, W stays
     `NO_ACTIVATION_HEIGHT` and Sapling works as today. A "very high" placeholder is rejected: it
     is a real rule every node of that release would enforce at that height, so cancelling it would
     need every node upgraded before then, or the chain splits there. When W is wanted, a later
     release sets a real height at or above Yugen's and step 2's.
3. **Activation spacing.** The gap between release and height, and between upgrades, is a lead
   architect decision per release.

## 6. Constraints the code already enforces

- Heights are compiled in for mainnet; `-nuparams` only works on regtest.
- On regtest, setting only a Vault height implies PQREADY at the same height (`src/init.cpp`); on
  mainnet both are compiled in, and release 2 must keep PQREADY at or below Vault.
- The three node lines (ycashd 4.5.0 line, ycashd 6.x line, koganyd) carry the same heights, and the
  cross-line audit fails a release whose lines disagree.

## 7. Implementation log

- 2026-12-14: recorded. beta6 sets heights on the fast testnet only.
