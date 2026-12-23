# beta7 section: Wallets and clients (CL)

Status: plan, nothing started. YEC is the coin; YED is the unit of Ycash Yellowback (YED).

Code was read at these commits. Every `file:line` below refers to them.

| Repository | Ref | Commit |
|---|---|---|
| ycash6 | `origin/upgrade/pqready` | `70063b524` |
| ycash-dd | `origin/upgrade/pqready` | `4f25f8fb5` |
| yecwallet-dd | `origin/upgrade/pqready` | `0c866b9` |
| yew | `origin/upgrade/pqready` | `82d84bd` |
| lightwalletd-dd | `origin/upgrade/pqready` | `562c5bf` |
| ycash-infra | `origin/upgrade/pqready` | `75f6b82` |
| chain-viz | `origin/upgrade/pqready` | `700951a` |
| x402-ycash | `origin/upgrade/pqready` | `68b111e` |
| yolo | `origin/upgrade/pqready` | `b99dd67` |
| inzyght | `origin/upgrade/yugen` | `07b0ce6` |
| hawkeye | `origin/upgrade/vault` | `7029cbb` |
| ycash-pq-paperwallet | `origin/upgrade/vault` | `4351677` |

Terms used here:
- **Shared signature**: one post-quantum signature that covers every coin of one address in a
  transaction. Only the group's first input carries it. The later inputs have an empty scriptSig.
- **Multisig**: a k-of-n address whose keys are all Falcon (FN-DSA-512) keys.
- **Co-signer key**: a Falcon key a wallet makes only for a multisig.
- **Account file**: the public description of one multisig, the policy record of falcon-multisig.md §4.2: k, n and the n `sqf…` addresses of the co-signer keys. An address already is the key's hash, so nobody exchanges public keys.
- **SN-n**: an item of the security notes, a private file that is not published before the fixes ship.
- **Partial transaction**: an unsigned or partly signed transaction with what a co-signer needs to
  check it and sign it.

## 1. Findings that change earlier assumptions

1. **The HTTPS Yugen engine does not accept ycashd's seed.** On `upgrade/pqready`, `yewd-yugen`
   refuses `-seed` and `-seedfd` (`yew/yewd/yugen/wallet/src/main.rs:142-143`). It takes viewing keys
   on `-keysfd` and asks a signer on `-relayfd`. ycashd passes `-seedfd=3`
   (`ycash6/src/wallet/yugenaccount.cpp:475`). The pinned engine `ab5007fa` accepts it. So changing
   only the pin breaks every Yugen wallet call in ycashd. See CL-9 and CL-10.
2. **The duplicate-nullifier fix is half done already.** ycash6 `CWallet::IsSpent` asks the chain's
   coin set when the wallet lags (`src/wallet/wallet.cpp:3455-3466`, since `9f98125e5`, test
   `qa/rpc-tests/wallet_spent_notify_lag.py`). `IsSaplingSpent` (`:3489`) and `IsSproutSpent`
   (`:3474`) do not. **ycash-dd has neither** (`src/wallet/wallet.cpp:1374-1389`, `:1452-1466`). The
   report's "same window applies to transparent coins" is out of date for ycash6 and true for ycash-dd.
3. **YEW needs nothing new in compact blocks.** Compact blocks carry no transparent-only transaction
   (`lightwalletd-dd/walletrpc/compact_formats.proto:28`). YEW finds transparent coins by address:
   `GetTaddressTxids` returns whole raw transactions and `GetAddressUtxos` the coins
   (`yew/core/src/sync.rs:5-9`, `:285-325`). What the server must do is accept the new address, and the
   **node's address index must index the new script** (§2.2, need N-2).
4. **`rpcversion` cannot tell a client that shared signatures or multisig work.** It is served by
   `yed_getinfo`, which answers "method not found" where no YED attestor set exists. The fast testnet
   is such a network (`yecwallet-dd/docs/release-notes/release-notes-6.25.0-beta6.md`, "The Yellowback
   tab is off on the fast testnet"). A stock call must carry it (need N-1).
5. **A bundled Yugen deposit takes only P2PKH and scheme 1 or 2 coins**
   (`ycash6/src/primitives/yugen.h:222-229`, `DepositScriptOk`), and each input signs its own deposit
   message (`yew/yewd/signer/src/yugen.rs:1483-1517`). So Bonsai and multisig coins cannot enter Yugen
   through a bundle, and wallets must not share signatures in any Yugen deposit. This corrects §4.7 of
   the Bonsai plan, which expected ordinary deposits to work with no Yugen change. A leaf deposit may
   work; that is UNVERIFIED.
6. **Two of the deferred YecWallet items are done.** The Send tab already sends a null fee for a
   post-quantum sender (`yecwallet-dd/src/controller.cpp:153-158`, #31). Still open: Max, the shield
   action, the Balances-tab block (`src/mainwindow.cpp:1302`, `:1325-1328`), and a wrong address class:
   `isTAddress` is "valid and starts with `s`" (`src/settings.cpp:105-110`), so a mainnet `sqf…` address
   counts as an ordinary transparent one while `tqf…` does not. On mainnet that would offer "Shield"
   and route auto-shield change with the flat fee.

## 2. Contract

### 2.1 What the clients take from other sections

The names are reconciled: **00-integration.md §2 is the contract**, and its names are used below.

| Item | Working name here | Owner |
|---|---|---|
| Shared message, hashtype or tag, group rule, vectors | `pq_shared_vectors.json` | shared-signatures |
| Multisig output script, commitment, address versions, maximum k and n | `TX_PQMULTISIG`, `sqk…`/`tqk…`/`rqk…`, k at most 5, n at most 16, `pq_multisig_static.json`, `pq_multisig_spends.json` | falcon-multisig |
| Partial-transaction container | magic `YPMT`, MS §4.4 | falcon-multisig |
| Multisig wallet RPCs | `pqmultisig_*`, MS §4.3 | falcon-multisig |
| Bonsai: scheme `0x03`, key 40 B, signature 7,812 B, scriptSig 7,902 B, context `YcashT`, versions `4DDC8C` / `4F64A1` / `4C5477` (`sqb…` / `tqb…` / `rqb…`), `pqschemename` `"Bonsai"`, `getnewaddress "pqbonsai"` | `pq_bonsai_vectors.json` | bonsai.md §4 |
| Names `saplingNoDeposit`, `bad-txns-sapling-no-deposit` | as ruled 2026-12-21 | the rename section |
| `rpcversion` 15, bumped once | 15 | node lines |

### 2.2 What the clients need from the node (requests)

**N-1. Feature heights in `getblockchaininfo`, all three lines.** Same shape as `saplingNoDeposit`:

```
"pqfeatures": {
  "peerminimum": v,
  "sharedsignatures": {"height": h, "useheight": u, "nextblock": bool},
  "multisig":         {"height": h, "useheight": u, "nextblock": bool, "maxk": 5, "maxn": 16},
  "bonsai":           {"height": h, "useheight": u, "nextblock": bool}
}
```
`height` is the consensus height, `useheight` the first-use height (`H_U` or later). An entry is absent where the network
has no height; the object is absent on a 6.25 node. `nextblock` is true when a wallet may use the feature in the next
block, so it follows `useheight`. **Clients decide by `nextblock` alone** and show a countdown from `useheight`. Clients treat an absent entry as "not available".
Reason: finding 4. Without it YecWallet would have to guess from the client version string.

**N-2. The address index covers the new outputs**, on ycash6, ycash-dd and kogany:
`getaddressutxos`, `getaddresstxids`, `getaddressdeltas`, `getaddressbalance` and `getaddressmempool`
accept a multisig and a Bonsai address. Today only scheme 1 and 2 match
(`ycash6/src/script/script.cpp:270-274`, `src/rpc/misc.cpp:641-645`). `SpentInfoDestination`
(`src/rpc/rawtransaction.cpp:231-262`) must name a spent multisig output too. It reads the spent output,
not the scriptSig, so an empty scriptSig is already safe there. An index built by 6.25 has no entry for
such outputs made earlier: the node sections say whether a reindex is needed.

**N-3. `validateaddress` and `scriptPubKey`**: a multisig address answers `isvalid` true, `isscript`
false, and `pqmultisig: {"policyhash", "k": k | null, "n": n | null}`; `getblock` and `getrawtransaction` print its address
in `scriptPubKey.addresses` with a type of its own, `pqmultisig`. `k` and `n` are null where only the hash is known.

**N-4. Multisig wallet RPCs** for YecWallet, served by ycashd and, with the same shapes, by yewd:
make a co-signer key; create an address from k and n `sqf…` addresses, and store it; list accounts; export and
import an account file; create a partial transaction from (address, recipients, optional fee) with a
node-priced fee when it is null; describe a partial transaction (inputs, outputs, change, fee, signers
present and missing); sign one with the wallet's own keys; combine several; finalise and send. No call
returns a secret key. Balances of a multisig address are reported apart from spendable balances.

**N-5. `signrawtransaction` shares signatures only when asked.** By default each input keeps its own
signature. Reason: the x402 payer signs YED coins of one Falcon address through it
(`x402-ycash/packages/ycash/src/exact/client/rpcWalletSigner.ts`, `signYedPayment`) and the x402
checker refuses an input without a signature (`exact/script.ts:43`, `exact/facilitator/verify.ts:160-164`).
`z_sendmany`, `z_mergetoaddress` and `z_shieldcoinbase` share by themselves.

**N-6. Value pools.** `transparentPools.pools` gains the id `pq_multisig`. Bonsai is part of `transparent_pq` and gets a
row of its own in `pq_by_scheme` (scheme 3). There is no id `pq_bonsai`. Existing ids keep their meaning.

**N-7. Shared-signature message inputs.** The spec must state the message for a transaction with a
Sapling part, since YEW builds "post-quantum to Sapling" (`yew/core/src/build/hybrid.rs`), and must
state that Yugen version-group transactions do not share (finding 5) or give their message.

### 2.3 What this section provides

- **Client fixtures**, made in CL-7 and copied by the others: one JSON file per contract
  (`beta7_blockchaininfo.json`: a 6.25 node, a beta7 node before and after each height;
  `beta7_multisig_rpc.json`: one request and one answer per N-4 call, with errors).
- **Mock rule.** Every screen package works against these fixtures. No screen package waits for a
  node branch. The fixtures are replaced by recorded node answers at the joining step (CL-24).
- **Wording** used by every wallet:
  - multisig: "Shared address (k of n)". In text: "k of the n key holders must sign".
  - before a multisig address is shown: "Save the account file. Your recovery phrase alone cannot
    restore this address."
  - Bonsai: "Bonsai (test networks only)". No security claim beyond the Bonsai plan §2.3.
  - Nothing is said to the user about shared signatures except the lower fee.

### 2.4 Rules for all wallets

1. **Never reuse a key.** A co-signer key is a new Falcon key, never a receive key or a YED holder key.
2. **Show before signing.** A co-signer sees every recipient, the change address, the fee and the
   amount of each input before signing. The wallet recomputes them from the transaction and the spent
   coins. It never trusts text inside the container.
3. **Change goes back to the multisig address.** Any other destination of the wallet's own is shown as
   a recipient.
4. **Refuse what cannot be spent**: paying a multisig or Bonsai address before its height, sending
   exactly 0.0001 YEC to or from these paths in YEW (it looks like a YED token,
   `yew/core/src/build/pq_send.rs:288-294`), YED to a multisig or Bonsai address.
5. **Share only plain YEC spends.** YED transfers, vault paths, multisig and Yugen deposits keep one
   signature per input in beta7. Given up: a smaller fee for a YED transfer of several tokens.
6. **A shared transaction the server refuses is rebuilt once with one signature per input**, with a
   new preview and the user's new confirmation. This covers a node that is not updated yet.

### 2.5 Sizes the wallets show (computed, not measured)

Input = 40 (outpoint, sequence) + compact size + scriptSig. A later shared input = 40 + 1 + 0 = 41 B.
These assume the shared signature has the ordinary length; the shared-signatures spec decides.

| Coins of one address | SLH-DSA today | SLH-DSA shared | Falcon today | Falcon shared |
|---|---|---|---|---|
| 1 | 7,981 | 7,981 | 1,620 | 1,620 |
| 10 | 79,810 | 7,981 + 9 × 41 = 8,350 | 16,200 | 1,620 + 9 × 41 = 1,989 |
| 50 | 399,050 | 7,981 + 49 × 41 = 9,990 | 81,000 | 1,620 + 49 × 41 = 3,629 |

A signer's part in a multisig is 1,575 B (672 + 903, falcon-multisig.md §3.4). A partial transaction with two
signers therefore exceeds one QR code, whose limit is 2,953 bytes. What people exchange to join is an `sqf…` address
of 53 characters, which fits. So **addresses travel by QR or text, account files and partial transactions by file or
text**. Animated QR codes are left out.

## 3. Design choices

**C-1. Where the Yugen engine gets its keys under ycashd.** (a) Turn ycashd into a signer that speaks
the relay protocol; (b) let the engine take the seed again, in a build only ycashd uses; (c) backport
HTTPS and #77 onto `ab5007fa`. (a) puts new Falcon and address-key code into the node wallet. (c) is
small but conflicts in three source files (`build.rs`, `main.rs`, `node.rs`, by a trial merge) and
keeps an engine that never rewinds after a chain reorganisation. **Chosen: (b)**, a cargo feature
`node-seed`, off by default. The full-key account code exists (`account.rs:171-181`,
`engine.rs:889-895`). In yewd's build the refusal stays, so its trust boundary does not change. Fall
back to (c) if the state-file test of CL-9 fails.

**C-2. yew #74** (in-flight send shown as pending; clearer coinbase deposit error). Everything below its
last commit already reached `upgrade/pqready` through #70 (`a727ff1`). **Chosen**: re-apply only
`89416c9` by hand, close #74.

**C-3. Duplicate nullifier.** The report's option A (wait for the wallet) alone still builds a bad
transaction on a timeout. The chain check alone stops the bad transaction, but the change of the spent
note is not visible yet, so a wallet with one note answers "insufficient funds". **Chosen: both.** The
chain check guarantees correctness and the wait makes the send succeed. The wait compares the block the
wallet was last told about, published by the notifier thread. That needs no change to `main.cpp`, whose
sequence counters are regtest-only (`ycash6/src/main.cpp:5278-5287`).

**C-4. Max from a post-quantum address in YecWallet.** (a) A new fee-estimate RPC; (b) compute the fee in
the wallet; (c) use `z_mergetoaddress`, which sweeps an address to one recipient at the node's fee.
**Chosen: (c)**: no node change, no second fee formula. Max is offered for one recipient only.

**C-5. Multisig keys in YEW.** (a) Next receive index; (b) a separate index range; (c) a derivation label of their own.
**Chosen: (c)**, label `"Ycash PQ multisig key"`, index from 0 (multisig specification 4.1). (b) was dropped because indexes from
`0x80000000` are in use for change and imported keys. A restore finds the keys without touching the receive gap. The account file is
still needed for the other co-signers' addresses.

**C-6. Bonsai in the wallets.** YEW and yewd make, receive and spend Bonsai on test networks. YecWallet
shows it by the node's answer. x402, the paper wallet and Hawkeye do not make Bonsai keys. Reasons: test
only, no finished audit, a signing limit per key. On mainnet every wallet refuses to pay or make one.

## 4. Packages

Branch base is `upgrade/pqready` unless stated. Worktree `wt/b7-<name>`, branch `b7/<name>`.
"Review: 1" means one independent review; none of these packages is consensus code.

### 4.1 Overview

| ID | Title | Depends on | Can start now |
|---|---|---|---|
| CL-1 | YecWallet: feature gate | none | yes |
| CL-2 | YecWallet: hide inactive features | CL-1 | after CL-1 |
| CL-3 | YecWallet: spend from post-quantum addresses | CL-2 | after CL-2 |
| CL-4 | YecWallet: multisig screens | none; hook after CL-3, before CL-5 | yes, on mocks |
| CL-5 | YecWallet: Bonsai, rpcversion 15, no-deposit | CL-3, CL-4 | after CL-4's hook |
| CL-6 | YecWallet: bundler setting | CL-5 | last, may be dropped |
| CL-7 | Client fixtures; yew addresses, outputs, stubs | CL-8b, vectors of SS-0, MS-1, BZ-1 | yes, provisional |
| CL-8a | yew: the missed-payment fix | none | yes, **first of all in yew** |
| CL-8b | yew: the rest of the `upgrade/yugen` work; docs | none | yes |
| CL-9 | yew: Yugen engine for ycashd with seed and HTTPS | CL-8a | after CL-8a |
| CL-10 | ycash6: wallet engine re-pin | CL-9, RN-3, IN-1 | after CL-9 |
| CL-11 | yew core: Bonsai signing and budget | CL-7 | after CL-7 |
| CL-12 | yew core: shared signatures | CL-7, spec vectors | after CL-7 |
| CL-13 | yew core: Falcon multisig | CL-7, spec vectors | after CL-7 |
| CL-14 | yew: bridge to app and web | CL-7, CL-16 | on stubs |
| CL-15 | YEW app screens | CL-14 interface | on fake API |
| CL-16 | YEW web findings | none | yes |
| CL-17 | YEW web screens | CL-14 interface, CL-16 | on mock |
| CL-18 | yewd: Bonsai and shared signatures | CL-11, CL-12, RN-6 | after all three |
| CL-19 | yewd: multisig RPCs | CL-13, CL-18 | after both |
| CL-20 | ycash6: send right after a block | RN-3 | written now, merged after RN-3 |
| CL-21 | ycash-dd: send right after a block | none | yes |
| CL-22 | lightwalletd-dd and yindex: new addresses | address versions | on vectors |
| CL-23a to CL-23f | Readers: explorer, pools page, faucet, chain-viz, yolo, x402 | vectors of BZ-1 and MS-1; CL-23c after RN-7 | on vectors |
| CL-24 | Joining run on real nodes | all above, node merges | no |

### CL-1: YecWallet feature gate
- Repo / base / branch: yecwallet-dd / `upgrade/pqready` / `b7/feature-gate`
- Goal: one object that knows, for each upgrade and feature, whether it is not set, scheduled or active.
- Depends on: none / Can run beside: everything except CL-2, CL-3, CL-5, CL-6.
- Owns files: `src/featuregate.{h,cpp}`, `tests/featuregate_test.cpp`, `tests/data/blockchaininfo/*.json`
  (new); `src/controller.{h,cpp}`, `CMakeLists.txt`.
- Contract provided: `FeatureGate::state(Feature)` with `PQREADY, VAULT, YUGEN, SHARED, MULTISIG, BONSAI`;
  `height()`; `blocksLeft()`; `refusalFor(address)`; signal `featureStateChanged`. Reads N-1.
- Steps:
  1. Implement §3 and §4 of `yecwallet-activation-gated-ui.md` as written; its line numbers are of an older commit, so search by name (match upgrades by name;
     PQREADY implied by Vault or Yugen; next block counts as active).
  2. Add the three N-1 features. Absent object = `NotSet`.
  3. Add `saplingNoDeposit()` : read `saplingNoDeposit`, else `saplingWithdrawOnly`.
  4. Feed it from the existing `fetchBlockchainInfo` call in `Controller::getInfoThenRefresh`
     (`src/controller.cpp:336`). Move the call out of any height-change condition if needed.
  5. Accept a status of `"disabled"` as not set.
- Acceptance: `ctest -R featuregate` passes on fixtures for ycash6 and kogany: mainnet PQREADY only; slow
  testnet with its own branch IDs; fast testnet; Vault without a PQReady entry; tip at height minus 1; a
  6.25 node (the three features `NotSet`); a reorganisation below the height. A failed call keeps the
  last state. No additional RPC per refresh on success.
- Reviews: 1. Risks: `z_gettotalbalance.yugen` is not an activation signal (it follows `-yugenprover`).

### CL-2: YecWallet hides inactive features
- Repo / base / branch: yecwallet-dd / `upgrade/pqready` / `b7/hide-inactive`
- Goal: show Yellowback, YED and Yugen only where scheduled or active, and never hide funds.
- Depends on: CL-1 / Can run beside: CL-4 (new files only).
- Owns files: `src/mainwindow.{h,cpp}`, `src/settings.{h,cpp,ui}`, `src/sendtab.cpp`,
  `src/addressbook.cpp`, `src/yellowbackcontroller.{h,cpp}`, `src/yellowbacktab.cpp`,
  `src/controller.cpp` (Yugen balance text only), `docs/` user notes.
- Contract used: CL-1. Behaviour: §5 and §6 of the design with D-1 to D-4 as recommended (§6 below).
- Steps: tasks T3 to T8 and T10 of the design. In particular:
  1. Insert and remove the tab added at `src/mainwindow.cpp:1360`, and the rows of `:1381-1382`. Keep the
     ycashd console tab last (`src/controller.cpp:89-91`).
  2. No `yed_*` call while Vault is not set.
  3. Show the Yugen text (`src/controller.cpp:524-535`) by state or holdings, not by the field alone.
  4. Call `refusalFor` in `doSendTxValidations` (`src/sendtab.cpp`) and in the address book.
- Acceptance: tests of design §9 (unit). On a PQREADY-only regtest node: no Yellowback tab, no YED rows, no
  Yugen text, no `yed_*` line in the log, and a pasted `yqrf…` address is **refused** with the named
  message. With Vault added the tab appears within one refresh, without a wallet restart. A wallet that
  holds YED or Yugen shows it in every state.
- Reviews: 1. Risks: the persisted YED balance is per wallet and network; a wrong key shows stale funds.

### CL-3: YecWallet spends from post-quantum addresses
- Repo / base / branch: yecwallet-dd / `upgrade/pqready` / `b7/pq-spend`
- Goal: send, send all, and shield from an `sqf…` or `sqs…` address at the fee the node sets.
- Depends on: CL-2 / Can run beside: CL-4.
- Owns files: `src/pqspend.{h,cpp}`, `tests/pqspend_test.cpp` (new); `src/settings.{h,cpp}`,
  `src/sendtab.cpp`, `src/mainwindow.{h,cpp,ui}`, `src/controller.{h,cpp}`, `src/zcashdrpc.{h,cpp}`,
  `src/balancestablemodel.cpp`, `src/nodecompat.h`.
- Contract used: `z_sendmany` fee null; `z_mergetoaddress`; `z_shieldcoinbase "<pq>" "<sapling>"`
  (`ycash6/src/wallet/rpcwallet.cpp:8014-8150`); `getnewaddress "pq"` and `"pqslh"` (`:230-300`).
- Steps:
  1. Fix the classes: `isTAddress` is false for a post-quantum address on every network. Check each user
     of it: `sendtab.cpp:294`, `:442`, `:502`; `mainwindow.cpp:1339`, `:1765`, `:1799`; `controller.cpp:447`.
  2. Balances tab: allow "Send from" and double-click for a post-quantum row (`mainwindow.cpp:1302`, `:1325`).
  3. Max with a post-quantum source: one recipient only, sent with `z_mergetoaddress` and a null fee. The
     confirm dialog says "All coins of this address, less the fee set by the node".
  4. Shield: the mining rewards of the row with `z_shieldcoinbase`, its other coins with
     `z_mergetoaddress`. Repeat while the answer reports remaining coins, one confirmation each.
  5. A row whose coins are all mining rewards: before step 1 only "Shield" is offered, with the reason.
  6. From the no-deposit height: hide "Shield", and turn auto-shield change off for the send
     (`sendtab.cpp:442-470`), saying so once.
  7. Receive tab: a "Post-quantum" type (Falcon; "larger, hash-based" for SLH-DSA). The node's address
     list goes through `refreshAddresses` (`controller.cpp:443-452`), which drops them today.
  8. Show the real fee after the send from the operation result or `gettransaction`.
- Acceptance: unit tests on RPC parameters: a post-quantum source never sends a number as the fee. On
  regtest **with an attested price** (without one the old bug does not show): send, Max and shield from
  `rqf…` and `rqs…` succeed. A Max with two recipients is **refused** by the wallet. After the no-deposit
  height a send with auto-shield on succeeds and leaves transparent change.
- Reviews: 1. Risks: ycash-dd's `z_shieldcoinbase` with such a source was not checked (UNVERIFIED); pass
  the node's text through. `z_mergetoaddress` leaves mining rewards out.

### CL-4: YecWallet multisig screens
- Repo / base / branch: yecwallet-dd / `upgrade/pqready` / `b7/multisig-ui`
- Goal: create a shared address, collect keys, build, co-sign, combine and send, all over RPC.
- Depends on: none to start; the hook waits for CL-3, and CL-5 waits for the hook / Can run beside: CL-1 to CL-3.
- Owns files (all new): `src/multisig.{h,cpp}` (model and RPC names), `src/multisigtab.{h,cpp}`,
  `src/multisigcreate.ui`, `src/multisigspend.ui`, `src/multisigrpc.h`, `tests/multisig_test.cpp`,
  `tests/data/multisig/*.json`, `docs/multisig.md`. Hook: a few lines in `src/mainwindow.cpp`,
  `src/controller.cpp` and `CMakeLists.txt`, committed after CL-3 merges and before CL-5.
- Contract used: N-1, N-3, N-4; the container.
- Steps:
  1. **Create**: choose k and n within the spec's maximum; "My key" button (new co-signer key, shown as its
     `sqf…` address); paste, load or scan the others' addresses; reject a duplicate, a wrong checksum, an SLH-DSA or Bonsai address and one of another network; show
     the address only after the account file is saved, with a warning that losing more than n - k keys is final.
  2. **Join**: load an account file, check that it contains one of the wallet's keys, else offer
     "watch only".
  3. **Spend**: recipients, amount, node-priced fee; save the partial transaction as a file.
  4. **Co-sign**: load a file; show the decoded recipients, change, fee, signers and expiry ("never expires" for 0); sign; save.
     The sign button is off while `amounts` is not "checked".
  5. **Combine and send**: load several files; show "2 of 3 signed"; send when complete.
  6. Shared addresses have their own list with balances, apart from the spendable total.
  7. The screens show only when `MULTISIG` is scheduled or active, or an account exists.
- Acceptance: all steps run offscreen against the fixtures. **Rejected with a clear message**: a file for
  another transaction; a changed amount or recipient (the node's description differs from the previous
  one); a signature by a key outside the set; the same signer twice; fewer than k signatures on send; an
  expired transaction. No screen or log contains a secret.
- Reviews: 1, plus a second one on step 4 (what the user sees before signing).
- Risks: transaction expiry is short, so signing by several people can run out. The spend screen must let
  the user set the expiry within the node's limits (`expirydelta` 4 to 34,560 blocks).

### CL-5: YecWallet Bonsai, rpcversion 15, no-deposit names
- Repo / base / branch: yecwallet-dd / `upgrade/pqready` / `b7/contract-15`
- Goal: accept the beta7 node and show Bonsai where it is active.
- Depends on: CL-3, CL-4 (its hook) / Can run beside: the work on CL-4's new files.
- Owns files: `src/yellowbackrpc.h`, `docs/yellowback-rpc-contract.json`, `tests/check-rpc-contract.py`,
  `tests/data/pq_address_vectors.json`, `tests/yellowbacktab_test.cpp`, `src/yellowbackcontroller.cpp`,
  `src/settings.cpp`, `src/mainwindow.cpp`, `contrib/yecwallet-release/bundled-ycashd.env`.
- Contract used: Bonsai plan §5.1 and §5.3; N-1.
- Steps:
  1. `RPC_VERSION` 15, minimum 9 (`src/yellowbackrpc.h:62-63`).
  2. Add `b` to the address pattern (`src/settings.cpp:94`) and to `describePayee`
     (`src/yellowbackcontroller.cpp:860-863`), as a table by scheme letter; add the multisig prefix.
  3. Receive tab: "Bonsai (test networks only)", shown while `BONSAI` is active; show the signature
     count and limit the node reports, with a warning at half.
  4. No text about shared signatures; the node applies them in `z_sendmany`.
- Acceptance: tests accept 15 and 9 to 14, **refuse** 8 and 16; address vectors pass for all schemes; a
  `ybb…` string is refused as a YED address; on a node without a Bonsai height the type is not offered and
  a pasted `sqb…` address is refused.
- Reviews: 1. Risks: bump the version only with the node's (one bump on all lines).

### CL-6: YecWallet bundler setting (last; may be dropped)
- Repo / base / branch: yecwallet-dd / `upgrade/pqready` / `b7/bundler-setting`
- Goal: let a user give the embedded node a Yugen bundler address, which it lacks today (no `bundler`
  in `src/` beyond comments).
- Depends on: CL-5 / Can run beside: CL-4.
- Owns files: `src/settings.{ui,cpp,h}`, `src/mainwindow.cpp` (settings dialog), `src/connection.cpp`.
- Contract used: `-yugenbundler`, `-yugenbundlerwait` (`ycash6/src/init.cpp:559-564`). The URL must be the
  full wallet URL ending in `/wallet`.
- Steps: a field under Options, shown when Yugen is scheduled or active and the node is embedded; write
  `yugenbundler=` to `ycash.conf`; ask for a restart; for an external node show the line to add. Check the
  form: `https://`, or `http://` to loopback only, no credentials in the URL. No address is prefilled.
- Acceptance: the option reaches the node's log; an `http://` address to another host is **refused**; an
  empty field removes the line; other lines of the file are unchanged.
- Reviews: 1.
- Risks: a wrong address must not stop the node: ycashd falls back by itself after `-yugenbundlerwait`.

### CL-7: Client fixtures, and yew addresses, outputs and stubs
- Repo / base / branch: yew / `upgrade/pqready` / `b7/core-forms`
- Goal: every new address and output form is known to the yew core, new modules exist as typed stubs, and
  the fixtures of §2.3 exist, so the other yew packages never edit the same file.
- Depends on: CL-8b; SS-0, MS-1, BZ-1 (their vector files). Start with the working names / Can run beside: CL-16, CL-9.
- Owns files: `core/src/{lib,keys,params,pq,coins,store,script,wallet}.rs` (`wallet.rs`: one co-signer accessor, with a key reference of its own that no holder, change or imported key of yewd can equal), `core/Cargo.toml`, `core/tests/vectors/*`
  and `PIN`; new `core/src/{bonsai,pq_shared,multisig}.rs` and `core/src/build/multisig_send.rs` as
  stubs; new `core/tests/fixtures/beta7_*.json`.
- Contract provided: Rust signatures of the stubs (they return an error "not in this build");
  `YecDestination::PqMultisig`, `AddressKind` additions, `UtxoClass::PqMultisig`.
- Steps:
  1. `pq.rs`: scheme 3 constants and sizes. Keep `is_known_scheme` at {1, 2} for vault owners and YED;
     add `is_plain_scheme` at {1, 2, 3}. Check each caller (`core/src/pq.rs:172-190`, `:255-277`).
  2. `keys.rs:389-460`: decode from the version table, not from a fixed list of two schemes; add the
     multisig version. `params.rs:317-347`: the new plain versions; no YED version for scheme 3.
  3. `coins.rs`: a multisig coin is its own class, never `yec_spendable`, never a fee source.
  4. `store.rs`: additive tables `multisig_accounts`, `multisig_drafts`, `pq_sig_counters` with their
     accessors, created on open, no schema version change (as `store.rs:1364`).
  5. Heights per network, for a light wallet that has no `getblockchaininfo`: a table with the **first-use height `H_U`** for all
     three features, never 510,400. It is filled at the release cut (TR-12) and is "none" until then and on mainnet.
- Acceptance: address vectors both ways for every network; an address of another network, a wrong
  checksum and `ybb…` are **refused**; an old store opens and keeps its rows; `tests/vectors.rs` passes at
  the new pins; YED to a multisig or Bonsai address is refused by `parse_yed_destination`.
- Reviews: 1. Risks: `TypeSplit.pq` is an array of three (`any_to_any.rs:277`), so scheme 3 is dropped
  silently from balances today; CL-12 owns that file and must widen it.

### CL-8a: yew: the missed-payment fix
- Repo / base / branch: yew / `upgrade/pqready` / #77's branch, retargeted
- Goal: a payment that was missed at an epoch boundary is found. This is money people cannot see today, so it goes first and alone.
- Depends on: none / Can run beside: CL-8b, CL-16.
- Owns files: `yewd/yugen/wallet/{src,tests}` as touched by #77
- Contract provided: no interface change.
- Steps: move #77 (`7b5a5028`): retarget to `upgrade/pqready`. A trial merge shows no conflict.
- Acceptance: `package_anchored_before_an_epoch_boundary_is_found` passes and fails without the fix; an existing state file reads all
  epochs once, then stops doing so; CI green.
- Reviews: 2 (the fix was held for two).
- Risks: #77's head is based on the old line; review the merged result, not the old diff.

### CL-8b: yew: the rest of `upgrade/yugen`, and documentation
- Repo / base / branch: yew / `upgrade/pqready` / `b7/from-yugen`
- Goal: the key-layer build and #74's remaining commit are on the live line.
- Depends on: none / Can run beside: CL-8a, CL-16.
- Owns files: `core/Cargo.toml`, `core/build.rs`,
  `core/src/{lib,keys,shielded_keys}.rs`, `scripts/check-keys-only.sh`, `scripts/gen-bridge.sh`,
  `.github/workflows/ci.yml` (from #83); `yewd/facade/src/{yugen,yugen_account}.rs`,
  `yewd/wallet/src/yugendeposit.rs` (from `89416c9`); `yewd/README.md`; `yewd/wallet/src/lib.rs` and
  `yewd/wallet/tests/send_matrix.rs` (low items).
- Contract provided: the key-only build of the core (#83), which the paper wallet pins; no interface change.
- Steps (separate commits):
  1. Bring over #83 (`16ee998`), the key-only build the paper wallet pins. It is on `upgrade/yugen` only. A
     trial merge shows six conflict blocks; keep the `upgrade/pqready` pins of librustzcash6 and x402.
  2. Re-apply `89416c9`; close #74 with a note.
  3. README: `yewd/README.md:395-403` and `:470` say ycashd refuses a post-quantum source in
     `z_shieldcoinbase`; it accepts one. State that both do, and that yewd serves only that source. Low
     items of the 2026-12-13 review: back off when the node reports no coinbase rule (L-1), re-read at
     the same tip after a restart (L-2), tests (L-3), the pin comment at `core/Cargo.toml:64` (L-4).
- Acceptance: `scripts/check-keys-only.sh` passes; the full build and the key-only build give the same addresses for the shared vectors; CI green.
- Reviews: 2 (it moves the key code).
- Risks: `core/Cargo.toml` conflicts: take the live line's pins.

### CL-9: yew: Yugen engine for ycashd, with seed and HTTPS
- Repo / base / branch: yew / `upgrade/pqready` / `b7/engine-seed`
- Goal: `yewd-yugen`, built with the feature `node-seed`, accepts `-seedfd=N` as ycashd calls it and
  reaches the mailbox hosts over HTTPS.
- Depends on: CL-8a / Can run beside: CL-7, CL-8b, CL-11 to CL-17.
- Owns files: `yewd/yugen/wallet/{Cargo.toml,src/main.rs,src/engine.rs,src/account.rs,src/store.rs}`,
  `yewd/yugen/wallet/tests/node_seed.rs` (new), `yewd/yugen/docs/{node-interface,yugen-seed-at-rest}.md`,
  `yewd/docs/decisions/` (an addendum to Y-W13).
- Contract provided: command line as `ab5007fa`: `-datadir -network -node -rpccookiefile -yugenhosts
  -yugenbundlerwait -seedfd=3 <method> <json>`; same methods; same error object.
- Steps:
  1. `Engine::open_seed` beside `open_view` (`engine.rs:118`), using `Account::from_seed`. Restore
     `read_seed_fd` from `ab5007fa`. `-seed=` on the command line stays refused in every build.
  2. Zeroise the seed; correct the comment "test fixtures only" (`account.rs:172`).
  3. Open a state file written by `ab5007fa`. The new fields have defaults; prove it with a recorded file.
  4. Decide who talks to the bundler. ycashd exports `YEWD_YUGEN_BUNDLERS` (`ycash6/src/init.cpp:1312-1319`)
     and also forwards the engine's `submittransfer` to a bundler itself. The old engine ignored the
     variable, the new one reads it (`main.rs:157-159`). In seed mode the engine must ignore it.
  5. ycashd edits `notes[].pending` in the state file (`yugenaccount.cpp`, `ReleasePendingSpend`). Make
     the new `held_pending` and `submitted` records follow such an edit.
- Acceptance: a default build **refuses** `-seedfd`; a `node-seed` build passes `getaddress`, `sync`, `send`
  with a seed; addresses equal those of `ab5007fa` for the same seed; the recorded old state opens with
  the same balance; a transfer is submitted exactly once with a bundler configured; a wrong certificate is
  refused; after a simulated reorganisation the balance is right.
- Reviews: 2 (key handling). Risks: state-file edits from two programs; if step 5 cannot be made safe, use
  the fallback (c) of C-1.

### CL-10: ycash6: wallet engine re-pin
- Repo / base / branch: ycash6 / `upgrade/pqready` / `b7/yewd-yugen-pin`
- Goal: ycashd ships the engine with the missed-payment fix and HTTPS.
- Depends on: CL-9, RN-3 and IN-1 (`doc/yugen-node.md`, `yugenaccount.cpp`) / Can run beside: CL-20.
- Owns files: `contrib/yugen-sendbuild/{PINS,Cargo.toml,Cargo.lock}`, the script that builds `yewd-yugen`,
  `src/wallet/yugenaccount.cpp` (comments and `ReleasePendingSpend` only), `doc/yugen-node.md`,
  `doc/yugen-bundler-first.md`, the release notes line "HTTPS needs a local forwarder".
- Contract used: CL-9's command line and state file.
- Steps: set `clones/yew` in `PINS` (now `ab5007faa…`) to CL-9's merge commit; build with `node-seed`;
  keep the other pins; note that yew's own `PINS` name older proof revisions than ycash6's and that
  ycash6's win; adjust `yugen-sendbuild` if the builder's types changed.
- Acceptance: `yugen_wallet*.py` tests pass; both helpers build offline; a fast-testnet run with
  `-yugenhosts=https://…` finds a static-address payment with **no forwarder**; the test wallet that missed
  124 notes finds them; an unlocked and an encrypted wallet both work. **Refused**: a mailbox host given as `http://` on another
  machine; an `https://` host with a wrong certificate.
- Reviews: 1. Risks: this is the only package that changes what a 6.25 data directory reads; keep a copy.
- Note: ycash6 #218 (expired deposit reported as malformed) targets `upgrade/yugen` too. It is a two-line
  node change; CI-8 step 4 owns it, with CI-9 for kogany.

### CL-11: yew core: Bonsai signing and signing limit
- Repo / base / branch: yew / `upgrade/pqready` / `b7/core-bonsai`
- Goal: make, receive and spend Bonsai coins on test networks, never beyond a key's limit.
- Depends on: CL-7 / Can run beside: CL-12, CL-13.
- Owns files: `core/src/bonsai.rs`, `core/tests/bonsai.rs`, `core/src/wallet.rs` (Bonsai key functions; CL-7 adds
  the accessor CL-13 needs for co-signer keys, so CL-13 does not edit this file),
  `core/Cargo.toml` (one dependency line). `pq.rs` only at the match arms CL-7 left for it.
- Contract used: crate `zpq-blake2-160 =0.4.0`, context `YcashT`, 60-byte seed, regular mode, limit 2^21.
- Steps: derivation through the seed function (the Bonsai plan fixes the 60-byte form); sign twice and
  compare; `is_canonical`; write the counter before a signature leaves; count spent inputs after a restore
  and add a margin; refuse on mainnet.
- Acceptance: shared vectors reproduce key, address and **signature bytes**; the counter survives a crash
  between write and send; signing at the limit is **refused**; mainnet key creation is refused; the crate
  builds for wasm32, iOS and Android.
- Reviews: 2 (key handling). Risks: key setup time in a browser is not measured.

### CL-12: yew core: shared signatures
- Repo / base / branch: yew / `upgrade/pqready` / `b7/core-shared`
- Goal: sign once when two or more coins of one post-quantum address are spent, and price it so.
- Depends on: CL-7; `pq_shared_vectors.json` / Can run beside: CL-11, CL-13.
- Owns files: `core/src/pq_shared.rs`, `core/src/tx.rs`,
  `core/src/build/{any_to_any,pq_send,hybrid,mint}.rs`, `core/tests/shared.rs`.
- Contract used: SS §2 and `pq_shared_vectors.json`; CL-7's stub signatures; `H_U` from the height table.
- Steps:
  1. `pq_shared.rs`: the message from the spec, over every spent amount and script; group detection.
  2. `tx.rs`: a group signer; `check_script_sig_sizes` (`:607`) accepts an empty scriptSig only inside a
     group.
  3. `any_to_any.rs`: `shape_size` (`:212`) charges 41 bytes for a later input; the policy signature
     count charges one check per group; widen `TypeSplit` to scheme 3 and multisig.
  4. `pq_send.rs:379-390` and `hybrid.rs:482-497`: one signature per group, checked before use. For the
     Sapling shape the shielded hashes come from the prepared bundle.
  5. Use it for plain sends, "to Sapling" and reward moves. Leave YED, vault, mint and Yugen paths.
  6. Rule 6 of §2.4 (rebuild once without sharing after a refusal).
- Acceptance: vectors match byte for byte; with one coin the transaction is unchanged from today; with
  10 coins the size matches the table of §2.5 plus outputs; local verification **rejects** a changed
  amount, output, sequence, outpoint, an added input, and an empty input with no signature before it;
  the preview fee equals the final fee; below the height no transaction shares.
- Reviews: 2. Risks: `parse_pqpkh_script_sig` callers assume every input has a key (`pq_send.rs:510`,
  `:661`); the gate and history code must take the owner from the spent coin.

### CL-13: yew core: Falcon multisig
- Repo / base / branch: yew / `upgrade/pqready` / `b7/core-multisig`
- Goal: create and join an account, find its coins, sign, combine and send.
- Depends on: CL-7; `pq_multisig_static.json` (MS-1) / Can run beside: CL-11, CL-12.
- Owns files: `core/src/multisig.rs`, `core/src/build/multisig_send.rs`, `core/src/sync.rs`,
  `core/src/gate.rs`, `core/cli/src/main.rs`, `core/tests/multisig.rs`.
- Contract used: MS §3 and §4; `pq_multisig_static.json`, whose containers include signed ones; CL-7's stub signatures.
- Steps:
  1. Account file and container codecs exactly as the spec; bounded sizes; unknown fields refused.
  2. Co-signer keys from the label of C-5 (specification 4.1, six vectors); import refuses an account without an own key unless
     the user asks for watch-only.
  3. Sync: add each account's address to the taddr lookups of `sync.rs:285-325`; coins get the class
     `PqMultisig`; a server that refuses the address sets the existing "unknown, not 0" note.
  4. Build: select coins, price by the spec's size for k signers, change to the account.
  5. Describe, sign, combine, finalise. Before signing, fetch each spent transaction with
     `GetTransaction`, check its txid, and compare amount and script with the container.
     **Refuse to sign if one cannot be fetched or differs.** There is no switch for it. Replay the `signs` rows of the static file.
  6. A gate path `PqMultisigSpend`: only coins of the named account, no data output, no token value.
- Acceptance, to merge (no node needed): vectors both ways; a 2-of-3 between three yew stores against the mock server;
  **rejected**: a wrong amount in the container, another script, a signer outside the set, a signer
  twice, k minus 1 signatures, a container above the size bound, a foreign network, a transaction with
  a hidden extra output. A restore from phrase plus account file finds coins and signs. In CL-24: the same with a ycashd wallet
  as one signer, and `pq_multisig_spends.json` (made by MS-2) replayed.
- Reviews: 2. Risks: container parsing is hostile input: a table of at least 10,000 mutated containers, made in the test, none of which
  crashes or is accepted with a changed meaning. No new dependency: yew's crates are an allow-list.

### CL-14: yew: bridge to the app and the browser
- Repo / base / branch: yew / `upgrade/pqready` / `b7/bridge`
- Goal: one interface for both shells, defined early so screens start on mocks.
- Depends on: CL-7 (stubs) / Can run beside: CL-11 to CL-13, CL-16.
- Owns files: `core/src/api.rs`, `core/src/frb_generated.rs`, `app/lib/src/rust/*`,
  `app/lib/api/{wallet_api,rust_wallet_api}.dart`, `app/test/fake_wallet_api.dart`,
  `web/core-wasm/src/{lib,dto}.rs` (after CL-16), `web/src/{core,mock,worker}.ts`.
- Contract provided: feature states and heights; receive kinds `pq_bonsai`, `multisig`; account
  create, join, list, export; draft create, describe, sign, combine, send; balances by scheme with
  `bonsai` and `multisig`; a signing counter per Bonsai key.
- Steps: add the types; regenerate with `scripts/gen-bridge.sh`; fill the fake API and `mock.ts` from the
  fixtures; replace stub errors as CL-11 to CL-13 land.
- Acceptance: app and web unit tests compile against the new interface; amounts cross as strings in the
  web; no secret type crosses the bridge.
- Reviews: 1. Risks: generated files conflict easily; no other package edits them.

### CL-15: YEW app screens
- Repo / base / branch: yew / `upgrade/pqready` / `b7/app-screens`
- Goal: the multisig steps of CL-4 on a phone, and Bonsai receive and send.
- Depends on: CL-14's interface / Can run beside: CL-11 to CL-13, CL-17.
- Owns files: `app/lib/screens/multisig/*.dart` (new), `app/lib/screens/{receive,send,home,keys}.dart`,
  `app/lib/widgets/{preview_card,scan_sheet}.dart`, `app/test/multisig_test.dart` (new),
  `app/test/{receive,send,home}_test.dart`, `docs/address-types.md`.
- Contract used: CL-14's interface, the wording of §2.3.
- Steps: show the co-signer key's `sqf…` address as QR and text; scan one; files through the system share sheet; the wording of
  §2.3; the signature count for Bonsai; entries only where the feature is active or an account exists.
- Acceptance: `flutter test` passes, including each refusal of CL-13, shown with its fixed text from the message table of `docs/address-types.md`; an address is
  not shown before the account file is exported; mainnet offers no Bonsai.
- Reviews: 1.
- Risks: files from the share sheet are hostile input: only the core parses them.

### CL-16: YEW web findings of 2026-12-15
- Repo / base / branch: yew / `upgrade/pqready` / `b7/web-findings`
- Goal: fix four findings of the web wallet's test on 6.25: a private send fails until the parameter files are loaded, and says so in developer's
  words; the "Private → post-quantum" choice shows where it cannot work, and an address breaks in the middle of a word; the page does not say which build it is; the slide-to-send was never tested with a real pointer.
- Depends on: none / Can run beside: all but CL-14 on `web/core-wasm/src/lib.rs` (this goes first).
- Owns files: `web/src/screens/{send,settings}.ts`, `web/src/vm/send.ts`, `web/src/format.ts`,
  `web/vite.config.ts`, `web/core-wasm/src/lib.rs` (message at `:402` only), `web/tests/*`.
- Contract used or provided: none.
- Steps:
  1. When a preview says `paramsNeeded` (`screens/send.ts`) and the files are not cached, the review card
     offers "Download the private sending files (52 MB)" and holds the slider until they are ready.
     Remove "call fetch_params first" from user text.
  2. Show "Private → post-quantum" only when From is "Automatic". Keep an address on one line, or wrap
     it by groups; "address" must not break.
  3. Settings > About: the yew commit, from the build (`VITE_BUILD_COMMIT`), with "unknown" if unset.
  4. Slide to send: a test with real pointer events in a headed browser, on desktop and touch emulation.
- Acceptance: unit tests for 1 to 3; the pointer test confirms on a full drag and does **not** confirm on a
  partial one; a local production build (`npm run build`, then `npm run preview`) shows the commit.
- Reviews: 1.
- Risks: synthetic pointer events passed before while a real drag was never tested: step 4 needs a headed browser.

### CL-17: YEW web screens
- Repo / base / branch: yew / `upgrade/pqready` / `b7/web-screens`
- Goal: multisig and Bonsai in the browser wallet.
- Depends on: CL-14's interface, CL-16 / Can run beside: CL-15.
- Owns files: `web/src/screens/multisig.ts`, `web/src/vm/multisig.ts` (new), `web/src/screens/{receive,home,send}.ts`,
  `web/src/vm/{receive,home,send}.ts`, `web/src/{prefixes,plain,main}.ts`, `web/tests/multisig.test.ts` (new).
- Contract used: CL-14's interface, the wording of §2.3.
- Steps: as CL-15, with file open and save; extend the prefix table (`prefixes.ts:14-18`, `:26-30`, `:58-60`) and
  the core test that compares it.
- Acceptance: `vitest` passes on `MockCore`; `params::tests::web_prefix_table_matches_the_core` passes; a
  co-sign with a changed amount is refused in the browser; the content policy of the hosted page is unchanged.
- Reviews: 1.
- Risks: Bonsai key setup in a browser is not measured (CL-11): show progress and keep the page alive.

### CL-18: yewd: Bonsai and shared signatures
- Repo / base / branch: yew / `upgrade/pqready` / `b7/yewd-pq`
- Goal: yewd keeps the same results as ycashd's wallet for both features.
- Depends on: CL-11, CL-12, RN-6 / Can run beside: CL-15, CL-17.
- Owns files: `yewd/signer/src/{sign,lib,pqimported}.rs`, `yewd/wallet/src/{zsend,send,merge,shield,rpc,admin,
  bytype,raw,yugendeposit}.rs`, `yewd/facade/src/ycashd_rpc.json`, `yewd/signer/tests/pq_shared.rs` (new),
  `yewd/README.md`.
- Contract used: SS §2, bonsai.md §4, N-1 and N-5; the same RPC shapes as ycashd.
- Steps:
  1. The signer signs input by input (`signer/src/sign.rs:807-864`). Add a group request. It must have every
     prevout, which the request already carries, and sign only if every input of the group is that key's.
  2. `z_sendmany`, `z_mergetoaddress`, `z_shieldcoinbase` share; `signrawtransaction` only when asked (N-5).
  3. `getnewaddress "pqbonsai"`, `z_importpqkey 3:…`, dumps, balances by type.
  4. `yugendeposit.rs:251`: a Bonsai or multisig coin is refused for a bundled deposit, with the reason.
  5. `validateaddress`, `decodescript` name the new forms. Update `ycashd_rpc.json` from the contract of IN-1 (`doc/yellowback-rpc-contract.json`, bonsai.md §4.4).
- Acceptance, to merge: sizes and fees equal the table of §2.5 and the shared vectors, on the mock node; the signer **refuses** a group with a
  foreign input or a prevout that differs from the preview; the ycash6 contract suites pass with yewd pairs, as far as they need no new form. In CL-24: the same
  call on yewd and ycashd gives the same size and fee, and `ycashd_rpc.json` is recorded again from a beta7 node.
- Reviews: 2 (signer).
- Risks: the signer must not trust the caller's grouping; it groups again from the prevouts.

### CL-19: yewd: multisig RPCs
- Repo / base / branch: yew / `upgrade/pqready` / `b7/yewd-multisig`
- Goal: the N-4 calls on yewd, so YecWallet and scripts work beside kogany.
- Depends on: CL-13, CL-18 / Can run beside: CL-15, CL-17.
- Owns files: `yewd/wallet/src/multisig.rs`, `yewd/signer/src/multisig.rs`, `yewd/wallet/tests/multisig.rs`,
  `yewd/qa/yewd_pq_multisig.py` (new); one row group in `yewd/facade/src/methods.rs`; hooks in both `lib.rs`.
- Contract used: MS §4.3 and §4.4, N-3, N-4.
- Steps: 1. The `pqmultisig_*` calls that need no secret in `yewd/wallet`, over CL-13's codec. 2. Key making and signing in the signer, which
  shows and checks the decoded transaction itself. 3. The row group in the facade, marked "never forward". 4. The functional test.
- Acceptance, to merge: names, shapes and error texts equal MS §4.3 (fixtures); a 2-of-3 between three yewd wallets on the mock node; the signer **refuses** to sign when the preview differs from the bytes;
  a listed multisig method is never forwarded to the node. In CL-24: the live comparison with ycashd, and a 2-of-3 with a ycashd wallet.
- Reviews: 2.
- Risks: the calls and their count follow MS §4.3; if a call changes there, this list follows.

### CL-20: ycash6: a send right after a block
- Repo / base / branch: ycash6 / `upgrade/pqready` / `b7/notify-lag`
- Goal: 6 of 6 sends succeed in the reproducer with no delay.
- Depends on: RN-3 (same files: RN-3 merges first). It can be written now / Can run beside: all others. IN-2b, IN-8 and SS-4 come after it.
- Owns files: `src/wallet/wallet.cpp` (two functions), `src/validationinterface.{h,cpp}`,
  `src/wallet/rpcwallet.cpp` (one call each), `src/wallet/asyncrpcoperation_{sendmany,shieldcoinbase}.cpp`
  (one call each), `qa/rpc-tests/wallet_spent_notify_lag.py`.
- Contract provided: `bool WaitForWalletNotified(int64_t timeoutMillis)` in `validationinterface.h`.
- Steps:
  1. **Correctness.** In `IsSaplingSpent` and `IsSproutSpent`: if the wallet knows a spender, no `asOfHeight` is
     given and `pcoinsTip->GetNullifier(nullifier, SAPLING | SPROUT)` is true, the note is spent. Same
     pattern as `IsSpent` (`wallet.cpp:3455-3466`).
  2. **Success.** `ThreadNotifyWallets` stores its `pindexLastTip` in an atomic after each finished block.
     `WaitForWalletNotified` takes the current tip once, then waits until the stored block has it as an
     ancestor or the tip has left the chain. Poll every 50 ms, at most 3 s, holding no lock. Return at once
     with no wallet, during initial download, or at shutdown.
  3. Call it before selection and before any lock: `z_sendmany` (`rpcwallet.cpp:7559`), `sendmany`,
     `sendtoaddress`, `z_shieldcoinbase`, `z_mergetoaddress`, and at the start of the two async operations
     (`asyncrpcoperation_sendmany.cpp:94`, `asyncrpcoperation_shieldcoinbase.cpp:86`).
  4. Extend the test: a wallet with **one** Sapling note sends six times, each right after `generate 1`. It is
     the reproducer: shield mining rewards into one note, then six times `z_sendmany` of 0.1 YEC to an address of the same wallet, wait
     for the operation, `generate 1`, no pause.
- Acceptance: that part of the test gives 6 of 6 successes; the test fails with
  step 1 or step 2 removed; with the notifier held back by a test hook a send answers after about 3 s with
  "insufficient funds" and never with `bad-txns-sapling-duplicate-nullifier`; `wallet_nullifiers.py` and
  `yellowback_attest_wallet.py` pass; in a chain without new blocks the wait returns at once: 100 calls take less than 100 ms in all.
- Reviews: 1, plus a second on locking.
- Risks: the notifier must not take `cs_main` after collecting its state (comment in
  `validationinterface.cpp`), which is why it stores an atomic. Waiting inside `LOCK2(cs_main, cs_wallet)`
  would deadlock. In `z_sendmany`, wait after the parameter checks for a Yugen address and before `LOCK2`.

### CL-21: ycash-dd: a send right after a block
- Repo / base / branch: ycash-dd / `upgrade/pqready` / `b7/notify-lag`
- Goal: the same fix; ycash-dd also lacks the transparent part.
- Depends on: none (same helper name as CL-20) / Can run beside: all.
- Owns files: `src/wallet/wallet.cpp`, `src/validationinterface.{h,cpp}`, `src/wallet/rpcwallet.cpp`,
  `src/wallet/asyncrpcoperation_{sendmany,mergetoaddress}.cpp`,
  `qa/rpc-tests/wallet_spent_notify_lag.py` (new, ported), `qa/pull-tester/rpc-tests.py`.
- Contract provided: `WaitForWalletNotified`, as CL-20.
- Steps: add the coin-set check to `IsSpent` (`wallet.cpp:1374-1389`); steps 1 to 4 of CL-20 at
  `wallet.cpp:1417`, `:1452`, `validationinterface.cpp:77`, `rpcwallet.cpp:533`, `:1111`, `:4425`, `:5018`,
  `:5252`; `asyncrpcoperation_sendmany.cpp:259`. Leave the `YCASH_WR` depth functions alone.
- Acceptance: the ported test, six sends included, passes with this line's start options, and fails without the change.
- Reviews: 1, plus a second on locking. The two node pull requests name each other (shared-defect rule).
- Risks: as CL-20: never wait while holding `cs_main` or `cs_wallet`.
- Note, kogany: not affected by this path. yewd reads the node's blocks itself before each call
  (`yew/yewd/wallet/src/lib.rs:1203-1231`). Run the same six-send loop against yewd in CL-24 to confirm.

### CL-22: lightwalletd-dd and yindex accept the new addresses
- Repo / base / branch: two pull requests: lightwalletd-dd `b7/addresses`; ycash-infra `b7/yindex-addresses`
- Goal: a light wallet can look up multisig and Bonsai coins.
- Depends on: address versions / Can run beside: all.
- Owns files: lightwalletd-dd `frontend/yellowback_addr.go`, `frontend/service.go` (comments),
  `common/yellowback.go`, `frontend/*_test.go`, vectors, `README.md`; ycash-infra
  `yindex/internal/addr/{addr,addr_test,pqvectors_test}.go` and its vectors,
  `charts/ycash-lightwallet/values*.yaml`, `Makefile` (version text).
- Contract used: 00-integration.md §2.6 (versions), N-2; `rpcversion` 15.
- Steps:
  1. Add the plain Bonsai versions and the multisig versions to `pqVersions` (`yellowback_addr.go:55-68`;
     `addr.go:56-69`). `checkTaddress` (`service.go:80-88`) then accepts them. Check the length rule: the
     decoder requires 53 characters and a 32-byte payload.
  2. `KnownRPCVersion` 15 (`common/yellowback.go:72`); `rpcVersionMax` 15 (`values.yaml:52`).
  3. No protocol change, and no change to compact blocks or the transaction parser: an empty scriptSig
     parses (`parser/transaction.go:60`), and the fee check reads prevouts, not scripts (`parser/fee.go:25-29`).
     yindex stores spends by prevout (`yindex/internal/store/store.go:117`).
- Acceptance, to merge: vectors pass in both; on a recorded block with a shared spend (from SS-0's vectors) the later inputs count as
  spent; a YED lookup of a Bonsai or multisig address is **refused**; `rpcversion` 16 and 8 are refused. In CL-24: `GetAddressUtxos` and
  `GetTaddressTxids` answer for both new forms against a beta7 regtest node.
- Reviews: 1. Risks: lightwalletd depends on N-2.

### Readers and small services (CL-23a to CL-23f)
Six small pull requests, CL-23a to CL-23f. They share nothing and can run beside each other and beside every other package.
Common contract for all: the addresses of 00-integration.md §2.6, `pqfeatures` of its §2.5, the vector files of its §2.7.

### CL-23a: inzyght, address labels
- Repo / base / branch: inzyght / `upgrade/yugen` / `b7/addresses`
- Goal: Bonsai and multisig addresses get their right name instead of "Transparent (ECC)".
- Depends on: BZ-1, MS-1 (vectors) / Can run beside: all.
- Owns files: `public/js/yugen.js`, `public/js/main.js`
- Contract used: the common one, and the pool id `pq_multisig` with the scheme row (N-6).
- Steps: 1. `addressKind` (`yugen.js:44-47`) knows only `f` and `s`: add `b` and `k`. 2. The supply rows (`:279-286`). 3. The search
  pattern (`main.js:334`). The indexer needs no change: input addresses come from the node (`src/models/RpcResponses.h:296-299` skips
  the scriptSig), and the miner's address falls back to "unknown" without `addresses` (`src/services/BlockIndexer.cc:1501-1506`).
- Acceptance: each vector address gets its label; a block with an empty scriptSig is indexed; an `ybb…` or `ybk…` string gets **no** label.
- Reviews: 1.
- Risks: this repository has another base branch than the rest.

### CL-23b: ycash-infra, pools page
- Repo / base / branch: ycash-infra / `upgrade/pqready` / `b7/pools-page`
- Goal: the page shows the new pool and the new scheme row.
- Depends on: none (fixture of N-6) / Can run beside: all.
- Owns files: `images/value-pools/index.html`, `images/value-pools/README.md`
- Contract used: N-6: one new id, `pq_multisig`; Bonsai is a row of `pq_by_scheme`.
- Steps: extend `index.html:188-200`, `:410` and the sum rule in `README.md:73`.
- Acceptance: the rows of `pq_by_scheme` add up to `transparent_pq`, and all pools to `transparent`; the page still works with a 6.25 node; an
  unknown id is shown by its name, **not dropped**.
- Reviews: 1.
- Risks: its image workflow runs only from `upgrade/vault` today (TR-12 owns that change).

### CL-23c: ycash-infra, faucet
- Repo / base / branch: ycash-infra / `upgrade/pqready` / `b7/faucet-addresses`
- Goal: the faucet pays the new addresses once they can be used.
- Depends on: RN-7 (same file) / Can run beside: all others.
- Owns files: `images/faucet/faucet.py`, `images/faucet/tests/test_faucet.py`
- Contract used: N-1, N-3.
- Steps: 1. It asks the node (`faucet.py:645-656`), so Bonsai works. A multisig address has no `pqscheme` and would be called
  "transparent": use `pqmultisig` of N-3. 2. Ask `pqfeatures.<feature>.nextblock` before paying.
- Acceptance: tests for both address kinds, before and after `nextblock`; before it the request is **refused** with the height named.
- Reviews: 1.
- Risks: the image must also run against a 6.25 node: no object means "not available".

### CL-23d: chain-viz, readers
- Repo / base / branch: chain-viz / `upgrade/pqready` / `b7/readers`
- Goal: scheme 3 and multisig are recognised and counted.
- Depends on: BZ-1, MS-1 / Can run beside: all.
- Owns files: `src/pq.rs`, `src/pools.rs`, `src/rpc.rs`, `ui/panels/health.js`, tests
- Contract used: the common one; `rpcversion` 15.
- Steps: 1. `pq.rs:60-76`, `:223-243`: scheme 3, the multisig script and its scriptSig. 2. `pools.rs:17`: the id. 3. `rpc.rs:556-558` and
  `health.js`: version 15. A shared group's later inputs carry no bytes and need no change (`block_pq_bytes`, `:246-262`).
- Acceptance: byte counts of vector blocks are right; versions 8 and 16 are **refused** by the health check.
- Reviews: 1.
- Risks: not planned: showing `pqcoinbase`; the read-only gate keeps `getblocktemplate` out (README, "rpcversion").

### CL-23e: yolo, payout addresses
- Repo / base / branch: yolo / `upgrade/pqready` / `b7/bonsai-payout`
- Goal: a miner can be paid at a Bonsai address; a multisig address is refused clearly.
- Depends on: BZ-1, MS-1 / Can run beside: all.
- Owns files: `src/pairs.rs`, `src/pq.rs`, `src/stratum.rs`, tests
- Contract used: N-1; the node's refusal texts.
- Steps: `pairs.rs:93` and `pq.rs:73` accept schemes 1 and 2 only. Add scheme 3 with its own activation from `nextblock`, treated like Falcon in
  `stratum.rs:106-148`.
- Acceptance, to merge (mock node): a miner at `rqb…` gets a payout output with the vector's script; before `nextblock` and on a node without Bonsai it is
  **refused**; `rqk…` is always **refused**, because a multisig script cannot be a coinbase output in beta7. In CL-24: on regtest a miner at `rqb…` is paid by ycashd and by koganyd with yewd.
- Reviews: 1.
- Risks: a pool's own payout address signs once per reward: advise a custody key or Falcon in the README.

### CL-23f: x402-ycash, pay to Bonsai
- Repo / base / branch: x402-ycash / `upgrade/pqready` / `b7/bonsai-payto`
- Goal: a payee may use a Bonsai address. Nothing else changes.
- Depends on: BZ-1, MS-1 / Can run beside: all.
- Owns files: `packages/ycash/src/tx/address.ts`, `packages/ycash/src/pq/{scheme,script}.ts`, tests
- Contract used: the address versions; `rpcversion` is not read here.
- Steps: extend `address.ts:49-62`, `scheme.ts:10-70`, `script.ts:58-91`. Keep scheme 3 out of `yedKey.ts`, channels and signing.
- Acceptance, to merge: the checker accepts a recorded YEC payment to `rqb…`. In CL-24 one settles on regtest. **Refused** with a clear text: YED to it, a payment **from** a shared or Bonsai input, a multisig
  pay-to address.
- Reviews: 1.
- Risks: `signrawtransaction` must be called without `PQSHARED` (N-5).

No package needed:
- **ycash-pq-paperwallet**: keys are 48-byte seeds of schemes 1 and 2 and do not change; it pins yew
  `16ee998` (`Cargo.toml:18`). Not extended to Bonsai (C-6) or multisig (an address needs other people's
  keys). CL-8b only makes a later re-pin to the live line possible.
- **hawkeye**: does not read `rpcversion` (`README.md:170`); its recipient codec refuses other schemes
  (`crates/hawkeye-core/src/pq.rs:18`, `recipient.rs:126-128`), so a burn to a Bonsai or multisig
  address is not possible, which is right for beta7.
- **ycash-infra `rpcVersion` of kind and EKS**: covered by CL-22.

### CL-24: Joining run on real nodes
- Repo / base / branch: yecwallet-dd `contrib/beta7-regtest/run.py`, yew `scripts/real-run/beta7/` (new files);
  branch `b7/client-run` in both.
- Goal: replace mocks by nodes and prove the wallets agree.
- Depends on: every package above that is in the release, and the node merges / Can run beside: none.
- Owns files: the two new paths above; the fixture files of CL-7 and CL-4 (replaced by recorded answers).
- Contract used: every request N-1 to N-7.
- Steps:
  1. Record the N-1 and N-4 answers of ycash6, ycash-dd and kogany with yewd; replace the fixtures; any
     difference is a defect.
  2. 2-of-3 with keys in YecWallet (ycashd), YEW (light) and yewd: each of the three builds once, the
     other two sign and combine, in every order.
  3. Shared signatures: 1, 10 and 50 coins, both schemes, from YEW, yewd and ycashd: record size, fee and
     signing time (measured), mined by ycash6 and accepted by kogany and ycash-dd.
  4. Bonsai: receive, spend, restore, limit warning.
  5. YecWallet design scenarios 1 to 7. Six quick sends on each node wallet and yewd.
  6. **The node half of the client packages:** CL-13 and CL-19 (2-of-3 with a ycashd wallet; `pq_multisig_spends.json` replayed in yew), CL-18 (same size
     and fee as ycashd; `ycashd_rpc.json` recorded again), CL-22 (both lookups against a beta7 node), CL-23e (a miner paid at `rqb…`), CL-23f (a payment settles). The
     owner of the package fixes what fails.
  (The fast testnet is not part of this package: its wallets are steps 12 and 13 of test-and-release.md T.4.2, in TR-13.)
- Acceptance: all pass on ycash6 and on kogany with yewd; a table of measured sizes replaces §2.5's
  estimates in the release notes; every refusal listed in CL-4, CL-12 and CL-13 was exercised once.
- Reviews: 1 of the evidence.
- Risks: kogany joins with yewd only after the Zakura sync has landed; the ycash6 half is run first.

## 5. Order and file safety

- **Start at once, no contract needed**: CL-1, CL-8a, CL-8b, CL-16, CL-20 (merges after RN-3), CL-21.
- **Start on working names or vectors**: CL-4, CL-7, CL-14 (after CL-7's stubs), CL-22, CL-23a to CL-23f.
- **yew merge order**: CL-8a; CL-8b, then CL-7. CL-16 any time before CL-14's web part. Then CL-9, CL-11, CL-12,
  CL-13, CL-14, CL-15 and CL-17 in any order, since their files do not overlap. Then CL-18, CL-19.
  `core/Cargo.toml` is edited by CL-8b, then CL-7, then one line in CL-11.
- **YecWallet merge order**: CL-1, CL-2, CL-3, CL-4 (its hook), CL-5, CL-6. These share `mainwindow.cpp`, `settings.cpp`,
  `sendtab.cpp` and `controller.cpp`, so they are ordered, not parallel. CL-4 is new files until its hook.
- **The no-deposit rename** also edits yew (`withdraw_only.rs`, `build.rs`, facade) and the faucet. It goes
  before CL-18 and CL-23c. Readers with a fallback must be deployed before the nodes.
- **ycash6 `wallet.cpp` and `rpcwallet.cpp`**: RN-3, CL-20, IN-2b (two visitor arms), IN-8, SS-4. On ycash-dd: CL-21, IN-4b (one arm), IN-9, SS-8.
- **Deploy order**: lightwalletd and yindex, then nodes, then wallets. An old wallet keeps working with a
  new node, since nothing existing changes shape.

## 6. Open decisions

| # | Decision | Recommendation | Blocked until made |
|---|---|---|---|
| CL-D1 | D-1 to D-4 of the activation design: show scheduled features with a countdown; read `getblockchaininfo` first; one "show upcoming" switch per installation, off by default; treat height minus 1 as active | Approve all four. For D-4, YEW already signs for the next block, and the node's own refusals are by next block | CL-2 (CL-1 can start) |
| CL-D2 | Is the YecWallet bundler setting in beta7? Ruling 8 defers bundling and prover speed, not this field | Yes, as CL-6: small, no node change, last in line, droppable | CL-6 only |
| CL-D3 | Decision record Y-W13 says the Yugen engine never takes a seed. May a separate build for ycashd take it, as the shipped engine does today? | Yes (C-1 b). ycashd already hands over the seed in every release, so nothing gets weaker; yewd's build keeps refusing | CL-9, CL-10 |

Settled here without a ruling: C-2 to C-6.

## 7. Joining with the other sections

Done in 00-integration.md:
1. The names of §2.1, N-1, N-3, N-4 and N-6 are those of its §2. No request was declined.
2. These points were checked, answers in its §2 and §3: the maximum k (screens), whether unused keys are revealed (size and
   fee), expiry (CL-4), the scheme letter of the multisig address against `f`, `s` and `b`, coinbase
   eligibility (CL-23e), whether a multisig input may stand beside other inputs, and the shared message
   with a Sapling part.
3. Finding 5 is taken over by bonsai.md §4.6.

## 8. Not verified

- Nothing was built or run. Conflict counts come from trial merges without a checkout.
- That a Bonsai or multisig coin can enter Yugen by a leaf deposit.
- That the new Yugen engine opens a state file of `ab5007fa` (CL-9 tests it).
- ycash-dd's `z_shieldcoinbase` with a post-quantum source.
- kogany's address index for new scripts, and its value-pool ids.
- YEW's Bonsai key setup and signing time in a browser and on a phone.
- That the change of a note mined in the last block is the only cause left after the chain check
  (reasoned from `GetDepthInMainChain`, not reproduced).
