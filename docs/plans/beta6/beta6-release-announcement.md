# Ycash 6.24.0-beta6 and kogany 1.8.0-ycash beta6: release announcement (draft)

*Draft for the release pages (GitHub releases, the ycash.team product pages, the Kogany site).
Every statement here is taken from the beta6 list (wt/beta6-list.md), the pull requests it names and
the release notes of ycash6 (`doc/release-notes/release-notes-6.24.0-beta6.md`) and kogany
(`doc/release-notes/v1.8.0-ycash.beta6.md`); check it again against those notes before it is
published. Copyright (c) 2026 The Ycash developers.*

---

## What beta6 is

Beta6 is the release of **Yugen bundling**. Yugen, the post-quantum shielded pool, has been live
on the public fast testnet since block 513,488 (beta5). Until now every Yugen payment went on chain
as a single 1.41 MB "leaf". With beta6, wallets hand their payments to a **bundler**, which
proves many of them together into one bundle, and miners prefer the bundle. It ships as one
tested set:

- **ycashd 6.24.0-beta6**, the Ycash full node (the Yugen line moves to 6.24.x);
- **koganyd, kogany 1.8.0-ycash beta6**, the Ycash full node in Rust, with `yewd`, its wallet daemon;
- **the yugen-bundler image**, the bundling node the public bundler runs;
- the programs tested with them: the YEW wallets, YecWallet (through its bundled ycashd), the
  yolo pool, lightwalletd, the Inzyght explorer and the x402 library.

It is a beta, for the fast testnet, regtest and devnets. **No Yugen or vault height is set on
mainnet**, and nothing in this release turns either on.

## What changes for users

- **Wallets send to a bundler first.** A Yugen transfer or deposit goes to a bundler; the wallet
  waits for it on chain and falls back to sending the single leaf itself only when no bundler is
  reachable, the bundler drops it, or it is not mined within `-yugenbundlerwait` blocks (default
  8). In ycashd and YecWallet: `yugenbundler=<url>` in `ycash.conf`; in yewd: `-yugenbundler`.
- **Anyone can submit.** The public fast-testnet bundler takes wallet submissions with no
  credential, behind per-client rate, burst and pending limits and a connection limit at the
  proxy. Provers keep their credential.
- **Deposits can be bundled too.** A deposit's inputs are signed so that a bundle can carry it,
  instead of each deposit costing a 1.41 MB block of its own.
- **The explorer shows Yugen.** The fast-testnet explorer shows the Yugen pool, bundles and the
  transfers in them, leaves, deposits and withdrawals, and post-quantum and Yugen addresses, on its
  block, transaction, mempool, address and supply pages.

## What changes for node operators and miners

- **Bundles relay between nodes with their proofs.** A pool mines bundles from its usual node; it
  no longer has to take its templates from the bundler's node. A beta5 node does not accept a
  relayed bundle, so miners should upgrade.
- **One template budget.** A bundle that would not fit beside the coinbase reserve is refused when
  it is submitted, rather than pooled and never mined.
- **`-yugenleafwait=<seconds>`** (ycashd, off by default): a miner may hold a Yugen leaf transfer
  out of its templates for its first seconds, so that its bundle can arrive first. No template
  ever waits for a bundler.
- **`b2verify` in every ycashd package.** System B's root verifier now ships in the package
  (macOS included); its verifying plan (about 6.9 GB) is still a separate download. koganyd needs
  neither binary.
- **No chain restart, no consensus change.** beta5 and beta6 nodes agree on every block.
- **`rpcversion` stays 13.** `yugen_checktransfer` is a new call, used by bundlers.
- An older node given the new options (`-yugenleafwait`, `yugenbundler=`, `yugenbundlerwait=`)
  starts and ignores them.

## CI

- Docs-only changes skip the build and test tiers; every code change, consensus code included,
  still runs the full tier once.
- The nightly tier runs on the Yugen line; the vault line runs weekly.

## Known limits

- A deposit mined inside a bundle does not yet show in the ycashd wallet's balance (its coins stay
  locked; the spend and change are not shown).
- The pool-cap, cap-raise and two-hop-to-Sapling limits of beta5 still apply.
- Yugen, the vault upgrade and Yellowback are proposed, not adopted by the Ycash Foundation, and
  not audited.

## Downloads and verification

ycashd: `ycashd_v6.24.0-beta6_<platform>.tar.gz` (Linux x86_64 and aarch64, macOS aarch64 and
x86_64) with `SHA256SUMS` and its signatures (the ycash-ops sign-release workflow). koganyd:
`koganyd_v1.8.0-ycash.beta6_<platform>.tar.gz`, cosign-signed `SHA256SUMS` and build attestations.
The macOS binaries are not notarized by Apple: clear the quarantine flag before the first run
(`xattr -d com.apple.quarantine <file>`); the release's own signatures are the trust anchor.
