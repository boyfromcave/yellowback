# Yellowback post-quantum — frozen byte layouts (Q0 spec)

**Companion to [`yellowback-quantum-plan.md`](yellowback-quantum-plan.md) revision 3; normative for the
implementation on `upgrade/quantum-vaults`.** Where this file and plan §4 differ, this file wins.

**Coordinator rulings on §7 (2026-10-10):** every recommendation in §7 is adopted as written, except
**F-5**: `OP_CHECKPQSIG` counts **0** consensus sigops (as `OP_CHECKSETSIG`; a context-free count would reprice
historical blocks, and D-Q-7 keeps fees and relay out of consensus). The 20-sigop cost is a **policy** count
(mempool acceptance and the block template). **A-12**: PQ key seed material is HKDF-SHA256 from each line's
wallet seed, byte-identical across lines (deviation from plan §4.6's BIP32 path). **F-7**: `TOK-PQ` (PQ-only YED
token outputs once `pqFalconActive`) is a new consensus rule and goes through the review gate.

**Rulings after the client survey (`yellowback-quantum-clients.md`, 2026-10-10):**
- **F-2 superseded (C-1):** only **MINT** carries payload version **`0x04`** (its owner field changed); every other
  type stays **`0x03`**, so client TRANSFER builders are unchanged and no v3 TRANSFER is burned. A MINT at `0x03`
  is invalid on this line. Smallest footprint; one version byte per type.
- **C-4:** the node wallet gains `vault_getnewowner` → `{scheme, keyhash, address}` (Q5); hawkeye's `lock` uses it.
- **C-5:** `yed_getinfo.params.pq` carries `feeRateZatPerKB`.
- **C-8:** Falcon keygen seed is **48** bytes (PQClean's DRBG seed), like SLH-DSA's.
- **C-3** (x402 YED channels in P2SH vs `TOK-PQ`) is deferred to the owner at Q8; `TOK-PQ` only binds after Falcon.

**Rulings after consensus review A of `q/op` (2026-10-10):**
- **R-A1 (verification bound):** with 0 consensus sigops, per-block PQ verification is bounded by
  `MAX_OPS_PER_SCRIPT` × inputs (one signature re-checked ~11× via `OP_PICK`; staged in a bare output, a spend input
  is ~41 B), **the same order as the legacy `OP_CHECKSIG` loop worst case Ycash already has** (measured Q6, 2026-10-10: ≈20 µs/op ECDSA vs
  ≈250 µs SLH, ≈21–27 µs Falcon — R-A1's original 22/7 µs figures were wrong); both need a miner to include non-standard outputs. Accepted: a hard per-block PQ verify
  bound would need an execution-time counter, a new consensus rule. The "≈252 SLH spends per block" bound in §5.1
  and plan §6 is wrong and is replaced by this.
- **R-B1 (supersedes R-A1's "accepted"; both reviewers flagged it):** at most **one executed `OP_CHECKPQSIG` per
  `EvalScript`** where `SCRIPT_VERIFY_VAULT` is set (precedent: the set-signature count), else `SCRIPT_ERR_PQ_COUNT`.
  Every template (PQPKH, V selectors 2/3, I selector 3) executes exactly one; the cap is ≤ 3 PQ verifies per input
  (scriptSig, scriptPubKey, redeem script). What remains is the staged-output class (a non-standard bare output
  holding the signature, spent by a ~41 B input: 1 verify per input), the same class as legacy bare `OP_CHECKSIG`
  outputs, whose spends Ycash has never charged; its creation costs ~9 KB of earlier block space per verify and is
  miner-only (non-standard). Given up: PQ k-of-n in one script, e.g. a PQ 2-of-2 or a PQ x402 channel (a later upgrade can lift the cap).
  **Amended (beta7, Falcon multisig):** the cap stands; the same counter also counts `OP_CHECKPQMULTISIG` (0xc3), so a script executes one `OP_CHECKPQSIG` or one `OP_CHECKPQMULTISIG`, not both (ycash6 `src/script/interpreter.cpp:1087`, `:1175`).
  Re-review A (2026-10-10): residual bound **≤ 2 PQ verifies per input** (one in a non-push-only scriptSig, one in
  the scriptPubKey; P2SH: 1); staged outputs ≈48k verifies per 2 MB block (measured: 48,000 in 1.97 MB; 18.2 s at -par=1, 8.0 s connect at default -par; ≈ 383 MB undo and ≈ 1.2 GB peak RSS per node), the legacy CHECKSIG-at-spend order by count — by time ≈ 18× a legacy single-CHECKSIG staged block, ≈ 1.7× a full Sapling z→z block, 3.6× below the legacy multi-CHECKSIG staged block consensus already admits (ycash-dd doc/yellowback-pq-dos.md).
- **R-B2:** `AreInputsStandard`'s P2SH redeem-script check counts the PQ policy sigops toward `MAX_P2SH_SIGOPS`, so a
  redeem script containing `OP_CHECKPQSIG` is non-standard (spec §2.3's claim now holds for every shape).
- **R-B3:** `-pqfalcon`/`-pqfalconheight` on a non-regtest network is an `InitError`, like `-nuparams`.
- **R-B4:** the scriptSig encoding is unique **under standard policy** (MINIMALDATA); consensus admits re-encoded pushes,
  as for every Ycash push.
- **R-A2 (Falcon activation):** `pqFalconActive` (bool) becomes **`pqFalconHeight`** (int): **0 on mainnet and
  testnet — Falcon and TOK-PQ are live from the vault activation block (D-Q-2, owner 2026-10-10, final)**;
  `NO_ACTIVATION_HEIGHT` is the default, which regtest keeps; regtest `-pqfalconheight=<h>` (and `-pqfalcon=1` ≡
  height 0). `SCRIPT_VERIFY_PQ_FALCON` and `TOK-PQ` apply at `nHeight >= pqFalconHeight` within the Vault epoch
  (`IsPQFalconActive` also requires `UPGRADE_VAULT`). A bool would split the chain at no coordinated height and
  apply TOK-PQ to history on reindex. (Reconciled with the code 2026-10-12, audit 02/N-1: this line said
  `NO_ACTIVATION_HEIGHT` on mainnet/testnet, the value before D-Q-2's final ruling.)
- **R-A3 (transaction version; audit 04/F-2; owner decision 2026-10-13, U-26):** the vault templates, `OP_CHECKSETSIG`,
  `OP_CHECKSETDORMANT`, `OP_CHECKPQSIG` and TOK-PQ are defined for **v4** (Sapling version group, ZIP-243 sighash)
  transactions only. Under `UPGRADE_VAULT` a transaction whose `nVersionGroupId ≠ SAPLING_VERSION_GROUP_ID` is
  invalid. On ycash6 (`ContextualCheckTransaction`) the reason is `bad-vault-tx-version-group-id` only where NU5 is
  also active — which no network or startable node allows — and otherwise the existing
  `bad-sapling-tx-version-group-id`; its DoS level is "potentially relaxing" (block 100, mempool 10, 0 in IBD).
  ycash-dd has no v5 type — a v5 transaction does not deserialize — and already rejects every non-Sapling group
  once Sapling is active (`bad-sapling-tx-version-group-id`). No ZIP-244 message is defined for the vault opcodes;
  a network upgrade that brings v5 to Ycash must define it then. At start-up, on every network (compiled schedule
  and regtest `-nuparams` alike), a node refuses (`InitError`) Vault scheduled without Sapling active at or below
  its height (both lines: a pre-Sapling transaction would spend a vault under the Sprout / ZIP-143 sighash) and,
  on ycash6, Vault scheduled together with any of NU5..NU6.2 (ycash6 builds V1 history-tree leaves in the Vault
  epoch, so no order of the two is usable). The mempool/miner rechecks and the vault RPCs'
  sighash data refuse a non-v4 transaction explicitly (`non-v4 transaction (R-A3)`) rather than compute a
  digest over placeholder coins. librustzcash6 agrees: `BranchId::Vault.has_orchard() = false`,
  `TxVersion::V5.valid_in_branch(Vault) = false`.
- Push minimality of `s`/`p`/scheme is **policy** (MINIMALDATA); consensus requires a 1-byte element. §0's
  `PQ_SIGOP_COST` row means the policy count only. `getblocktemplate`'s per-tx `sigops` includes the PQ policy count.

**Rulings after the Q3 reviews (2026-10-10):** Q3, Q5 and Q4 merge into `upgrade/quantum-vaults` as **one unit**, gated
on Q4's MINT-3 Falcon gate, MINT payload 0x04, regenerated `yellowback_golden.json` + Python model, and a green YED
functional suite. **The old EC-owner V/I skeleton is `Shape::NONE`** (an ordinary output, not MALFORMED): smaller
consensus footprint; such an output is non-standard, so only a miner can create one, and if it does the set (selector 1,
no covenant) or, after `appHeight`, anyone (selector 4) can spend it. **A chain carrying `upgrade/vault`-era EC vaults is
not compatible with this line** (no public network has either). **Policy refuses scheme-2 V re-locks before Falcon**, so
a miner-created scheme-2 vault can only be unlocked without re-lock until then. The selector is outside the sighash:
a selector-2 owner signature also satisfies selector 3 for the same transaction, as with EC — a template spend's txid
is third-party malleable until it confirms (upgrade plan §15.3 "Malleability", audit 01/V-4).

**D-Q-19 — hybrid payment-channel template `TX_PQCHANNEL` (owner, 2026-10-10).** Bare output, standard once the vault
upgrade is active at tip+1 (P2SH is not used: R-B2 makes PQ redeem scripts non-standard):
```
OP_IF
  <clientHash:32> OP_1|OP_2 OP_CHECKPQSIG OP_VERIFY  <serverKey:33 compressed> OP_CHECKSIG
OP_ELSE
  <refundHeight> OP_CHECKLOCKTIMEVERIFY OP_DROP  <clientHash:32> OP_1|OP_2 OP_CHECKPQSIG
OP_ENDIF
```
bytes `63 20<h> 5n c2 69 21<pk> ac 67 <num> b1 75 20<h> 5n c2 68` (111 B + the refund-height push = 112–117 B); both client slots byte-identical
(scheme and hash), `refundHeight` a minimal positive CScriptNum (1–5 bytes, < 500,000,000 = a height), server key a
valid compressed secp256k1 key. scriptSigs: cooperative `<serverSig> <sig_1>…<sig_s> <s> <pk_1>…<pk_p> <p> OP_1`;
refund `<sig_1>…<sig_s> <s> <pk_1>…<pk_p> <p> OP_0`. One `OP_CHECKPQSIG` executes on either path (R-B1); the 9,000-byte
PQ scriptSig allowance covers it (SLH coop ≈ 8,013 B). `Solver` returns `TX_PQCHANNEL` with solutions
{client CPQKeyID, server pubkey, refundHeight}; `ScriptSigArgsExpected` −1 with an exact-count check in
`AreInputsStandard` (cooperative s+p+4 incl. the server signature and selector; refund s+p+3). Policy refuses a scheme-2 client before Falcon (as A-1).
**`TOK-PQ`** (after `pqFalconHeight`): an assigned YED token output must be `TX_PQPKH` scheme 2 **or `TX_PQCHANNEL` with a
scheme-2 client**. Before Falcon, channels may use an SLH client (no token-shape rule applies). Given up: a pure PQ
2-of-2. Security (corrected after review A of Q4): the client's funds and the refund path need the client's PQ key, so an
outside attacker who breaks the server's EC key gains nothing without a client signature. But a **quantum-capable
client** can forge the server's ECDSA signature on the cooperative path and close with a fresh state paying itself
everything, clawing back its in-channel payments: the **server's in-channel balance is only secp256k1-secure**, as with
x402's P2SH channels today. Mitigation is operational: servers settle or close channels promptly. TOK-PQ's invariant (no
EC key alone moves the YED) holds.

**Q4 (YED module) as implemented (2026-10-10):** **TOK-PQ binds only token outputs that actually
receive YED** (ruling after both Q4 reviews, superseding the first implementation that checked every payload assignment
before XFER-1..3): a TRANSFER/REDEEM payload with no YED input, or one that XFER-1..3 burns (over-assignment), is
unaffected by TOK-PQ (non-Yellowback / burn as before); a successful assignment of YED to a non-holder output after the
Falcon height makes the transaction **invalid** (fund safety). Smallest footprint: TOK-PQ never reads non-YED data. A
port must evaluate it after XFER-1..3 on the assignments that succeed. a TRANSFER/REDEEM payload whose token output fails `TOK-PQ` makes the
transaction **invalid** rather than burning the YED (fund safety; a deliberate departure from burn semantics). After
Falcon a holder must be scheme 2 (an SLH-DSA PQPKH is not a valid holder). `yed_getinfo.attest.payloadVersion` stays 3
(non-MINT types) and `mintPayloadVersion` is 4. A channel output's YED is listed under the client's address and is not a
wallet-spendable coin. `pqFalconHeight` is not in the hashed Params record (no schema change; differing Falcon heights
diverge in consensus anyway). Golden state hash `17926ca6…24a1` (C++ = Python model).

**Q5 (node wallet) as implemented, normative for ycash6 (2026-10-10):** A-12 derivation = HKDF-SHA256 (RFC 5869),
IKM = the line's raw wallet seed (dd: `HDSeed::RawSeed()`, 32 B; 6: the `MnemonicSeed` raw seed), **salt empty**,
info = `"Ycash PQ key"` (12 ASCII bytes) ‖ scheme u8 ‖ index u32 big-endian, L = 48 for both schemes. Vectors in
`src/test/data/pq_wallet_vectors.json`, byte-identical on both lines (written by
`qa/rpc-tests/test_framework/gen_pq_wallet_vectors.py`, CI `--check`; replayed by `pq_wallet_tests`; copied and
pinned by YEW): `hdSeed` = HD seed 0x00..0x1f (dd's IKM), `mnemonic` = the BIP39 seed of the 24-word English phrase
of entropy 0x00..0x1f, empty passphrase (6's IKM, and YEW's). (Change request of remedial LOW-06-Y-1, audit 06/Y-2:
before, the vector was five literals in `pq_wallet_tests.cpp`.) No index lookahead. `-pqfeerate` defaults to
`-minrelaytxfee`. `vault_lock` accepts external owners; V/I outputs are never `ISMINE_SPENDABLE`.
Wallets pay at least the ZIP-317 conventional fee (6.20.0's `zip317.h`: 500 zat × max(2, logical actions)) for a
transaction with a PQ input on both lines (audit 04/N-1), so a 6.20.0 node with `-txunpaidactionlimit=0` relays it.
`pq::Sign` signs SLH-DSA hedged (16 bytes of `opt_rand` from the OS RNG, audit 02/PQ-3); `SignWithEntropy` with empty
entropy stays the deterministic vector mode. An encrypted wallet caches the PQ keys it decrypts until `Lock()` (audit
02/PQ-4).

(The original draft header follows.)


Spec agent, 2026-10-10. Read-only survey of `wt/q-dd` (ycash-dd, `upgrade/quantum-vaults` @ `ec9abe852`) and
`wt/q6` (ycash6, `upgrade/quantum-vaults` @ `0f150defb`). Both are `upgrade/vault` today. Normative inputs:
quantum plan rev 2 §2 and §4, upgrade plan §15.3, §15.6 and §15.10, in-term plan §4, `wt/BRIEFING-quantum.md`.
Citations are `file:line`: **dd** is `wt/q-dd`, **6** is `wt/q6`. "dd=6" means the file is byte-identical on both
lines, so the line numbers are the same.

Scratch tools, run with `.venv/bin/python`:
- `wt/scratch/q-spec/pq_addr_prefix.py`: the Base58Check version search and its proof (§4); superseded by
  `scripts/pq_addr_prefix.py` in this repository (§4.1, D-9), which also writes the shared address vectors.
- `wt/scratch/q-spec/pq_template_sizes.py`: V/I/PQPKH and scriptSig byte lengths (§1, §2).

**Decisions this draft forces (details in §7):**
- **F-1.** `schemeId` is pushed as **`OP_1`/`OP_2` (0x51/0x52)**, not as `01 01`. With that push, `TX_PQPKH` is
  **35 bytes**, not 36.
- **F-2.** Payload version byte → **0x04 for every type**.
- **F-3.** The owner's residual intent commits `SHA256(PQPKH(owner))`.
- **F-4.** PQ address versions `ye` **0x56BF**, `yt` **0x571E**, `yr` **0x5710**, giving **53**-character
  addresses.
- **F-5.** Sigop counting reprices history, and verification is not bounded by it.
- **F-6.** The scriptSig limit splits across `IsStandardTx`/`AreInputsStandard`.
- **F-7.** There is no holder-shape rule today.

---

## 0. Constants (additions; both lines identical)

| Name | Value | Where |
|---|---|---|
| `OP_CHECKPQSIG` | `0xc2` | `src/script/script.h` after `OP_CHECKSETDORMANT = 0xc1` (dd `script.h:179`, 6 `script.h:180`); `GetOpName` case in `script.cpp` |
| `SCRIPT_VERIFY_PQ_FALCON` | `(1U << 12)` (next free; `SCRIPT_VERIFY_VAULT = 1U<<11` at dd `interpreter.h:100`, 6 `:103`) | `src/script/interpreter.h` |
| `SCRIPT_ERR_PQ_SCHEME`, `SCRIPT_ERR_PQ_CHUNK`, `SCRIPT_ERR_PQ_SIZE` | appended after `SCRIPT_ERR_SETSIG_COUNT` (dd `script_error.h:58`), before `SCRIPT_ERR_ERROR_COUNT`; strings in `script_error.cpp` | both |
| `pq::SCHEME_SLH_DSA_SHA2_128S` / `pq::SCHEME_FN_DSA_512` | `0x01` / `0x02` | `src/crypto/pq/scheme.h` (briefing contract) |
| `pq::PubKeySize` | 32 / 897 | |
| `pq::SigSize` (no hashtype) | 7,856 / 666; **on the stack +1 hashtype byte = 7,857 / 667** | |
| chunking (sig incl. hashtype) | SLH: s=16 = 15×520 + **57**; p=1 = **32**. Falcon: s=2 = 520 + **147**; p=2 = 520 + **377** | |
| `MAX_STANDARD_PQ_SCRIPTSIG` | 9,000 | `src/policy/policy.h` |
| `PQ_SIGOP_COST` | 20 | `script.cpp` `GetSigOpCount` (see §5, F-5) |
| `Consensus::Params::pqFalconActive` | `bool`, main/test `false`, regtest from `-pqfalcon=1` | `consensus/params.h` (dd fields near `:349`, 6 near `:314`); regtest setter in `chainparams.h` next to `UpdateNetworkUpgradeParameters` (dd `:153`, 6 `:237`); `init.cpp` beside the `-nuparams` loop (dd `:1272`, 6 `:1404`) |

Push encodings under `SCRIPT_VERIFY_MINIMALDATA`, which is a standard flag (dd `policy.h:38`, 6 `policy.h:50`).
`CheckMinimalPush` is at dd `interpreter.cpp:235-256` and is identical on 6. A 520-byte chunk is
`4d 0802 <520>` (3 bytes of overhead). 377 bytes is `4d 7901`. 147 is `4c 93`. 57 is `39`. 32 is `20`. `s` and `p`
are `OP_n`: `0x60` for 16, `0x52` for 2, `0x51` for 1.

---

## 1. Vault V and Intent I with the PQ owner (the only owner shape)

The parser and builder live in `src/vault/template.{h,cpp}`. **dd=6** (byte-identical), so every line below holds
on both lines. Tokens are matched by `MatchSkeleton` (`template.cpp:121-133`). A field `F` is any push, `OP_0`..`OP_16`
included (`IsPushTok`, `:34-37`). After matching, `MatchVault`/`MatchIntent` decode the fields, check the ranges,
**rebuild and compare bytes** (`:197-230`), and that comparison enforces minimal pushes.

### 1.1 The owner slot

| | Before Q3 (pre-quantum §15.3; §15.3 now shows the PQ slot) | PQ (quantum plan §4.3) |
|---|---|---|
| tokens | `<ownerKey:33> OP_CHECKSIG` (2 tokens) | `<ownerHash:32> <schemeId> OP_CHECKPQSIG` (3 tokens) |
| bytes | `21 <33>` `ac` = **35** | `20 <32>` `51`/`52` `c2` = **35** |
| field check | `IsCompressedKeyBytes` (`template.cpp:137-140`): 33 bytes, `02`/`03` | `ownerHash` exactly 32 bytes (`TokU256`). `schemeId` via `TokNum` ∈ {1, 2} (`pq::IsKnownScheme`), else `Shape::MALFORMED` ("not a template", V-1 rejects) |
| builder | `<< valtype(key)` (`:161`, `:167`, `:169`, `:184`, `:192`) | `<< valtype(hash) << (int64_t)scheme << OP_CHECKPQSIG`. The `int64_t` push gives `OP_1`/`OP_2` (F-1) |

The slot is 35 bytes before and after, so **V and I keep their byte lengths**: V **209..220**, I **196..199**
(`pq_template_sizes.py`). The current `vault_vectors.json` lies inside those ranges: V 211..217, I 196/198. A
YED V (delay 576, `ownerHeight = appHeight = ref+1` ≈ 3.1M) is 217 bytes.

### 1.2 V skeleton: token indices (today → PQ)

```
idx today | idx PQ | token
 0..4     | 0..4   | <tag:4> <cancelSetId:32> <delay> OP_2DROP OP_DROP
 5..8     | 5..8   | OP_DUP OP_1 OP_EQUAL OP_IF
 9..12    | 9..12  | OP_DROP <setId:32>@10 OP_1 OP_CHECKSETSIG
13..17    | 13..17 | OP_ELSE OP_DUP OP_2 OP_EQUAL OP_IF
18..21    | 18..21 | OP_DROP <ownerHeight>@19 OP_CHECKLOCKTIMEVERIFY OP_DROP
22..23    | 22..24 | today <ownerKey>@22 OP_CHECKSIG@23  →  PQ <ownerHash>@22 <schemeId>@23 OP_CHECKPQSIG@24
24..28    | 25..29 | OP_ELSE OP_DUP OP_3 OP_EQUAL OP_IF                      (+1)
29..32    | 30..33 | OP_DROP <setId:32> OP_CHECKSETDORMANT OP_VERIFY          (+1; setId copy @30 → @31)
33..34    | 34..36 | today <ownerKey>@33 OP_CHECKSIG@34  →  PQ <ownerHash>@34 <schemeId>@35 OP_CHECKPQSIG@36
35..39    | 37..41 | OP_ELSE OP_4 OP_EQUALVERIFY <appHeight> OP_CHECKLOCKTIMEVERIFY   (+2; appHeight @38 → @40)
40..42    | 42..44 | OP_ENDIF OP_ENDIF OP_ENDIF                               (+2)
size 43   | size 45
```

**Shift:** +0 up to index 22, **+1 after the first owner slot, +2 after the second**. Plan §4.3 says "+1", which is
true only of the selector-3 prologue (F-8). `MatchVault` (`template.cpp:204-209`) becomes:
`t[22]`→hash, `t[23]`→scheme, `t[31]`→setId2, `t[34]`→hash2, `t[35]`→scheme2, `t[40]`→appHeight. It requires
`setId2 == setId`, `hash2 == hash` and `scheme2 == scheme`. The skeleton table (`:93-106`) gains
`F, F, OP_CHECKPQSIG` in place of `F, OP_CHECKSIG`, twice. `OP_CHECKPQSIG` must be a named opcode there, or a
`VAULT_OP_CHECKPQSIG = (opcodetype)0xc2` beside `template.h:32-35`.

### 1.3 I skeleton (today → PQ)

```
 0..4  | 0..4   | <tag:4> <recipientHash:32> <vaultHash:32> OP_2DROP OP_DROP
 5..8  | 5..8   | OP_DUP OP_1 OP_EQUAL OP_IF
 9..11 | 9..11  | OP_DROP <delay>@10 OP_CHECKSEQUENCEVERIFY
12..16 | 12..16 | OP_ELSE OP_DUP OP_2 OP_EQUAL OP_IF
17..20 | 17..20 | OP_DROP <cancelSetId:32>@18 OP_2 OP_CHECKSETSIG
21..26 | 21..26 | OP_ELSE OP_3 OP_EQUALVERIFY <setId:32>@24 OP_CHECKSETDORMANT OP_VERIFY
27..28 | 27..29 | today <ownerKey>@27 OP_CHECKSIG@28  →  PQ <ownerHash>@27 <schemeId>@28 OP_CHECKPQSIG@29
29..30 | 30..31 | OP_ENDIF OP_ENDIF (+1)
size 31 | size 32
```

`MatchIntent` (`template.cpp:221-223`) becomes `t[27]`→hash and `t[28]`→scheme.

### 1.4 Structs and call sites that carry the owner (dd=6 unless noted)

| Site | Today | PQ |
|---|---|---|
| `VaultParams::ownerKey` (`template.h:59`, `==` at `:65`) | `CPubKey` | `CPQKeyID owner` (scheme + uint256; `==` compares both) |
| `IntentParams::ownerKey` (`template.h:77`) | `CPubKey` | `CPQKeyID owner` |
| `VaultParamsValid` / `IntentParamsValid` (`template.cpp:142-153`) | `IsCompressedKey` | `pq::IsKnownScheme(owner.scheme)` |
| `IntentFor` (`template.cpp:258`) | copies `ownerKey` | copies `owner` |
| S-2 covenant (`vault/state.cpp:499`) | `ip.ownerKey != v.ownerKey` | `ip.owner != v.owner` |
| `TokKey` (`template.cpp:75-81`) | used for owner and bond | stays for Bond B only |
| `template.h:8` `#include "pubkey.h"` | | stays (Bond B) |

### 1.5 scriptSigs (selector = last push, parsed by `ParseSelector`, `template.cpp:295-315`, unchanged)

| Selector | Today | PQ | Bytes (PQ) |
|---|---|---|---|
| V 1 UNLOCK | `<sig_1>…<sig_k> OP_1` | **unchanged** | ≤ 15×66 + 1 |
| V 2 OWNER | `<ownerSig> OP_2` | `<sig_1>…<sig_s> <s> <pk_1>…<pk_p> <p> OP_2` | SLH **7,939**; Falcon 1,578 |
| V 3 OWNER-RELEASED | `<ownerSig> OP_3` | `… <p> OP_3` | same |
| V 4 APP | `OP_4` | **unchanged** (one byte `54`) | 1 |
| I 1 RELEASE / I 2 CANCEL | `OP_1` / `<sigs> OP_2` | **unchanged** | |
| I 3 OWNER-RELEASED | `<ownerSig> OP_3` | `… <p> OP_3` | as V 3 |

Selectors 1 and 4, and I 1 and I 2, are byte-identical because neither the opcode/push sequence of their branches
nor their scriptSigs touch the owner slot. Their **sighash** is unchanged too: the scriptCode is the whole V/I
script, `OP_CODESEPARATOR` is disabled (dd `interpreter.cpp:315`), and the V/I bytes before and after the owner slot
are equal. **The V bytes themselves do change** (the owner slot), so `vaultHash = SHA256(V)` differs from
today's for the same parameters. That is expected, and every vector regenerates.

`ParseSelector` returns every push before the selector in `ts.sigs` (`:302-313`). OP_n pushes come back as one byte
(`:305-306`), so `s` and `p` arrive as `{0x10}` and `{0x01}`. Nothing in the module reads `ts.sigs` for owner
selectors (grep `ts.sigs`/`->sigs`: set-signature paths only). No change.

Stack at `OP_CHECKPQSIG` for V selector 2: the scriptSig leaves `sig_1..sig_s s pk_1..pk_p p 2`. Then V runs
`… OP_DUP OP_2 OP_EQUAL OP_IF OP_DROP <ownerHeight> CLTV OP_DROP <ownerHash> <scheme>` → top is `scheme, hash, p,
pk_p..pk_1, s, sig_s..sig_1`, as quantum plan §4.2 requires. `OP_CHECKPQSIG` leaves one element, which satisfies
`CLEANSTACK` (a standard flag, dd `policy.h:41`).

### 1.6 Bond B and other owner-key templates

| Template | Owner key? | Change |
|---|---|---|
| Bond B `BuildBondRedeem`/`ParseBondRedeem` (`template.cpp:262-293`) | `memberKey:33`, an attestor's key | **none** (D-Q-5) |
| v2 P2SH `VaultScript`/`ParseVaultScript` (`yellowback/script.h:52-55`, dd=6) | `ownerPubKey` | **none**: refused for new mints since U-23 (MINT-3 compares the V). No v2 vault exists on the upgrade line (the index starts at activation, U-22). Dead for PQ; left as is (rule 7) |
| `OwnerScriptSig` (`yellowback/script.h:58`) | v2 only | none |
| set acts (`vault/act.cpp`) | member/admin keys | none (D-Q-5) |
| `ATTESTOR_REGISTER` payload | attestor + bond keys | none (plan §4.4) |
| YED token output vout[1] of a MINT (`txbuilder.cpp:51` dd) | P2PKH(**owner** EC key): the owner key doubles as the first holder key | must change: see §3.6 |

---

## 2. `TX_PQPKH`

### 2.1 Bytes (F-1)

```
20 <keyHash:32> 51|52 c2        35 bytes     (<32-byte push> OP_1|OP_2 OP_CHECKPQSIG)
```
scriptSig: `<sig_1>…<sig_s> <s> <pk_1>…<pk_p> <p>`, push-only. SLH **7,938** B, Falcon **1,577** B. A Falcon spend
fits under today's 1,650-byte limit. Only SLH needs `MAX_STANDARD_PQ_SCRIPTSIG`.

`Solver` match (exact): `size == 35 && s[0] == 0x20 && (s[33] == OP_1 || s[33] == OP_2) && s[34] == OP_CHECKPQSIG`.
`vSolutions = { {scheme}, hash32 }`. Any other scheme byte is `TX_NONSTANDARD` (and fails in the interpreter
anyway). **For scheme `0x03` §2.1a supersedes this paragraph** on the node lines that have Bonsai: there `Solver` returns
`TX_PQPKH` for the `OP_3` script on every network and at every height, and the interpreter accepts it from the Bonsai height.

### 2.1a Scheme `0x03`, Bonsai (beta7, 2026-12-23)

Adds one value to the scheme registry. No new opcode, script shape, transaction field or branch ID. **It is valid on the fast
testnet and, by option, on regtest. No other network has a Bonsai height, and this section sets none.** ycash6 and kogany verify it;
ycash-dd does not have it. Bonsai is ZPQ-B2SB-160 of the crate `zpq-blake2-160`, exactly version 0.4.0 (tag `zpq-blake2-160-v0.4.0`,
commit `59e93709de8ea62b3c11ec6251fa40c044c924e6`, crate SHA-256 `07ca987b8fa532bd7443a30e8fd5043617cf4ccbb2111ecf0e9137f13d100308`). Key and
signature lengths do not tell the revisions of that library apart, so another version is a new decision. Upstream calls Bonsai scheme 1; here it is 3.

| Item | Value |
|---|---|
| Scheme byte | `0x03`, `pq::SCHEME_BONSAI`; name in RPC and wallets `Bonsai` |
| Public key, signature | 40 bytes, 7,812 bytes |
| Output | `20 <keyHash:32> 53 c2`, 35 bytes, type `TX_PQPKH`; `keyHash = SHA256(0x03 ‖ pk)` |
| scriptSig | `sig_1 … sig_16 OP_16 pk_1 OP_1`: 15 chunks of 520 bytes and one of 13, which ends with the hash type; then the key. 19 pushes, **7,902** bytes; the whole input 7,945 |
| Message | the 32 bytes any post-quantum input signs: the ZIP-243 digest in memory order (or the shared digest for the leader of a shared-signature group) |
| Context | the 6 ASCII bytes `YcashT`. Valid means `zpq_blake2_160::verify(pk, digest, b"YcashT", sig)` |
| Policy signature operations | 20 per input, as the other schemes; 0 consensus sigops |

The steps, their order and their errors are those of `OP_CHECKPQSIG` for the other schemes (§5), one executed check per script included.
Consensus accepts any signature the library's `verify` accepts. It does **not** ask for the smallest one-time counters
(`is_canonical`); a signer must.

**When it is valid.** Parameter `pqBonsaiHeight` (kogany `pq_bonsai_height`). `IsPQBonsaiActive(params, h)` = PQREADY is active at `h`
and `h >= pqBonsaiHeight`. It sets `SCRIPT_VERIFY_PQ_BONSAI = 1 << 14` beside `SCRIPT_VERIFY_PQ`. Without the flag, scheme 3 is
`SCRIPT_ERR_PQ_SCHEME`, as before this section.

| Network | `pqBonsaiHeight` |
|---|---|
| fast testnet | **510,400**, the height of PQREADY there |
| mainnet, slow testnet, legacy testnet | none |
| regtest | none, or `-pqbonsaiheight=<h>` |
| every network on ycash-dd | none, and no option |

A start with a height below PQREADY's, or with the option off regtest, is refused. The height is not recorded in any block database.
Relay, block templates and wallets use Bonsai only from the common first-use height of the beta7 features (`nPQFeaturesUseHeight`),
never from the consensus height alone.

**Script type, address and use are three separate things** (ycash6, kogany and the wallets):

| | No Bonsai height on the network | Bonsai height set, before a wallet may use it | From the first use on |
|---|---|---|---|
| `Solver` for the `OP_3` script | `TX_PQPKH` | `TX_PQPKH` | `TX_PQPKH` |
| Address text (§4.1a) | not decoded and not encoded: "invalid address" | decoded and encoded, at every height | the same |
| Sending to it | refused: invalid address | refused: `pqbonsai-not-active` | yes |
| The output in relay | nonstandard | nonstandard | standard |

So no wallet can pay an output that nobody can spend. Given up: a message that says why the address is refused. ycash-dd behaves as the
first column, except that its `Solver` returns `TX_NONSTANDARD`.

**Two predicates.** Which code asks which is consensus.

| Predicate | Schemes | Meaning | Asked by |
|---|---|---|---|
| `pq::IsKnownScheme` (`is_known_scheme`) | `{1, 2}`, **unchanged at every height** | may own a vault, make a YED mint, be a price-tag or fee payee, sign a channel | the V and I templates, the YED module, `TX_PQCHANNEL` |
| `pq::IsPlainScheme` (`is_plain_scheme`) | `{1, 2, 3}`, the same on every line and at every height | may appear in a `TX_PQPKH` | the interpreter, the shared-signature group rule, the coinbase list **with a height**, relay policy, wallets, indexes |

`IsPQCoinbaseScript` takes the height: below the Bonsai height, and on a network without one, an `OP_3` script is not on the
coinbase list. YED still goes only to scheme 2 (`TOK-PQ`). A deposit inside a Yugen bundle accepts schemes 1 and 2 only
(`DepositScriptOk`, unchanged).

**Why the height may lie below the tip.** 510,400 reaches back over blocks that nodes without scheme 3 have already judged. For every
place where consensus asks about a scheme, "allows more" means: a block that was valid stays valid; some blocks that were invalid would
now be valid, and none of those is in the chain.

| # | Place (ycash6) | Without scheme 3 | With it | Old blocks |
|---|---|---|---|---|
| R1 | the interpreter, `OP_CHECKPQSIG` | an executed scheme-3 check is an error | valid with flag 14 | allows more. A check in a branch that is not taken is not looked at, before and after |
| R2a | coinbase from step 2: every paid output is post-quantum (`ContextualCheckTransaction`) | `OP_3` output refused | accepted | allows more |
| R2b | coinbase from step 1: no output of an inactive scheme (`IsPQCoinbaseSchemeInactive`) | `OP_3` is an ordinary output, accepted | accepted: 510,400 is below step 1 (527,008), so Bonsai is active wherever the rule applies | same. With a Bonsai height **above** step 1 a list without a height would refuse outputs that were accepted; so the list takes the height |
| R2c | shielding waived for a post-quantum coinbase coin (`IsCoinbaseShieldingWaived`) | `OP_3` coins not waived between the steps | waived | allows more |
| R2d | payees of a Yugen bundle (`PayeePolicyRefusal`, `RecordRunCoinbaseRefusal`) | `OP_3` refused from step 2 | accepted | allows more |
| R3 | vault and intent templates (`src/vault/template.cpp`) | owner scheme 1 or 2 | **unchanged** | same. Widening would turn old outputs into vaults and change `vault_getinfo.statehash` |
| R4 | price tags and fee payees (`src/yellowback/tag.cpp`) | 1 or 2 | **unchanged** | same. Widening would make an ignored tag count |
| R5 | YED holders and mint owners (`src/yellowback/script.cpp`, `state.cpp`) | holders 2, owners 1 or 2 | **unchanged** | same |
| R6 | channels (`MatchPQChannel`) | 1 or 2 | **unchanged** | same |
| R7 | Yugen bundle deposits (`DepositScriptOk`) | 1 or 2 | **unchanged** | same |
| R8 | not consensus: standardness, address index, value pools, wallet | 1 or 2 | scheme 3 added | an `OP_3` output made before the update has no index row and was counted as `transparent_ecc`; a node adds what is missing once, at start |

`GetScriptForPQKey` is reachable from consensus through R4 and the residual intent (F-3). It may write scheme 3 only because the payee and
owner checks before it refuse scheme 3.

**Keys.** The seed has 60 bytes: `HKDF-SHA256(wallet seed, salt empty, info = "Ycash PQ key" ‖ 0x03 ‖ index:4 big-endian, L = 60)`,
ruling A-12 with a longer output. Bytes 0 to 39 are the library's secret, 40 to 59 its public seed. The **mode** is part of the key:
`0` regular, at most 2^21 signatures; `1` custody, at most 2^28. One seed gives a different public key in each mode; the default is
regular. Text form for `z_importpqkey` and wallet exports: `3:<mode>:<index>:<120 hex>`, index `-1` for an imported key.
Signing: count the signature and write the count to disk; sign twice and compare; check `is_canonical`; only then release the
signature. A mismatch releases nothing.

**RPC.** `getnewaddress "pqbonsai"`; `"pq"` never means Bonsai. `pqscheme` 3, `pqschemename` `"Bonsai"`. `validateaddress` of an own
key adds `"pqsignatures": {"used", "limit", "mode", "exact"}`. `getblockchaininfo.pqfeatures.bonsai` is present only where the network
has a height. Value pools: part of `transparent_pq`, with its own row in `pq_by_scheme` on such a network. Errors:
`pqbonsai-not-active`, `pqbonsai-signature-limit`, `pqbonsai-signer-fault`.

**Vectors** (master in ycash6 `src/test/data/`, format and generator in `contrib/bonsai-vectors/`): `pq_bonsai_kat.json`, the library's own
36 cases, and `pq_bonsai_vectors.json` (format `ycash-pq-bonsai-vectors-1`): seeds to addresses, accepted and refused spends with their
error text, refused addresses. Signing is deterministic: a signer reproduces the signature bytes.

### 2.1b Shared signatures (beta7)

Contract: `docs/plans/beta7/sections/shared-signatures.md` §2 (frozen by SS-0); this part copies its rules. ycash6, ycash-dd
and kogany. Consensus from PQREADY, no new script flag; relay and wallets from `nPQFeaturesUseHeight` (`H_U`).

- **PQ coin**: scriptPubKey exactly `0x20 <keyHash:32> OP_n 0xc2`, `n` in `pq::IsPlainScheme` (`{1, 2, 3}`), activity not asked.
  An empty scriptSig is length 0; `OP_0` is not empty.
- **Group**: v4 Sapling or Yugen version group, not coinbase, all spent coins known. For each scriptPubKey `S` spent
  by an input with an empty scriptSig, `M(S)` = all inputs spending exactly `S`. Valid if its lowest-index input (LEADER) has a
  non-empty scriptSig and all others (MEMBERs) are empty; else malformed. At least two inputs; one group per address; other
  inputs may be mixed in; values and sequences may differ.
- **Marker**: the LEADER's hash type byte is `SIGHASH_PQ_SHARED = 0x11`, compared as a whole byte. The scriptSig layout is unchanged.
- **Message**: `BLAKE2b-256("YcashPQShare" ‖ LE32(branchId), preimage)`: the ZIP-243 header, version group, hashPrevouts,
  **hashSpentCoins** (`"YcashPQSpentCoin"` over `LE64(value) ‖ CompactSize ‖ scriptPubKey` of every input), hashSequence,
  hashOutputs, the shielded hashes, nLockTime, nExpiryHeight, valueBalance, hashYugen (Yugen group only), `11 00 00 00`,
  `0x23 ‖ S`. 288 bytes, 320 with hashYugen. No SINGLE, NONE or ANYONECANPAY form.
- **Verdict** (with `SCRIPT_VERIFY_PQ`): MEMBER valid when its group is; an empty scriptSig on a PQ coin without a role fails
  `SCRIPT_ERR_PQ_SHARED`; LEADER: push-only, the ordinary `OP_CHECKPQSIG` rules, last byte `0x11`, verified over the shared
  digest, else `SCRIPT_ERR_EVAL_FALSE`. A caller checks every input. Without the flag: `SCRIPT_ERR_BAD_OPCODE`, as before.
- **Old blocks**: an empty scriptSig on a PQ coin was always invalid, so no accepted block holds one; `0x11` selects nothing outside a LEADER.
- **Policy**: MEMBER standard; LEADER as any PQ spend; `GetPQSigOpCount` 20 for the LEADER, 0 per MEMBER; no fee rule or
  limit changes. Before `H_U` the mempool refuses a group (`pq-shared-signature-not-yet`); blocks are never affected.
- **Schemes**: Bonsai (scheme 3) may share (lead architect, 2026-12-26); Bonsai has a height on the fast testnet only (§2.1a).
  Multisig coins (`OP_CHECKPQMULTISIG`) are never in a group. A Yugen bundle deposit does not share.
- **RPC**: `getblockchaininfo.pqfeatures.sharedsignatures` `{height, useheight, nextblock}`, rpcversion 15. Clients share only
  when `nextblock` is true.

Code: ycash6 `src/script/pqshared.h:24`, `src/script/pqshared.cpp:72`, `:95`, `src/script/interpreter.cpp:1725`; kogany
`crates/zakura-script/src/pq_shared.rs:25`, `:62`; crosswalk `docs/mapping.md` §26.

### 2.2 Integration points

The tables cover both lines. **Line numbers marked † come from the CTxDestination survey agent** (§2.4).

| What | dd | 6 | Change |
|---|---|---|---|
| `enum txnouttype` | `script/standard.h:56-69` | `standard.h:49-61` | add `TX_PQPKH` after `TX_VAULT_INTENT` |
| `CTxDestination` variant | `standard.h:85` | `standard.h:77` | `std::variant<CNoDestination, CKeyID, CScriptID, CPQKeyID>`; `CPQKeyID { uint8_t scheme; uint256 hash; }` with `==`/`<` (scheme then hash) |
| `GetTxnOutputType` | `standard.cpp:25-39` | `standard.cpp:~26-40` | `"pqpubkeyhash"` |
| `Solver` | `standard.cpp:87-151`, insert before the vault block `:134` | `:88-152` | the match in §2.1 |
| `ScriptSigArgsExpected` | `standard.cpp:153-174` | `:154-175` | `TX_PQPKH`: `-1` (variable), like `TX_VAULT`; `AreInputsStandard` special-cases it (§2.3) |
| `ExtractDestination` | `standard.cpp:176-204` | `:177-205` | `TX_PQPKH` → `CPQKeyID{vSolutions[0][0], uint256(vSolutions[1])}` |
| `CScriptVisitor` / `GetScriptForDestination` | `standard.cpp:248-280` | `:249-281` | `operator()(const CPQKeyID&)` → `<< ToByteVector(hash) << CScript::EncodeOP_N(scheme) << OP_CHECKPQSIG` |
| `IsKeyDestination` etc. | `standard.cpp:298-308` | `:299-309` | add `IsPQKeyDestination` |
| `DestFromAddressHash` (insightexplorer, `uint160`) | `standard.cpp:311-324` | `:312-…` | no PQ case (the address index keys on uint160): PQ outputs are not address-indexed (record it) |
| sigops `GetSigOpCount` | `script/script.cpp:156-176` | `script.cpp:158-178` | `OP_CHECKPQSIG` → `n += 20` (F-5) |
| IsMine / Sign / keystore / key_io | see §2.4 | | |

### 2.3 Policy: the scriptSig limit (quantum plan §4.5), F-6

| Site | dd | 6 | Today | PQ |
|---|---|---|---|---|
| `IsStandardTx` scriptSig size | `policy/policy.cpp:94` (`> 1650`) | `policy.cpp:125` | every input ≤ 1,650; no prevout access (signature dd `:60`, 6 `:84`) | `> (vaultActive ? MAX_STANDARD_PQ_SCRIPTSIG : 1650)`. `vaultActive` is computed at dd `:106` / 6 `:137`, so hoist it above the vin loop |
| `AreInputsStandard` | `policy.cpp:145-213`; vault skip at `:161` | `:176-…`; skip at `:192` | V/I inputs `continue` | sees the prevout: `TX_PQPKH`, `TX_VAULT`, `TX_VAULT_INTENT` → scriptSig ≤ `MAX_STANDARD_PQ_SCRIPTSIG`, `continue`; **every other type → re-check `scriptSig.size() ≤ 1650`** (the limit IsStandardTx now relaxes) |
| outputs standard only when active | `policy.cpp:120` | `:151` | `TX_VAULT/_INTENT && !vaultActive` → `scriptpubkey` | add `TX_PQPKH` to that test |
| Falcon output policy (recommended, §7 A-6) | same loop | same | — | `TX_PQPKH`/V/I with scheme 2 and `!pqFalconActive` → `scriptpubkey` |
| callers | `main.cpp:1652` (IsStandardTx), `:1756` (AreInputsStandard) | `main.cpp:1907`, `:2002` | | unchanged |

P2SH-wrapped PQPKH (redeem `20 <h> 51 c2`) is valid by consensus once active, but it stays **non-standard**: its
redeem `Solver`s to `TX_PQPKH`, args are `-1` → reject. Record it. Nothing needs it.

### 2.4 IsMine / signing / keystore / key_io / CTxDestination visitors

This section comes from a read-only survey agent, not re-verified line by line. Treat its lines as ±2.

Failure modes:
- **C**: an exhaustive visitor. It stops compiling once `CPQKeyID` is in the variant, which is good: the compiler
  lists the sites.
- **S**: a silent mishandling.
- **T**: an unchecked `std::get<CKeyID>`, which throws.

**Core (both lines; standard.cpp/ismine/sign switches are the same code with shifted lines)**

| Site | dd | 6 | Mode | Change |
|---|---|---|---|---|
| `CScriptID` definition (put `CPQKeyID` beside it) | `script/standard.h:23` | **`script/script.h:655`** (moved) | — | the location differs by line |
| `GetTxnOutputType` | `standard.cpp:25-38` | `:26-39` | S (returns NULL) | add a case |
| `IsMineInner` switch | `script/ismine.cpp:55-104` | `:56-105` | S (`ISMINE_NO`) | `TX_PQPKH` → `HavePQKey(CPQKeyID)` → `ISMINE_SPENDABLE` |
| watch-only dummy sign | `ismine.cpp:111` | `:112` | S | dummy PQ creator (sizes from the registry) |
| `SignStep` | `script/sign.cpp:70-121` | `:71-122` | S (`default: false`) | `TX_PQPKH`: push the sig chunks, `s`, the pk chunks, `p` |
| `CombineSignatures` (static) | `sign.cpp:284-332` | `:287-335` | **S, drops the sigs** | treat like a single-signer type (keep the non-empty side) |
| `ProduceSignature` self-verify flags | `sign.cpp:157` | `:158` | S | `STANDARD` only, so a PQ input fails with `BAD_OPCODE`. Pass `GetVaultScriptFlags(tip+1)` in (signature change) or verify separately (§5.2) |
| signature creator | `TransactionSignatureCreator(ks, tx, nIn, amount, hashType)` `sign.cpp:21` | adds `PrecomputedTransactionData&` (`sign.h:37-53`) | — | the PQ `CreateSig` follows each line's constructor |
| `IsStandard` | `policy/policy.cpp:38-58` | `:62-82` | — | follows Solver |
| bloom filter | `bloom.cpp:139-140` | `:140-141` | S | optional (no SPV for PQ) |

**Visitors over `CTxDestination`**

| Site | dd | 6 | Mode | Change |
|---|---|---|---|---|
| `DestinationEncoder` / `EncodeDestination` | `key_io.cpp:21-44`, `:267` | `:24-47`, `:391` | C | **Recommend: no plain-YEC PQ encoding (D-Q-11 defers `yq1…`).** The operator returns `""`. YED addresses come from `yellowback::EncodeAddress` (§4) |
| `CScriptVisitor` | `standard.cpp:249` | `:250` | C | §2.2 |
| `DescribeAddressVisitor` (validateaddress) | `rpc/misc.cpp:118-160` | `:124-166` | C | `isscript=false`, `pqscheme` |
| `CAffectedKeysVisitor` (key birth) | `wallet/wallet.cpp:6369-6399` | `:7268-7298` | C | no-op for PQ |
| `DecodePaymentAddress` transparent `match{}` | — | `key_io.cpp:516-529` | C | PQ → nullopt |
| `DecodeLegacyPaymentAddress` `match{}` | — | `key_io.cpp:553-566` | C | PQ → nullopt |
| `GetSourceForDestination` | — | `wallet/rpcwallet.cpp:623-633` | C | PQ lambda |
| `CKeyStore::GetUFVKMetadataForAddress` | — | `keystore.cpp:18-26` | C | PQ → nullopt (no UA receiver) |
| `-mineraddress` | `init.cpp:1922-1925`, `miner.cpp:736` | `init.cpp:1537`, `miner.cpp:743-768` (`ExtractMinerAddress` over `PaymentAddress`) | **T on dd** | dd: `get_if` (mining to PQ is not a goal); 6: unchanged unless `PaymentAddress` gains PQ |
| `IsChange` | `wallet.cpp:3326-3346` (address book) | `wallet.cpp:4711-4740` `match{CKeyID, auto→false}` | S on 6 | PQ change is never recognised on 6. The YED wallet does not use PQ change, so leave it and record it |
| insight address index (`uint160`) | `script.cpp:249-273`, `addressindex.h`, `spentindex.h:45`, `main.cpp:2821-3270` | `script.cpp:270-319`, `main.cpp:3143-3891` | S (PQ outputs are not indexed) | **no change** (A-11) |
| signmessage / verifymessage / dumpprivkey | `rpcwallet.cpp:597`, `misc.cpp:442`, `rpcdump.cpp:580` | `:1095`, `:483`, `:561` | S (errors) | none in Q5 |
| ZIP-317 fee | — | `zip317.cpp:24-35` (`P2PKH_STANDARD_INPUT_SIZE=150`); `yellowback/txbuilder.cpp:250` | — | 6 only: a PQ input is about 53 logical actions (7,938/150). Plan §4.5 adds the size term there |
| q6 only: `PaymentAddress` / `RecipientAddress` / `ZTXOPattern` | — | `zcash/Address.hpp:257-262`, `zcash/address/unified.h:55-59`, `wallet.h:1139-1148` | — | **Do not add PQ** (smallest). PQ outputs are built by the YED/vault builders, not by `z_sendmany`/`WalletTxBuilder`. Consequence: on 6, `z_sendmany` cannot pay or spend PQPKH; recorded |

**Keystore / walletdb / derivation (the main difference between the lines)**

| Item | dd | 6 |
|---|---|---|
| `CKeyStore` API | `keystore.h:20-97` | `keystore.h:37-160` (+ UA API `:121-159`) |
| `CBasicKeyStore` maps | `keystore.h:119-133` | `keystore.h:184-206` (+ `mapP2PKHUnified`/`mapP2SHUnified` `:205-206`) |
| add | `PQKeyMap = std::map<CPQKeyID, CPQKey>`; `AddPQKey`, `HavePQKey`, `GetPQKey` (plan §4.6) | same |
| encrypted | `CCryptoKeyStore` `wallet/crypter.h:131-200` (`mapCryptedKeys` `:135`, `EncryptKeys` `:152`) | `crypter.h:132-206` (`:137`, `:154`) → `mapCryptedPQKeys` |
| walletdb `ReadKeyValue` | `walletdb.cpp:495-946` (`key` `:650`, `ckey` `:729`, `hdseed` `:890`, `hdchain` `:923`) | `walletdb.cpp:411-981` (`mnemonicphrase` `:864`, `mnemonichdchain` `:928`, `unifiedfvk` `:755`, …) |
| add records | `pqkey`, `cpqkey`; `IsKeyType` `walletdb.cpp:948-956` | the same; `IsKeyType` `:983-993` |
| HD seed | `HDSeed` (random), `GenerateNewSeed` `wallet.cpp:3425-3446`. **Transparent keys are NOT HD** (`GenerateNewKey` `:267-291`, `MakeNewKey`) | `MnemonicSeed` (BIP39). Transparent keys are **BIP44 HD**: `GenerateNewKey(bool)` `wallet.cpp:342-376` → `transparent::AccountKey::ForAccount` `zcash/address/transparent.cpp:71-99`; legacy account `0x7FFFFFFF` |
| PQ derivation (plan §4.6 `m/44'/347'/account'/0x5100'/index'`) | from `HDSeed.RawSeed()` through the ZIP-32/BIP-32 transparent derivation, which dd does not have for transparent keys. See A-12 | from `MnemonicSeed.RawSeed()` through the same `transparent::AccountKey` machinery, account = the legacy account. See A-12 |
| sighash | C++ `SignatureHash`: ZIP-243, v4 only (R-A3) | ZIP-243, v4 only (R-A3; v5 is invalid under Vault), C++, with `PrecomputedTransactionData` required by the checker and creator |

---

## 3. YED module

### 3.1 MINT payload byte map (`src/yellowback/payload.{h,cpp}`, `params.h:47-53`; dd=6)

Offsets are from the start of the OP_RETURN data push (magic at 0). Header layout: `payload.h:21-25`. MINT body:
`payload.h:27-28`, `MINT_BODY_SIZE` at `payload.cpp:17`, decoded at `payload.cpp:242-250`, encoded at
`payload.cpp:314-322`.

| Offset | Len | v3 (today, version byte 0x03) | v4 (PQ) |
|---|---|---|---|
| 0 | 2 | magic `59 42` | same |
| 2 | 1 | version `03` | **`04`** (F-2) |
| 3 | 1 | type `01` MINT | same |
| 4 | 1 | termClass | same |
| 5 | 4 | cents u32 LE | same |
| 9 | 4 | lockHeight u32 LE | same |
| 13 | 4 | refHeight u32 LE | same |
| 17 | 33 | ownerPubKey (any 33 bytes; MINT-3 judges) | **17: ownerScheme u8; 18..49: ownerHash 32** (the uint256's internal bytes, = the bytes pushed in V) |
| 50 | 1 | feeVout | **same offset** |
| 51 | 1 | attestFeeVout | **same offset** |
| | **52** | total (header 4 + body 48) | **52** |

`feeVout`/`attestFeeVout` do not move, which confirms quantum plan §4.4. The "80-byte" figure in the plan is the cap
(`MAX_PAYLOAD`, `params.h:53`), not the MINT size.

Codec changes:
- `Payload::ownerPubKey` (`payload.h:99`) becomes `CPQKeyID owner` (scheme + hash).
- `ownerKeyBytes` (`:100`) stays as "the 33 payload bytes verbatim" (`scheme ‖ hash`).
- `Payload::Mint(…, const CPubKey& owner, …)` (`payload.h:129`, `payload.cpp:103-113`) takes a `CPQKeyID`.
- The decoder (`payload.cpp:246-249`) sets `owner.scheme = bytes[0]` and `owner.hash = uint256(bytes[1..33])`.
  **Any scheme byte decodes**: the codec fixes the shape and MINT-3 judges, the same pattern as today's comment at
  `:247-248`.
- `PAYLOAD_VERSION` (`params.h:49`) changes to `0x04`. The decoder's version gate (`payload.cpp:376`) then makes v3
  payloads non-Yellowback. The other bodies are unchanged byte for byte.
- `DecodeBodyV3` keeps its name (rule 7) or gains a one-line comment.
- `yed_getinfo.attest.payloadVersion` (`rpc/yellowback.cpp:724`) reports 4.
- Check `yellowback_attest_vectors.json` / BUNDLE messages for a bound version byte before Q4 (see §7 A-2).

### 3.2 Rules that read the owner, and what each compares

dd=6 for `state.cpp`, `script.cpp` and `vault/state.cpp`. The `txbuilder`/RPC line numbers differ on 6 and are
given where known.

| Rule / site | File:line | Today | PQ |
|---|---|---|---|
| **MINT-3 key validity** | `yellowback/state.cpp:338` | `ownerPubKey.IsValid && IsCompressed && IsFullyValid` → `bad-mint-owner-key` | `pq::IsKnownScheme(owner.scheme) && (owner.scheme != 0x02 \|\| P.pqFalconActive)`. Read the consensus param through `ctx` (`EvalContext` has `params`, the yellowback params; the Falcon flag must be reachable there, see A-5) |
| **MINT-3 vault script** | `state.cpp:342-343` | `vout[0].spk == YedVaultScript(P, ownerPubKey, ref)` | `YedVaultScript(P, owner, ref)` with `CPQKeyID`; byte compare unchanged |
| MINT-3 record | `SetVault` `state.cpp:297` | `v.ownerPubKey = p.ownerKeyBytes` | unchanged bytes (33 = scheme‖hash), see §3.4 |
| **RED-1/RED-4 claim (S-2 recognition)** | `state.cpp:550` | `vaultSpk = YedVaultScriptAt(P, vault.OwnerKey(), …)` | `vault.Owner()` (`CPQKeyID`) |
| **RED-5 residual (IT-3)** | `state.cpp:625-634` | `owner.IsValid()`; `ownerHash = SHA256(P2PKHOf(owner.GetID()))` | `ownerHash = SHA256(GetScriptForDestination(vault.Owner()))`, i.e. SHA256 of the **35-byte PQPKH** (F-3); the `IsValid` test becomes `IsKnownScheme` |
| **I-2 cancel relock** | `state.cpp:759` | `YedVaultScriptAt(P, vault->OwnerKey(), …)` | `vault->Owner()` |
| IT-1 heights | `script.cpp:94-108` | `YedVaultScriptAt(p, CPubKey owner, oh, ah)` | `const CPQKeyID& owner`; body sets `v.owner` (`:90`) |
| primitive S-2 | `vault/state.cpp:499` | `ownerKey` equality | `owner` equality |
| MINT-8 / RED-3 / AFEE-1 fee payees | `state.cpp:283, 387, 438, 578, 691` (`P2PKHKey`) | P2PKH of a pool payee / bond key | **unchanged** (§3.5) |
| IT-2, IT-4..IT-6, IT-9 | `state.cpp:567-612` | no owner read | unchanged |

`YedVaultScriptAt` / `YedVaultParams*` signatures (`script.h:104-111`): `const CPubKey& owner` → `const CPQKeyID& owner`.
Python follows: `yed_vault_script` / `yed_intent_script(params, owner_pubkey, …)` in
`qa/rpc-tests/test_framework/` (used e.g. `test_yellowback_model.py:172, 227`), and `vault.py` /
`gen_vault_vectors.py:100-163` (`owner_key=`) on both lines.

### 3.3 The residual intent (F-3)

The question was: is the owner's residual a holder script, or the owner key hash? **It is both, read the smallest
way: `holderScript(owner) := GetScriptForDestination(CPQKeyID owner)` = `20 <ownerHash> OP_scheme OP_CHECKPQSIG`**,
the 35-byte `TX_PQPKH` of the owner's own key. `recipientHash = SHA256(those 35 bytes)`.
- The vault record holds nothing else. The record has `scheme ‖ hash` only, with no EC key and no second address,
  so the payee is derived from the record exactly as `P2PKHOf(owner.GetID())` is today.
- The I-1 release pays exactly that script. The owner spends the residual with the same SLH-DSA key, an 8 KB spend,
  once.
- The holder policy (D-Q-2, PQ-only after Falcon) concerns **token** outputs. The residual carries YEC, not YED,
  so it is not a holder output. The question of a Falcon-holder destination does not arise.
- Wallet sites: `txbuilder.cpp` dd `:113` (`ownerIntent`) and `:183` (`RESIDUAL` output) use
  `GetScriptForDestination(s.ownerPubKey.GetID())`; 6 `:114`, `:184`. These become
  `GetScriptForDestination(s.owner)`.
- In-term model: `yed_intent_script(..., ym.p2pkh_script(OWNER_KEYHASH))` (`test_yellowback_model.py:227`) becomes
  `pqpkh_script(owner)`.

### 3.4 Vault record (index DB)

`VaultRecord::ownerPubKey` (`yellowback/view.h:216`, serialized first at `:245`) is a `std::vector` holding "the
33 payload bytes verbatim". **The serialization is unchanged**: it holds `scheme ‖ hash`, 33 bytes.
- Rename the accessor `OwnerKey()` (`:240`) to `Owner()` → `CPQKeyID`, invalid (scheme 0) when the size is not 33.
- Keeping the field name `ownerPubKey` is the smallest diff. It is misleading, so add a one-line comment instead of
  renaming. Renaming touches the DB code and the RPC (rule 7 spirit).
- No index-format version bump is needed, because no v3 record exists on a PQ chain: the index starts at
  activation.

### 3.5 Holder recognition (`P2PKHKey`) — F-7

`P2PKHKey` (`state.cpp:77-83`) is used **only for fee payees**: the pool payee (MINT-8 `:387`, RED-3 `:578`, logs
`:438`, `:691`) and the attestor-fee payee (`AttestFeeOk` `:283`, compared with `BondKey()`, an attestor key).
**No rule today checks a token output's shape.** `TokenRecord.scriptPubKey` stores any script (`:446`,
`:654-660`). Smallest reading of plan §4.4 "HolderKey":
- **Fee payees stay `P2PKHKey`.** They are pool and attestor keys, unchanged under D-Q-5, and the eligible set is
  `CKeyID` from coinbase tags.
- **Tokens:** while `pqFalconActive` is false there is no shape rule, as today. That satisfies "accepts P2PKH or
  TX_PQPKH".
- Once `pqFalconActive`, a **new** rule applies, proposed as `TOK-PQ`: every assigned token output of a MINT
  (vout[1]), a TRANSFER and a REDEEM (`p.assignments`) must be `TX_PQPKH` with scheme 0x02, else
  `bad-yed-holder`. This is new consensus surface: flag it for the review gate.
- `HolderKey(script) → CTxDestination` is then needed only by the wallet/index (`yed_listtokens`, balances), not by
  rules.

### 3.6 MINT construction (wallet)

`yed_mint` has **no `ownerkey` argument today**. Its signature is
`yed_mint cents lockBlocks ( "from" "bundleHex" wait maxCollateralZat )` (`rpc/yellowbackwallet.cpp:778` dd). The
owner is a fresh keypool key (`txbuilder.cpp:1270` dd, `ctx.FreshKey("yellowback-vault")`), and **the same key**
receives the token (vout[1] = P2PKH(owner), `txbuilder.cpp:51`). PQ:
- owner = a fresh SLH-DSA wallet key (`CPQKeyID`).
- vout[1] (token) = a fresh holder key, P2PKH while Falcon is inactive and Falcon PQPKH once active. Today's
  owner-is-holder coupling cannot hold: an SLH-DSA PQPKH token would cost an 8 KB scriptSig per transfer.
- `ctx.Payee(R, owner bytes)` (`:1278`) seeds payee selection with the 33 owner bytes. It passes the 33
  `scheme ‖ hash` bytes; this is a wallet-only choice, not consensus.
- Owner signing (`SignVaultSpend`, dd `txbuilder.cpp:197-203`, 6 `:216-222`) uses
  `keystore.GetKey(ownerPubKey.GetID())` + `CKey::Sign` + `<< sig << OP_2`. It becomes `GetPQKey(owner)` +
  `pq::Sign` + the chunked pushes + `OP_2`. The same applies to `vault_ownerspend` (`rpc/vault.cpp` dd
  `:1590-1617`, 6 `:1609-1635`, `OP_2`/`OP_3`).
- `VAULT_RPC_FEE = 10000` (`rpc/vault.cpp:51` dd) covers an 8 KB spend at the 100 zat/KB floor (≈ 800). Leave it.

---

## 4. Address encoding (F-4)

Today: `yellowback::Params::addressVersion` (`yellowback/params.h:119`). Mainnet is `{0x1F,0xE4}` (`params.cpp:138`),
testnet `{0x20,0x07}` (`:154`), regtest `{0x20,0x02}` (`:187`). The codec is `yellowback/address.{h,cpp}`
(dd=6): `EncodeAddress(CKeyID)` `:11-16`, and `DecodeAddress` `:18-27`, which requires exactly `ver.size() + 20`
bytes. These addresses are 35 characters.

Search (`wt/scratch/q-spec/pq_addr_prefix.py`): all 2-byte versions `v` for which the whole interval
`[v·2^296, (v+1)·2^296)` (33-byte payload + 4-byte checksum, so every payload and every checksum) encodes with the
target prefix and one length. The self-check re-derives today's 20-byte versions: `0x1FE4`, `0x2007` and `0x2002`
are each the lowest of their two hits.

| Net | Hits (all length 53) | **Chosen** (the lowest, same rule as `0x1FE4`) |
|---|---|---|
| main `ye` | 0x56BF..0x56C4 | **`{0x56, 0xBF}`** |
| test `yt` | 0x571E..0x5723 | **`{0x57, 0x1E}`** |
| regtest `yr` | 0x5710..0x5715 | **`{0x57, 0x10}`** |

Proof by sampling: 20,006 payloads per network all start with the target and are 53 characters long. The samples
are the all-zero and all-0xFF payloads, scheme 1 and 2 with zero and 0xFF hashes, 10,000 random `scheme∈{1,2} ‖
hash`, and 10,000 fully random 33-byte payloads.
- Mainnet: min `ye3SZot1kepFFNT7S9eGf61sufuSARvXG4VZQ4WqPqJKrosTayohv`, max
  `yeC2CP3NepyAPLy8ChifYtByPvLdpGLnzDwBXcyBVKn5a6CXWeucQ`.
- Testnet: min `yt6XU8DF…Apcp6`, max `ytF76hNc…fnPb`.
- Regtest: min `yr2Qe7xC…cND`, max `yrAzGh7Z…gKKG`.

**Length is 53, not "~52".** The plan's estimate is one short.

Integration:
- `Params` gains `pqAddressVersion`, set beside `addressVersion` at `params.cpp:138/154/187`.
- `EncodeAddress(const CPQKeyID&, const Params&)` returns `Base58Check(pqVer ‖ scheme ‖ hash)`.
- `DecodeAddress(str, params, CTxDestination&)` accepts **either** length (22 → `CKeyID`, 35 → `CPQKeyID`) by
  version. A decoded scheme outside {1, 2} is invalid.
- Both forms start `ye`, so the length disambiguates. The 20-byte decoder already refuses 35-byte data
  (`address.cpp:23`).
- Callers to widen: `rpc/yellowback.cpp` dd `:236, :1189, :1229, :1281`; `rpc/yellowbackwallet.cpp` dd
  `:150-160, :206, :688, :700` (6 offsets: see §6).

### 4.1 Scheme-visible prefixes (D-9, 2026-11-10) — supersedes the 2-byte versions above

**Decision D-9** (the Yellowback lead architect, 2026-11-10; beta2 address plan W6): a post-quantum address shows its
signature scheme in its prefix. Clean cut: the 2-byte version ‖ scheme byte form above (`4DD9`/`4F61`/`4C51` plain,
`56AB`/`571E`/`5710` YED) is neither produced nor accepted (only the node wallet reads it, to load an address-book
record or check a key-dump line written before D-9). The ECC YED address (35 characters, `addressVersion`) and every
script are unchanged: this is a text encoding, not a consensus change; `CPQKeyID(scheme, keyHash)`, `TX_PQPKH`, the
V/I owner slot and the address index key (Hash160(scheme ‖ keyHash)) do not move.

**Method.** The address keeps its 39 bytes and 53 characters: Base58Check(**3-byte version** ‖ 32-byte keyHash),
one version per (network, coin, scheme); the first three bytes, formerly 2-byte version ‖ scheme, are read as one
version, and the decoder maps the version to the scheme (an unknown version, a wrong length or the old form is
refused). With the scheme as a separate byte the third character comes from a fixed set shared by both schemes
(`4 D M W e o x` on mainnet, the versions `4DD9`…`4DDF` with a scheme byte 1 or 2), so a chosen letter needs the
scheme inside the version. A fixed fourth character is
not reachable at this length.

**Proof** (`scripts/pq_addr_prefix.py prove`, standard library only, exit 0): a version v covers the integer
interval [v·2^288, (v+1)·2^288) — every key hash and every checksum — and renders the prefix p at 53 characters
iff that interval lies inside [val(p)·58^50, (val(p)+1)·58^50). The tool solves this in closed form, lists every
hit and takes the lowest (the rule `0x1FE4`, `0x1FDD`, `0x4DD9`… followed); it re-derives the versions in use
before D-9 as a self-check (each is the lowest of its hits); it samples the all-zero and all-0xFF hashes and
10,000 random hashes per version (seeded, reproducible; none off-prefix or off-length); and it proves
non-collision: Base58 is a bijection on byte strings, so two families can share a string only at the same byte
length with overlapping intervals, and no new interval overlaps any other on any network — P2PKH/P2SH and their
legacy versions, WIF, BIP32, Sprout address/viewing/spending key, the 35-character YED form, or the old 2-byte PQ
versions with any third byte (no new version begins with an old 2-byte version). The two schemes have disjoint
versions on every (network, coin), so a scheme-1 address never decodes as scheme 2. Sapling is bech32. A testnet
Sprout payment address (version `16 52`, 95 characters: `ytYo…` to `yu8H…`) can also begin `ytf` or `yts`; the
lengths differ (95 against 53), so a decoder that checks the length, as every Base58Check decoder here does, is never
ambiguous.

| Network | Coin | Scheme | Prefix | **Version** | Hits (lowest taken) | First / last address |
|---|---|---|---|---|---|---|
| main | YEC | 2 FN-DSA-512 | `sqf` | **`4D DD 04`** | 29 | `sqf2UdbX…` / `sqf4RNmm…` |
| main | YEC | 1 SLH-DSA-SHA2-128s | `sqs` | **`4D DE 6A`** | 29 | `sqs2P8kY…` / `sqs4Ksvn…` |
| test | YEC | 2 | `tqf` | **`4F 65 19`** | 29 | `tqf2UPZe…` / `tqf4R8jt…` |
| test | YEC | 1 | `tqs` | **`4F 66 7F`** | 29 | `tqs2Ntif…` / `tqs4Kdtu…` |
| regtest | YEC | 2 | `rqf` | **`4C 54 EF`** | 29 | `rqf2UsdQ…` / `rqf4Rcoe…` |
| regtest | YEC | 1 | `rqs` | **`4C 56 55`** | 29 | `rqs2PNnR…` / `rqs4L7xe…` |
| main | YED | 2 | `ybf` | **`56 AE DE`** | 29 | `ybf2PMJN…` / `ybf4L6Ub…` |
| main | YED | 1 | `ybs` | **`56 B0 44`** | 29 | `ybs2HrTN…` / `ybs4Ebdc…` |
| test | YED | 2 | `ytf` | **`57 21 C9`** | 29 | `ytf15U9w…` / `ytf32DLA…` |
| test | YED | 1 | `yts` | **`57 23 30`** | 28 | `yts2viVB…` / `yts4sTfQ…` |
| regtest | YED | 2 | `yrf` | **`57 14 44`** | 29 | `yrf1M2bQ…` / `yrf3Hmme…` |
| regtest | YED | 1 | `yrs` | **`57 15 AA`** | 29 | `yrs1FXkR…` / `yrs3CGve…` |

All twelve are the lead architect's 2026-11-10 candidates, each proved and each the lowest of its hits. A later
scheme takes its own letter the same way (`m` for ML-DSA is free; base58 has no `l`). On mainnet the 35-character
ECC YED address is `yb…` (`1FDD`, D-Q-21), so mainnet YED has `yb…` (35, ECC) and `ybf…`/`ybs…` (53, post-quantum),
told apart by length as before.

**RPC (`rpcversion` 9).** `yed_getinfo.params.pqAddressVersion` and `.params.pq.plainAddressVersion` change from a
hex string to an object of hex keyed by scheme number (`{"1": "5715aa", "2": "571444"}` on regtest); `addressVersion`
(ECC) stays a hex string. The shape change bumps `YELLOWBACK_RPC_VERSION` to 9 (the Yellowback lead architect,
2026-11-11); the machine-readable delta is [`yellowback-pq-prefix-rpc-delta.md`](yellowback-pq-prefix-rpc-delta.md)
§4.12, generated by `make spec-prefix`.

**Shared vectors.** `scripts/pq_addr_prefix.py vectors` writes `src/test/data/pq_address_vectors.json`
(format `ycash-pq-address-vectors-1`): 72 valid (network, coin, scheme, version, keyhash, address) rows — six hashes per
combination: zero, 0xFF, 00..1F, 20..01 and two SHA-256 values — and 60 invalid strings (the old form, a 31- and a
33-byte hash, a bad checksum, and the next version up, which renders the same prefix but is not registered). The
file lives in ycash-dd (and, byte-identical, in every other component that encodes addresses); each consumer checks
every row against its own codec. Its consumers: ycash-dd `src/test/pq_address_tests.cpp` and
`qa/rpc-tests/test_framework/pq_address.py`, then ycash6, kogany, yewd/YEW, lightwalletd-dd, x402-ycash, chain-viz,
hawkeye and yecwallet-dd as they port D-9.

lightwalletd guard (`lightwalletd-dd`, read on `upgrade/vault` @ `f0746e4`):
- `frontend/yellowback.go:37` sets `maxAddressLen = 64`, enforced at `:430-431` (`GetAddressTokens`). A 53-character
  address passes.
- **However:** `frontend/yellowback_vault.go:21` `pubkeyPattern = ^0[23][0-9a-fA-F]{64}$` guards
  `ListVaultOutputs.owner` (`:90-94`), and a PQ owner filter fails it. In Q7 it becomes `^0[12][0-9a-fA-F]{64}$`
  (scheme ‖ hash, 66 hex digits: the same length).
- The t-address regex at `frontend/service.go:67` is untouched.
- `common/yellowback.go:40` `KnownRPCVersion = 6` is an exact match (`:184-185`) → 7.

### 4.1a Bonsai prefixes (scheme 3, beta7)

Letter `b`, by the method of §4.1: a 3-byte version, 53 characters, the lowest version that fixes the prefix. The decoder maps the
version to scheme 3.

| Network | Coin | Prefix | **Version** | Hits (lowest taken) | First / last address |
|---|---|---|---|---|---|
| main | YEC | `sqb` | **`4D DC 8C`** | 29 | `sqb1DJRi…` / `sqb3A3bw…` |
| test | YEC | `tqb` | **`4F 64 A1`** | 29 | `tqb1D4Pq…` / `tqb39oa4…` |
| regtest | YEC | `rqb` | **`4C 54 77`** | 29 | `rqb1DYTb…` / `rqb3AHdp…` |
| main | YED, reserved | `ybb` | `56 AE 66` | 29 | `ybb1828Y…` / `ybb34mJm…` |
| test | YED, reserved | `ytb` | `57 21 52` | 29 | `ytb1ktAL…` / `ytb3hdLa…` |
| regtest | YED, reserved | `yrb` | `57 13 CD` | 29 | `yrb22Sbp…` / `yrb3yBn3…` |

A Bonsai key cannot hold YED (§2.1a), so the three YED forms are reserved: no program produces them and every decoder refuses them.
The mainnet version is fixed here so that nothing else takes it; no mainnet wallet makes such an address while mainnet has no Bonsai
height. **On a network without a Bonsai height ycash6, kogany and the wallets neither decode nor encode any of the six**: "invalid
address", as on ycash-dd. With a height set the three YEC forms decode at every block height; whether one may be paid is another
question (§2.1a).

`scripts/pq_addr_prefix.py prove` proves these versions together with the twelve of §4.1 and the three multisig versions
(`sqk` `4D DD 99`, `tqk` `4F 65 AE`, `rqk` `4C 55 84`): each proved, each the lowest of its hits, all 21 pairwise disjoint and disjoint
from every other family. The shared vector file of §4.1 does not change; Bonsai addresses are in `pq_bonsai_vectors.json`, which marks
the rows that need a Bonsai height and lists the same addresses as refused on mainnet, the slow testnet and a regtest without the option.

---

## 5. Sigops and script-flag plumbing

### 5.1 Counting sites

`CScript::GetSigOpCount(bool)` (dd `script/script.cpp:156-176`, 6 `:158-178`) is the one place to add
`OP_CHECKPQSIG → n += PQ_SIGOP_COST`. Every site below inherits it.

| Site | dd | 6 |
|---|---|---|
| `GetLegacySigOpCount` (scriptSig + **scriptPubKey of outputs**) | `main.cpp:871-883` | `main.cpp:927-939` |
| `GetP2SHSigOpCount` (P2SH inputs only) | `main.cpp:885-897` | `main.cpp:941-953` |
| mempool `MAX_STANDARD_TX_SIGOPS` (= 4,000, `policy.h:27` / 6 `:39`) | `main.cpp:1764-1769` | `main.cpp:2013-2021`; entry carries `nSigOps` `:2048` |
| ConnectBlock `MAX_BLOCK_SIGOPS` | `main.cpp:3170-3173`, `:3234-3237` | `main.cpp:3701-3702`, `:3796-3801` |
| CheckBlock (context-free, **every historical block**) | `main.cpp:4575-4582` | `main.cpp:5955-5960` |
| miner | `miner.cpp:531-532`, `:565-566`, `:700` | `miner.cpp:485`, `:530-542`, `:617-620` (from `CTxMemPoolEntry::GetSigOpCount`, `txmempool.h:103`) |
| 6 only: `zcash_script` FFI copy | — | `script/zcash_script.cpp:23-36`, `:252`, `:273` (calls `CScript::GetSigOpCount`, so inherits it) |
| `MAX_BLOCK_SIGOPS = 20000` | `consensus/consensus.h:26` | `consensus.h:31` |
| `getblocktemplate` `sigoplimit` | `rpc/mining.cpp:787` | `:842` |

**F-5, the consequences of "count wherever OP_CHECKSIG counts":**
1. **Cost moves to creation.** Legacy counting charges a bare script's sigops when the *output is created*. Spends
   of bare outputs cost nothing, because `GetP2SHSigOpCount` covers P2SH only. Effects:
   - creating a `TX_PQPKH` output costs 20;
   - creating a V or I costs 40 (two `OP_CHECKPQSIG`), up from 2;
   - a block can create at most 1,000 PQ outputs;
   - PQ *verification* per block is bounded only by size (2 MB / 1,577 B ≈ 1,268 Falcon spends, or / 7,938 B ≈
     252 SLH spends).

   The plan's aim "toward MAX_BLOCK_SIGOPS" therefore throttles creation, not verification. Say so in plan §6.
2. **Historical repricing.** CheckBlock counts legacy sigops for every block on reindex. Any pre-activation script
   that contains a raw `0xc2` *opcode* gains 20 per occurrence. Push data is not counted; garbage output scripts or
   coinbase scriptSigs are. The upgrade plan §15.2 declined to count `OP_CHECKSETSIG` for exactly this reason.
   Smallest safe reading: count 20 as written, **and** make Q6 run a mainnet history scan (Ycash, which includes
   the Zcash history before the fork) proving that no block crosses 20,000 with the new count. If any block does,
   count 0, as `OP_CHECKSETSIG` does. This needs owner and reviewer sign-off at Q2.

### 5.2 Where the vault flags are assembled (the `SCRIPT_VERIFY_PQ_FALCON` choke point)

There is one function on each line: `GetVaultScriptFlags(nHeight, params)`, dd `main.cpp:781-786` and 6
`main.cpp:837-842`. It returns `SCRIPT_VERIFY_CHECKSEQUENCEVERIFY | SCRIPT_VERIFY_VAULT` when `UPGRADE_VAULT` is
active, else 0. **Add `| (params.pqFalconActive ? SCRIPT_VERIFY_PQ_FALCON : 0)` inside the active branch.** Every
caller then inherits it:

| Caller | dd | 6 |
|---|---|---|
| mempool accept (tip+1), standard + mandatory | `main.cpp:1856`, used `:1862`, `:1878` | `main.cpp:2122`, `:2128`, `:2144` |
| ConnectBlock flags | `main.cpp:3102` | `main.cpp:3575` |
| snapshot required when VAULT set | `main.cpp:2483`, `:2602` | `:2792`, `:2929` |
| miner re-check | `miner.cpp:575` | — (6's miner trusts the mempool) |
| `signrawtransaction` verify | `rpc/rawtransaction.cpp:1075-1079` | `:1241-1245` |
| vault node mempool re-check | `vault/node.cpp:170` | same |
| yellowback policy | `yellowback/policy.cpp:123-124` | same |
| unit tests asserting the flag value | `test/vault_script_tests.cpp:147, 168-169, 529` | `:154, 175-176, 540` |

The tests compare against `VAULT_FLAGS`. Regtest without `-pqfalcon` keeps the value; with it the test adds a case.

Not covered by `GetVaultScriptFlags`, so they never see PQ flags: `script/sign.cpp` `ProduceSignature` verifies with
`STANDARD_SCRIPT_VERIFY_FLAGS` only (dd `sign.cpp:157`, 6 `:158`), and so does `bitcoin-tx.cpp` (dd `:498`, 6
`:488`). The wallet's PQ signer must self-verify with `STANDARD | GetVaultScriptFlags(tip+1)`, or a PQ input fails
its own check with `BAD_OPCODE`. Today's vault signing is done by hand (`txbuilder.cpp`, `rpc/vault.cpp`) and
bypasses `ProduceSignature`, so it is not affected. A `TX_PQPKH` input signed through `SignSignature` **is**
affected (§2.4).

### 5.3 Checker hook (for Q2)

`BaseSignatureChecker` (dd `interpreter.h:128-180`; 6 has the same set-signature trio) gains:
```cpp
virtual bool CheckPQSig(uint8_t scheme, const std::vector<unsigned char>& sigWithHashtype,
                        const std::vector<unsigned char>& pk, const CScript& scriptCode,
                        uint32_t consensusBranchId) const { return false; }
```
`TransactionSignatureChecker` implements it: `SignatureHash(scriptCode, *txTo, nIn, sig.back(), amount, branchId,
txdata)` → `pq::Verify`. On 6 the constructor requires `PrecomputedTransactionData` (`bitcoin-tx.cpp:488`, 6
`interpreter.h` checker ctor). The result is cached in the signature cache (q/pqcache, 2026-10-11: key binds scheme, sighash, pk and sig under an independent nonce; successes only): `CachingTransactionSignatureChecker`
overrides only `VerifySignature(…CPubKey…)` (dd `sigcache.h:27`).

---

## 6. RPC contract delta, `rpcversion` 7

From a read-only survey agent plus spot checks. Lines are dd; 6 is the same unless given.

### 6.1 Where the version lives

| Item | Location |
|---|---|
| constant | `YELLOWBACK_RPC_VERSION = 6`, `rpc/yellowback.cpp:60` (both lines) → **7** |
| emitted | `yed_getinfo` `rpc/yellowback.cpp:613`; `params` object built at `:672-756` (`inTermClaims` `:714`, `attest.payloadVersion` `:724`) |
| `vault_getinfo` | `rpc/vault.cpp:320` (6 `:334`): no rpcversion; the vault contract is versioned by `branchid` only |
| doc | `doc/yellowback-rpc.md:1` title "rpcversion 6", rule at `:18`; `doc/yellowback-rpc-contract.json:435`, `:832` |
| tests asserting 6 | `qa/rpc-tests/yellowback_rpc_contract.py:189,192`, `yellowback_attest.py:348`, `yellowback_upgrade.py:171`, `yellowback_attest_agent.py:291`, `yellowback_index.py` (dd `:97`, 6 `:106`), 6 `yellowback_demo_v6.py:427`; 6 `qa/yellowback-release-smoke.sh:67` still says **5** (stale, pre-existing) |
| lightwalletd | `common/yellowback.go:40` `KnownRPCVersion = 6`, exact match |

### 6.2 Argument and field delta

Naming rule: the primitive's RPCs use lower-case keys (`ownerkey`) and YED's use camelCase (`ownerPubKey`). Keep
each family's style.

A new JSON type `pqkeyid` is 66 hex digits, `scheme ‖ hash`, scheme ∈ {01, 02}. It is the same length as today's
`key` type, so it is **renamed, never reused**: a 66-hex value beginning `02` would otherwise be read silently as
a Falcon key id.

| RPC | Today | rpcversion 7 |
|---|---|---|
| `vault_lock {…}` (`vault.cpp:1167`, 6 `:1185`; parse `:1192`/`:1210` via `WalletKeyParam`/`ParseKey` `:102`) | param key `"ownerkey"?: key` (default: a new wallet key); result `"ownerkey"` `:1207` | param **`"owner"?: pqkeyid`**, which must be a wallet PQ key (default: a new SLH-DSA wallet key). The old key `"ownerkey"` is **refused** with `ownerkey-removed: use owner (pqkeyid)`. Result **`"owner"`** (pqkeyid) |
| `vault_list {filter}` (`vault.cpp:416`; filter `:435`) | filter `"owner"?: key` | filter `"owner"?: pqkeyid` (same name, new type) |
| `VaultParamsJSON` / `IntentParamsJSON` (`vault.cpp:162-184`, 6 `:176-198`), used by `vault_list`, `vault_decodescript` | `"ownerkey"` | **`"owner"`** (pqkeyid) + **`"ownerscheme"`** (int) |
| `vault_ownerspend "outpoint" "address"` (`vault.cpp:1562`) | signs with the EC owner (`:1591-1617`) | arguments unchanged; signs with the wallet's PQ key (scheme-dispatched) |
| `yed_mint` (`yellowbackwallet.cpp:774`) | no owner argument (A-3) | **unchanged arguments**; the owner is a fresh SLH-DSA key. Result adds **`ownerAddress`** (the PQ `ye…`) |
| `yed_getnewaddress` (`:678`) | P2PKH `ye…` (35 characters) | the holder address per D-Q-2: P2PKH `ye…` while `!falconActive`, Falcon `ye…` (53) once active. **Optional arg 1 `"type"`** `"p2pkh"`, `"pq"` or `"pqowner"`. The plan says "returns a PQ address"; smallest reading = follow the holder policy, A-13 |
| `yed_getvault` / `yed_listvaults` (`VaultToJSON`, `yellowback.cpp:225-257`) | `ownerPubKey` `:233`, `ownerKeyId` `:235`, `ownerAddress` `:236` | **`ownerScheme`** (int), **`ownerHash`** (hex 64), `ownerAddress` (PQ `ye…`). `ownerPubKey` / `ownerKeyId` are **removed** (no public key exists on chain) |
| `yed_listpositions` (`VaultRow`, `yellowbackwallet.cpp:197-227`) | `ownerPubKey` `:203`, `ownerKeyId` `:205`, `ownerAddress` `:206` | as `yed_getvault`: + `ownerScheme`, `ownerHash`; − `ownerPubKey`, `ownerKeyId` |
| `yed_listclaimable` | `ownerAddress` `yellowback.cpp:1281` | same name, PQ address |
| `yed_decodepayload` (MINT, `PayloadToJSON` `yellowback.cpp:478`) | `ownerPubKey` | **`ownerScheme`**, **`ownerHash`**; `version` 4 |
| `yed_listtokens <addresses>` (`yellowback.cpp:1189-1192`) | `CKeyID` only | accepts both `ye…` forms |
| `yed_getinfo.params` | — | add `"pq": {"schemes": [1] or [1,2], "falconActive": bool}`; `attest.payloadVersion` 4 |
| `yed_redeem` / `yed_claim` / `yed_estimateredeem` | — | fields unchanged; `earlyRedeemFeeZat` etc. as rpcversion 6. The fees grow by size (Q5) |

Removed fields (`ownerPubKey`, `ownerKeyId`, `ownerkey`) make this a breaking bump, which is the reason for 7.

### 6.3 The contract generator and gates

Workspace `scripts/extract_spec.py`:
- `UPGRADE_RPCVERSION = 5` `:157`, `INTERM_RPCVERSION = 6` `:160`, `SECTION_INTERM = "4.1"` `:159`.
- `doc_line()` `:550-560` reads 6+ as `interm`. `contract_text_interm` dies when the doc version ≠ the plan's
  (`:775-776`), **so a doc at 7 fails every mode today.**
- Makefile targets: `spec*` (`:38-53`).

Needed (mirrors in-term T-phase), coordinator-owned except the node files:
1. Quantum plan: a new `§4.10 RPC contract delta (\`rpcversion\` 7)` with `#### \`yed_*\`` JSON blocks, in the
   format of `yellowback-in-term-claims-plan.md:151-226`. "Removed fields" must be expressible: the in-term
   generator only merges, so `contract_text_quantum` needs a removal list. Recommendation: a fenced
   `removed` list in the section.
2. `extract_spec.py`: `PLAN_QUANTUM`, `SECTION_QUANTUM`, `QUANTUM_RPCVERSION = 7`, a `quantum` line in `doc_line`
   (≥7), and `contract_text_quantum` (in-term contract + quantum delta), `--write-quantum` / `--check-quantum`;
   Makefile `spec-quantum` / `spec-check-quantum`.
3. Node: `rpc/yellowback.cpp:60`, `doc/yellowback-rpc.md`, the regenerated `doc/yellowback-rpc-contract.json` +
   `doc/yellowback-spec.md` on both lines; `doc/vault-rpc.md` (`key` `:53`, `VaultFields.ownerkey` `:74`,
   `IntentFields.ownerkey` `:75`, `vault_list` `:116-122`, `vault_lock` `:208-213`) via
   `qa/vault-rpc-contract.py` (write, `--check`). This has no version, so the field rename is its own delta.
4. CI on these files, all **local only** (D-Q-17), so they are edited but not run on GitHub:
   - a quantum marker (as `"inTermClaims"` is grepped): recommend grepping `"falconActive"` in
     `src/rpc/yellowback.cpp`;
   - dd `qa/yellowback-audit.sh:334-335` (`want=`), `:383-384`;
   - 6 `.github/workflows/yellowback-tests.yml:511`, `:676`, `:784`, `:798`.
5. Clients (Q7): `yecwallet-dd/docs/yellowback-rpc-contract.json`;
   `lightwalletd-dd/testdata/yellowback/contract.json`; lightwalletd `KnownRPCVersion` 7.

lightwalletd proto fields that change (`walletrpc/yellowback.proto`):
- `YedPayload.ownerPubKey = 5` (`:128`)
- `YedVault.ownerAddress/ownerKeyId/ownerPubKey = 14/15/16` (`:140-141`)
- `VaultOutputFilter.owner = 3` (`:217`)
- `VaultOutput.ownerkey = 14` (`:239`)
- a `pq` field beside `inTermClaims = 22` (`:66`)

Recommended: **reserve** the removed field numbers and add `ownerScheme`/`ownerHash` as new numbers.

### 6.4 Owner-key storage (no format change)

- YED `VaultRecord.ownerPubKey` (`view.h:216`, key `'V'`+outpoint `view.cpp:115`, statehash `view.cpp:455`,
  `SCHEMA_VERSION = 8` `view.h:83`) holds 33 bytes, `scheme ‖ hash` (§3.4).
- Primitive `TemplateOutRecord` (`vault/state.h:135-150`) stores the whole scriptPubKey and re-parses it.
- Neither changes format. **No `SCHEMA_VERSION` bump is needed**, but the statehash vectors change, because the
  bytes do.

---

## 7. Findings and ambiguities (recommended smallest reading)

| # | Plan text | Problem | Recommendation |
|---|---|---|---|
| **F-1** | §4.3 "`TX_PQPKH` (bare, 36 bytes)", `<schemeId:1>` | A 36-byte script means pushing the scheme as `01 01`. `SCRIPT_VERIFY_MINIMALDATA` is a standard flag and requires a 1-byte value 1..16 to be `OP_n` (`interpreter.cpp:239-241`), so a `01 01` output is **unspendable under standard policy** (`SCRIPT_ERR_MINIMALDATA`). | Push the scheme as **`OP_1`/`OP_2`**. `TX_PQPKH` = **35 bytes**; the V/I owner slot = 35 bytes (V/I lengths unchanged). The interpreter reads a 1-byte element `{0x01}` either way. The parser/Solver accept only the `OP_n` form. Fix plan §1 item 2 ("stays 36 bytes"; P2PKH is 25) and §4.3 |
| **F-2** | §4.4 "MINT payload (v4 codec)" | It is unclear whether the version byte changes, and for which types. Keeping `03` with a re-meant MINT body makes the same bytes mean two things across `upgrade/vault` and the quantum line (clients: YEW, lightwalletd, chain-viz). | `PAYLOAD_VERSION = 0x04` for **every** type. Bodies are unchanged except MINT offset 17..49. v3 decodes as non-Yellowback (the existing V23 rule). Golden vectors regenerate (the version byte) |
| **F-3** | §4.4 "residual intent commits `SHA256(holderScript(owner))`" | `holderScript` is undefined; the owner has no holder key in the record | `holderScript(owner) = PQPKH(owner.scheme, owner.hash)` (35 B), §3.3 |
| **F-4** | §4.4 "~52 characters" | Exact length is **53** | versions `0x56BF` / `0x571E` / `0x5710`; 53 < 64 |
| **F-5** | §4.1/§4.2 step 6 "20 sigops wherever OP_CHECKSIG counts" | (a) Legacy counting charges creation, not spend, so verification is not bounded by it. (b) Context-free CheckBlock reprices historical scripts that contain a raw 0xc2 | Implement as written. Q6 adds a mainnet history scan; if any block exceeds 20,000, count 0 (as `OP_CHECKSETSIG`). Correct the plan §6 wording |
| **F-6** | §4.5 "an input whose previous output is TX_PQPKH … may carry 9,000" | `IsStandardTx` has no prevouts | Two sites: `IsStandardTx` allows ≤ 9,000 when `vaultActive`; `AreInputsStandard` enforces 9,000 for PQPKH/V/I prevouts and 1,650 for everything else. The V/I allowance covers **all** selectors (smallest; the parser bounds them) |
| **F-7** | §4.4 "the module accepts both shapes … PQ-only holders once Falcon is active" | No token-shape rule exists today: any script can hold YED | Before Falcon: no rule (status quo). After `pqFalconActive`: new rule `TOK-PQ` (assigned token outputs must be `TX_PQPKH` scheme 2). Fee payees stay `P2PKHKey` (D-Q-5). `HolderKey` is wallet/index only |
| **F-8** | §4.3 "token offsets after the owner slot shift by +1" | V has two owner slots | +1 after the first, +2 after the second (§1.2); I +1 |
| A-1 | §4.3 "A V-/I-shaped output with an unregistered scheme is not a template" | Is scheme 2 a template before Falcon is active? `Solver`/`ParseVault` are context-free | The parser accepts {1, 2} always. The interpreter rejects scheme 2 without the flag. **Policy** refuses creating scheme-2 V/I/PQPKH outputs while `!pqFalconActive` (§2.3). Consensus (V-1) is untouched; a bridge vault with a Falcon owner created by a miner is spendable by the set (selector 1) |
| A-2 | §4.4 | Attestation bundle / `BUNDLE-1` messages may bind `PayloadVersion()` | Q4 agent to grep `PayloadVersion`/`PAYLOAD_VERSION` in `bundle.cpp`/`attest.cpp` and regenerate `yellowback_attest_vectors.json` if it is bound |
| A-3 | §4.4 "`yed_mint` takes `owneraddress` in place of `ownerkey`" | `yed_mint` has no `ownerkey` argument (§3.6) | `yed_mint` keeps its six arguments. The owner is a fresh wallet SLH-DSA key, the token a fresh holder key (P2PKH until Falcon). Add an **optional 7th** `"owneraddress"` only if a client needs an external owner (no client does today) — recommend not adding it |
| A-4 | §4.3 "MINT-3 … Falcon only while `pqFalconActive`" for owners | Plan §1 says owners are SLH-DSA | Accept both registered schemes as owner, with Falcon gated (as written). Wallets create SLH-DSA owners only |
| A-5 | §4.8 `pqFalconActive` per-network consensus param | MINT-3 runs in `yellowback::EvalContext` with `yellowback::Params`, not `Consensus::Params` | Mirror it into `yellowback::Params` (like `attestorSetId`, U-22: `-yellowbackattestorset`), set from `Consensus::Params::pqFalconActive` at index init. One source of truth: the consensus param |
| A-6 | §4.2 step 4 "Hashtype handling as OP_CHECKSIG (including STRICTENC)" | `IsDefinedHashtypeSignature` reads the last byte. LOW_S / DER checks are ECDSA-only | Apply only the hashtype check (`STRICTENC`: `SIGHASH_ALL/NONE/SINGLE[|ANYONECANPAY]`); no DER/LOW_S. `NULLFAIL` is not a Ycash flag (`interpreter.h` has none): "push false" only |
| A-7 | §4.2 step 2 "pop `p` … 1..ceil(pkLen/520)" | The order of the size check vs. scheme activation | Order: scheme byte → registered (`SCRIPT_ERR_PQ_SCHEME`, including scheme 2 without `PQ_FALCON`) → hash 32 → p/s range → chunk canonicality (`PQ_CHUNK`) → total sizes (`PQ_SIZE`) → hash compare (false) → verify. Freeze this order in `pq_script_tests` |
| A-8 | §4.6 keystore `std::map<CPQKeyID, CPQKey>` | ycash6's wallet differs (§2.4) | Add the map to `CBasicKeyStore` on both lines. 6 needs the `pqkey` walletdb record in its own `ReadKeyValue` list. HD path per §4.6 on both, from each line's seed type (§2.4) |
| A-9 | §4.4 "`vault_lock`'s `ownerkey` accepts a PQ key hash with scheme" | Naming | §6 |
| A-10 | `src/test/data/vault_vectors.json` identity | Both lines are identical today | Regenerate once on dd, copy to 6 byte for byte; `VAULT_VECTORS.md` schema `ownerKey` → `owner{scheme, hash}` |
| A-12 | §4.6 "derived from the wallet's existing HD seed: `m/44'/347'/account'/0x5100'/index'`" | dd has **no HD transparent derivation** (random keys, `HDSeed` used only for Sapling `m/32'`); 6 has BIP44 on a `MnemonicSeed`. "account'" is undefined for dd | Both lines: BIP32 secp256k1 CKD (hardened) from each line's raw seed, path `m/44'/347'/0x7FFFFFFF'/0x5100'/index'` (account = 6's legacy account `ZCASH_LEGACY_ACCOUNT`), then the 32-byte child private key ‖ chain code (64 bytes) is the seed material. dd needs the BIP32 code that 6 has in `zcash/address/transparent.cpp` (or ships HKDF-SHA256(seed, "YcashPQ", path) on both). Recommend **HKDF on both lines** (smallest, byte-identical, no BIP32 port to dd), and flag the deviation from §4.6's path |
| A-13 | §4.4 "`yed_getnewaddress` returns a PQ address" | That conflicts with "holders may use P2PKH until Falcon" and with 8 KB SLH transfers | Follow the holder policy (P2PKH until `falconActive`); add the optional `type` arg so tests can request PQ |
| A-14 | `ScriptSigArgsExpected(TX_PQPKH)` | The survey agent proposed `2` | **`-1` + an `AreInputsStandard` special case**: the arg count is `s+p+2` (19 for SLH, 6 for Falcon). Optionally check the exact count per scheme there |
| A-15 | ycash6 `z_sendmany`/`WalletTxBuilder` | PQ is absent from `PaymentAddress`/`RecipientAddress`/`ZTXOPattern` | Leave it absent; PQ outputs are built only by the YED/vault builders. Record it as a 6-only limitation; `IsChange` on 6 does not see PQ change |
| A-11 | address index | The insightexplorer address index is keyed by `uint160` (`DestFromAddressHash`) | PQPKH outputs are not address-indexed (no change); `yed_listtokens` uses the YED index, not insight |
