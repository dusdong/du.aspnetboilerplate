"""回归 AUTH-01 的观测判据，使用构造的接收点和订阅者记录。"""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_request_authorization import CASES, assess


OMITTED_EMPTY, OMITTED_STORED, BEARER_EMPTY, BEARER_STORED, CUSTOM_EMPTY, CUSTOM_STORED, CONTROL = CASES


def observation(case, authorization):
    url = f"/controlled/{case.name}"
    return {
        "angularVersion": "19.2.1",
        "requests": [{"method": "GET", "url": url, "authorization": authorization}],
        "storage": {"before": None, "active": case.stored, "after": None},
        "subscriber": {"responses": [{"status": 200, "body": {"request": url, "result": "received"}}],
                       "completions": 1, "errors": 0},
    }


class RequestAuthorizationTests(unittest.TestCase):
    def assert_failure(self, case, observed, failures):
        answer = assess(case, observed)
        self.assertEqual("failed", answer["verdict"])
        self.assertEqual(failures, answer["failures"])

    def test_registered_matrix_accepts_only_its_expected_cardinality_and_value(self):
        matrix = (
            (OMITTED_EMPTY, None, []),
            (OMITTED_STORED, ["Bearer fixture-storage"], ["storage-bearer"]),
            (BEARER_EMPTY, ["Bearer fixture-caller"], ["caller-bearer"]),
            (BEARER_STORED, ["Bearer fixture-caller"], ["caller-bearer"]),
            (CUSTOM_EMPTY, ["TestAuth fixture-custom"], ["caller-custom"]),
            (CUSTOM_STORED, ["Bearer fixture-storage"], ["storage-bearer"]),
        )
        for case, values, categories in matrix:
            with self.subTest(case=case.name):
                result = assess(case, observation(case, values))
                self.assertEqual("passed", result["verdict"])
                self.assertEqual([], result["failures"])
                self.assertEqual(1, result["requestCount"])
                self.assertEqual(values, result["expected"]["authorization"]["values"])
                self.assertEqual([{"state": "missing" if values is None else "present",
                                   "count": len(categories), "categories": categories,
                                   "matchesExpected": True}], result["authorization"])

    def test_rejects_missing_required_header(self):
        self.assert_failure(OMITTED_STORED, observation(OMITTED_STORED, None), ["authorization:missing"])

    def test_requires_a_recorded_absence_for_anonymous_request(self):
        row = observation(OMITTED_EMPTY, None)
        del row["requests"][0]["authorization"]
        self.assert_failure(OMITTED_EMPTY, row, ["authorization:unobserved"])

    def test_rejects_unexpected_header_in_anonymous_request(self):
        self.assert_failure(OMITTED_EMPTY, observation(OMITTED_EMPTY, ["Bearer fixture-storage"]),
                            ["authorization:value"])

    def test_rejects_duplicate_or_multiple_values_even_when_one_matches(self):
        for label, values in (
            ("duplicate", ["Bearer fixture-caller", "Bearer fixture-caller"]),
            ("multiple", ["Bearer fixture-caller", "Bearer fixture-storage"]),
        ):
            with self.subTest(case=label):
                self.assert_failure(BEARER_STORED, observation(BEARER_STORED, values), ["authorization:count"])

    def test_rejects_wrong_complete_value_even_if_scheme_matches(self):
        for label, case, value in (
            ("storage_overrides_explicit_bearer", BEARER_STORED, "Bearer fixture-storage"),
            ("wrong_bearer", OMITTED_STORED, "Bearer fixture-other"),
            ("wrong_custom", CUSTOM_EMPTY, "TestAuth fixture-other"),
            ("custom_retained_with_storage", CUSTOM_STORED, "TestAuth fixture-custom"),
        ):
            with self.subTest(case=label):
                self.assert_failure(case, observation(case, [value]), ["authorization:value"])

    def test_rejects_zero_or_repeated_requests(self):
        for count in (0, 2):
            with self.subTest(count=count):
                row = observation(OMITTED_EMPTY, None)
                row["requests"] *= count
                self.assert_failure(OMITTED_EMPTY, row, ["request:count"])

    def test_requires_exact_get_target(self):
        row = observation(OMITTED_EMPTY, None)
        row["requests"][0]["method"] = "POST"
        self.assert_failure(OMITTED_EMPTY, row, ["request:target"])

    def test_rejects_missing_business_response(self):
        row = observation(OMITTED_EMPTY, None)
        row["subscriber"]["responses"].clear()
        self.assert_failure(OMITTED_EMPTY, row, ["subscriber"])

    def test_rejects_wrong_success_body(self):
        row = observation(OMITTED_EMPTY, None)
        row["subscriber"]["responses"][0]["body"]["result"] = "unexpected"
        self.assert_failure(OMITTED_EMPTY, row, ["subscriber"])

    def test_requires_storage_to_start_empty_and_be_cleared(self):
        row = observation(OMITTED_STORED, ["Bearer fixture-storage"])
        row["storage"]["after"] = "fixture-storage"
        self.assert_failure(OMITTED_STORED, row, ["storage"])

    def test_removal_control_accepts_only_missing_header_with_successful_response(self):
        row = observation(CONTROL, None)
        result = assess(CONTROL, row)
        self.assertEqual("detected", result["verdict"])
        self.assertEqual(["authorization:missing"], result["failures"])
        row["subscriber"]["responses"].clear()
        self.assert_failure(CONTROL, row, ["authorization:missing", "subscriber"])
        self.assert_failure(CONTROL, observation(CONTROL, ["Bearer fixture-storage"]), [])
