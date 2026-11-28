import json
import unittest
from pathlib import Path

from agent import collect, parse_choice
from canary import judge
from capacity import plan, resources
from gitops import proposed_change, proposal_diff
from incident import diagnose, endpoints


def workload(path="/readyz", ready=False, waiting=None, selector="canary"):
    return {
        "labels": {"app": "canary"},
        "selector": {"app": selector},
        "path": path,
        "pods": {"canary-new": {"uid": "new-uid", "ready": ready, "waiting": waiting}},
    }


class RoutingTest(unittest.TestCase):
    def test_refuses_unavailable_tools_and_undeclared_fields(self):
        for reply in ('{"tool":"shell"}', '{"tool":"read","args":"anything"}', '["read"]'):
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                parse_choice(reply, ("read",))

    def test_model_selects_first_read_and_stops_when_evidence_is_enough(self):
        choices_seen = []

        def choose(goal, choices, collected):
            choices_seen.append((choices, collected))
            return parse_choice('{"tool":"fast"}', choices)

        def unused():
            self.fail("unnecessary tool ran")

        evidence = collect("test goal", {"unused": unused, "fast": lambda: "proof"},
                           complete=lambda data: "fast" in data, choose=choose)
        self.assertEqual(evidence, {"fast": "proof"})
        self.assertEqual(choices_seen, [(("unused", "fast"), {})])


class IncidentTest(unittest.TestCase):
    def test_handles_endpoint_slice_without_backends(self):
        class FakeAPI:
            def get(self, resource, group, **selectors):
                return {"items": [{"endpoints": None}]}

        self.assertEqual(endpoints(FakeAPI()), {})

    def test_distinguishes_three_causes(self):
        for state, targets, events, expected in (
            (workload("/missing"), {"canary-new": False}, {"new-uid"}, "READINESS_404"),
            (workload(ready=True, selector="other"), {}, set(), "SELECTOR_MISMATCH"),
            (workload(waiting="ImagePullBackOff"), {}, set(), "IMAGE_PULL_FAILED"),
            (workload(ready=True), {"canary-new": True}, set(), "CANARY_SERVING"),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(diagnose(state, targets, events), expected)

    def test_does_not_use_stale_events_or_unrelated_endpoints_to_claim_failure(self):
        self.assertEqual(diagnose(workload("/missing"), {"canary-new": False}, {"old-uid"}),
                         "INSUFFICIENT_EVIDENCE")
        self.assertEqual(diagnose(workload("/missing"), {"canary-old": False}, {"new-uid"}),
                         "INSUFFICIENT_EVIDENCE")


class CanaryTest(unittest.TestCase):
    def test_thresholds_and_precedence(self):
        stable = {"errors": 0, "samples": 20, "p95": 15}
        at_budget = {"errors": 2, "samples": 20, "p95": 165}
        self.assertEqual(judge(stable, at_budget), "PROMOTE")
        self.assertEqual(judge(stable, {**at_budget, "errors": 3}), "ROLL_BACK")
        self.assertEqual(judge(stable, {**at_budget, "p95": 166}), "ROLL_BACK")
        self.assertEqual(judge({**stable, "errors": 2}, {**at_budget, "errors": 3}), "HOLD")


class CapacityTest(unittest.TestCase):
    def test_aggregate_capacity_cannot_share_a_single_pod_between_nodes(self):
        nodes = {"cpu-bound": [99, 128], "memory-bound": [300, 63]}
        self.assertEqual(plan([100, 64], [300, 256], nodes, 1),
                         (3, {"cpu-bound": 0, "memory-bound": 0}, ["node snapshot"]))

    def test_quota_blocker_and_binary_memory(self):
        request = resources({"cpu": "100m", "memory": "64Mi"})
        available = resources({"cpu": "1", "memory": "1Gi"})
        self.assertEqual(plan(request, [100, 2**30], {"one": available}, 2),
                         (1, {"one": 10}, ["namespace quota"]))


class GitOpsTest(unittest.TestCase):
    def test_proposes_only_guarded_probe_fix_when_current_pods_confirm_it(self):
        state = workload("/missing")
        decision, patch = proposed_change("/readyz", state, {"new-uid"})
        self.assertEqual(decision, "PROPOSE_REPAIR")
        self.assertEqual([operation["op"] for operation in patch], ["test", "test", "replace"])
        self.assertEqual(patch[1]["path"], patch[2]["path"])
        self.assertEqual((patch[1]["value"], patch[2]["value"]), ("/missing", "/readyz"))
        self.assertEqual(proposed_change("/readyz", state, {"old-uid"}),
                         ("INSUFFICIENT_EVIDENCE", []))
        self.assertEqual(proposed_change("/readyz", workload(), set()), ("NO_DRIFT", []))

        source = json.loads((Path(__file__).parents[1] / "examples" / "canary.json").read_text())
        changed = [line.strip() for line in proposal_diff(source, "/missing").splitlines()[3:]
                   if line.startswith(("-", "+"))]
        self.assertEqual(changed, ['-                "path": "/missing",',
                                   '+                "path": "/readyz",'])
