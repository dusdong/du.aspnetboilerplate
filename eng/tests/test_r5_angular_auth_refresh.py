"""AUTH-02 离线判定器的构造记录回归。"""

from argparse import Namespace
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_auth_refresh import INDEX_FORMAT, MODE, WORKFLOW, replay, replay_report
from r5_angular_auth_refresh_evidence import (
    ADAPTER, FESM_SHA, FULL_FAILURE_CASES, LIVE_CASES, PUBLIC_ARCHIVES, TEMPLATE, assess, fixed_input,
)
from r5_angular_anonymous_bootstrap import PACKAGES, PAIR_LOCK
from r5_angular_user_error_fixture import PUBLIC_LOCK
from r5_conf01_test_browser import VERSION
from verify import VerificationError


def event(kind, **fields):
    return {"kind": kind, **fields}


def subscribe(request):
    return event("subscribe", request=request, scope={"application": 1, "client": 2, "interceptor": 3})


def received(request, status=401, session="old-bearer"):
    return event("backend", request=request, url=f"/controlled/{request}", method="GET", status=status,
                 authorization=[session])


def notifications(request):
    return [event("next", request=request, status=200, result=request), event("complete", request=request)]


def checkpoint(kind, *markers):
    return event(kind, pending=list(markers))


def observation(scenario, events):
    return {"scenario": scenario, "angularVersion": "19.2.1", "serviceRegistered": scenario != "default",
            "initialStorageEmpty": True, "observationMs": 750, "observedMs": 750,
            "events": [*events, checkpoint("observation-end"), event("cleanup-end", storageEmpty=True)]}


def default_receipt():
    return observation("default", [
        subscribe("first"), received("first"), event("error", request="first", error="http", status=401),
        checkpoint("first-checkpoint"), subscribe("following"), received("following", status=200),
        *notifications("following"),
    ])


def shared_success_receipt():
    return observation("shared-success", [
        subscribe("first"), received("first"), event("refresh-call"), subscribe("second"), received("second"),
        checkpoint("refresh-pending", "first", "second"), event("refresh-result", outcome="success"),
        received("second", status=200, session="new-bearer"), *notifications("second"),
        received("first", status=200, session="new-bearer"), *notifications("first"),
    ])


def constructed_full(scenario="shared-false"):
    # 仅构造符合契约的离线记录以检验判定器。
    outcome = scenario.split("-")[1]
    error, status = ("http", 401) if outcome == "false" else ("refresh", None)
    return observation(scenario, [
        subscribe("first"), received("first"), event("refresh-call"), subscribe("second"), received("second"),
        checkpoint("refresh-pending", "first", "second"), event("refresh-result", outcome=outcome),
        event("error", request="first", error=error, status=status),
        event("error", request="second", error=error, status=status),
        checkpoint("first-checkpoint"),
        subscribe("following"), received("following"), event("refresh-call"),
        checkpoint("second-refresh-pending", "following"), event("refresh-result", outcome="success"),
        received("following", status=200, session="new-bearer"), *notifications("following"),
    ])


def select(receipt, kind, request=None):
    return next(row for row in receipt["events"] if row["kind"] == kind
                and (request is None or row.get("request") == request))


def shared_pending_receipt(scenario, *, late_401=False):
    receipt = constructed_full(scenario)
    rows = receipt["events"]
    rows.remove(select(receipt, "error", "second"))
    select(receipt, "first-checkpoint")["pending"] = ["second"]
    select(receipt, "observation-end")["pending"] = ["second"]
    rows.insert(-1, event("cleanup-unsubscribe", request="second"))
    if late_401:
        backend = select(receipt, "backend", "second")
        rows.remove(backend)
        rows.insert(rows.index(select(receipt, "refresh-result")) + 1, backend)
    return receipt


class AuthRefreshAssessmentTests(unittest.TestCase):
    def assert_rejected(self, receipt, reason, behavior="nonconforming"):
        result = assess(receipt["scenario"], receipt)
        self.assertEqual(result["behavior"], behavior)
        self.assertEqual(result["execution"], "incomplete" if behavior == "unverified" else "observed")
        self.assertIn(reason, result["failures"])

    def test_accepts_only_observed_default_unauthorized_then_following_result(self):
        result = assess("default", default_receipt())
        self.assertEqual(result, {"execution": "observed", "behavior": "passed", "failures": []})

    def test_only_checkpoints_and_cleanup_cannot_prove_any_scenario_started(self):
        for scenario in LIVE_CASES + FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                if scenario == "default":
                    receipt = default_receipt()
                elif scenario in FULL_FAILURE_CASES:
                    receipt = constructed_full(scenario)
                else:
                    receipt = observation(scenario, [checkpoint("refresh-pending")])
                receipt["events"] = [row for row in receipt["events"]
                                     if "pending" in row or row["kind"] == "cleanup-end"]
                self.assert_rejected(receipt, "receipt:start:first", behavior="unverified")

    def test_same_pending_observation_with_and_without_proof_of_each_start(self):
        for scenario in ("shared-success", *FULL_FAILURE_CASES):
            with self.subTest(case=scenario):
                if scenario == "shared-success":
                    receipt = observation(scenario, [
                        subscribe("first"), received("first"), subscribe("second"), received("second"),
                        checkpoint("refresh-pending", "first", "second"),
                    ])
                    pending = ["first", "second"]
                else:
                    receipt = constructed_full(scenario)
                    receipt["events"].remove(select(receipt, "error", "second"))
                    select(receipt, "first-checkpoint")["pending"] = ["second"]
                    pending = ["second"]
                select(receipt, "observation-end")["pending"] = pending
                receipt["events"][-1:-1] = [event("cleanup-unsubscribe", request=marker) for marker in pending]
                self.assert_rejected(receipt, "observation-end:pending")
                receipt["events"].remove(select(receipt, "backend", "second"))
                self.assert_rejected(receipt, "receipt:start:second", behavior="unverified")

    def test_missing_following_subscription_leaves_its_round_unverified(self):
        for scenario in ("default", *FULL_FAILURE_CASES):
            with self.subTest(case=scenario):
                receipt = default_receipt() if scenario == "default" else constructed_full(scenario)
                receipt["events"].remove(select(receipt, "subscribe", "following"))
                self.assert_rejected(receipt, "receipt:start:following", behavior="unverified")

    def test_following_start_must_belong_to_the_observed_next_round(self):
        receipt = constructed_full()
        rows = receipt["events"]
        subscription = select(receipt, "subscribe", "following")
        rows.remove(subscription)
        rows.insert(rows.index(select(receipt, "first-checkpoint")), subscription)
        self.assert_rejected(receipt, "receipt:start:following", behavior="unverified")

    def test_full_failure_following_round_requires_its_own_initial_401(self):
        receipt = constructed_full()
        receipt["events"].remove(select(receipt, "backend", "following"))
        self.assert_rejected(receipt, "receipt:start:following", behavior="unverified")

    def test_start_requires_one_associated_subscription_and_first_401(self):
        for label in ("missing", "duplicate", "invalid-scope", "wrong-order", "wrong-target", "not-first-401"):
            with self.subTest(case=label):
                receipt = default_receipt()
                rows = receipt["events"]
                subscription = select(receipt, "subscribe", "first")
                request = select(receipt, "backend", "first")
                if label == "missing":
                    rows.remove(subscription)
                elif label == "duplicate":
                    rows.insert(0, subscription.copy())
                elif label == "invalid-scope":
                    subscription["scope"]["client"] = None
                elif label == "wrong-order":
                    rows[0], rows[1] = rows[1], rows[0]
                elif label == "wrong-target":
                    request["url"] = "/controlled/following"
                else:
                    rows.insert(1, received("first", status=200))
                self.assert_rejected(receipt, "receipt:start:first", behavior="unverified")

    def test_normal_following_request_with_wrong_status_was_observed(self):
        receipt = default_receipt()
        select(receipt, "backend", "following")["status"] = 503
        rows = receipt["events"]
        rows.remove(select(receipt, "next", "following"))
        rows.remove(select(receipt, "complete", "following"))
        rows.insert(-2, event("error", request="following", error="http", status=503))
        self.assert_rejected(receipt, "request:following:attempts")

    def test_rejects_default_pending_at_cutoff_and_cleanup_as_error(self):
        receipt = default_receipt()
        receipt["events"].remove(select(receipt, "error", "first"))
        select(receipt, "first-checkpoint")["pending"] = ["first"]
        select(receipt, "observation-end")["pending"] = ["first"]
        receipt["events"].insert(-1, event("cleanup-unsubscribe", request="first"))
        self.assert_rejected(receipt, "request:first:natural-error")

    def test_rejects_timeout_received_instead_of_http_401(self):
        receipt = default_receipt()
        select(receipt, "error", "first").update(error="timeout", status=None)
        self.assert_rejected(receipt, "request:first:natural-error")

    def test_accepts_constructed_complete_two_round_receipts(self):
        for scenario in ("shared-false", "shared-error"):
            with self.subTest(case=scenario):
                result = assess(scenario, constructed_full(scenario))
                self.assertEqual(result, {"execution": "observed", "behavior": "passed", "failures": []})

    def test_mismatched_first_round_input_does_not_identify_a_failure_scenario(self):
        for scenario, other in (("shared-false", "error"), ("shared-error", "false")):
            with self.subTest(case=scenario):
                receipt = constructed_full(scenario)
                select(receipt, "refresh-result")["outcome"] = other
                self.assert_rejected(receipt, "receipt:refresh-input:first", behavior="unverified")

    def test_missing_or_later_refresh_input_does_not_prove_first_round_failure(self):
        for scenario in FULL_FAILURE_CASES:
            for mutation in ("missing", "only-later-round", "released-before-call"):
                with self.subTest(case=scenario, input=mutation):
                    receipt = constructed_full(scenario)
                    rows = receipt["events"]
                    result = select(receipt, "refresh-result")
                    rows.remove(result)
                    if mutation == "only-later-round":
                        rows.insert(rows.index(select(receipt, "second-refresh-pending")) + 1, result)
                    elif mutation == "released-before-call":
                        rows.insert(rows.index(select(receipt, "refresh-call")), result)
                    self.assert_rejected(receipt, "receipt:refresh-input:first", behavior="unverified")

    def test_recorded_first_round_input_preserves_observed_duplicate_calls(self):
        receipt = constructed_full()
        rows = receipt["events"]
        rows.insert(rows.index(select(receipt, "refresh-result")) + 1, event("refresh-call"))
        self.assert_rejected(receipt, "refresh:count")

    def test_complete_failure_contract_allows_distinct_natural_error_kinds(self):
        receipt = constructed_full("shared-error")
        select(receipt, "error", "second").update(error="http", status=401)
        self.assertEqual(assess("shared-error", receipt)["behavior"], "passed")
        select(receipt, "error", "second").update(error="timeout", status=None)
        self.assert_rejected(receipt, "request:second:natural-error")

    def test_pending_first_round_is_never_a_pass(self):
        receipt = constructed_full()
        receipt["events"].remove(select(receipt, "error", "second"))
        select(receipt, "first-checkpoint")["pending"] = ["second"]
        self.assert_rejected(receipt, "request:second:natural-error")

    def test_rejects_late_retry_of_each_first_round_request(self):
        for request in ("first", "second"):
            with self.subTest(case=request):
                receipt = constructed_full()
                receipt["events"].insert(-2, received(request, status=200, session="new-bearer"))
                self.assert_rejected(receipt, f"request:{request}:attempts")

    def test_rejects_duplicate_retry_even_with_own_success(self):
        receipt = constructed_full()
        receipt["events"].insert(-2, received("following", status=200, session="new-bearer"))
        self.assert_rejected(receipt, "request:following:attempts")

    def test_rejects_stale_or_multiple_authorization_values(self):
        for label, values in (("old-session", ["old-bearer"]), ("duplicate", ["new-bearer", "new-bearer"])):
            with self.subTest(case=label):
                receipt = constructed_full()
                retry = [row for row in receipt["events"]
                         if row["kind"] == "backend" and row.get("request") == "following"][-1]
                retry["authorization"] = values
                self.assert_rejected(receipt, "request:following:attempts")

    def test_rejects_crossed_result_even_with_completion(self):
        receipt = constructed_full()
        select(receipt, "next", "following")["result"] = "first"
        self.assert_rejected(receipt, "request:following:own-result-and-completion")

    def test_rejects_recovery_using_any_replaced_instance(self):
        for attribute in ("application", "client", "interceptor"):
            with self.subTest(case=attribute):
                receipt = constructed_full()
                select(receipt, "subscribe", "following")["scope"][attribute] = 4
                self.assert_rejected(receipt, "request:following:same-instance")

    def test_rejects_claimed_independent_recovery_without_second_refresh(self):
        receipt = constructed_full("shared-error")
        rows = receipt["events"]
        second_call = [index for index, row in enumerate(rows) if row["kind"] == "refresh-call"][-1]
        rows[second_call:] = [
            checkpoint("second-refresh-pending", "following"), checkpoint("observation-end", "following"),
            event("cleanup-unsubscribe", request="following"), event("cleanup-end", storageEmpty=True),
        ]
        self.assert_rejected(receipt, "round:independent-refresh")

    def test_late_401_is_unverified_and_same_pending_with_overlap_is_nonconforming(self):
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                self.assert_rejected(shared_pending_receipt(scenario, late_401=True),
                                     "receipt:overlap:401-after-result", behavior="unverified")
                self.assert_rejected(shared_pending_receipt(scenario), "request:second:natural-error")

    def test_either_request_can_trigger_the_same_shared_failure(self):
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                receipt = constructed_full(scenario)
                expected = assess(scenario, receipt)
                self.assertEqual(expected["behavior"], "passed")
                rows = receipt["events"]
                for kind in ("subscribe", "backend"):
                    first = rows.index(select(receipt, kind, "first"))
                    second = rows.index(select(receipt, kind, "second"))
                    rows[first], rows[second] = rows[second], rows[first]
                self.assertEqual(assess(scenario, receipt), expected)

    def test_pending_members_are_unordered_but_missing_or_repeated_members_are_detected(self):
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                receipt = constructed_full(scenario)
                expected = assess(scenario, receipt)
                self.assertEqual(expected["behavior"], "passed")
                checkpoint = select(receipt, "refresh-pending")
                checkpoint["pending"] = ["second", "first"]
                self.assertEqual(assess(scenario, receipt), expected)
                checkpoint["pending"] = ["second"]
                self.assert_rejected(receipt, "receipt:overlap:pending-members", behavior="unverified")
                checkpoint["pending"] = ["second", "first", "second"]
                self.assert_rejected(receipt, "receipt:checkpoints", behavior="unverified")

    def test_overlap_requires_second_401_after_call_and_before_checkpoint(self):
        for scenario in FULL_FAILURE_CASES:
            for anchor, failure in (("refresh-call", "401-before-call"), ("refresh-pending", "checkpoint-order")):
                with self.subTest(case=scenario, boundary=anchor):
                    receipt = constructed_full(scenario)
                    rows = receipt["events"]
                    backend = select(receipt, "backend", "second")
                    subscription = select(receipt, "subscribe", "second")
                    rows.remove(backend)
                    rows.remove(subscription)
                    position = rows.index(select(receipt, anchor)) + (anchor == "refresh-pending")
                    rows[position:position] = [subscription, backend]
                    self.assert_rejected(receipt, f"receipt:overlap:{failure}", behavior="unverified")

    def test_two_calls_before_first_result_cannot_prove_one_shared_refresh(self):
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                receipt = constructed_full(scenario)
                rows = receipt["events"]
                rows.insert(rows.index(select(receipt, "refresh-result")), event("refresh-call"))
                self.assert_rejected(receipt, "receipt:overlap:ambiguous-refresh", behavior="unverified")

    def test_pending_checkpoint_must_link_active_requests_in_the_same_instance(self):
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                receipt = constructed_full(scenario)
                select(receipt, "subscribe", "second")["scope"]["client"] = 4
                self.assert_rejected(receipt, "receipt:overlap:instance", behavior="unverified")
                receipt = constructed_full(scenario)
                rows = receipt["events"]
                error = select(receipt, "error", "second")
                rows.remove(error)
                rows.insert(rows.index(select(receipt, "refresh-pending")), error)
                self.assert_rejected(receipt, "receipt:overlap:pending-terminal", behavior="unverified")

    def test_cannot_borrow_a_later_refresh_result_to_prove_overlap(self):
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                receipt = shared_pending_receipt(scenario, late_401=True)
                rows = receipt["events"]
                pending = select(receipt, "refresh-pending")
                rows.remove(pending)
                later_401 = rows.index(select(receipt, "backend", "second"))
                rows[later_401 + 1:later_401 + 1] = [
                    event("refresh-call"), pending,
                    event("refresh-result", outcome=scenario.split("-")[1]),
                ]
                self.assert_rejected(receipt, "receipt:overlap:401-after-result", behavior="unverified")

    def test_missing_required_checkpoint_leaves_behavior_unverified(self):
        for kind in ("refresh-pending", "first-checkpoint", "second-refresh-pending", "observation-end"):
            with self.subTest(case=kind):
                receipt = default_receipt() if kind == "observation-end" else constructed_full()
                receipt["events"].remove(select(receipt, kind))
                self.assert_rejected(receipt, "receipt:checkpoints", behavior="unverified")

    def test_malformed_or_reordered_checkpoint_leaves_behavior_unverified(self):
        receipt = default_receipt()
        check = select(receipt, "first-checkpoint")
        check["pending"] = "first"
        self.assert_rejected(receipt, "receipt:checkpoints", behavior="unverified")
        check["pending"] = []
        receipt["events"].remove(check)
        receipt["events"].insert(-1, check)
        self.assert_rejected(receipt, "receipt:checkpoints", behavior="unverified")

    def test_substantially_short_or_overrun_observation_leaves_behavior_unverified(self):
        for label, elapsed in (("premature-cutoff", 1), ("timer-overrun", 1400)):
            with self.subTest(case=label):
                receipt = default_receipt()
                receipt["observedMs"] = elapsed
                self.assert_rejected(receipt, "receipt:window", behavior="unverified")
        receipt = default_receipt()
        receipt["observedMs"] = 752
        self.assertEqual(assess("default", receipt)["behavior"], "passed")

    def test_missing_or_failed_cleanup_leaves_behavior_unverified(self):
        receipt = default_receipt()
        cleanup = receipt["events"].pop()
        self.assert_rejected(receipt, "receipt:cleanup", behavior="unverified")
        receipt["events"].append(cleanup | {"storageEmpty": False})
        self.assert_rejected(receipt, "receipt:cleanup", behavior="unverified")

    def test_pending_without_cleanup_or_later_terminal_leaves_behavior_unverified(self):
        receipt = default_receipt()
        receipt["events"].remove(select(receipt, "error", "first"))
        select(receipt, "first-checkpoint")["pending"] = ["first"]
        select(receipt, "observation-end")["pending"] = ["first"]
        self.assert_rejected(receipt, "receipt:cleanup", behavior="unverified")

    def test_late_terminal_observed_with_cleanup_is_nonconforming(self):
        receipt = default_receipt()
        error = select(receipt, "error", "first")
        receipt["events"].remove(error)
        select(receipt, "first-checkpoint")["pending"] = ["first"]
        select(receipt, "observation-end")["pending"] = ["first"]
        receipt["events"].insert(-1, error)
        self.assert_rejected(receipt, "request:first:natural-error")

    def test_incomplete_and_unexecuted_records_are_unverified(self):
        receipt = constructed_full()
        del select(receipt, "backend", "second")["authorization"]
        self.assert_rejected(receipt, "receipt:events", behavior="unverified")
        self.assertEqual(assess("shared-error", None),
                         {"execution": "unverified", "behavior": "unverified", "failures": ["receipt:missing"]})

    def test_fixed_identity_rejects_side_mix_and_modified_fesm(self):
        evidence = {"input": {"lock": {"sha256": PUBLIC_LOCK}, "packages": {
            name: {"version": version, "sha256": PUBLIC_ARCHIVES[name]} for name, (version, *_) in PACKAGES.items()
        }}, "build": {"adapter": {"sha256": FESM_SHA}}}
        self.assertTrue(fixed_input(evidence, "public"))
        self.assertFalse(fixed_input(evidence, "pair"))
        evidence["build"]["adapter"]["sha256"] = "0" * 64
        self.assertFalse(fixed_input(evidence, "public"))

    def test_offline_entry_rejects_unexecuted_envelope(self):
        with self.assertRaises(VerificationError):
            replay_report({"workflow": WORKFLOW, "mode": MODE, "execution": "unverified",
                           "sourceInput": {"templateCommit": TEMPLATE, "adapterCommit": ADAPTER},
                           "browser": {"version": VERSION}, "sides": {}})


def synthetic_cli_report():
    # 仅提供 CLI 回归输入。各侧构建摘要用测试文本生成。
    report = {
        "syntheticRegression": True, "workflow": WORKFLOW, "mode": MODE, "execution": "completed",
        "purpose": "full-contract", "browser": {"version": VERSION},
        "sourceInput": {"templateCommit": TEMPLATE, "adapterCommit": ADAPTER,
                        "defaultInterceptorRegistered": True, "defaultRefreshServiceRegistered": False},
        "cleanup": {"chromeStopped": True, "portsReleased": {"40001": True, "40002": True},
                    "temporaryDirectoriesRemaining": []},
        "sides": {},
    }
    for label, lock in (("public", PUBLIC_LOCK), ("pair", PAIR_LOCK)):
        packages = {name: {"version": version, "sha256": PUBLIC_ARCHIVES[name] if label == "public" else sealed}
                    for name, (version, _, _, sealed) in PACKAGES.items()}
        scripts = {name: {"status": 200, "sha256": sha256(f"synthetic:{label}:{name}".encode()).hexdigest()}
                   for name in ("fixture.js", "abp.js")}
        observations = [default_receipt(), shared_success_receipt(),
                        *(constructed_full(scenario) for scenario in FULL_FAILURE_CASES)]
        report["sides"][label] = {
            "execution": "completed", "inputUnchanged": True,
            "input": {"lock": {"sha256": lock}, "packages": packages},
            "types": {"exitCode": 0},
            "build": {"exitCode": 0, "adapter": {"sha256": FESM_SHA},
                      "bundle": {"sha256": scripts["fixture.js"]["sha256"]},
                      "resourceScript": {"sha256": scripts["abp.js"]["sha256"]}},
            "cases": {record["scenario"]: {"observed": record, "receivedScripts": scripts, "pageErrors": []}
                      for record in observations},
        }
    return report


def invoke_cli(*args):
    entry = Path(__file__).resolve().parents[1] / "r5_angular_auth_refresh.py"
    argv = [sys.executable, "-E", "-S", "-B", str(entry), *args]
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", timeout=10)


class AuthRefreshSyntheticCliTests(unittest.TestCase):
    def invoke(self, report, *, expected, digest=None):
        self.assertIs(report["syntheticRegression"], True)
        with TemporaryDirectory(prefix="auth02-synthetic-cli-") as directory:
            path = Path(directory) / "synthetic-report.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            result = invoke_cli("replay", "--report", str(path), "--sha256",
                                digest if digest is not None else sha256(path.read_bytes()).hexdigest())
        self.assertEqual(result.returncode, expected, result.stderr)
        return result

    def test_cli_keeps_synthetic_dual_pass_separate_from_real_acceptance(self):
        result = self.invoke(synthetic_cli_report(), expected=2)
        report = json.loads(result.stdout)
        self.assertIs(report["syntheticRegression"], True)
        self.assertEqual((report["behavior"], report["syntheticBehavior"]), ("unverified", "passed"))
        for cases in report["sides"].values():
            for scenario in ("default", "shared-success", *FULL_FAILURE_CASES):
                self.assertEqual(cases[scenario], {"execution": "observed", "behavior": "passed", "failures": []})

    def test_cli_distinguishes_wrong_failure_labels_from_observed_behavior(self):
        sample = synthetic_cli_report()
        for scenario, other in (("shared-false", "error"), ("shared-error", "false")):
            record = sample["sides"]["public"]["cases"][scenario]["observed"]
            select(record, "refresh-result")["outcome"] = other
        report = json.loads(self.invoke(sample, expected=2).stdout)
        self.assertEqual((report["behavior"], report["syntheticBehavior"]), ("unverified", "unverified"))
        for scenario in FULL_FAILURE_CASES:
            self.assertEqual(report["sides"]["public"][scenario], {
                "execution": "incomplete", "behavior": "unverified", "failures": ["receipt:refresh-input:first"],
            })

    def test_cli_requires_both_baselines_in_every_side(self):
        for label, scenario in (("public", "default"), ("pair", "shared-success")):
            with self.subTest(side=label, case=scenario):
                report = synthetic_cli_report()
                del report["sides"][label]["cases"][scenario]
                result = json.loads(self.invoke(report, expected=2).stdout)
                self.assertEqual(result["sides"][label][scenario]["execution"], "unverified")

    def test_cli_rejects_one_side_and_scripts_from_another_build(self):
        report = synthetic_cli_report()
        del report["sides"]["pair"]
        self.assertIn("回执缺少固定组合", self.invoke(report, expected=2).stderr)
        report = synthetic_cli_report()
        pair = report["sides"]["pair"]["cases"]["shared-error"]
        pair["receivedScripts"] = report["sides"]["public"]["cases"]["shared-error"]["receivedScripts"]
        self.assertIn("pair shared-error", self.invoke(report, expected=2).stderr)

    def test_cli_keeps_partial_report_and_its_relabel_unverified(self):
        report = synthetic_cli_report()
        report["purpose"] = "live-scope"
        for side in report["sides"].values():
            side["requiredFailureCases"] = {case: assess(case, None) for case in FULL_FAILURE_CASES}
            for case in FULL_FAILURE_CASES:
                del side["cases"][case]
        result = json.loads(self.invoke(report, expected=2).stdout)
        for cases in result["sides"].values():
            self.assertEqual(cases["shared-false"]["execution"], "unverified")
        report["purpose"] = "full-contract"
        self.assertIn("局部实跑的缺项登记", self.invoke(report, expected=2).stderr)

    def test_cli_preserves_pending_behavior_when_first_failure_input_is_proven(self):
        report = synthetic_cli_report()
        record = report["sides"]["pair"]["cases"]["shared-error"]["observed"]
        record["events"].remove(select(record, "error", "second"))
        select(record, "first-checkpoint")["pending"] = ["second"]
        select(record, "observation-end")["pending"] = ["second"]
        record["events"].insert(-1, event("cleanup-unsubscribe", request="second"))
        result = json.loads(self.invoke(report, expected=2).stdout)
        self.assertEqual(result["sides"]["pair"]["shared-error"]["execution"], "observed")
        self.assertEqual(result["sides"]["pair"]["shared-error"]["behavior"], "nonconforming")
        self.assertEqual((result["behavior"], result["syntheticBehavior"]), ("unverified", "nonconforming"))

    def test_cli_rejects_report_not_matching_independent_digest(self):
        result = self.invoke(synthetic_cli_report(), expected=2, digest="0" * 64)
        self.assertIn("SHA-256 不符", result.stderr)


class AuthRefreshSyntheticIndexCliTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory(prefix="auth02-synthetic-index-")))
        self.index = self.directory / "delivery" / "index.json"
        self.index.parent.mkdir()
        self.files = {side: self.directory / f"synthetic-{side}.json" for side in ("public", "pair")}
        for side, pid, ports in (("public", 101, {"40101": True}), ("pair", 202, {"40201": True, "40202": True})):
            report = synthetic_cli_report()
            report["browser"]["pid"] = pid
            report["cleanup"]["portsReleased"] = ports
            report["sides"] = {side: report["sides"][side]}
            self.write_source(side, report)

    def read_source(self, side):
        return json.loads(self.files[side].read_bytes())

    def write_source(self, side, report):
        self.assertIs(report["syntheticRegression"], True)
        self.files[side].write_text(json.dumps(report), encoding="utf-8")

    def export(self, *, expected=0, output=None, public_digest=None, swapped=False):
        public, pair = (self.files[side] for side in (("pair", "public") if swapped else ("public", "pair")))
        result = invoke_cli("export-index", "--public-report", str(public),
                            "--public-sha256", public_digest or sha256(public.read_bytes()).hexdigest(),
                            "--pair-report", str(pair), "--pair-sha256", sha256(pair.read_bytes()).hexdigest(),
                            "--output", str(self.index if output is None else output))
        self.assertEqual(result.returncode, expected, result.stderr)
        return result

    def replay_index(self, expected, index_digest=None):
        digest = index_digest or sha256(self.index.read_bytes()).hexdigest()
        result = invoke_cli("replay", "--report", str(self.index), "--sha256", digest)
        self.assertEqual(result.returncode, expected, result.stderr)
        return result

    def replay_side(self, side, *, path=None, digest=None):
        path = self.files[side] if path is None else path
        return invoke_cli("replay", "--side", side, "--report", str(path), "--sha256",
                          digest if digest is not None else sha256(path.read_bytes()).hexdigest())

    def test_first_side_replay_identifies_original_and_keeps_synthetic_verdict_scoped(self):
        for side, path in self.files.items():
            with self.subTest(side=side):
                original = path.read_bytes()
                report = json.loads(original)
                replayed = self.replay_side(side)
                self.assertEqual(replayed.returncode, 2, replayed.stderr)
                result = json.loads(replayed.stdout)
                self.assertEqual((result["side"], result["sha256"]), (side, sha256(original).hexdigest()))
                self.assertEqual(result["source"], {"path": str(path.resolve()), "group": f"sides.{side}.cases",
                                                     "browser": report["browser"], "cleanup": report["cleanup"]})
                self.assertIs(result["syntheticRegression"], True)
                self.assertEqual((result["behavior"], result["sideBehavior"], result["syntheticBehavior"]),
                                 ("unverified", "unverified", "passed"))
                self.assertEqual(set(result["sides"]), {side})
                for scenario in ("default", "shared-success", *FULL_FAILURE_CASES):
                    self.assertEqual(result["sides"][side][scenario]["execution"], "observed")
                self.assertEqual(path.read_bytes(), original)
        self.assertFalse(self.index.exists())

    def test_first_side_replay_rejects_digest_side_scope_and_index_mismatches(self):
        self.export()
        original = self.read_source("public")
        self.write_source("public", {**original, "purpose": "live-scope"})
        for result, message in (
            (self.replay_side("pair", digest="0" * 64), "SHA-256 不符"),
            (self.replay_side("public", path=self.files["pair"]), "须仅包含 public 单侧"),
            (self.replay_side("public"), "回执覆盖与要求的实测范围不符"),
            (self.replay_side("public", path=self.index), "双侧索引"),
        ):
            with self.subTest(message=message):
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_first_side_replay_distinguishes_missing_evidence_and_observed_deviation(self):
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                sample = self.read_source("pair")
                row = sample["sides"]["pair"]["cases"][scenario]
                row["observed"] = shared_pending_receipt(scenario, late_401=True)
                self.write_source("pair", sample)
                missing = self.replay_side("pair")
                self.assertEqual(missing.returncode, 2, missing.stderr)
                self.assertIn("receipt:overlap:401-after-result", missing.stderr)
                self.assertEqual(missing.stdout, "")

                row["observed"] = shared_pending_receipt(scenario)
                self.write_source("pair", sample)
                deviation = self.replay_side("pair")
                self.assertEqual(deviation.returncode, 2, deviation.stderr)
                result = json.loads(deviation.stdout)
                self.assertEqual((result["behavior"], result["sideBehavior"], result["syntheticBehavior"]),
                                 ("unverified", "unverified", "nonconforming"))
                self.assertEqual(result["sides"]["pair"][scenario]["execution"], "observed")
                self.assertEqual(result["sides"]["pair"][scenario]["behavior"], "nonconforming")
                row["observed"] = constructed_full(scenario)
                self.write_source("pair", sample)

    def test_first_side_replay_exit_codes_use_only_verified_side_verdict(self):
        # 只模拟已核验结果，检查退出码与输出汇总，不生成未标注的构造原件。
        args = Namespace(side="public", report=self.files["public"], sha256="1" * 64)
        report = {"browser": {}, "cleanup": {}}
        for behavior, exit_code in (("passed", 0), ("nonconforming", 1)):
            with self.subTest(behavior=behavior):
                verdict = {"public": {case: {"behavior": behavior}
                                      for case in ("default", "shared-success", *FULL_FAILURE_CASES)}}
                with (patch("r5_angular_auth_refresh.verified_report", return_value=report),
                      patch("r5_angular_auth_refresh.replay_report", return_value=verdict) as assess_report,
                      patch("builtins.print") as output):
                    self.assertEqual(replay(args), exit_code)
                assess_report.assert_called_once_with(report, only_side="public")
                result = json.loads(output.call_args.args[0])
                self.assertEqual((result["behavior"], result["sideBehavior"]), ("unverified", behavior))
                self.assertNotIn("syntheticBehavior", result)

    def invoke_native_replay(self, report):
        self.assertIs(report["syntheticRegression"], True)
        path = self.directory / "synthetic-combined.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        return invoke_cli("replay", "--report", str(path), "--sha256", sha256(path.read_bytes()).hexdigest())

    def replay_native(self, report):
        result = self.invoke_native_replay(report)
        self.assertEqual(result.returncode, 2, result.stderr)
        return json.loads(result.stdout)

    def assert_all_offline_paths_reject(self, report, reason):
        pair = {**report, "sides": {"pair": report["sides"]["pair"]}}
        self.write_source("pair", pair)
        pair_sha256 = sha256(self.files["pair"].read_bytes()).hexdigest()
        index = json.loads(self.index.read_bytes())
        index["sources"]["pair"]["sha256"] = pair_sha256
        self.index.write_text(json.dumps(index), encoding="utf-8")
        rejected = self.index.with_name(f"rejected-synthetic-{pair_sha256}.json")
        for entry, invoke in (
            ("single", lambda: self.replay_side("pair")),
            ("dual", lambda: self.invoke_native_replay(report)),
            ("export", lambda: self.export(expected=2, output=rejected)),
            ("index", lambda: self.replay_index(2)),
        ):
            with self.subTest(entry=entry):
                result = invoke()
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn(reason, result.stderr)
        self.assertFalse(rejected.exists())

    def test_rejects_invalid_release_port_keys_on_all_offline_paths(self):
        self.export()
        for name, port in (("text", "not-a-port"), ("zero", "0"), ("above_maximum", "65536"),
                           ("unicode_digit", "１"), ("sign", "+1"), ("leading_zero", "01")):
            with self.subTest(case=name):
                report = synthetic_cli_report()
                report["cleanup"]["portsReleased"] = {port: True, "40002": True}
                self.assert_all_offline_paths_reject(report, "portsReleased 含无效 TCP 端口号")

    def test_accepts_release_port_boundaries_on_all_offline_paths(self):
        report = synthetic_cli_report()
        ports = {"1": True, "65535": True}
        report["cleanup"]["portsReleased"] = ports
        self.assertEqual(self.replay_native(report)["syntheticBehavior"], "passed")

        pair = self.read_source("pair")
        pair["cleanup"]["portsReleased"] = ports
        self.write_source("pair", pair)
        replayed = self.replay_side("pair")
        self.assertEqual(replayed.returncode, 2, replayed.stderr)
        summary = json.loads(replayed.stdout)
        self.assertEqual(summary["syntheticBehavior"], "passed")
        self.assertEqual(summary["source"]["cleanup"]["portsReleased"], ports)

        index = json.loads(self.export().stdout)
        replayed = json.loads(self.replay_index(2, index["sha256"]).stdout)
        self.assertEqual(replayed["syntheticBehavior"], "passed")
        self.assertEqual(replayed["sources"]["pair"]["cleanup"]["portsReleased"], ports)

    def test_preserves_release_port_count_by_report_scope(self):
        report = synthetic_cli_report()
        report["cleanup"]["portsReleased"] = {"1": True}
        dual = self.invoke_native_replay(report)
        self.assertEqual(dual.returncode, 2)
        self.assertIn("回执缺少已释放的运行环境", dual.stderr)
        pair = self.read_source("pair")
        pair["cleanup"]["portsReleased"] = {}
        self.write_source("pair", pair)
        first_side = self.replay_side("pair")
        self.assertEqual(first_side.returncode, 2)
        self.assertIn("回执缺少已释放的运行环境", first_side.stderr)

    def test_reports_missing_case_fields_on_all_offline_paths(self):
        self.export()
        for case, field in (("shared-error", "observed"), ("shared-error", "receivedScripts"),
                            ("shared-error", "pageErrors"), ("single-error", "observed")):
            with self.subTest(case=case, field=field):
                report = synthetic_cli_report()
                cases = report["sides"]["pair"]["cases"]
                if case == "single-error":
                    cases[case] = dict(cases["shared-error"])
                del cases[case][field]
                self.assert_all_offline_paths_reject(report, f"sides.pair.cases.{case} 缺少字段：{field}")
        report = synthetic_cli_report()
        report["sides"]["pair"]["cases"]["single-error"] = None
        self.assert_all_offline_paths_reject(report, "sides.pair.cases.single-error 须为 JSON 对象")

    def test_exports_and_replays_both_synthetic_originals_without_merging_runs(self):
        originals = {side: path.read_bytes() for side, path in self.files.items()}
        exported = json.loads(self.export().stdout)
        index = json.loads(self.index.read_bytes())
        self.assertEqual(index["format"], INDEX_FORMAT)
        self.assertNotIn("browser", index)
        self.assertNotIn("cleanup", index)
        self.assertIs(index["syntheticRegression"], True)
        self.assertIs(exported["syntheticRegression"], True)
        self.assertEqual(exported["sha256"], sha256(self.index.read_bytes()).hexdigest())
        result = json.loads(self.replay_index(2, exported["sha256"]).stdout)
        self.assertIs(result["syntheticRegression"], True)
        self.assertEqual((result["behavior"], result["syntheticBehavior"]), ("unverified", "passed"))
        native = self.replay_native(synthetic_cli_report())
        for field in ("behavior", "syntheticBehavior", "syntheticRegression", "sides"):
            self.assertEqual(result[field], native[field])
        for side, path in self.files.items():
            with self.subTest(side=side):
                entry = index["sources"][side]
                self.assertEqual((self.index.parent / entry["path"]).resolve(), path.resolve())
                self.assertEqual(entry["sha256"], sha256(originals[side]).hexdigest())
                self.assertEqual(entry["group"], f"sides.{side}.cases")
                self.assertEqual(path.read_bytes(), originals[side])
                source = result["sources"][side]
                original = json.loads(originals[side])
                self.assertEqual(source["browser"], original["browser"])
                self.assertEqual(source["cleanup"], original["cleanup"])
                for case in ("default", "shared-success", *FULL_FAILURE_CASES):
                    self.assertEqual(result["sides"][side][case]["behavior"], "passed")

    def test_rejects_wrong_side_and_source_missing_its_side(self):
        self.assertIn("须仅包含 public 单侧", self.export(expected=2, swapped=True).stderr)
        report = self.read_source("pair")
        report["sides"].clear()
        self.write_source("pair", report)
        self.assertIn("须仅包含 pair 单侧", self.export(expected=2).stderr)
        self.assertFalse(self.index.exists())

    def test_rejects_index_missing_a_side(self):
        self.export()
        sample = json.loads(self.index.read_bytes())
        del sample["sources"]["pair"]
        self.index.write_text(json.dumps(sample), encoding="utf-8")
        self.assertIn("索引缺少双侧原件", self.replay_index(2).stderr)

    def test_checks_each_original_digest_at_export_and_replay(self):
        self.assertIn("public 回执与提供的 SHA-256 不符", self.export(expected=2, public_digest="0" * 64).stderr)
        index_digest = json.loads(self.export().stdout)["sha256"]
        pair = self.files["pair"]
        pair.write_bytes(pair.read_bytes() + b"\n")
        self.assertIn("pair 回执与提供的 SHA-256 不符", self.replay_index(2, index_digest).stderr)
        pair.unlink()
        self.assertIn("pair 无法读取原件", self.replay_index(2, index_digest).stderr)

    def test_rejects_missing_baseline_and_mismatched_scripts(self):
        original = self.files["pair"].read_bytes()
        report = self.read_source("pair")
        del report["sides"]["pair"]["cases"]["default"]
        self.write_source("pair", report)
        self.assertIn("pair default 缺完整观测", self.export(expected=2).stderr)
        report = json.loads(original)
        public_case = self.read_source("public")["sides"]["public"]["cases"]["shared-error"]
        report["sides"]["pair"]["cases"]["shared-error"]["receivedScripts"] = public_case["receivedScripts"]
        self.write_source("pair", report)
        self.assertIn("pair shared-error", self.export(expected=2).stderr)
        self.assertFalse(self.index.exists())

    def test_rejects_partial_source_and_incomplete_resource_cleanup(self):
        report = self.read_source("public")
        report["purpose"] = "live-scope"
        self.write_source("public", report)
        self.assertIn("回执覆盖与要求的实测范围不符", self.export(expected=2).stderr)
        report["purpose"] = "full-contract"
        report["cleanup"]["portsReleased"]["40101"] = False
        self.write_source("public", report)
        self.assertIn("回执缺少已释放的运行环境", self.export(expected=2).stderr)
        self.assertFalse(self.index.exists())

    def test_export_cannot_overwrite_an_original_or_an_existing_index(self):
        public = self.files["public"]
        original = public.read_bytes()
        self.assertIn("输出已存在", self.export(expected=2, output=public).stderr)
        self.assertEqual(public.read_bytes(), original)
        self.export()
        existing = self.index.read_bytes()
        self.assertIn("输出已存在", self.export(expected=2).stderr)
        self.assertEqual(self.index.read_bytes(), existing)

    def test_stripping_the_synthetic_marker_from_index_does_not_promote_it(self):
        self.export()
        index = json.loads(self.index.read_bytes())
        del index["syntheticRegression"]
        self.index.write_text(json.dumps(index), encoding="utf-8")
        self.assertIn("索引的构造回归标记与原件不符", self.replay_index(2).stderr)

    def test_exports_complete_observed_deviation_without_changing_its_verdict(self):
        report = self.read_source("pair")
        record = report["sides"]["pair"]["cases"]["shared-error"]["observed"]
        select(record, "next", "following")["result"] = "first"
        self.write_source("pair", report)
        self.export()
        result = json.loads(self.replay_index(2).stdout)
        self.assertEqual(result["syntheticBehavior"], "nonconforming")
        self.assertEqual(result["sides"]["pair"]["shared-error"]["behavior"], "nonconforming")

    def test_native_and_index_require_overlap_and_preserve_complete_pending_deviation(self):
        self.export()
        index = json.loads(self.index.read_bytes())
        rejected = self.index.parent / "rejected-synthetic-index.json"
        for scenario in FULL_FAILURE_CASES:
            with self.subTest(case=scenario):
                report = synthetic_cli_report()
                row = report["sides"]["pair"]["cases"][scenario]
                row["observed"] = shared_pending_receipt(scenario, late_401=True)
                direct = self.replay_native(report)
                diagnosis = "receipt:overlap:401-after-result"
                self.assertEqual(direct["syntheticBehavior"], "unverified")
                self.assertEqual(direct["sides"]["pair"][scenario], {
                    "execution": "incomplete", "behavior": "unverified", "failures": [diagnosis],
                })
                source = self.read_source("pair")
                source["sides"]["pair"] = report["sides"]["pair"]
                self.write_source("pair", source)
                self.assertIn(diagnosis, self.export(expected=2, output=rejected).stderr)
                self.assertFalse(rejected.exists())
                index["sources"]["pair"]["sha256"] = sha256(self.files["pair"].read_bytes()).hexdigest()
                self.index.write_text(json.dumps(index), encoding="utf-8")
                self.assertIn(diagnosis, self.replay_index(2).stderr)

        report = synthetic_cli_report()
        for scenario in FULL_FAILURE_CASES:
            report["sides"]["pair"]["cases"][scenario]["observed"] = shared_pending_receipt(scenario)
        source = self.read_source("pair")
        source["sides"]["pair"] = report["sides"]["pair"]
        self.write_source("pair", source)
        self.index.unlink()
        self.export()
        indexed = json.loads(self.replay_index(2).stdout)
        direct = self.replay_native(report)
        self.assertEqual(indexed["syntheticBehavior"], "nonconforming")
        self.assertEqual(indexed["sides"], direct["sides"])
        for scenario in FULL_FAILURE_CASES:
            self.assertEqual(indexed["sides"]["pair"][scenario]["execution"], "observed")
