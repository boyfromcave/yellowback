#!/usr/bin/env python3
"""The release train: every component of a Ycash Yellowback (YED) node release at one named commit.

In plain words: a release candidate of the node is only tested together with the programs around it
(the wallets, the light-wallet server, the pool, the visualizer, the bridge attestor). This file is
the list of exactly which version of each of them the candidate was tested with, and the checker
makes sure the list is real: every commit exists on its repository's main line, the clients carry
the same RPC contract as the node, and everything states the same RPC version.

  scripts/release-train.py check [--online] [FILE ...]   validate trains (default: releases/v*.yaml)
  scripts/release-train.py pins FILE                      print the train as KEY=VALUE lines (rc-qualify)

A train is a SKELETON while any value is the literal `placeholder` (any field but release.version
and the tags may be one): it is written ahead of the release so the run's shape is visible, `check` passes its shape and never goes online, and `pins` refuses it, so the
qualification harness (the workspace's qualify/) cannot run against a train that is not filled in.

Testnet plan §5.4. One file per release, releases/v<version>.yaml, in the flat shape of repos.yaml
(unindented `section:` lines, two-space `key: value` fields, `# comment`s stripped, nothing else):

  release:        version (6.22.N, 6.22.N-rcM or 6.22.N-betaM), rpcversion (the node's
                  YELLOWBACK_RPC_VERSION), workspace (the workspace commit whose generated spec and
                  contract copies the clients carry)
  testnet:        fast-vault-height, fast-set-id, slow-vault-height, slow-set-id, bundle-height
                  (H_B of the state bundle the release pins); `none` when not set. From 6.25 also
                  fast-pq-step1-height, fast-pq-step2-height, fast-sapling-nd-height (PQ-D29;
                  step 1 < step 2 <= W, a height or `none`; up to 6.25.0-beta6 the last
                  one is named fast-sapling-wo-height). After 6.25.0-beta6 also
                  fast-pq-use-height and fast-peer-minimum (testnet-yb-fast's first-use height of the
                  post-quantum features and the peer version asked from it; a number or `none`, together)
  <component>:    commit (40 hex); yugen-bundler after 6.25.0-beta6 also image ([name@]sha256:<64 hex>);
                  for ycash6 / ycash-dd also tag (v<version> /
                  vault-params/v<version>). Components: every repository of repos.yaml that a release
                  is qualified with (COMPONENTS below); each must be present.

`check` (offline) validates the shape: every field present and well formed, the file named after its
version, tags matching the version, a final release naming both testnet-yb networks. `check --online`
also clones each component (commit graph only, plus the few files read) and checks:
  - every commit is on that repository's upgrade/vault (repos.yaml `branch`) or one of its release/*
    branches, and nowhere else;
  - a tag, when it already exists, names the train's commit (a train is written before the tag);
  - rpcversion: the node lines' YELLOWBACK_RPC_VERSION and every client contract copy's top-level
    "rpcversion" equal the train's;
  - the contract copies: the workspace at `workspace` runs its scripts/extract_spec.py check for
    that rpcversion's line against ycash-dd, ycash6, yecwallet-dd and lightwalletd-dd at their
    train commits (the `make spec-check` logic). A Yugen- or PQREADY-line train after 6.25.0-beta6: kogany's copies
    too, ycash-dd at its tag vault-params/v<version> (else its branch tip), and a skipped copy is refused;
  - after 6.25.0-beta6: fast-pq-use-height and fast-peer-minimum equal what ycash6's and kogany's params tools
    read at their train commits, and the use height is yew's testnet first-use height (core/src/params.rs);
  - hawkeye's pinned wyec commit (eth/tools/fetch-wyec.sh WYEC_COMMIT) is the train's wyec commit.

`pins` prints TRAIN_<SECTION>_<KEY>=<value> lines (upper case, '-' as '_'), every value validated,
for the qualification (qualify/rc-qualify.sh train) to read in place of the push tier's YOLO_COMMIT /
CHAINVIZ_COMMIT / LWD_COMMIT / YB_WORKSPACE_COMMIT env pins. Python 3 standard library and git only.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS_FILE = os.environ.get("REPOS_FILE") or os.path.join(ROOT, "repos.yaml")
RELEASES = os.path.join(ROOT, "releases")
# The workspace repository itself (not in repos.yaml: it is the manifest's own home).
WORKSPACE_URL = os.environ.get("RELEASE_TRAIN_WORKSPACE_URL") or "https://github.com/boyfromcave/yellowback.git"

# Components a node release is qualified with (testnet plan §5.4), in the order they are reported.
COMPONENTS = ("ycash6", "ycash-dd", "librustzcash6", "lightwalletd-dd", "yecwallet-dd", "yew", "yolo",
              "chain-viz", "x402-ycash", "hawkeye", "wyec")
TAGGED = {"ycash6": "v{version}", "ycash-dd": "vault-params/v{version}"}
# The Yugen line (6.23 and later, ycash6 upgrade/yugen; beta6 list): ycash-dd carries no Yugen, so it
# leaves the train, and kogany (the third node line, released as koganyd), its crate fork and the
# bundler join it. kogany's tag is v<its own version>-ycash.<the release's stage>, e.g.
# v1.8.0-ycash.beta6 beside 6.24.0-beta6; a point release may add `.<m>` (v1.8.0-ycash.beta6.1 beside
# 6.24.1-beta6, kogany's own guard accepts the form). `check --online` takes each component's commit on its
# upgrade/yugen branch where the repository has one, else on repos.yaml's branch (check_online_yugen).
YUGEN_MINOR = 23
YUGEN_DROPPED = ("ycash-dd",)
YUGEN_RPC = (12, 13, 14, 15) # the Yugen line's YELLOWBACK_RPC_VERSION (= YUGEN_RPC_VERSION); 14 and 15 are the PQREADY line's (6.25.0-beta6, -beta7)
YUGEN_COMPONENTS = ("kogany", "zakura-common-ycash", "yugen-bundler")
YUGEN_BRANCH = "upgrade/yugen"
# The PQREADY line (6.25 and later; docs/plans/pqready/pqready-plan.md PQ-D16, PQ-D21): the Yugen line's train rules,
# with its commits on upgrade/pqready in place of upgrade/yugen.
PQREADY_MINOR = 25
PQREADY_BRANCH = "upgrade/pqready"
# Not in repos.yaml (a Yugen repository outside the workspace): where check --online finds it.
YUGEN_URLS = {"yugen-bundler": "https://github.com/boyfromcave/yugen-bundler.git"}
# The Yugen line's RPC version constants (all equal to release.rpcversion at the cut).
YUGEN_RPC_SOURCES = {
    "ycash6": [("src/rpc/yellowback.cpp", r"static const int YELLOWBACK_RPC_VERSION\s*=\s*(\d+)\s*;"),
               ("src/rpc/yugen.cpp", r"static const int YUGEN_RPC_VERSION\s*=\s*(\d+)\s*;")],
    "kogany": [("crates/kogany-rpc/src/yugen.rs", r"pub const YUGEN_RPC_VERSION: i64 = (\d+);")],
}
# From 6.25 also kogany's yed_* constant (the 6.24 releases shipped it at 11 beside YUGEN_RPC_VERSION 13).
PQREADY_RPC_SOURCES = dict(YUGEN_RPC_SOURCES, kogany=YUGEN_RPC_SOURCES["kogany"] + [
    ("crates/kogany-rpc/src/yed/mod.rs", r"pub const YED_RPC_VERSION: i64 = (\d+);")])
# The crate forks pinned by exact rev in a node's Cargo.toml: (node, fork, repository URL fragment).
YUGEN_CRATE_PINS = [("ycash6", "librustzcash6", "boyfromcave/librustzcash6"),
                    ("kogany", "zakura-common-ycash", "boyfromcave/zakura-common-ycash")]
YUGEN_TAGGED = {"kogany": re.compile(r"^v\d+\.\d+\.\d+-ycash\.(?P<stage>(?:rc|beta)[1-9]\d*)(?:\.[1-9]\d*)?$")}
SECTIONS = {
    "release": ("version", "rpcversion", "workspace"),
    "testnet": ("fast-vault-height", "fast-set-id", "slow-vault-height", "slow-set-id", "bundle-height"),
}
# The PQREADY line's fast-testnet heights (6.25 and later; pqready plan PQ-D29, release checklist RC-2): the
# coinbase rule's step 1 and step 2 and Sapling no-deposit (W), compiled into both live nodes. Required in
# the testnet section of a 6.25-or-later train, unknown before it; each a height or `none`, and in order
# step 1 < step 2 <= W, a later one only with the earlier ones. Sapling no-deposit was called withdraw-only up to
# 6.25.0-beta6: a train up to that version has W under the old key, a later one under the new key, never both
# (pqready_testnet).
PQREADY_STEPS = ("fast-pq-step1-height", "fast-pq-step2-height")
SAPLING_W_KEY, SAPLING_W_KEY_OLD = "fast-sapling-nd-height", "fast-sapling-wo-height"
SAPLING_W_KEY_OLD_LAST = "6.25.0-beta6"
# After 6.25.0-beta6 (6.25.0-beta7's post-quantum features, R12): testnet-yb-fast's first-use height of the features
# (nPQFeaturesUseHeight; kogany PQ_FEATURES_USE_HEIGHT_FAST; yew pq_first_use_height) and the peer protocol version asked
# from it (nPQFeaturesProtocolVersion; kogany PQ_FEATURES_PROTOCOL_VERSION_FAST). Each a number or `none`, the minimum
# only with the height. check --online compares both with the nodes' params tools and yew's height table.
PQ_FEATURES_KEYS = ("fast-pq-use-height", "fast-peer-minimum")
# The bundler image, required (the ruling of 2026-12-15: the train names it), from the same release on.
BUNDLER_IMAGE = re.compile(r"^(?:[a-z0-9][a-z0-9./_-]*(?::[A-Za-z0-9_.-]+)?@)?sha256:[0-9a-f]{64}$")
YCASH6_PARAMS_TOOL = "qa/yellowback-vault-params.py"
KOGANY_PARAMS_TOOL, KOGANY_PARAMS_SOURCE = "qa/kogany_vault_params.py", "crates/zakura-chain/src/parameters/ycash.rs"
YEW_PARAMS_SOURCE = "core/src/params.rs"
# rpcversion -> the extract_spec.py check of that line (scripts/extract_spec.py THE ... LINE).
SPEC_MODE = {5: "--check-upgrade", 6: "--check-in-term", 7: "--check-quantum", 8: "--check-fees", 9: "--check-prefix", 10: "--check-beta3", 11: "--check-beta4"}
# Where each spec repository keeps what extract_spec.py reads, and its override variable.
SPEC_TREES = {
    "ycash-dd": ("EXTRACT_SPEC_NODE_DIR", ["doc", "src/rpc"]),   # src/rpc: YELLOWBACK_RPC_VERSION, the title bridge's evidence
    "ycash6": ("EXTRACT_SPEC_NODE6_DIR", ["doc", "src/rpc"]),
    "yecwallet-dd": ("EXTRACT_SPEC_WALLET_DIR", ["docs"]),
    "lightwalletd-dd": ("EXTRACT_SPEC_LWD_DIR", ["testdata"]),
}
CLIENT_CONTRACTS = {
    "ycash-dd": "doc/yellowback-rpc-contract.json",
    "ycash6": "doc/yellowback-rpc-contract.json",
    "yecwallet-dd": "docs/yellowback-rpc-contract.json",
    "lightwalletd-dd": "testdata/yellowback/contract.json",
}
# The Yugen and PQREADY lines: rpcversion -> the extract_spec.py check, the trees it reads (SPEC_TREES and kogany's)
# and every copy it must report as compared: extract_spec.py exits 0 when it skips a tree, the train does not.
# Trains up to YUGEN_SPEC_FREE_LAST were released without this comparison and stay as they are.
YUGEN_SPEC_MODE = {12: "--check-yugen", 13: "--check-freemove", 14: "--check-pqready", 15: "--check-beta7"}
YUGEN_SPEC_TREES = dict(SPEC_TREES, kogany=("EXTRACT_SPEC_KOGANY_DIR", ["doc", "crates/kogany-rpc"]))
YUGEN_SPEC_COPIES = {
    "ycash-dd": ("doc/yellowback-spec.md", "doc/yellowback-rpc-contract.json"),
    "ycash6": ("doc/yellowback-spec.md", "doc/yellowback-rpc-contract.json"),
    "yecwallet-dd": ("docs/yellowback-rpc-contract.json",),
    "lightwalletd-dd": ("testdata/yellowback/contract.json",),
    "kogany": ("doc/yellowback-spec.md", "doc/yellowback-rpc-contract.json", "doc/vault-rpc-contract.json"),
}
YUGEN_SPEC_FREE_LAST = "6.25.0-beta6"
NODE_RPC_SOURCE = "src/rpc/yellowback.cpp"
HAWKEYE_WYEC_PIN = "eth/tools/fetch-wyec.sh"

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
VERSION = re.compile(r"^6\.(?P<minor>2[2-9])\.(?P<patch>\d+)(?:-(?P<stage>rc|beta)(?P<n>[1-9]\d*))?$")
HEIGHT = re.compile(r"^[1-9]\d{0,8}$")
# A value not known yet in a skeleton train (see the module doc); never allowed in these fields.
PLACEHOLDER = "placeholder"
NEVER_PLACEHOLDER = {("release", "version")} | {(name, "tag") for name in list(TAGGED) + list(YUGEN_TAGGED)}


class TrainError(Exception):
    pass


def yugen_line(train):
    """True for a train of the Yugen line (release.version 6.23 or later)."""
    m = VERSION.match((train.get("release") or {}).get("version") or "")
    return bool(m) and int(m.group("minor")) >= YUGEN_MINOR


def line_branch(train):
    """The integration branch a Yugen-line train's commits are looked for on: upgrade/pqready from 6.25, else upgrade/yugen."""
    m = VERSION.match((train.get("release") or {}).get("version") or "")
    return PQREADY_BRANCH if m and int(m.group("minor")) >= PQREADY_MINOR else YUGEN_BRANCH


def pqready_line(train):
    """True for a train of the PQREADY line (release.version 6.25 or later)."""
    m = VERSION.match((train.get("release") or {}).get("version") or "")
    return bool(m) and int(m.group("minor")) >= PQREADY_MINOR


def version_order(version):
    """A release version as a sortable tuple: beta before rc before the final release."""
    m = VERSION.match(version)
    return (int(m.group("minor")), int(m.group("patch")), {"beta": 0, "rc": 1, None: 2}[m.group("stage")], int(m.group("n") or 0))


def pqready_testnet(version):
    """The PQREADY line's testnet keys, in their height order, for a train of this version."""
    old = version_order(version) <= version_order(SAPLING_W_KEY_OLD_LAST)
    return PQREADY_STEPS + (SAPLING_W_KEY_OLD if old else SAPLING_W_KEY,)


def features_line(train):
    """True for a train after 6.25.0-beta6 (the post-quantum features' testnet keys, the required bundler image)."""
    v = (train.get("release") or {}).get("version") or ""
    return pqready_line(train) and version_order(v) > version_order(SAPLING_W_KEY_OLD_LAST)


def sections(train):
    """The fixed sections and their keys for this train: the testnet section gains pqready_testnet() from 6.25,
    and PQ_FEATURES_KEYS after 6.25.0-beta6."""
    if not pqready_line(train):
        return SECTIONS
    extra = PQ_FEATURES_KEYS if features_line(train) else ()
    return dict(SECTIONS, testnet=SECTIONS["testnet"] + pqready_testnet(train["release"]["version"]) + extra)


def components(train):
    """The components the train must name: the vault line's, or the Yugen line's."""
    if not yugen_line(train):
        return COMPONENTS
    return tuple(n for n in COMPONENTS if n not in YUGEN_DROPPED) + YUGEN_COMPONENTS


def tagged(train):
    return {n: p for n, p in TAGGED.items() if n in components(train)}


def parse_flat(text, where):
    """The repos.yaml shape: {section: {key: value}}; anything else is an error, never ignored."""
    out, section = {}, None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9][A-Za-z0-9_./-]*):\s*(#.*)?$", line)
        if m:
            section = m.group(1)
            if section in out:
                raise TrainError("%s:%d: section %s twice" % (where, n, section))
            out[section] = {}
            continue
        m = re.match(r"^  ([a-z][a-z0-9-]*):\s*(\S.*?)?\s*$", line)
        if not m or section is None:
            raise TrainError("%s:%d: not `section:` or `  key: value`: %r" % (where, n, raw))
        key, value = m.group(1), re.sub(r"\s+#.*$", "", m.group(2) or "").strip()
        if key in out[section]:
            raise TrainError("%s:%d: %s.%s twice" % (where, n, section, key))
        out[section][key] = value
    return out


def repos():
    with open(REPOS_FILE, encoding="utf-8") as fh:
        return parse_flat(fh.read(), os.path.basename(REPOS_FILE))


def placeholders(train):
    """The fields of a skeleton train still set to `placeholder`, as section.key (empty: a full train)."""
    return ["%s.%s" % (section, key) for section, fields in train.items() for key, value in fields.items()
            if value == PLACEHOLDER]


def validate(train, filename=None):
    """Offline shape checks; returns the list of problems (empty when the train is well formed).
    A `placeholder` value passes its field's check (a skeleton); placeholders() lists them."""
    problems = []
    for section, fields in train.items():
        for key, value in fields.items():
            if value == PLACEHOLDER and (section, key) in NEVER_PLACEHOLDER:
                problems.append("%s.%s cannot be a placeholder" % (section, key))
    # Checked as if filled in: a placeholder stands for a well-formed value.
    train = {section: {key: (None if value == PLACEHOLDER else value) for key, value in fields.items()}
             for section, fields in train.items()}
    for section, keys in sections(train).items():
        got = train.get(section)
        if got is None:
            problems.append("missing section %s" % section)
            continue
        for key in keys:
            if key not in got:
                problems.append("missing %s.%s" % (section, key))
        for key in sorted(set(got) - set(keys)):
            problems.append("unknown field %s.%s" % (section, key))
    comps = components(train)
    for name in comps:
        got = train.get(name)
        if got is None:
            problems.append("missing component %s" % name)
            continue
        want = {"commit", "tag"} if name in TAGGED or name in YUGEN_TAGGED else {"commit"}
        if name == "yugen-bundler" and features_line(train):
            want = want | {"image"}   # required after 6.25.0-beta6 (the ruling of 2026-12-15)
        for key in sorted(want - set(got)):
            problems.append("missing %s.%s" % (name, key))
        if "image" in want and got.get("image") is not None and not BUNDLER_IMAGE.match(got["image"]):
            problems.append("yugen-bundler.image is not an image with a sha256 digest: %r" % got["image"])
        for key in sorted(set(got) - want):
            problems.append("unknown field %s.%s" % (name, key))
        if got.get("commit") is not None and not HEX40.match(got["commit"]):
            problems.append("%s.commit is not a full 40-hex commit: %r" % (name, got["commit"]))
    for section in sorted(set(train) - set(SECTIONS) - set(comps)):
        problems.append("unknown section %s" % section)
    if problems:
        return problems
    rel, net = train["release"], train["testnet"]
    version = rel["version"]
    if version is None or not VERSION.match(version):
        problems.append("release.version %r is not a 6.22.x (or, the Yugen line, 6.23.x or later) release version" % version)
    if version is None:
        return problems
    rpcs = sorted(SPEC_MODE) + list(YUGEN_RPC) if yugen_line(train) else sorted(SPEC_MODE)
    if rel["rpcversion"] is not None and (not re.match(r"^[1-9]\d*$", rel["rpcversion"])
                                          or int(rel["rpcversion"]) not in rpcs):
        problems.append("release.rpcversion %r is not one of %s" % (rel["rpcversion"], rpcs))
    if rel["workspace"] is not None and not HEX40.match(rel["workspace"]):
        problems.append("release.workspace is not a full 40-hex commit: %r" % rel["workspace"])
    for key in ("fast-vault-height", "slow-vault-height", "bundle-height"):
        if net[key] not in ("none", None) and not HEIGHT.match(net[key]):
            problems.append("testnet.%s is not a height or none: %r" % (key, net[key]))
    if pqready_line(train):
        bad = False
        keys = pqready_testnet(version)
        for key in keys:
            if net[key] not in ("none", None) and not HEIGHT.match(net[key]):
                problems.append("testnet.%s is not a height or none: %r" % (key, net[key]))
                bad = True
        # step 1 < step 2 <= W; a later height only with the earlier ones (a placeholder stands for a height).
        if not bad:
            for earlier, later in zip(keys, keys[1:]):
                if net[later] != "none" and net[earlier] == "none":
                    problems.append("testnet.%s without testnet.%s" % (later, earlier))
            s1, s2, w = (net[k] for k in keys)
            if s1 not in ("none", None) and s2 not in ("none", None) and not int(s1) < int(s2):
                problems.append("testnet.fast-pq-step1-height %s is not below testnet.fast-pq-step2-height %s" % (s1, s2))
            if s2 not in ("none", None) and w not in ("none", None) and not int(s2) <= int(w):
                problems.append("testnet.fast-pq-step2-height %s is above testnet.%s %s" % (s2, keys[2], w))
    if features_line(train):
        use, floor = (net[k] for k in PQ_FEATURES_KEYS)
        for key in PQ_FEATURES_KEYS:
            if net[key] not in ("none", None) and not HEIGHT.match(net[key]):
                problems.append("testnet.%s is not a number or none: %r" % (key, net[key]))
        if (use == "none") != (floor == "none") and None not in (use, floor):
            problems.append("testnet.fast-pq-use-height and testnet.fast-peer-minimum are set together or not at all")
    for key in ("fast-set-id", "slow-set-id"):
        if net[key] not in ("none", None) and not (HEX64.match(net[key]) and set(net[key]) != {"0"}):
            problems.append("testnet.%s is not a 64-hex set id or none: %r" % (key, net[key]))
    # The node's own R7 for the testnet (qa/yellowback-vault-params.py): a set only with its height;
    # fast is launched by every rc and final release; a final release names slow's set too.
    for net_name in ("fast", "slow"):
        if net["%s-set-id" % net_name] != "none" and net["%s-vault-height" % net_name] == "none":
            problems.append("testnet.%s-set-id without testnet.%s-vault-height" % (net_name, net_name))
    stage = "beta" if "-beta" in version else "rc" if "-rc" in version else "final"
    if stage in ("rc", "final") and "none" in (net["fast-vault-height"], net["fast-set-id"]):
        problems.append("an %s names testnet-yb-fast's vault height and set id" % stage)
    if stage == "final" and "none" in (net["slow-vault-height"], net["slow-set-id"]):
        problems.append("a final release names testnet-yb-slow's vault height and set id")
    for name, pattern in tagged(train).items():
        if train[name]["tag"] != pattern.format(version=version):
            problems.append("%s.tag must be %s" % (name, pattern.format(version=version)))
    for name, pattern in YUGEN_TAGGED.items():
        if name in comps:
            m = pattern.match(train[name]["tag"] or "")
            want = version.split("-", 1)[1] if "-" in version else None
            if not m or (want is not None and m.group("stage") != want) or (want is None):
                problems.append("%s.tag must be v<version>-ycash.%s[.<m>]" % (name, want or "<stage>"))
    if filename is not None and os.path.basename(filename) != "v%s.yaml" % version:
        problems.append("the file of release %s is releases/v%s.yaml" % (version, version))
    return problems


def load(path):
    with open(path, encoding="utf-8") as fh:
        train = parse_flat(fh.read(), path)
    problems = validate(train, path)
    if problems:
        raise TrainError("%s:\n  %s" % (path, "\n  ".join(problems)))
    return train


def pins(train):
    lines = []
    for section in list(SECTIONS) + list(components(train)):
        for key, value in train[section].items():
            lines.append("TRAIN_%s_%s=%s" % (section.upper().replace("-", "_"), key.upper().replace("-", "_"), value))
    return lines


# ------------------------------------------------------------------------------------------- online

def git(*args, cwd=None, check=True):
    proc = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True, text=True,
                          env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    if check and proc.returncode != 0:
        raise TrainError("git %s: %s" % (" ".join(args), proc.stderr.strip()[-400:]))
    return proc


class Remote:
    """One component: its commit graph (tree:0 partial clone of the branch) and lazily read files."""

    def __init__(self, name, url, branch, scratch, extra=()):
        self.name, self.url, self.branch = name, url, branch
        self.dir = os.path.join(scratch, name + ".git")
        # A Yugen repository may have only an extra branch (yugen-bundler: upgrade/yugen alone, no upgrade/pqready).
        if extra and git("ls-remote", "--exit-code", url, "refs/heads/" + branch, check=False).returncode != 0:
            for b in extra:
                if b != branch and git("ls-remote", "--exit-code", url, "refs/heads/" + b, check=False).returncode == 0:
                    self.branch = branch = b
                    break
        git("clone", "-q", "--bare", "--filter=tree:0", "--single-branch", "--branch", branch, url, self.dir)
        # A release branch counts too (one rule with the qualification's proving run): release/*.
        git("fetch", "-q", "--filter=tree:0", "origin", "+refs/heads/release/*:refs/heads/release/*", cwd=self.dir)
        # Further branches that count (the Yugen line's upgrade/yugen beside repos.yaml's branch).
        self.extra = []
        for b in extra:
            if b != branch and git("ls-remote", "--exit-code", url, "refs/heads/" + b, check=False).returncode == 0:
                git("fetch", "-q", "--filter=tree:0", "origin", "+refs/heads/%s:refs/heads/%s" % (b, b), cwd=self.dir)
                self.extra.append(b)

    def branches(self):
        out = git("for-each-ref", "--format=%(refname)", "refs/heads/release/", cwd=self.dir).stdout.split()
        return ["refs/heads/" + b for b in self.extra + [self.branch]] + sorted(out)

    def on_branch(self, commit):
        """True when COMMIT is on the repository's branch (upgrade/vault) or on one of its release/* branches."""
        if git("cat-file", "-e", commit + "^{commit}", cwd=self.dir, check=False).returncode != 0:
            return False
        return any(git("merge-base", "--is-ancestor", commit, ref, cwd=self.dir, check=False).returncode == 0
                   for ref in self.branches())

    def tag_commit(self, tag):
        out = git("ls-remote", self.url, "refs/tags/%s" % tag, "refs/tags/%s^{}" % tag).stdout.split("\n")
        found = dict(reversed(line.split("\t")) for line in out if "\t" in line)
        return found.get("refs/tags/%s^{}" % tag) or found.get("refs/tags/%s" % tag)

    def show(self, commit, path):
        proc = git("show", "%s:%s" % (commit, path), cwd=self.dir, check=False)
        return proc.stdout if proc.returncode == 0 else None

    def materialize(self, commit, paths, dest):
        """A sparse working tree of PATHS at COMMIT (for extract_spec.py)."""
        git("clone", "-q", "--filter=blob:none", "--no-checkout", "--sparse", "--depth", "1",
            "--single-branch", "--branch", self.branch, self.url, dest)
        git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", commit, cwd=dest)
        git("sparse-checkout", "set", *paths, cwd=dest)
        git("checkout", "-q", "--detach", commit, cwd=dest)
        return dest


def node_rpcversion(text):
    m = re.search(r"static const int YELLOWBACK_RPC_VERSION\s*=\s*(\d+)\s*;", text or "")
    return int(m.group(1)) if m else None


def contract_rpcversion(text):
    try:
        value = json.loads(text or "").get("rpcversion")
    except (ValueError, AttributeError):
        return None
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def wyec_pin(text):
    m = re.search(r"^WYEC_COMMIT=([0-9a-f]{40})\s*$", text or "", flags=re.M)
    return m.group(1) if m else None


def spec_check(workspace_dir, mode, trees):
    """Run the workspace's extract_spec.py at the train's workspace commit; returns (ok, output)."""
    env = dict(os.environ)
    env.update(trees)
    proc = subprocess.run([sys.executable, os.path.join(workspace_dir, "scripts", "extract_spec.py"), mode],
                          capture_output=True, text=True, env=env, cwd=workspace_dir)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def paired_ycash_dd(train, scratch, log):
    """(Remote, commit) of the ycash-dd that goes with a Yugen-line train, which does not name it: its pairing tag
    vault-params/v<version>, or before that tag exists the tip of the line's branch. lightwalletd-dd's contract copy
    is ycash-dd's, so the comparison needs it."""
    entry = repos().get("ycash-dd") or {}
    if not entry.get("url") or not entry.get("branch"):
        raise TrainError("ycash-dd: no url/branch in repos.yaml")
    lb = line_branch(train)
    remote = Remote("ycash-dd", entry["url"], entry["branch"], scratch, extra=(lb,))
    tag = TAGGED["ycash-dd"].format(version=train["release"]["version"])
    commit = remote.tag_commit(tag)
    if commit is None:
        branch = lb if lb in remote.extra else remote.branch
        commit = git("rev-parse", "refs/heads/" + branch, cwd=remote.dir).stdout.strip()
        log("note %-20s %s is not tagged yet: compared at the tip of %s, %s" % ("ycash-dd", tag, branch, commit[:12]))
    elif not remote.on_branch(commit):
        raise TrainError("ycash-dd: tag %s names %s, not on %s or release/*" % (tag, commit, " or ".join(remote.extra + [remote.branch])))
    return remote, commit


def not_compared(output):
    """The copies of YUGEN_SPEC_COPIES that extract_spec.py's `copies match (...)` line does not name."""
    m = re.search(r"copies match \((.*)\)\s*$", output, flags=re.M)
    paths = m.group(1).split(", ") if m else []
    return ["%s/%s" % (name, copy) for name, copies in YUGEN_SPEC_COPIES.items() for copy in copies
            if not any(p.endswith("%s-tree/%s" % (name, copy)) for p in paths)]


def check_copies_yugen(train, remotes, ws, scratch, log):
    """The spec and contract copies of a Yugen-line train against the generator at its workspace commit."""
    rpc, mode = int(train["release"]["rpcversion"]), YUGEN_SPEC_MODE[int(train["release"]["rpcversion"])]
    dd, dd_commit = paired_ycash_dd(train, scratch, log)
    sources = {name: (remotes[name], train[name]["commit"]) for name in YUGEN_SPEC_TREES if name != "ycash-dd"}
    sources["ycash-dd"] = (dd, dd_commit)
    problems = []
    got = node_rpcversion(dd.show(dd_commit, NODE_RPC_SOURCE))
    if got != rpc:
        problems.append("ycash-dd: %s at %s says rpcversion %s, the train says %d" % (NODE_RPC_SOURCE, dd_commit[:12], got, rpc))
    for name in YUGEN_SPEC_COPIES:
        path = CLIENT_CONTRACTS.get(name, "doc/yellowback-rpc-contract.json")
        remote, commit = sources[name]
        got = contract_rpcversion(remote.show(commit, path))
        if got != rpc:
            problems.append("%s: %s states rpcversion %s, the train says %d" % (name, path, got, rpc))
    if problems:
        return problems
    ws_dir = ws.materialize(train["release"]["workspace"], ["scripts", "docs"], os.path.join(scratch, "workspace"))
    trees = {var: sources[name][0].materialize(sources[name][1], paths, os.path.join(scratch, name + "-tree"))
             for name, (var, paths) in YUGEN_SPEC_TREES.items()}
    ok, output = spec_check(ws_dir, mode, trees)
    for line in output.splitlines():
        log("     | " + line)
    if not ok:
        return ["the contract and spec copies differ from the workspace's (extract_spec.py %s)" % mode]
    missing = not_compared(output)
    if missing:
        return ["extract_spec.py %s did not compare %s" % (mode, ", ".join(missing))]
    log("ok   contract and spec copies (extract_spec.py %s at workspace %s)" % (mode, train["release"]["workspace"][:12]))
    return []


def features_from_ycash6(remote, commit, scratch):
    """(first-use height, peer minimum) of testnet-yb-fast by ycash6's params tool at COMMIT; None for unset."""
    tool = remote.show(commit, YCASH6_PARAMS_TOOL)
    if tool is None:
        raise TrainError("ycash6: no %s at %s" % (YCASH6_PARAMS_TOOL, commit[:12]))
    path = os.path.join(scratch, "ycash6-params-tool.py")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(tool)
    proc = subprocess.run([sys.executable, "-I", path, "extract", "--git-ref", commit, "--git-dir", remote.dir],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise TrainError("ycash6: %s extract failed: %s" % (YCASH6_PARAMS_TOOL, proc.stderr.strip()[-400:]))
    fast = json.loads(proc.stdout).get("test", {}).get("fast", {})
    use, version = fast.get("pq_features_use_height") or None, fast.get("pq_features_protocol_version") or None
    return use, version if use else None


def features_from_kogany(remote, commit, scratch):
    """The same of kogany, by its params tool's reader (pq_features_from_source) on its ycash.rs at COMMIT."""
    tool, source = remote.show(commit, KOGANY_PARAMS_TOOL), remote.show(commit, KOGANY_PARAMS_SOURCE)
    if tool is None or source is None:
        raise TrainError("kogany: no %s or %s at %s" % (KOGANY_PARAMS_TOOL, KOGANY_PARAMS_SOURCE, commit[:12]))
    path = os.path.join(scratch, "kogany-params-tool.py")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(tool)
    code = ("import importlib.util,json,sys\ns=importlib.util.spec_from_file_location('k',sys.argv[1])\n"
            "m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\n"
            "print(json.dumps(m.pq_features_from_source(sys.stdin.read())))\n")
    proc = subprocess.run([sys.executable, "-I", "-c", code, path], input=source, capture_output=True, text=True)
    if proc.returncode != 0:
        raise TrainError("kogany: %s failed on %s: %s" % (KOGANY_PARAMS_TOOL, KOGANY_PARAMS_SOURCE, proc.stderr.strip()[-400:]))
    values = json.loads(proc.stdout)
    use, version = values.get("PQ_FEATURES_USE_HEIGHT_FAST"), values.get("PQ_FEATURES_PROTOCOL_VERSION_FAST")
    return use, version if use else None


def features_from_yew(text):
    """The testnet's first-use heights in yew's Network::pq_first_use_height: a set of heights (None for unset).
    Two forms: the table `Network::Testnet => [Some(h), None, ...]`, one per feature (to yew #110), and the tuple
    `let (.., use_height) = match self { Network::Testnet => (.., PQ_FEATURES_USE_HEIGHT_TESTNET) }` whose
    use-height element is a literal or a `pub const` of the file, 0 for none. None when neither is found."""
    text = text or ""
    fn = re.search(r"fn pq_first_use_height\b(.*?)(?=\n[ \t]*(?:pub(?:\([^)]*\))?\s+)?fn\s|\Z)", text, flags=re.S)
    if not fn:
        return None
    body = fn.group(1)
    m = re.search(r"Network::Testnet\s*=>\s*\[([^\]]*)\]", body)
    if m:
        out = set()
        for item in m.group(1).split(","):
            item = item.strip()
            if not item:
                continue
            h = re.fullmatch(r"Some\(\s*([0-9_]+)\s*\)", item)
            if item != "None" and not h:
                return None
            out.add(int(h.group(1).replace("_", "")) if h else None)
        return out
    names = re.search(r"let\s*\(([^)]*)\)\s*=\s*match\s+self\b", body)
    row = re.search(r"Network::Testnet\s*=>\s*\(((?:[^()]|\([^()]*\))*)\)", body)
    if not names or not row:
        return None
    names = [n.strip() for n in names.group(1).split(",") if n.strip()]
    items = [i.strip() for i in re.split(r",(?![^()]*\))", row.group(1)) if i.strip()]
    if "use_height" not in names or len(items) != len(names):
        return None
    item = items[names.index("use_height")]
    if not re.fullmatch(r"[0-9_]+", item):
        const = re.fullmatch(r"[A-Z][A-Z0-9_]*", item) and re.findall(
            r"^pub const %s\s*:\s*u64\s*=\s*([0-9_]+)\s*;" % item, text, flags=re.M)
        if not const or len(const) != 1:
            return None
        item = const[0]
    h = int(item.replace("_", ""))
    return {h or None}


def check_features_heights(train, remotes, scratch, log=print):
    """After 6.25.0-beta6: the train's fast-pq-use-height and fast-peer-minimum against ycash6's and kogany's
    params tools and yew's height table at the train's commits."""
    net = train["testnet"]
    want_use = None if net["fast-pq-use-height"] == "none" else int(net["fast-pq-use-height"])
    want_min = None if net["fast-peer-minimum"] == "none" else int(net["fast-peer-minimum"])
    problems = []
    for name, read in (("ycash6", features_from_ycash6), ("kogany", features_from_kogany)):
        use, floor = read(remotes[name], train[name]["commit"], scratch)
        if use != want_use:
            problems.append("%s: compiles testnet-yb-fast's first-use height %s, the train says %s"
                            % (name, use or "none", net["fast-pq-use-height"]))
        if floor != want_min:
            problems.append("%s: compiles testnet-yb-fast's peer minimum %s, the train says %s"
                            % (name, floor or "none", net["fast-peer-minimum"]))
    heights = features_from_yew(remotes["yew"].show(train["yew"]["commit"], YEW_PARAMS_SOURCE))
    if heights is None:
        problems.append("yew: no testnet first-use height in pq_first_use_height (%s)" % YEW_PARAMS_SOURCE)
    elif heights != {want_use}:
        problems.append("yew: %s first-use heights %s, the train says %s" % (
            YEW_PARAMS_SOURCE, ", ".join(sorted("none" if h is None else str(h) for h in heights)), net["fast-pq-use-height"]))
    if not problems:
        log("ok   testnet-yb-fast first-use height %s, peer minimum %s (ycash6, kogany, yew)"
            % (net["fast-pq-use-height"], net["fast-peer-minimum"]))
    return problems


def check_online_yugen(train, scratch, log=print):
    """The Yugen line: each commit on its repository's upgrade/yugen (upgrade/pqready from 6.25, line_branch; where there is one) or repos.yaml's
    branch or release/*; ycash6's and kogany's tags; the RPC version constants of ycash6 and kogany and
    ycash6's contract copy; the crate-fork revs; hawkeye's wyec pin; the workspace commit (on upgrade/vault, or from
    6.25 on upgrade/pqready); after YUGEN_SPEC_FREE_LAST the contract and spec copies (check_copies_yugen)."""
    problems = []
    manifest = repos()
    rpc = int(train["release"]["rpcversion"])
    remotes = {}
    lb = line_branch(train)
    for name in components(train):
        entry = manifest.get(name) or {}
        url = entry.get("url") or YUGEN_URLS.get(name)
        branch = entry.get("branch") or lb
        if not url:
            problems.append("%s: no url in repos.yaml or YUGEN_URLS" % name)
            continue
        commit = train[name]["commit"]
        # A component outside repos.yaml (yugen-bundler) has no upgrade/pqready: its upgrade/yugen counts from 6.25.
        extra = (lb,) if entry or lb == YUGEN_BRANCH else (lb, YUGEN_BRANCH)
        remote = remotes[name] = Remote(name, url, branch, scratch, extra=extra)
        if not remote.on_branch(commit):
            problems.append("%s: %s is not on %s or release/*" % (name, commit, " or ".join(remote.extra + [remote.branch])))
            continue
        log("ok   %-20s %s on %s or release/*" % (name, commit[:12], " or ".join(remote.extra + [remote.branch])))
        tag = train[name].get("tag")
        if tag:
            tagged = remote.tag_commit(tag)
            if tagged is None:
                log("note %-20s %s is not tagged yet (a train is written before its tag)" % (name, tag))
            elif tagged != commit:
                problems.append("%s: tag %s names %s, the train says %s" % (name, tag, tagged, commit))
    if problems:
        return problems
    for name, sources in (PQREADY_RPC_SOURCES if pqready_line(train) else YUGEN_RPC_SOURCES).items():
        for path, pattern in sources:
            m = re.search(pattern, remotes[name].show(train[name]["commit"], path) or "")
            got = int(m.group(1)) if m else None
            if got != rpc:
                problems.append("%s: %s says rpcversion %s, the train says %d" % (name, path, got, rpc))
    got = contract_rpcversion(remotes["ycash6"].show(train["ycash6"]["commit"], CLIENT_CONTRACTS["ycash6"]))
    if got != rpc:
        problems.append("ycash6: %s states rpcversion %s, the train says %d" % (CLIENT_CONTRACTS["ycash6"], got, rpc))
    for node, fork, fragment in YUGEN_CRATE_PINS:
        text = remotes[node].show(train[node]["commit"], "Cargo.toml") or ""
        revs = set(re.findall(r'git\s*=\s*"https://github\.com/%s(?:\.git)?"\s*,\s*rev\s*=\s*"([0-9a-f]+)"' % re.escape(fragment), text))
        if revs != {train[fork]["commit"]}:
            problems.append("%s: Cargo.toml pins %s at %s, the train says %s" % (node, fork, sorted(revs) or "nothing", train[fork]["commit"]))
    pinned = wyec_pin(remotes["hawkeye"].show(train["hawkeye"]["commit"], HAWKEYE_WYEC_PIN))
    if pinned != train["wyec"]["commit"]:
        problems.append("hawkeye: %s pins wyec %s, the train says %s" % (HAWKEYE_WYEC_PIN, pinned, train["wyec"]["commit"]))
    if problems:
        return problems
    ws = Remote("workspace", WORKSPACE_URL, "upgrade/vault", scratch, extra=(lb,) if lb == PQREADY_BRANCH else ())
    if not ws.on_branch(train["release"]["workspace"]):
        return ["workspace: %s is not on %s" % (train["release"]["workspace"], " or ".join(ws.extra + ["upgrade/vault"]))]
    log("ok   rpcversion %d (ycash6, kogany, ycash6's contract), crate-fork revs, wyec pin" % rpc)
    if features_line(train):
        problems = check_features_heights(train, remotes, scratch, log)
        if problems:
            return problems
    if version_order(train["release"]["version"]) <= version_order(YUGEN_SPEC_FREE_LAST):
        log("note contract and spec copies not compared: a train up to %s" % YUGEN_SPEC_FREE_LAST)
        return problems
    return check_copies_yugen(train, remotes, ws, scratch, log)


def check_online(train, scratch, log=print):
    if yugen_line(train):
        return check_online_yugen(train, scratch, log)
    problems = []
    manifest = repos()
    rpc = int(train["release"]["rpcversion"])
    remotes = {}
    for name in COMPONENTS:
        entry = manifest.get(name) or {}
        url, branch = entry.get("url"), entry.get("branch")
        if not url or not branch:
            problems.append("%s: no url/branch in repos.yaml" % name)
            continue
        commit = train[name]["commit"]
        remote = remotes[name] = Remote(name, url, branch, scratch)
        if not remote.on_branch(commit):
            problems.append("%s: %s is not on %s or a release/* branch" % (name, commit, branch))
            continue
        log("ok   %-16s %s on %s or release/*" % (name, commit[:12], branch))
        if name in TAGGED:
            tag = train[name]["tag"]
            tagged = remote.tag_commit(tag)
            if tagged is None:
                log("note %-16s %s is not tagged yet (a train is written before its tag)" % (name, tag))
            elif tagged != commit:
                problems.append("%s: tag %s names %s, the train says %s" % (name, tag, tagged, commit))
    if problems:
        return problems
    for name in ("ycash-dd", "ycash6"):
        got = node_rpcversion(remotes[name].show(train[name]["commit"], NODE_RPC_SOURCE))
        if got != rpc:
            problems.append("%s: YELLOWBACK_RPC_VERSION is %s, the train says %d" % (name, got, rpc))
    for name, path in CLIENT_CONTRACTS.items():
        got = contract_rpcversion(remotes[name].show(train[name]["commit"], path))
        if got != rpc:
            problems.append("%s: %s states rpcversion %s, the train says %d" % (name, path, got, rpc))
    pinned = wyec_pin(remotes["hawkeye"].show(train["hawkeye"]["commit"], HAWKEYE_WYEC_PIN))
    if pinned != train["wyec"]["commit"]:
        problems.append("hawkeye: %s pins wyec %s, the train says %s" % (HAWKEYE_WYEC_PIN, pinned, train["wyec"]["commit"]))
    if problems:
        return problems
    ws = Remote("workspace", WORKSPACE_URL, "upgrade/vault", scratch)
    if not ws.on_branch(train["release"]["workspace"]):
        return ["workspace: %s is not on upgrade/vault" % train["release"]["workspace"]]
    ws_dir = ws.materialize(train["release"]["workspace"], ["scripts", "docs"], os.path.join(scratch, "workspace"))
    trees = {}
    for name, (var, paths) in SPEC_TREES.items():
        trees[var] = remotes[name].materialize(train[name]["commit"], paths, os.path.join(scratch, name + "-tree"))
    ok, output = spec_check(ws_dir, SPEC_MODE[rpc], trees)
    for line in output.splitlines():
        log("     | " + line)
    if not ok:
        problems.append("the contract and spec copies differ from the workspace's (extract_spec.py %s)" % SPEC_MODE[rpc])
    else:
        log("ok   contract and spec copies (extract_spec.py %s at workspace %s)" % (SPEC_MODE[rpc], train["release"]["workspace"][:12]))
    return problems


def main(argv):
    if not argv or argv[0] not in ("check", "pins"):
        print(__doc__.split("\n\n")[2], file=sys.stderr)
        return 2
    if argv[0] == "pins":
        if len(argv) != 2:
            print("usage: release-train.py pins FILE", file=sys.stderr)
            return 2
        try:
            train = load(argv[1])
        except (TrainError, OSError) as e:
            print("release-train: %s" % e, file=sys.stderr)
            return 1
        skeleton = placeholders(train)
        if skeleton:
            print("release-train: %s is a skeleton, not a release train: %s still placeholder; fill every value "
                  "before qualifying (releases/README.md)" % (argv[1], ", ".join(skeleton)), file=sys.stderr)
            return 1
        print("\n".join(pins(train)))
        return 0
    online = "--online" in argv[1:]
    files = [a for a in argv[1:] if a != "--online"]
    if not files:
        files = sorted(os.path.join(RELEASES, f) for f in os.listdir(RELEASES)
                       if re.match(r"^v.*\.yaml$", f)) if os.path.isdir(RELEASES) else []
        if not files:
            print("release-train: no releases/v*.yaml yet; nothing to check")
            return 0
    bad = 0
    for path in files:
        try:
            train = load(path)
        except (TrainError, OSError) as e:
            print("FAIL %s" % e)
            bad += 1
            continue
        skeleton = placeholders(train)
        if skeleton:
            # Nothing to look up yet; `pins` (and so the qualification) refuses it until it is filled in.
            print("ok   %s: release %s (shape; a SKELETON: %d placeholders, not qualifiable, not checked online)"
                  % (path, train["release"]["version"], len(skeleton)))
            continue
        print("ok   %s: release %s (shape)" % (path, train["release"]["version"]))
        if online:
            with tempfile.TemporaryDirectory(prefix="release-train-") as scratch:
                try:
                    problems = check_online(train, scratch)
                except TrainError as e:
                    problems = [str(e)]
            for problem in problems:
                print("FAIL %s: %s" % (path, problem))
            bad += bool(problems)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
