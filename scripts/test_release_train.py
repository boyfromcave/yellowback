#!/usr/bin/env python3
"""Unit tests for scripts/release-train.py (testnet plan §5.4). Offline: the online checks run against
local fixture repositories over file://, never the network."""
import contextlib
import importlib.util
import io
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("release_train", os.path.join(HERE, "release-train.py"))
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)

ATT = "ab" * 32
IMAGE = "ghcr.io/x/yugen-bundler@sha256:" + "cd" * 32
IMAGE_LINE = "  image: %s\n" % IMAGE


def train_text(version="6.22.0-rc1", commits=None, extra="", rpcversion=8, **net):
    commits = commits or {}
    values = {"fast-vault-height": "510400", "fast-set-id": ATT, "slow-vault-height": "none",
              "slow-set-id": "none", "bundle-height": "none"}
    if int(version.split(".")[1]) >= rt.PQREADY_MINOR:   # the PQREADY line's fast-testnet heights (PQ-D29)
        values.update({"fast-pq-step1-height": "525856", "fast-pq-step2-height": "533920",
                       rt.pqready_testnet(version)[2]: "535072"})
        if rt.features_line({"release": {"version": version}}):   # after 6.25.0-beta6: the post-quantum features
            values.update({"fast-pq-use-height": "537000", "fast-peer-minimum": "270400"})
    values.update({k.replace("_", "-"): v for k, v in net.items()})
    out = ["# a release train", "release:", "  version: %s" % version, "  rpcversion: %d" % rpcversion,
           "  workspace: %s" % commits.get("workspace", "1" * 40), "testnet:"]
    out += ["  %s: %s   # comment" % (k, v) for k, v in values.items()]
    for name in rt.COMPONENTS:
        out.append("%s:" % name)
        out.append("  commit: %s" % commits.get(name, "2" * 40))
        if name in rt.TAGGED:
            out.append("  tag: %s" % rt.TAGGED[name].format(version=version))
    return "\n".join(out) + "\n" + extra


def git(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=cwd, check=True, capture_output=True, text=True,
                          env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                                   GIT_COMMITTER_EMAIL="t@t")).stdout.strip()


def make_repo(path, files, branch="upgrade/vault"):
    os.makedirs(path)
    git(path, "init", "-q", "-b", branch)
    git(path, "config", "uploadpack.allowFilter", "true")
    git(path, "config", "uploadpack.allowAnySHA1InWant", "true")
    for rel, text in files.items():
        full = os.path.join(path, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "c")
    return git(path, "rev-parse", "HEAD")


def yew_params(use_height, const="PQ_FEATURES_USE_HEIGHT_TESTNET"):
    """yew core/src/params.rs in its form since yew #110: the use height a const of the file, named in a tuple."""
    return ("pub const PQ_FALCON_HEIGHT_TESTNET: u64 = 0;\n"
            "pub const %s: u64 = %s;\n"
            "pub const PQ_BONSAI_HEIGHT_TESTNET: u64 = 510_400;\n\n"
            "impl Network {\n"
            "    pub fn pq_first_use_height(self, feature: PqFeature) -> Option<u64> {\n"
            "        let (falcon, bonsai, use_height) = match self {\n"
            "            Network::Mainnet => (PQ_FALCON_HEIGHT_MAINNET, None, 0),\n"
            "            Network::Testnet => (\n"
            "                PQ_FALCON_HEIGHT_TESTNET,\n"
            "                Some(PQ_BONSAI_HEIGHT_TESTNET),\n"
            "                PQ_FEATURES_USE_HEIGHT_TESTNET,\n"
            "            ),\n"
            "            Network::Regtest => return None,\n"
            "        };\n"
            "        Some(pq.max(own).max(use_height))\n"
            "    }\n\n"
            "    pub fn attestor_set_id(self) -> Option<[u8; 32]> {\n        None\n    }\n}\n") % (
                const, "{:_}".format(use_height))


class YewParams(unittest.TestCase):
    """features_from_yew: yew's testnet first-use heights, in both forms of pq_first_use_height."""

    def test_the_tuple_form_reads_the_named_const(self):
        self.assertEqual(rt.features_from_yew(yew_params(543210)), {543210})   # written 543_210

    def test_the_tuple_form_reads_0_as_none(self):
        self.assertEqual(rt.features_from_yew(yew_params(0)), {None})

    def test_the_tuple_form_reads_a_literal(self):
        text = yew_params(0).replace("                PQ_FEATURES_USE_HEIGHT_TESTNET,\n", "                537_000,\n")
        self.assertEqual(rt.features_from_yew(text), {537000})

    def test_the_tuple_form_without_the_const_is_not_found(self):
        self.assertIsNone(rt.features_from_yew(yew_params(543210, const="PQ_FEATURES_USE_HEIGHT_OTHER")))

    def test_the_tuple_form_without_a_testnet_arm_is_not_found(self):
        self.assertIsNone(rt.features_from_yew(yew_params(543210).replace("Network::Testnet", "Network::Other")))

    def test_the_tuple_form_without_use_height_is_not_found(self):
        self.assertIsNone(rt.features_from_yew(yew_params(543210).replace("use_height) =", "floor) =")))

    def test_the_table_form_up_to_yew_110(self):
        text = ("    pub fn pq_first_use_height(self, feature: PqFeature) -> Option<u64> {\n"
                "        let [shared, multisig, bonsai] = match self {\n            Network::Mainnet => [None, None, None],\n"
                "            Network::Testnet => [Some(537_000), Some(537_000), None],\n        };\n")
        self.assertEqual(rt.features_from_yew(text), {537000, None})

    def test_no_function_is_not_found(self):
        self.assertIsNone(rt.features_from_yew("pub const PQ_FEATURES_USE_HEIGHT_TESTNET: u64 = 543_210;\n"))
        self.assertIsNone(rt.features_from_yew(None))

    def test_a_train_names_the_missing_height(self):
        class Remote:
            def show(self, commit, path):
                return "fn other() {}\n"
        saved = rt.features_from_ycash6, rt.features_from_kogany
        rt.features_from_ycash6 = rt.features_from_kogany = lambda remote, commit, scratch: (537000, 270400)
        self.addCleanup(lambda: setattr(rt, "features_from_ycash6", saved[0]) or setattr(rt, "features_from_kogany", saved[1]))
        train = {"testnet": {"fast-pq-use-height": "537000", "fast-peer-minimum": "270400"},
                 "ycash6": {"commit": "a"}, "kogany": {"commit": "b"}, "yew": {"commit": "c"}}
        self.assertEqual(rt.check_features_heights(train, {"ycash6": None, "kogany": None, "yew": Remote()}, None, log=lambda *_: None),
                         ["yew: no testnet first-use height in pq_first_use_height (%s)" % rt.YEW_PARAMS_SOURCE])


class Shape(unittest.TestCase):
    def check(self, text, name="v6.22.0-rc1.yaml"):
        return rt.validate(rt.parse_flat(text, name), name)

    def test_a_good_rc_train(self):
        self.assertEqual(self.check(train_text()), [])
        lines = rt.pins(rt.parse_flat(train_text(), "x"))
        self.assertIn("TRAIN_RELEASE_VERSION=6.22.0-rc1", lines)
        self.assertIn("TRAIN_TESTNET_FAST_SET_ID=" + ATT, lines)
        self.assertIn("TRAIN_CHAIN_VIZ_COMMIT=" + "2" * 40, lines)
        self.assertIn("TRAIN_YCASH_DD_TAG=vault-params/v6.22.0-rc1", lines)

    def test_every_component_and_field_is_required(self):
        text = train_text().replace("hawkeye:\n  commit: %s\n" % ("2" * 40), "")
        self.assertIn("missing component hawkeye", self.check(text))
        self.assertIn("missing release.workspace", self.check(train_text().replace("  workspace: " + "1" * 40 + "\n", "")))
        self.assertIn("unknown section extra", self.check(train_text(extra="extra:\n  a: b\n")))
        self.assertIn("unknown field yolo.tag", self.check(train_text().replace("yolo:\n", "yolo:\n  tag: x\n")))

    def test_values_are_checked(self):
        self.assertTrue(any("not a full 40-hex" in p for p in self.check(train_text(commits={"yew": "abc"}))))
        self.assertTrue(any("not a 6.22.x" in p for p in self.check(train_text(version="6.21.0-rc1"), "v6.21.0-rc1.yaml")))
        self.assertTrue(any("64-hex set id" in p for p in self.check(train_text(fast_set_id="0" * 64))))
        self.assertTrue(any("not a height" in p for p in self.check(train_text(bundle_height="-5"))))
        self.assertIn("the file of release 6.22.0-rc1 is releases/v6.22.0-rc1.yaml", self.check(train_text(), "v6.22.0-rc2.yaml"))
        bad_tag = train_text().replace("tag: v6.22.0-rc1", "tag: v6.22.0-rc2")
        self.assertIn("ycash6.tag must be v6.22.0-rc1", self.check(bad_tag))

    def test_stage_rules_follow_the_node_guard(self):
        # rc and final name fast; final names slow too; a set only with its height; beta needs nothing.
        self.assertIn("an rc names testnet-yb-fast's vault height and set id", self.check(train_text(fast_set_id="none")))
        self.assertEqual(self.check(train_text(slow_vault_height="520000")), [])
        self.assertIn("testnet.slow-set-id without testnet.slow-vault-height", self.check(train_text(slow_set_id=ATT)))
        final = train_text(version="6.22.0")
        self.assertIn("a final release names testnet-yb-slow's vault height and set id", self.check(final, "v6.22.0.yaml"))
        final = train_text(version="6.22.0", slow_vault_height="520000", slow_set_id=ATT)
        self.assertEqual(self.check(final, "v6.22.0.yaml"), [])
        beta = train_text(version="6.22.0-beta1", fast_vault_height="none", fast_set_id="none")
        self.assertEqual(self.check(beta, "v6.22.0-beta1.yaml"), [])

    def yugen_text(self, version="6.24.0-beta6", kogany_tag="v1.8.0-ycash.beta6", **net):
        net.setdefault("fast_set_id", "none")
        text = train_text(version=version, rpcversion=13, **net)
        text = text.replace("ycash-dd:\n  commit: %s\n  tag: vault-params/v%s\n" % ("2" * 40, version), "")
        return text + "kogany:\n  commit: %s\n  tag: %s\nzakura-common-ycash:\n  commit: %s\nyugen-bundler:\n  commit: %s\n" % (
            "3" * 40, kogany_tag, "4" * 40, "5" * 40) + (IMAGE_LINE if rt.features_line({"release": {"version": version}}) else "")

    def test_the_yugen_line(self):
        name = "v6.24.0-beta6.yaml"
        self.assertEqual(self.check(self.yugen_text(), name), [])
        lines = rt.pins(rt.parse_flat(self.yugen_text(), "x"))
        self.assertIn("TRAIN_KOGANY_TAG=v1.8.0-ycash.beta6", lines)
        self.assertIn("TRAIN_YUGEN_BUNDLER_COMMIT=" + "5" * 40, lines)
        self.assertFalse(any(l.startswith("TRAIN_YCASH_DD_") for l in lines))
        self.assertIn("kogany.tag must be v<version>-ycash.beta6[.<m>]", self.check(self.yugen_text(kogany_tag="v1.8.0-ycash.beta5"), name))
        # A point release: 6.24.1-beta6 beside koganyd v1.8.0-ycash.beta6.1.
        self.assertEqual(self.check(self.yugen_text(version="6.24.1-beta6", kogany_tag="v1.8.0-ycash.beta6.1"), "v6.24.1-beta6.yaml"), [])
        for bad in ("v1.8.0-ycash.beta5.1", "v1.8.0-ycash.beta6.0", "v1.8.0-ycash.beta6.", "v1.8.0-ycash.beta6.1.1"):
            self.assertIn("kogany.tag must be v<version>-ycash.beta6[.<m>]",
                          self.check(self.yugen_text(version="6.24.1-beta6", kogany_tag=bad), "v6.24.1-beta6.yaml"), bad)
        self.assertIn("missing component yugen-bundler", self.check(self.yugen_text().replace("yugen-bundler:\n  commit: %s\n" % ("5" * 40), ""), name))
        with_dd = self.yugen_text() + "ycash-dd:\n  commit: %s\n  tag: vault-params/v6.24.0-beta6\n" % ("2" * 40)
        self.assertIn("unknown section ycash-dd", self.check(with_dd, name))
        self.assertIn("unknown section kogany", self.check(train_text() + "kogany:\n  commit: %s\n  tag: v1.8.0-ycash.rc1\n" % ("3" * 40)))
        self.assertTrue(any("rpcversion" in p for p in self.check(train_text(rpcversion=13))))

    def test_the_pqready_line_testnet_heights(self):
        name = "v6.25.0-beta6.yaml"
        pq = lambda **net: self.check(self.yugen_text(version="6.25.0-beta6", kogany_tag="v1.9.0-ycash.beta6", **net), name)
        self.assertEqual(pq(), [])
        lines = rt.pins(rt.parse_flat(self.yugen_text(version="6.25.0-beta6", kogany_tag="v1.9.0-ycash.beta6"), "x"))
        self.assertIn("TRAIN_TESTNET_FAST_PQ_STEP1_HEIGHT=525856", lines)
        self.assertIn("TRAIN_TESTNET_FAST_PQ_STEP2_HEIGHT=533920", lines)
        self.assertIn("TRAIN_TESTNET_FAST_SAPLING_WO_HEIGHT=535072", lines)
        # Required from 6.25; unknown before it.
        for key in rt.pqready_testnet("6.25.0-beta6"):
            text = self.yugen_text(version="6.25.0-beta6", kogany_tag="v1.9.0-ycash.beta6")
            text = "\n".join(l for l in text.split("\n") if not l.startswith("  %s:" % key)) + "\n"
            self.assertIn("missing testnet.%s" % key, self.check(text, name))
        older = self.yugen_text().replace("testnet:\n", "testnet:\n  fast-pq-step1-height: 525856\n")
        self.assertIn("unknown field testnet.fast-pq-step1-height", self.check(older, "v6.24.0-beta6.yaml"))
        # A height or none.
        self.assertIn("testnet.fast-pq-step1-height is not a height or none: '0'", pq(fast_pq_step1_height="0"))
        self.assertIn("testnet.fast-sapling-wo-height is not a height or none: 'x'", pq(fast_sapling_wo_height="x"))
        self.assertEqual(pq(fast_pq_step1_height="none", fast_pq_step2_height="none", fast_sapling_wo_height="none"), [])
        self.assertEqual(pq(fast_pq_step2_height="none", fast_sapling_wo_height="none"), [])
        # step 1 < step 2 <= W.
        self.assertEqual(pq(fast_pq_step2_height="535072"), [])   # step 2 = W
        self.assertIn("testnet.fast-pq-step1-height 533920 is not below testnet.fast-pq-step2-height 533920",
                      pq(fast_pq_step1_height="533920"))
        self.assertIn("testnet.fast-pq-step1-height 533921 is not below testnet.fast-pq-step2-height 533920",
                      pq(fast_pq_step1_height="533921"))
        self.assertIn("testnet.fast-pq-step2-height 533920 is above testnet.fast-sapling-wo-height 533919",
                      pq(fast_sapling_wo_height="533919"))
        # A later height only with the earlier ones; a placeholder stands for a height.
        self.assertIn("testnet.fast-pq-step2-height without testnet.fast-pq-step1-height", pq(fast_pq_step1_height="none"))
        self.assertIn("testnet.fast-sapling-wo-height without testnet.fast-pq-step2-height", pq(fast_pq_step2_height="none"))
        self.assertEqual(pq(fast_pq_step2_height="placeholder"), [])
        self.assertIn("testnet.fast-pq-step2-height without testnet.fast-pq-step1-height",
                      pq(fast_pq_step1_height="none", fast_pq_step2_height="placeholder"))

    def test_the_sapling_no_deposit_key_follows_the_version(self):
        old, new = "fast-sapling-wo-height", "fast-sapling-nd-height"

        def text(version):
            stage = version.partition("-")[2]
            return self.yugen_text(version=version, kogany_tag="v1.9.0-ycash.%s" % stage, fast_set_id=ATT)

        for version in ("6.25.0-beta1", "6.25.0-beta6"):
            self.assertEqual(rt.pqready_testnet(version)[2], old, version)
        for version in ("6.25.0-beta7", "6.25.0-beta10", "6.25.0-rc1", "6.25.0", "6.25.1-beta1", "6.26.0-beta1"):
            self.assertEqual(rt.pqready_testnet(version)[2], new, version)
        for version, right, wrong in (("6.25.0-beta6", old, new), ("6.25.0-beta7", new, old), ("6.25.0-rc1", new, old)):
            name, good = "v%s.yaml" % version, text(version)
            self.assertEqual(self.check(good, name), [])
            self.assertIn("TRAIN_TESTNET_%s=535072" % right.upper().replace("-", "_"), rt.pins(rt.parse_flat(good, "x")))
            # The wrong key for the version, and both keys at once: refused.
            self.assertEqual(self.check(good.replace(right, wrong), name),
                             ["missing testnet.%s" % right, "unknown field testnet.%s" % wrong])
            both = good.replace("  %s:" % right, "  %s: 535072\n  %s:" % (wrong, right))
            self.assertEqual(self.check(both, name), ["unknown field testnet.%s" % wrong])
        # The order rule is the same under the new key.
        below = text("6.25.0-beta7").replace("%s: 535072" % new, "%s: 533919" % new)
        self.assertIn("testnet.fast-pq-step2-height 533920 is above testnet.%s 533919" % new, self.check(below, "v6.25.0-beta7.yaml"))
        alone = text("6.25.0-beta7").replace("fast-pq-step2-height: 533920", "fast-pq-step2-height: none")
        self.assertIn("testnet.%s without testnet.fast-pq-step2-height" % new, self.check(alone, "v6.25.0-beta7.yaml"))

    def test_the_beta7_testnet_keys_and_bundler_image(self):
        name = "v6.25.0-beta7.yaml"
        b7 = lambda **net: self.yugen_text(version="6.25.0-beta7", kogany_tag="v1.9.0-ycash.beta7", **net)
        self.assertEqual(self.check(b7(), name), [])
        self.assertIn("TRAIN_TESTNET_FAST_PQ_USE_HEIGHT=537000", rt.pins(rt.parse_flat(b7(), "x")))
        for key in rt.PQ_FEATURES_KEYS:   # required after 6.25.0-beta6, unknown up to it
            text = "\n".join(l for l in b7().split("\n") if not l.startswith("  %s:" % key)) + "\n"
            self.assertIn("missing testnet.%s" % key, self.check(text, name))
            older = self.yugen_text(version="6.25.0-beta6", kogany_tag="v1.9.0-ycash.beta6").replace(
                "testnet:\n", "testnet:\n  %s: 537000\n" % key)
            self.assertIn("unknown field testnet.%s" % key, self.check(older, "v6.25.0-beta6.yaml"))
        self.assertEqual(self.check(b7(fast_pq_use_height="none", fast_peer_minimum="none"), name), [])
        self.assertIn("testnet.fast-pq-use-height and testnet.fast-peer-minimum are set together or not at all",
                      self.check(b7(fast_peer_minimum="none"), name))
        self.assertIn("testnet.fast-peer-minimum is not a number or none: 'x'", self.check(b7(fast_peer_minimum="x"), name))
        self.assertIn("TRAIN_YUGEN_BUNDLER_IMAGE=" + IMAGE, rt.pins(rt.parse_flat(b7(), "x")))
        self.assertIn("missing yugen-bundler.image", self.check(b7().replace(IMAGE_LINE, ""), name))
        self.assertIn("yugen-bundler.image is not an image with a sha256 digest: 'latest'",
                      self.check(b7().replace(IMAGE, "latest"), name))
        self.assertEqual(self.check(b7().replace(IMAGE, "sha256:" + "cd" * 32), name), [])
        b6 = self.yugen_text(version="6.25.0-beta6", kogany_tag="v1.9.0-ycash.beta6") + IMAGE_LINE
        self.assertIn("unknown field yugen-bundler.image", self.check(b6, "v6.25.0-beta6.yaml"))

    def test_the_trains_in_releases_pass(self):
        for f in ("v6.25.0-beta6.yaml", "v6.25.0-beta7.yaml"):
            path = os.path.join(HERE, "..", "releases", f)
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(rt.validate(rt.parse_flat(fh.read(), f), path), [], f)

    def test_a_skeleton_passes_its_shape_and_lists_its_placeholders(self):
        text = train_text(version="6.22.0-beta3").replace("  rpcversion: 8", "  rpcversion: placeholder")
        text = text.replace("  commit: " + "2" * 40, "  commit: placeholder")
        self.assertEqual(self.check(text, "v6.22.0-beta3.yaml"), [])
        train = rt.parse_flat(text, "x")
        self.assertIn("release.rpcversion", rt.placeholders(train))
        self.assertIn("ycash6.commit", rt.placeholders(train))
        self.assertEqual(rt.placeholders(rt.parse_flat(train_text(), "x")), [])
        # The version and the tags are never placeholders: they name the file and the release.
        bad = train_text().replace("tag: v6.22.0-rc1", "tag: placeholder")
        self.assertIn("ycash6.tag cannot be a placeholder", self.check(bad))
        self.assertIn("release.version cannot be a placeholder", self.check(train_text().replace("  version: 6.22.0-rc1", "  version: placeholder")))

    def test_pins_refuses_a_skeleton_and_check_passes_it_offline(self):
        tmp = tempfile.mkdtemp(prefix="release-train-skel-")
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "v6.22.0-beta3.yaml")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(train_text(version="6.22.0-beta3").replace("  commit: " + "2" * 40, "  commit: placeholder", 1))
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            self.assertEqual(rt.main(["pins", path]), 1)
            self.assertEqual(rt.main(["check", "--online", path]), 0)   # never goes online
        self.assertIn("is a skeleton", err.getvalue())
        self.assertIn("ycash6.commit", err.getvalue())
        self.assertNotIn("TRAIN_", out.getvalue())
        self.assertIn("SKELETON", out.getvalue())

    def test_pins_exits_non_zero_on_the_beta7_skeleton_and_a_train_without_its_image(self):
        tmp = tempfile.mkdtemp(prefix="release-train-pins-")
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "v6.25.0-beta7.yaml")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.yugen_text(version="6.25.0-beta7", kogany_tag="v1.9.0-ycash.beta7").replace(IMAGE_LINE, ""))
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            self.assertEqual(rt.main(["pins", path]), 1)
            self.assertEqual(rt.main(["check", path]), 1)
            self.assertEqual(rt.main(["pins", os.path.join(HERE, "..", "releases", "v6.25.0-beta7.yaml")]), 1)
        self.assertIn("missing yugen-bundler.image", err.getvalue())
        self.assertIn("missing yugen-bundler.image", out.getvalue())
        self.assertIn("is a skeleton", err.getvalue())
        self.assertNotIn("TRAIN_", out.getvalue())

    def test_the_flat_shape_is_strict(self):
        for bad in ("release:\n version: x\n", "release:\n  version: a\n  version: b\n", "  orphan: x\n",
                    "release:\nrelease:\n"):
            with self.assertRaises(rt.TrainError):
                rt.parse_flat(bad, "x")

    def test_readers(self):
        self.assertEqual(rt.node_rpcversion("static const int YELLOWBACK_RPC_VERSION = 8;   // 8: fees"), 8)
        self.assertIsNone(rt.node_rpcversion("nothing"))
        self.assertEqual(rt.contract_rpcversion('{"rpcversion": 8}'), 8)
        self.assertIsNone(rt.contract_rpcversion('{"rpcversion": true}'))
        self.assertIsNone(rt.contract_rpcversion("not json"))
        self.assertEqual(rt.wyec_pin("x\nWYEC_COMMIT=%s\n" % ("e" * 40)), "e" * 40)


class Online(unittest.TestCase):
    """check_online against file:// fixtures: every component a one-commit repository."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="release-train-test-")
        self.addCleanup(shutil.rmtree, self.tmp)
        self.wyec = make_repo(os.path.join(self.tmp, "src", "wyec"), {"README": "wyec\n"})
        node = {"src/rpc/yellowback.cpp": "static const int YELLOWBACK_RPC_VERSION = 8;\n",
                "doc/yellowback-rpc-contract.json": '{"rpcversion": 8}\n'}
        files = {
            "ycash6": node, "ycash-dd": node,
            "yecwallet-dd": {"docs/yellowback-rpc-contract.json": '{"rpcversion": 8}\n'},
            "lightwalletd-dd": {"testdata/yellowback/contract.json": '{"rpcversion": 8}\n'},
            "hawkeye": {"eth/tools/fetch-wyec.sh": "WYEC_COMMIT=%s\n" % self.wyec},
        }
        self.commits = {"wyec": self.wyec}
        manifest = ["wyec:", "  url: file://%s/src/wyec" % self.tmp, "  branch: upgrade/vault"]
        for name in rt.COMPONENTS:
            if name == "wyec":
                continue
            self.commits[name] = make_repo(os.path.join(self.tmp, "src", name), files.get(name, {"README": name + "\n"}))
            manifest += ["%s:" % name, "  url: file://%s/src/%s" % (self.tmp, name), "  branch: upgrade/vault"]
        self.commits["workspace"] = make_repo(os.path.join(self.tmp, "src", "workspace"),
                                              {"scripts/extract_spec.py": "", "docs/x.md": ""})
        repos_file = os.path.join(self.tmp, "repos.yaml")
        with open(repos_file, "w", encoding="utf-8") as fh:
            fh.write("\n".join(manifest) + "\n")
        self.saved = rt.REPOS_FILE, rt.WORKSPACE_URL, rt.spec_check
        rt.REPOS_FILE, rt.WORKSPACE_URL = repos_file, "file://%s/src/workspace" % self.tmp
        self.spec_calls = []
        rt.spec_check = lambda ws, mode, trees: (self.spec_calls.append((ws, mode, trees)) or (True, "spec ok"))

    def tearDown(self):
        rt.REPOS_FILE, rt.WORKSPACE_URL, rt.spec_check = self.saved

    def run_check(self, text):
        train = rt.parse_flat(text, "x")
        self.assertEqual(rt.validate(train), [])
        scratch = tempfile.mkdtemp(dir=self.tmp)
        with contextlib.redirect_stdout(io.StringIO()):
            return rt.check_online(train, scratch, log=lambda *_: None)

    def test_a_consistent_train_passes(self):
        self.assertEqual(self.run_check(train_text(commits=self.commits)), [])
        (ws, mode, trees), = self.spec_calls
        self.assertEqual(mode, "--check-fees")
        self.assertTrue(os.path.isfile(os.path.join(trees["EXTRACT_SPEC_WALLET_DIR"], "docs", "yellowback-rpc-contract.json")))
        self.assertTrue(os.path.isfile(os.path.join(ws, "scripts", "extract_spec.py")))

    def yugen_fixture(self, rpc=13, fork_rev=None, version="6.24.0-beta6", branch="upgrade/yugen", ktag="v1.8.0-ycash.beta6", train_rpc=13,
                      features=(537000, 270400, 537000, 537000), **at):
        """The Yugen line's extra components: ycash6/kogany on upgrade/yugen, the bundler by YUGEN_URLS. `at` puts one
        place at another rpcversion than `rpc`: kogany_yugen, kogany_yed, kogany_doc, dd, wallet, lwd."""
        src = os.path.join(self.tmp, "src")
        commits = dict(self.commits)
        for name in ("librustzcash6", "zakura-common-ycash"):
            if name not in commits:
                commits[name] = make_repo(os.path.join(src, name), {"README": name + "\n"})
        cargo = lambda frag, rev: '[patch.crates-io]\nx = { git = "https://github.com/%s.git", rev = "%s" }\n' % (frag, rev)
        ycash6 = os.path.join(src, "ycash6")
        git(ycash6, "checkout", "-q", "-b", branch)
        for rel, text in {"src/rpc/yellowback.cpp": "static const int YELLOWBACK_RPC_VERSION = %d;\n" % rpc,
                          "src/rpc/yugen.cpp": "static const int YUGEN_RPC_VERSION = %d;\n" % rpc,
                          "doc/yellowback-rpc-contract.json": '{"rpcversion": %d}\n' % rpc,
                          "Cargo.toml": cargo("boyfromcave/librustzcash6", fork_rev or commits["librustzcash6"]),
                          # ycash6's params tool: prints the extractor's testnet-yb-fast features (0: unset)
                          rt.YCASH6_PARAMS_TOOL: "import json\nprint(json.dumps({'test': {'fast': {'pq_features_use_height': %d, "
                                                 "'pq_features_protocol_version': %d}}}))\n" % (features[0], features[1])}.items():
            os.makedirs(os.path.dirname(os.path.join(ycash6, rel)) or ycash6, exist_ok=True)
            with open(os.path.join(ycash6, rel), "w", encoding="utf-8") as fh:
                fh.write(text)
        git(ycash6, "add", "-A"); git(ycash6, "commit", "-q", "-m", "yugen")
        commits["ycash6"] = git(ycash6, "rev-parse", "HEAD")
        for name, key, rels in (("ycash-dd", "dd", ["src/rpc/yellowback.cpp", "doc/yellowback-rpc-contract.json"]),
                                ("yecwallet-dd", "wallet", ["docs/yellowback-rpc-contract.json"]),
                                ("lightwalletd-dd", "lwd", ["testdata/yellowback/contract.json"])):
            repo = os.path.join(src, name)
            git(repo, "checkout", "-q", "-b", branch)
            for rel in rels:
                with open(os.path.join(repo, rel), encoding="utf-8") as fh:
                    text = fh.read().replace("8", str(at.get(key, rpc)))
                with open(os.path.join(repo, rel), "w", encoding="utf-8") as fh:
                    fh.write(text)
            git(repo, "commit", "-q", "-am", "rpcversion")
            commits[name] = git(repo, "rev-parse", "HEAD")
        commits["kogany"] = make_repo(os.path.join(src, "kogany"), {
            "crates/kogany-rpc/src/yugen.rs": "pub const YUGEN_RPC_VERSION: i64 = %d;\n" % at.get("kogany_yugen", rpc),
            "crates/kogany-rpc/src/yed/mod.rs": "pub const YED_RPC_VERSION: i64 = %d;\n" % at.get("kogany_yed", rpc),
            "doc/yellowback-rpc-contract.json": '{"rpcversion": %d}\n' % at.get("kogany_doc", rpc),
            "Cargo.toml": cargo("boyfromcave/zakura-common-ycash", commits["zakura-common-ycash"]),
            rt.KOGANY_PARAMS_TOOL: "import re\ndef pq_features_from_source(t):\n    h = re.search(r'USE_HEIGHT_FAST: Option<Height> = (?:None|Some\\(Height\\((\\d+)\\)\\))', t).group(1)\n"
                                   "    return {'PQ_FEATURES_USE_HEIGHT_FAST': int(h) if h else None, 'PQ_FEATURES_PROTOCOL_VERSION_FAST': 270400}\n",
            rt.KOGANY_PARAMS_SOURCE: "pub const PQ_FEATURES_USE_HEIGHT_FAST: Option<Height> = %s;\n" % (
                "Some(Height(%d))" % features[2] if features[2] else "None")}, branch=branch)
        yew = os.path.join(src, "yew")
        os.makedirs(os.path.join(yew, "core", "src"))
        with open(os.path.join(yew, rt.YEW_PARAMS_SOURCE), "w", encoding="utf-8") as fh:
            fh.write(yew_params(features[3]))
        git(yew, "add", "-A"); git(yew, "commit", "-q", "-m", "heights")
        commits["yew"] = git(yew, "rev-parse", "HEAD")
        commits["yugen-bundler"] = make_repo(os.path.join(src, "yugen-bundler"), {"README": "b\n"}, branch=branch)
        with open(rt.REPOS_FILE, "a", encoding="utf-8") as fh:
            for name in ("kogany", "zakura-common-ycash"):
                fh.write("%s:\n  url: file://%s/%s\n  branch: upgrade/vault\n" % (name, src, name))
        saved = dict(rt.YUGEN_URLS)
        rt.YUGEN_URLS["yugen-bundler"] = "file://%s/yugen-bundler" % src
        self.addCleanup(lambda: (rt.YUGEN_URLS.clear(), rt.YUGEN_URLS.update(saved)))
        text = train_text(version=version, commits=commits, rpcversion=train_rpc, fast_set_id="none")
        text = text.replace("ycash-dd:\n  commit: %s\n  tag: vault-params/v%s\n" % (commits["ycash-dd"], version), "")
        return text + "kogany:\n  commit: %s\n  tag: %s\nzakura-common-ycash:\n  commit: %s\nyugen-bundler:\n  commit: %s\n" % (
            commits["kogany"], ktag, commits["zakura-common-ycash"], commits["yugen-bundler"]) + (IMAGE_LINE if rt.features_line({"release": {"version": version}}) else "")

    def test_the_yugen_line_online(self):
        self.assertEqual(self.run_check(self.yugen_fixture(kogany_yed=11)), [])   # as the 6.24 releases shipped
        self.assertEqual(self.spec_calls, [])   # a train up to 6.25.0-beta6: copies not compared

    def test_the_pqready_line_online_reads_upgrade_pqready(self):
        self.assertEqual(rt.line_branch({"release": {"version": "6.25.0-beta6"}}), "upgrade/pqready")
        self.assertEqual(rt.line_branch({"release": {"version": "6.24.1-beta6"}}), "upgrade/yugen")
        text = self.yugen_fixture(rpc=14, version="6.25.0-beta6", branch="upgrade/pqready", ktag="v1.9.0-ycash.beta6", train_rpc=14,
                                  lwd=13)
        self.assertEqual(self.run_check(text), [])   # the last train whose copies are not compared
        self.assertEqual(self.spec_calls, [])

    def beta7(self, rpc=15, **at):
        return self.yugen_fixture(rpc=rpc, version="6.25.0-beta7", branch="upgrade/pqready", ktag="v1.10.0-ycash.beta7", train_rpc=15, **at)

    def compared(self, *left_out):
        """A spec_check that reports every copy as compared but those of the trees in left_out, as extract_spec.py prints it."""
        def run(ws, mode, trees):
            self.spec_calls.append((ws, mode, trees))
            var = {name: v for name, (v, _) in rt.YUGEN_SPEC_TREES.items()}
            paths = [os.path.join(trees[var[n]], c) for n, copies in rt.YUGEN_SPEC_COPIES.items() if n not in left_out for c in copies]
            skipped = "".join("spec-check-beta7: skipped %s (not the beta7 line)\n" % n for n in left_out)
            return True, "%sspec-check-beta7: %d beta7 copies match (%s)" % (skipped, len(paths), ", ".join(paths))
        rt.spec_check = run

    def test_a_train_at_rpcversion_15(self):
        self.compared()
        self.assertEqual(self.run_check(self.beta7()), [])
        (_, mode, trees), = self.spec_calls
        self.assertEqual(mode, "--check-beta7")
        self.assertEqual(sorted(trees), ["EXTRACT_SPEC_KOGANY_DIR", "EXTRACT_SPEC_LWD_DIR", "EXTRACT_SPEC_NODE6_DIR",
                                         "EXTRACT_SPEC_NODE_DIR", "EXTRACT_SPEC_WALLET_DIR"])
        self.assertTrue(os.path.isdir(os.path.join(trees["EXTRACT_SPEC_KOGANY_DIR"], "crates", "kogany-rpc")))

    def test_a_train_whose_use_height_differs_from_ycash6_is_refused(self):
        self.compared()
        self.assertEqual(self.run_check(self.beta7(features=(537016, 270400, 537000, 537000))),
                         ["ycash6: compiles testnet-yb-fast's first-use height 537016, the train says 537000"])

    def test_a_train_whose_use_height_kogany_lacks_is_refused(self):
        self.compared()
        self.assertEqual(self.run_check(self.beta7(features=(537000, 270400, 0, 537000))),
                         ["kogany: compiles testnet-yb-fast's first-use height none, the train says 537000",
                          "kogany: compiles testnet-yb-fast's peer minimum none, the train says 270400"])

    def test_a_train_whose_use_height_differs_from_yew_is_refused(self):
        self.compared()
        self.assertEqual(self.run_check(self.beta7(features=(537000, 270400, 537000, 0))),
                         ["yew: core/src/params.rs first-use heights none, the train says 537000"])

    def test_a_train_whose_peer_minimum_differs_is_refused(self):
        self.compared()
        self.assertEqual(self.run_check(self.beta7(features=(537000, 270300, 537000, 537000))),
                         ["ycash6: compiles testnet-yb-fast's peer minimum 270300, the train says 270400"])

    def test_a_train_at_15_refuses_nodes_at_14(self):
        self.compared()
        problems = self.run_check(self.beta7(rpc=14))
        self.assertTrue(any(p.startswith("ycash6: ") and "rpcversion 14" in p for p in problems), problems)

    def test_a_train_at_15_refuses_kogany_alone_at_14(self):
        self.compared()
        self.assertEqual(self.run_check(self.beta7(kogany_yugen=14, kogany_yed=14, kogany_doc=14)),
                         ["kogany: crates/kogany-rpc/src/yugen.rs says rpcversion 14, the train says 15",
                          "kogany: crates/kogany-rpc/src/yed/mod.rs says rpcversion 14, the train says 15"])

    def test_kogany_yed_behind_yugen_is_refused(self):
        self.compared()
        self.assertEqual(self.run_check(self.beta7(kogany_yed=14)),
                         ["kogany: crates/kogany-rpc/src/yed/mod.rs says rpcversion 14, the train says 15"])

    def refuses_copy(self, message, **at):
        self.compared()
        self.assertEqual(self.run_check(self.beta7(**at)), [message + " states rpcversion 14, the train says 15"])

    def test_a_yecwallet_copy_one_behind_is_refused(self):
        self.refuses_copy("yecwallet-dd: docs/yellowback-rpc-contract.json", wallet=14)

    def test_a_lightwalletd_copy_one_behind_is_refused(self):
        self.refuses_copy("lightwalletd-dd: testdata/yellowback/contract.json", lwd=14)

    def test_a_kogany_copy_one_behind_is_refused(self):
        self.refuses_copy("kogany: doc/yellowback-rpc-contract.json", kogany_doc=14)

    def test_a_skipped_copy_is_refused(self):
        # extract_spec.py exits 0 when it skips a tree.
        text = self.beta7()
        for name, copies in rt.YUGEN_SPEC_COPIES.items():
            self.compared(name)
            self.assertEqual(self.run_check(text), ["extract_spec.py --check-beta7 did not compare " +
                                                    ", ".join("%s/%s" % (name, c) for c in copies)])
        rt.spec_check = lambda *_: (True, "spec-check-beta7: no beta7 tree found; nothing checked")
        self.assertTrue(self.run_check(text)[0].startswith("extract_spec.py --check-beta7 did not compare"))

    def test_a_copy_that_differs_is_refused(self):
        rt.spec_check = lambda *_: (False, "spec-check-beta7: STALE")
        self.assertEqual(self.run_check(self.beta7()),
                         ["the contract and spec copies differ from the workspace's (extract_spec.py --check-beta7)"])

    def test_ycash_dd_is_read_at_its_pairing_tag(self):
        # Untagged: the branch tip (at 14 here, refused). Tagged: the tag's commit, whatever the tip says.
        self.compared()
        text = self.beta7(dd=15)
        repo = os.path.join(self.tmp, "src", "ycash-dd")
        good = git(repo, "rev-parse", "HEAD")
        with open(os.path.join(repo, "src/rpc/yellowback.cpp"), "w", encoding="utf-8") as fh:
            fh.write("static const int YELLOWBACK_RPC_VERSION = 14;\n")
        git(repo, "commit", "-q", "-am", "tip at 14")
        problems = self.run_check(text)
        self.assertEqual(len(problems), 1)
        self.assertRegex(problems[0], r"^ycash-dd: src/rpc/yellowback\.cpp at [0-9a-f]{12} says rpcversion 14, the train says 15$")
        git(repo, "tag", "-a", "vault-params/v6.25.0-beta7", "-m", "t", good)
        self.assertEqual(self.run_check(text), [])
        git(repo, "checkout", "-q", "-b", "side")
        git(repo, "commit", "-q", "--allow-empty", "-m", "side")
        git(repo, "tag", "-f", "-a", "vault-params/v6.25.0-beta7", "-m", "t")
        with self.assertRaisesRegex(rt.TrainError, "ycash-dd: tag vault-params/v6.25.0-beta7 names .* not on"):
            self.run_check(text)

    def test_the_yugen_line_online_refuses_a_wrong_rpcversion_and_fork_rev(self):
        problems = self.run_check(self.yugen_fixture(rpc=12, fork_rev="9" * 40))
        self.assertTrue(any("YUGEN_RPC_VERSION" in p or "yugen.rs says rpcversion 12" in p for p in problems), problems)
        self.assertTrue(any("pins librustzcash6" in p for p in problems), problems)

    def test_a_commit_off_the_branch_is_refused(self):
        side = os.path.join(self.tmp, "src", "yolo")
        git(side, "checkout", "-q", "-b", "side")
        with open(os.path.join(side, "x"), "w", encoding="utf-8") as fh:
            fh.write("x")
        git(side, "add", "x")
        git(side, "commit", "-q", "-m", "side")
        off = git(side, "rev-parse", "HEAD")
        git(side, "checkout", "-q", "upgrade/vault")
        problems = self.run_check(train_text(commits=dict(self.commits, yolo=off)))
        self.assertTrue(any(p.startswith("yolo: %s is not on upgrade/vault" % off) for p in problems), problems)

    def test_a_commit_on_a_release_branch_passes_and_on_another_does_not(self):
        repo = os.path.join(self.tmp, "src", "yolo")
        made = {}
        for branch in ("release/6.22", "feature/x"):
            git(repo, "checkout", "-q", "-b", branch, "upgrade/vault")
            with open(os.path.join(repo, "r"), "w", encoding="utf-8") as fh:
                fh.write(branch)
            git(repo, "add", "r")
            git(repo, "commit", "-q", "-m", branch)
            made[branch] = git(repo, "rev-parse", "HEAD")
        git(repo, "checkout", "-q", "upgrade/vault")
        self.assertEqual(self.run_check(train_text(commits=dict(self.commits, yolo=made["release/6.22"]))), [])
        problems = self.run_check(train_text(commits=dict(self.commits, yolo=made["feature/x"])))
        self.assertTrue(any("is not on upgrade/vault or a release/* branch" in p for p in problems), problems)

    def test_a_tag_on_another_commit_is_refused(self):
        repo = os.path.join(self.tmp, "src", "ycash6")
        with open(os.path.join(repo, "y"), "w", encoding="utf-8") as fh:
            fh.write("y")
        git(repo, "add", "y")
        git(repo, "commit", "-q", "-m", "later")
        git(repo, "tag", "-a", "v6.22.0-rc1", "-m", "rc1")
        problems = self.run_check(train_text(commits=self.commits))
        self.assertTrue(any("tag v6.22.0-rc1 names" in p for p in problems), problems)

    def test_rpcversion_and_wyec_disagreements(self):
        repo = os.path.join(self.tmp, "src", "lightwalletd-dd")
        with open(os.path.join(repo, "testdata/yellowback/contract.json"), "w", encoding="utf-8") as fh:
            fh.write('{"rpcversion": 7}\n')
        git(repo, "commit", "-q", "-am", "old contract")
        commits = dict(self.commits, **{"lightwalletd-dd": git(repo, "rev-parse", "HEAD")})
        problems = self.run_check(train_text(commits=commits))
        self.assertEqual(problems, ["lightwalletd-dd: testdata/yellowback/contract.json states rpcversion 7, the train says 8"])
        # A wyec commit on its branch but not the one hawkeye fetches.
        wyec = os.path.join(self.tmp, "src", "wyec")
        with open(os.path.join(wyec, "z"), "w", encoding="utf-8") as fh:
            fh.write("z")
        git(wyec, "add", "z")
        git(wyec, "commit", "-q", "-m", "newer")
        newer = git(wyec, "rev-parse", "HEAD")
        problems = self.run_check(train_text(commits=dict(self.commits, wyec=newer)))
        self.assertEqual(problems, ["hawkeye: eth/tools/fetch-wyec.sh pins wyec %s, the train says %s" % (self.wyec, newer)])
        self.assertEqual(self.spec_calls, [])

    def test_a_train_at_9_runs_the_prefix_check_and_refuses_a_client_at_8(self):
        # rpcversion 9 (D-9): every node line and client copy at 9 runs extract_spec.py --check-prefix; a client
        # copy still at 8 (which plain spec-check skips, one version behind) fails the train.
        commits = dict(self.commits)
        for name, files in (("ycash-dd", ["src/rpc/yellowback.cpp", "doc/yellowback-rpc-contract.json"]),
                            ("ycash6", ["src/rpc/yellowback.cpp", "doc/yellowback-rpc-contract.json"]),
                            ("yecwallet-dd", ["docs/yellowback-rpc-contract.json"]),
                            ("lightwalletd-dd", ["testdata/yellowback/contract.json"])):
            repo = os.path.join(self.tmp, "src", name)
            for rel in files:
                full = os.path.join(repo, rel)
                with open(full, encoding="utf-8") as fh:
                    text = fh.read().replace("= 8;", "= 9;").replace('"rpcversion": 8', '"rpcversion": 9')
                with open(full, "w", encoding="utf-8") as fh:
                    fh.write(text)
            git(repo, "commit", "-q", "-am", "rpcversion 9")
            commits[name] = git(repo, "rev-parse", "HEAD")
        self.assertEqual(self.run_check(train_text(commits=commits, rpcversion=9)), [])
        (ws, mode, trees), = self.spec_calls
        self.assertEqual(mode, "--check-prefix")
        self.spec_calls.clear()
        lwd = os.path.join(self.tmp, "src", "lightwalletd-dd")
        git(lwd, "checkout", "-q", "HEAD~1", "--", "testdata/yellowback/contract.json")
        git(lwd, "commit", "-q", "-am", "back to 8")
        problems = self.run_check(train_text(commits=dict(commits, **{"lightwalletd-dd": git(lwd, "rev-parse", "HEAD")}),
                                             rpcversion=9))
        self.assertEqual(problems, ["lightwalletd-dd: testdata/yellowback/contract.json states rpcversion 8, the train says 9"])


if __name__ == "__main__":
    unittest.main()
