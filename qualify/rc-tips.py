#!/usr/bin/env python3
# Copyright (c) 2026 The Ycash developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or https://www.opensource.org/licenses/mit-license.php .
"""Release-candidate checks of a PQREADY-line release against the branch tips (beta7 plan TR-11).

In plain words: before the release cut fills in the train (releases/v<version>.yaml), this runs every
check the cut will face on the commits that are on the line now, so a gap shows up before the freeze.

  qualify/rc-tips.py --bundler-image IMAGE [--train FILE] [--out DIR] [--use-height N]

  1. train   the skeleton FILE (default releases/v6.25.0-beta7.yaml) filled in with each component's
             tip on upgrade/pqready (else repos.yaml's branch; yugen-bundler: upgrade/yugen when it
             has no upgrade/pqready); the crate forks at the revs ycash6's and kogany's Cargo.toml
             pin, wyec at hawkeye's pin, the workspace at its upgrade/pqready tip, the fast testnet's
             first-use height as ycash6 compiles it (or --use-height). Written to DIR and checked with
             scripts/release-train.py check --online (commits on the line, rpcversion constants,
             crate-fork revs, the fast-testnet heights on ycash6, kogany and yew, the contract and
             spec copies of ycash-dd, ycash6, kogany, yecwallet-dd and lightwalletd-dd).
  2. version ycash6's src/clientversion.h names the release; kogany's crate version is the kogany tag's
             (its guard compares the numeric part only; koganyd --version prints the whole string).
  3. guard   the release guards as the release workflows run them (R10 release notes, R12 heights): ycash6
             qa/yellowback-release-heights.sh --release-version VERSION (with ycash-dd's parameters at
             its pairing tag, or its tip), and kogany qa/kogany_vault_params.py release TAG.
  4. clients the rpcversion window of every client at its tip and at the previous train's pin: a tip
             must accept the release's rpcversion; a previous pin that refuses it is listed (deploy
             order: that client is updated before the node).

Exit 0 when every check passes, 1 when one fails (each failure printed as FAIL), 2 on a usage error.
A failure at the tips before the cut is a finding for the cut (TR-12), not a fault of this tool.
Python 3 standard library and git only; reads public repositories, writes only under DIR.
"""
import argparse
import importlib.util
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TRAIN_TOOL = os.path.join(ROOT, "scripts", "release-train.py")


def load_train_tool():
    spec = importlib.util.spec_from_file_location("release_train", TRAIN_TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rt = load_train_tool()

# The client rpcversion windows (min, max) and where they are read.
CLIENT_GATES = {
    "lightwalletd-dd": ("common/yellowback.go", r"^const MinRPCVersion = (\d+)", r"^const KnownRPCVersion = (\d+)"),
    "yecwallet-dd": ("src/yellowbackrpc.h", r"constexpr int MIN_RPC_VERSION = (\d+);", r"constexpr int RPC_VERSION = (\d+);"),
    # yew-core: the web wallet, the app core and yewd (yewd/Cargo.toml takes yew-core by path).
    "yew": ("core/src/net/yellowback.rs", r"pub const MIN_RPCVERSION: i64 = (\d+);", r"pub const KNOWN_RPCVERSION: i64 = (\d+);"),
}
# chain-viz refuses nothing: a version outside MODELLED_RPC_VERSIONS shows a warning pill (src/rpc.rs).
CHAINVIZ_MODELLED = ("src/rpc.rs", r"pub const MODELLED_RPC_VERSIONS: \[u32; \d+\] = \[([0-9, ]+)\];")
# Clients with no window: rpcversion is read as a lower bound or not at all. An upper gate in their code
# (a comparison that would refuse a newer node, or a known/max version constant) is a failure.
UPPER_GATE = re.compile(r"rpc_?version\w*\s*(?:>=?|===?|!==?)\s*\d|(?:KNOWN|MAX)_?RPC_?VERSION", re.I)
NO_UPPER_GATE = {"x402-ycash": "packages/ycash/src", "hawkeye": "crates", "yolo": "src"}

# ycash6's src/clientversion.h stage encoding (doc/yellowback-release.md, Versioning).
CLIENT_VERSION = re.compile(r"^#define CLIENT_VERSION_(MAJOR|MINOR|REVISION|BUILD) (\d+)\s*$", re.M)
KOGANY_CRATE = "crates/zakurad/Cargo.toml"
# The trees the guards read (sparse, cone mode: the files directly under each parent directory come too).
YCASH6_GUARD_PATHS = ["qa", "src/consensus", "src/yellowback", "src/yugen", "doc/release-notes"]
KOGANY_GUARD_PATHS = ["qa", "crates/zakura-chain/src/parameters", "crates/zakurad", "doc/release-notes"]


def decode_version(text):
    """A release version from ycash6's src/clientversion.h (BUILD 0-24 beta BUILD+1, 25-49 rc BUILD-24, 50 final, >50 -(BUILD-50))."""
    found = dict(CLIENT_VERSION.findall(text or ""))
    if set(found) != {"MAJOR", "MINOR", "REVISION", "BUILD"}:
        return None
    base = "%s.%s.%s" % (found["MAJOR"], found["MINOR"], found["REVISION"])
    build = int(found["BUILD"])
    if build < 25:
        return "%s-beta%d" % (base, build + 1)
    if build < 50:
        return "%s-rc%d" % (base, build - 24)
    return base if build == 50 else "%s-%d" % (base, build - 50)


def crate_version(text):
    m = re.search(r'^version = "([^"]+)"', text or "", flags=re.M)
    return m.group(1) if m else None


def window(name, text):
    """(min, max) of a gated client's accepted rpcversion, or None when the constants are not found."""
    _, lo, hi = CLIENT_GATES[name]
    a, b = re.search(lo, text or "", flags=re.M), re.search(hi, text or "", flags=re.M)
    return (int(a.group(1)), int(b.group(1))) if a and b else None


def modelled(text):
    m = re.search(CHAINVIZ_MODELLED[1], text or "")
    return [int(v) for v in m.group(1).split(",") if v.strip()] if m else None


def upper_gates(files):
    """Code lines of FILES ((path, text) pairs) that would refuse a newer rpcversion; comment lines skipped."""
    hits = []
    for path, text in files:
        for n, line in enumerate(text.splitlines(), 1):
            code = line.strip()
            if code.startswith(("//", "*", "/*", "#")):
                continue
            if UPPER_GATE.search(code) and not re.search(r"rpc_?version\w*\s*<", code, flags=re.I):
                hits.append("%s:%d: %s" % (path, n, code[:120]))
    return hits


class Log:
    def __init__(self):
        self.fails, self.lines = [], []

    def ok(self, text):
        self.say("ok   " + text)

    def note(self, text):
        self.say("note " + text)

    def fail(self, text):
        self.fails.append(text)
        self.say("FAIL " + text)

    def say(self, text):
        self.lines.append(text)
        print(text, flush=True)


def remote_for(name, train, manifest, scratch):
    entry = manifest.get(name) or {}
    url = entry.get("url") or rt.YUGEN_URLS.get(name)
    if not url:
        raise rt.TrainError("%s: no url in repos.yaml or YUGEN_URLS" % name)
    lb = rt.line_branch(train)
    extra = (lb,) if entry else (lb, rt.YUGEN_BRANCH)
    return rt.Remote(name, url, entry.get("branch") or lb, scratch, extra=extra)


def tip(remote, train):
    """(branch, commit): the tip of the line's branch where the repository has it, else of its own branch."""
    lb = rt.line_branch(train)
    branch = lb if lb in remote.extra or remote.branch == lb else remote.branch
    return branch, rt.git("rev-parse", "refs/heads/" + branch, cwd=remote.dir).stdout.strip()


def crate_rev(text, fragment):
    revs = set(re.findall(r'git\s*=\s*"https://github\.com/%s(?:\.git)?"\s*,\s*rev\s*=\s*"([0-9a-f]+)"'
                          % re.escape(fragment), text or ""))
    return revs.pop() if len(revs) == 1 else None


def fill_train(skeleton, remotes, ws_tip, bundler_image, use_height, scratch, log):
    """The skeleton with every placeholder taken from the tips; returns (train, where each pin came from)."""
    train = {s: dict(f) for s, f in skeleton.items()}
    origin = {}
    for name in rt.components(train):
        if train[name].get("commit") != rt.PLACEHOLDER:
            continue
        branch, commit = tip(remotes[name], train)
        train[name]["commit"], origin[name] = commit, "tip of %s" % branch
    for node, fork, fragment in rt.YUGEN_CRATE_PINS:
        rev = crate_rev(remotes[node].show(train[node]["commit"], "Cargo.toml"), fragment)
        if rev is None:
            raise rt.TrainError("%s: Cargo.toml does not pin %s at one rev" % (node, fork))
        if rev != train[fork]["commit"]:
            log.note("%s: Cargo.toml pins %s at %s; the fork's tip is %s (the train takes the pin)"
                     % (node, fork, rev[:12], train[fork]["commit"][:12]))
        train[fork]["commit"], origin[fork] = rev, "%s's Cargo.toml pin" % node
    pinned = rt.wyec_pin(remotes["hawkeye"].show(train["hawkeye"]["commit"], rt.HAWKEYE_WYEC_PIN))
    if pinned is None:
        raise rt.TrainError("hawkeye: no WYEC_COMMIT in %s" % rt.HAWKEYE_WYEC_PIN)
    train["wyec"]["commit"], origin["wyec"] = pinned, "hawkeye's %s" % rt.HAWKEYE_WYEC_PIN
    if train["release"]["workspace"] == rt.PLACEHOLDER:
        train["release"]["workspace"], origin["workspace"] = ws_tip, "tip of upgrade/pqready"
    if train["yugen-bundler"].get("image") == rt.PLACEHOLDER:
        train["yugen-bundler"]["image"], origin["yugen-bundler image"] = bundler_image, "--bundler-image"
    net = train["testnet"]
    if net.get("fast-pq-use-height") == rt.PLACEHOLDER:
        if use_height is None:
            use, _ = rt.features_from_ycash6(remotes["ycash6"], train["ycash6"]["commit"], scratch)
            net["fast-pq-use-height"] = str(use) if use else "none"
            origin["fast-pq-use-height"] = "ycash6's nPQFeaturesUseHeight at its tip"
            if not use:
                # Unset before the cut: the train then names neither key, and check --online confirms that ycash6,
                # kogany and yew agree on "unset"; the release guards (step 3) refuse the tag until it is set.
                net["fast-peer-minimum"] = "none"
                log.note("testnet-yb-fast's first-use height is unset at ycash6's tip: the train names neither it nor "
                         "the peer minimum (the guards refuse the tag until the cut sets it)")
        else:
            net["fast-pq-use-height"], origin["fast-pq-use-height"] = str(use_height), "--use-height"
    left = rt.placeholders(train)
    if left:
        raise rt.TrainError("still placeholder after filling from the tips: %s" % ", ".join(left))
    return train, origin


def write_train(train, path):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# Written by qualify/rc-tips.py from the branch tips: a check input, not a release train.\n")
        for section, fields in train.items():
            fh.write("%s:\n" % section)
            for key, value in fields.items():
                fh.write("  %s: %s\n" % (key, value))


def run(cmd, cwd=None):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def check_versions(train, remotes, log):
    version, commit = train["release"]["version"], train["ycash6"]["commit"]
    got = decode_version(remotes["ycash6"].show(commit, "src/clientversion.h"))
    if got == version:
        log.ok("ycash6 %s: src/clientversion.h names %s" % (commit[:12], version))
    else:
        log.fail("ycash6 %s: src/clientversion.h names %s, the release is %s" % (commit[:12], got, version))
    tag, kcommit = train["kogany"]["tag"], train["kogany"]["commit"]
    crate = crate_version(remotes["kogany"].show(kcommit, KOGANY_CRATE))
    want = tag[1:].split("-")[0]
    # The guard (kogany-release.yml) compares the numeric part; the full string is what `koganyd --version`
    # reports, so it must be the tag's too (v1.9.0-ycash.beta6 shipped crate version 1.9.0-ycash.beta6).
    if crate == tag[1:]:
        log.ok("kogany %s: %s version %s, the tag's" % (kcommit[:12], KOGANY_CRATE, crate))
    elif crate and crate.split("-")[0] == want:
        log.fail("kogany %s: %s version %s; the guard passes (numeric part %s) but koganyd would report it, not %s"
                 % (kcommit[:12], KOGANY_CRATE, crate, want, tag[1:]))
    else:
        log.fail("kogany %s: %s version %s, tag %s needs %s" % (kcommit[:12], KOGANY_CRATE, crate, tag, want))


def check_guards(train, remotes, scratch, log):
    version, commit = train["release"]["version"], train["ycash6"]["commit"]
    tree = remotes["ycash6"].materialize(commit, YCASH6_GUARD_PATHS, os.path.join(scratch, "ycash6-guard"))
    dd, dd_commit = rt.paired_ycash_dd(train, scratch, log.say)
    code, out = run([sys.executable, os.path.join(tree, "qa", "yellowback-vault-params.py"), "extract",
                     "--git-ref", dd_commit, "--git-dir", dd.dir])
    if code != 0:
        log.fail("ycash-dd %s: parameter extract failed: %s" % (dd_commit[:12], out[-300:]))
        return
    other = os.path.join(scratch, "ycash-dd-params.json")
    with open(other, "w", encoding="utf-8") as fh:
        fh.write(out)
    code, out = run(["bash", os.path.join(tree, "qa", "yellowback-release-heights.sh"), "--root", tree,
                     "--release-version", version, "--other-json", other])
    for line in out.splitlines():
        log.say("     | " + line)
    if code == 0:
        log.ok("ycash6 %s: release guard passes for %s (ycash-dd at %s)" % (commit[:12], version, dd_commit[:12]))
    else:
        log.fail("ycash6 %s: release guard refuses %s (exit %d)" % (commit[:12], version, code))
    tag, kcommit = train["kogany"]["tag"], train["kogany"]["commit"]
    ktree = remotes["kogany"].materialize(kcommit, KOGANY_GUARD_PATHS, os.path.join(scratch, "kogany-guard"))
    code, out = run([sys.executable, os.path.join(ktree, "qa", "kogany_vault_params.py"), "release", tag, "--root", ktree])
    for line in out.splitlines():
        log.say("     | " + line)
    if code == 0:
        log.ok("kogany %s: release guard passes for %s" % (kcommit[:12], tag))
    else:
        log.fail("kogany %s: release guard refuses %s (exit %d)" % (kcommit[:12], tag, code))


def source_files(remote, commit, root):
    """(path, text) of the non-test sources under ROOT at COMMIT."""
    out = rt.git("ls-tree", "-r", "--name-only", commit, "--", root, cwd=remote.dir).stdout.split()
    keep = [p for p in out if p.endswith((".rs", ".ts", ".go", ".cpp", ".h"))
            and not re.search(r"(^|/)tests?/|\.test\.ts$|_test\.go$", p)]
    return [(p, remote.show(commit, p) or "") for p in keep]


def check_clients(train, previous, remotes, log):
    """Step 4; returns the clients of the previous train that refuse the release's rpcversion."""
    rpc = int(train["release"]["rpcversion"])
    refuse = []
    for name, (path, _, _) in CLIENT_GATES.items():
        for label, t in (("tip", train), ("previous", previous)):
            if t is None or name not in t:
                continue
            commit = t[name]["commit"]
            win = window(name, remotes[name].show(commit, path))
            if win is None:
                log.fail("%s %s (%s): no rpcversion window in %s" % (name, commit[:12], label, path))
            elif win[0] <= rpc <= win[1]:
                log.ok("%s %s (%s): accepts %d to %d, %d included" % (name, commit[:12], label, win[0], win[1], rpc))
            elif label == "tip":
                log.fail("%s %s (tip): accepts %d to %d, refuses %d" % (name, commit[:12], win[0], win[1], rpc))
            else:
                refuse.append(name)
                log.note("%s %s (%s train): accepts %d to %d, refuses %d by name: update it before the node"
                         % (name, commit[:12], previous["release"]["version"], win[0], win[1], rpc))
    commit = train["chain-viz"]["commit"]
    got = modelled(remotes["chain-viz"].show(commit, CHAINVIZ_MODELLED[0]))
    if got is None:
        log.fail("chain-viz %s: no MODELLED_RPC_VERSIONS in %s" % (commit[:12], CHAINVIZ_MODELLED[0]))
    elif rpc in got:
        log.ok("chain-viz %s: models %s, %d included (another version warns, never refuses)"
               % (commit[:12], ",".join(map(str, got)), rpc))
    else:
        log.fail("chain-viz %s: models %s, not %d" % (commit[:12], ",".join(map(str, got)), rpc))
    for name, root in NO_UPPER_GATE.items():
        commit = train[name]["commit"]
        hits = upper_gates(source_files(remotes[name], commit, root))
        if hits:
            log.fail("%s %s: an upper rpcversion gate under %s: %s" % (name, commit[:12], root, "; ".join(hits[:3])))
        else:
            log.ok("%s %s: no upper rpcversion gate under %s/ (accepts %d)" % (name, commit[:12], root, rpc))
    return refuse


def previous_train(version):
    """The newest filled-in train before VERSION, or None."""
    best = None
    for f in sorted(os.listdir(rt.RELEASES)):
        m = re.match(r"^v(.*)\.yaml$", f)
        if not m or not rt.VERSION.match(m.group(1)) or rt.version_order(m.group(1)) >= rt.version_order(version):
            continue
        train = rt.load(os.path.join(rt.RELEASES, f))
        if not rt.placeholders(train) and (best is None or rt.version_order(m.group(1)) > rt.version_order(best[0])):
            best = (m.group(1), train)
    return best[1] if best else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--train", default=os.path.join(rt.RELEASES, "v6.25.0-beta7.yaml"))
    parser.add_argument("--bundler-image", required=True, help="[name@]sha256:<64 hex> of the deployed yugen-bundler")
    parser.add_argument("--use-height", type=int, default=None)
    parser.add_argument("--out", default=None, help="where the filled train and the log go (default: a new temporary directory)")
    args = parser.parse_args(argv)
    if not rt.BUNDLER_IMAGE.match(args.bundler_image):
        parser.error("--bundler-image is not [name@]sha256:<64 hex>")
    skeleton = rt.load(args.train)
    if not rt.features_line(skeleton):
        parser.error("%s is not a PQREADY-line train after 6.25.0-beta6" % args.train)
    out = args.out or tempfile.mkdtemp(prefix="rc-tips-")
    os.makedirs(out, exist_ok=True)
    log = Log()
    with tempfile.TemporaryDirectory(prefix="rc-tips-scratch-") as scratch:
        try:
            manifest = rt.repos()
            remotes = {n: remote_for(n, skeleton, manifest, scratch) for n in rt.components(skeleton)}
            ws = rt.Remote("workspace", rt.WORKSPACE_URL, "upgrade/vault", scratch, extra=(rt.PQREADY_BRANCH,))
            ws_tip = rt.git("rev-parse", "refs/heads/" + rt.PQREADY_BRANCH, cwd=ws.dir).stdout.strip()
            train, origin = fill_train(skeleton, remotes, ws_tip, args.bundler_image, args.use_height, scratch, log)
        except rt.TrainError as e:
            log.fail("train: %s" % e)
            return 1
        path = os.path.join(out, os.path.basename(args.train))
        write_train(train, path)
        for name in list(rt.components(train)) + ["workspace"]:
            commit = train["release"]["workspace"] if name == "workspace" else train[name]["commit"]
            log.say("pin  %-20s %s  (%s)" % (name, commit, origin.get(name, "the skeleton")))
        log.say("pin  %-20s %s  (%s)" % ("fast-pq-use-height", train["testnet"]["fast-pq-use-height"],
                                         origin.get("fast-pq-use-height", "the skeleton")))
        log.say("== 1. train: release-train.py check --online %s" % path)
        code, text = run([sys.executable, TRAIN_TOOL, "check", "--online", path])
        for line in text.splitlines():
            log.say("     | " + line)
        (log.ok if code == 0 else log.fail)("release-train.py check --online on the tips (exit %d)" % code)
        log.say("== 2. version")
        check_versions(train, remotes, log)
        log.say("== 3. guard")
        try:
            check_guards(train, remotes, scratch, log)
        except rt.TrainError as e:
            log.fail("guard: %s" % e)
        log.say("== 4. clients")
        previous = previous_train(train["release"]["version"])
        refuse = check_clients(train, previous, remotes, log)
        if refuse:
            log.say("deploy order: %s at the %s train refuse rpcversion %s; update them before (or with) the node"
                    % (", ".join(refuse), previous["release"]["version"], train["release"]["rpcversion"]))
    with open(os.path.join(out, "rc-tips.log"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(log.lines) + "\n")
    print("rc-tips: %d failure(s); train and log in %s" % (len(log.fails), out))
    return 1 if log.fails else 0


if __name__ == "__main__":
    sys.exit(main())
