# Release trains

## In plain words

A new version of the Ycash node is only tested together with the programs around it: the wallets,
the light-wallet server, the mining pool, the chain visualizer, the agent-payment library and the
bridge attestor. Each file here is the list of exactly which version (which commit) of each of them
one node release was tested with. It is written before the release is tagged, checked by CI, and
read by the release-candidate qualification ([`qualify/`](../qualify/README.md), beside this
directory), so "tested together" always means the same set of commits.

## The file

One file per release, `releases/v<version>.yaml` (testnet plan §5.4), in the flat shape of
`repos.yaml`: an unindented `section:` line, then two-space `key: value` fields; a trailing
`# comment` is ignored; nothing else is allowed. `none` marks a value that is not set yet.

```yaml
release:
  version: 6.22.0-rc1        # 6.22.N, 6.22.N-rcM or 6.22.N-betaM
  rpcversion: 9              # the node's YELLOWBACK_RPC_VERSION
  workspace: <40-hex>        # the workspace commit whose spec and contract copies the clients carry
testnet:
  fast-vault-height: 510400  # testnet-yb-fast's UPGRADE_VAULT height
  fast-set-id: <64-hex>      # its YED attestor set, from its launch ceremony
  slow-vault-height: none    # testnet-yb-slow: set by its first rc (T-15)
  slow-set-id: none          # created after slow's activation; a later rc names it
  bundle-height: none        # H_B of the state bundle the release pins
ycash6:
  commit: <40-hex>
  tag: v6.22.0-rc1
ycash-dd:
  commit: <40-hex>
  tag: vault-params/v6.22.0-rc1
librustzcash6:
  commit: <40-hex>
lightwalletd-dd:
  commit: <40-hex>
yecwallet-dd:
  commit: <40-hex>
yew:
  commit: <40-hex>
yolo:
  commit: <40-hex>
chain-viz:
  commit: <40-hex>
x402-ycash:
  commit: <40-hex>
hawkeye:
  commit: <40-hex>
wyec:
  commit: <40-hex>
```

Every component is required. **The Yugen line** (release 6.23 and later, ycash6 `upgrade/yugen`;
`releases/v6.24.0-beta6.yaml`) names a different set: `ycash-dd` leaves it (it carries no Yugen) and
`kogany` (with `tag: v<its version>-ycash.<the release's stage>`, e.g. `v1.8.0-ycash.beta6`),
`zakura-common-ycash` and `yugen-bundler` (the bundler image's source commit) join it; `rpcversion`
is 12 or later. `check --online` takes each commit on its repository's `upgrade/yugen` (or `repos.yaml`'s branch where it has none; yugen-bundler, outside `repos.yaml`, by its URL), checks the ycash6 and kogany tags, the RPC version constants of both nodes and ycash6's contract copy, the crate-fork revs pinned in their `Cargo.toml`, and hawkeye's wyec pin. After 6.25.0-beta6 it also runs the workspace generator's check for the train's `rpcversion` and refuses a contract or spec copy that is behind, differs or is skipped: `yecwallet-dd`, `lightwalletd-dd`, `kogany` and both C++ nodes. `ycash-dd`, which the train does not name, is read at its tag `vault-params/v<version>`, or at its branch tip before that tag exists; run the check again after tagging. Trains up to 6.25.0-beta6 are not compared: they were released without it.

**The PQREADY line** (release 6.25 and later, `upgrade/pqready`; `releases/v6.25.0-beta6.yaml`) follows
the Yugen line's rules with its commits on `upgrade/pqready` (yugen-bundler, which has no `upgrade/pqready`, on its `upgrade/yugen`), and its `testnet:` section carries three
more keys, required from 6.25 and unknown before: `fast-pq-step1-height`, `fast-pq-step2-height` and
`fast-sapling-nd-height` (PQ-D29: the coinbase rule's two steps and Sapling no-deposit W, compiled into
both live nodes, release checklist RC-2). Sapling no-deposit was called withdraw-only up to 6.25.0-beta6: a train up to
that version has the last key under its old name, `fast-sapling-wo-height`, and a later train with the old key is refused. Each is a height or `none`; step 1 < step 2 <= W, and a later
height never appears without the earlier ones. The online check does not compare them with the nodes'
compiled parameters.

**After 6.25.0-beta6** (`releases/v6.25.0-beta7.yaml`, rpcversion 15) `testnet:` carries two more required keys:
`fast-pq-use-height`, testnet-yb-fast's first-use height of the post-quantum features (`nPQFeaturesUseHeight`), and
`fast-peer-minimum`, the peer protocol version asked from it (`nPQFeaturesProtocolVersion`); each a number or `none`,
set together. `check --online` compares both with what ycash6's `qa/yellowback-vault-params.py extract` and kogany's
`qa/kogany_vault_params.py` read at the train's commits, and the use height with yew's testnet row in
`core/src/params.rs` (`pq_first_use_height`); a difference is refused. `yugen-bundler` must name `image:`, the bundler
image as `[name@]sha256:<64 hex>`.

A train may be written ahead as a **skeleton**: any value but
`release.version` and the tags may be the literal `placeholder` (`releases/v6.22.0-beta3.yaml` is
one). The check passes a skeleton's shape and does not go online; `pins`, and so the qualification,
refuses it until every placeholder is filled in. The testnet values follow the node's own release rules for the stage
(`qa/yellowback-vault-params.py` on both node lines): an rc names testnet-yb-fast's height and set;
a set never appears without its height; a final release names both `yb` networks.

## The check

`make release-train-check` (CI: `workspace-check.yml`, job `release-train`) runs
`scripts/release-train.py check --online` on every train:

- every commit is on its repository's `upgrade/vault`;
- `ycash6`'s and `ycash-dd`'s tags, once they exist, name the train's commits;
- the node lines' `YELLOWBACK_RPC_VERSION` and every client contract copy state the train's `rpcversion`;
- the clients' contract copies match the node's, by the workspace's own `scripts/extract_spec.py`
  at `release.workspace` (the `make spec-check` logic for that rpcversion's line);
- hawkeye fetches the train's wyec commit.

`scripts/release-train.py pins releases/v<version>.yaml` prints the train as `TRAIN_*` lines. That
is how the qualification (`qualify/rc-qualify.sh train`) takes its pins, in place of the push tier's
`YOLO_COMMIT`, `CHAINVIZ_COMMIT`, `LWD_COMMIT` and `YB_WORKSPACE_COMMIT`.

## Order

1. The ceremony and the node's release parameters are done; the commits are known.
2. Add `releases/v<version>.yaml` here by pull request; the check passes (tags may not exist yet).
3. Tag ycash-dd `vault-params/v<version>`, then ycash6 `v<version>`, on those commits.
   ycash6's release workflow drafts the release. Then dispatch this repository's `rc-qualify`
   with this file as its `train` input ([`qualify/README.md`](../qualify/README.md)); the record
   names the train's commits and the harness commit that ran.
