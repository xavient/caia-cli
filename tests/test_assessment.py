"""Tests for the shared assessment surface (`caia.assessment`). No network access.

These exercise `analyze()` the way a consumer other than the CLI does: an inventory built
in memory rather than read from a workbook, credentials the caller already holds, and no
terminal to print to. `test_api_flow` covers the same engine reached through the terminal
program, so between them the CLI path and the library path are both pinned.

The contract asserted here is what keeps a second consumer honest: `analyze()` prints
nothing, exits nothing, writes nothing, does not mutate its input, and either returns a
verdict for every row or raises — it never returns an inventory of Needs review that could
be mistaken for a data-quality problem when Cisco access is what actually failed.
"""

from __future__ import annotations

import contextlib
import io
import unittest

from caia import assessment
from caia import matching as m
from caia import psirt
from tests.fixtures import psirt_responses as fx


def device(name, model, family, version, priority=2, **extra):
    """One device dict in exactly the shape `inventory.load_inventory` produces."""
    row = {"name": name, "model": model, "family": family, "version": version,
           "priority": priority, "raw": {"FirewallName": name}}
    row.update(extra)
    return row


# One row per path a consumer must be able to reach without a workbook.
INVENTORY = [
    device("WEB-IMPACT-1", "ISA-3000", "FTD", "7.4.2.3", 1),
    # Shares (ftd, ISA3000, 7.4.2.3) with the row above -> one request serves both.
    device("WEB-IMPACT-2", "ISA-3000", "FTD", "7.4.2.3", 2),
    device("WEB-CLEAN", "ISA-3000", "FTD", "7.9.9", 3),
    # FMC takes no platform alias at all.
    device("WEB-FMC", "Secure FMC 1600", "FMC", "7.4.2.3", 2),
    # Parenthetical shorthand must normalise before Cisco is asked.
    device("WEB-RELUNKNOWN", "ASA 5525", "ASA", "9.14(4)24", 2),
    # Resolved locally, so these two never reach Cisco.
    device("WEB-BADMODEL", "Unknown Appliance 9", "ASA", "9.16.4.67", 2),
    device("WEB-BADFAMILY", "Catalyst 9300", "SWITCH", "17.9.4", 3),
]


class FakeClient:
    """Answers from the fixtures, recording catalogue and advisory calls separately."""

    def __init__(self, fail_after=None, catalogue_error=None):
        self.asked = []
        self.catalogue_calls = []
        self.fail_after = fail_after
        self.catalogue_error = catalogue_error

    def get_platforms(self, os_type):
        self.catalogue_calls.append(("platforms", os_type))
        if self.catalogue_error is not None:
            raise self.catalogue_error
        return fx.PLATFORMS.get(os_type, [])

    def get_os_data(self, os_type):
        self.catalogue_calls.append(("os_data", os_type))
        if self.catalogue_error is not None:
            raise self.catalogue_error
        return fx.OS_DATA.get(os_type, [])

    def get_advisories(self, os_type, release, platform_alias=None):
        self.asked.append((os_type, platform_alias, release))
        if self.fail_after is not None and len(self.asked) > self.fail_after:
            raise psirt.PsirtUnreachableError("Cisco became unreachable (URLError).")
        if os_type == "asa" and release.startswith("9.14."):
            return m.INVALID_VERSION, []
        if release == "7.9.9":
            return m.NO_DATA, []
        return m.HAS_ADVISORIES, fx.advisories_response(
            2, platform_name=_display_name(os_type, platform_alias))["advisories"]


def _display_name(os_type, alias):
    for row in fx.PLATFORMS.get(os_type, []):
        if row["platformAlias"] == alias:
            return row["name"]
    return "Cisco Secure Firewall Management Center (FMC) Appliances"


def verdicts(devices):
    return {d["name"]: d["verdict"] for d in devices}


class AnalyzeTests(unittest.TestCase):
    """The library path: an in-memory inventory and a caller-owned client."""

    def test_every_row_gets_exactly_one_verdict_in_inventory_order(self):
        devices, partial = assessment.analyze(INVENTORY, FakeClient())
        self.assertIsNone(partial)
        self.assertEqual([d["name"] for d in devices], [d["name"] for d in INVENTORY])
        for entry in devices:
            self.assertIn(entry["verdict"],
                          (m.IMPACTED, m.NOT_IMPACTED, m.NEEDS_REVIEW))

    def test_verdicts_match_the_outcome_table(self):
        devices, _ = assessment.analyze(INVENTORY, FakeClient())
        self.assertEqual(verdicts(devices), {
            "WEB-IMPACT-1": m.IMPACTED,
            "WEB-IMPACT-2": m.IMPACTED,
            "WEB-CLEAN": m.NOT_IMPACTED,
            "WEB-FMC": m.IMPACTED,
            "WEB-RELUNKNOWN": m.NEEDS_REVIEW,
            "WEB-BADMODEL": m.NEEDS_REVIEW,
            "WEB-BADFAMILY": m.NEEDS_REVIEW,
        })

    def test_identical_devices_cost_one_request_between_them(self):
        client = FakeClient()
        assessment.analyze(INVENTORY, client)
        self.assertEqual(client.asked.count(("ftd", "ISA3000", "7.4.2.3")), 1)

    def test_locally_resolved_devices_never_reach_cisco(self):
        client = FakeClient()
        assessment.analyze(INVENTORY, client)
        self.assertNotIn("switch", [os_type for os_type, _a, _r in client.asked])
        self.assertEqual([r for _o, _a, r in client.asked].count("9.16.4.67"), 0)

    def test_advisories_are_attached_only_to_impacted_devices(self):
        devices, _ = assessment.analyze(INVENTORY, FakeClient())
        for entry in devices:
            if entry["verdict"] == m.IMPACTED:
                self.assertTrue(entry["advisories"])
            else:
                self.assertEqual(entry["advisories"], [])

    def test_caller_keys_are_carried_through_untouched(self):
        inventory = [device("WEB-EXTRA", "ISA-3000", "FTD", "7.4.2.3",
                            site="Vancouver", client_id=42)]
        devices, _ = assessment.analyze(inventory, FakeClient())
        self.assertEqual(devices[0]["site"], "Vancouver")
        self.assertEqual(devices[0]["client_id"], 42)
        self.assertEqual(devices[0]["raw"], {"FirewallName": "WEB-EXTRA"})

    def test_the_callers_inventory_is_not_mutated(self):
        before = [dict(d) for d in INVENTORY]
        assessment.analyze(INVENTORY, FakeClient())
        self.assertEqual(INVENTORY, before)
        for entry in INVENTORY:
            self.assertNotIn("verdict", entry)

    def test_nothing_is_printed(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assessment.analyze(INVENTORY, FakeClient())
        self.assertEqual(buf.getvalue(), "")

    def test_the_process_is_never_exited(self):
        """The terminal flow calls `die()` on these paths; the shared surface must not.

        Asserted explicitly rather than left to a test erroring out, because a
        `SystemExit` reintroduced here would take a consumer's whole process down
        (Constitution VI).
        """
        cases = (
            ("catalogue auth failure",
             FakeClient(catalogue_error=psirt.PsirtAuthError("rejected"))),
            ("catalogue unreachable",
             FakeClient(catalogue_error=psirt.PsirtUnreachableError("unreachable"))),
            ("failure before any answer", FakeClient(fail_after=0)),
            ("failure part-way through", FakeClient(fail_after=1)),
            ("clean run", FakeClient()),
        )
        for label, client in cases:
            with self.subTest(label):
                try:
                    assessment.analyze(INVENTORY, client)
                except SystemExit as exc:  # pragma: no cover - the failure being guarded
                    self.fail(f"analyze() exited the process on {label}: {exc}")
                except psirt.PsirtError:
                    pass  # raising is correct here; exiting is not


class CallbackTests(unittest.TestCase):
    """`on_plan` and `on_progress` are what a caller builds a progress display from."""

    def test_on_plan_reports_request_count_and_unresolved_count(self):
        seen = []
        assessment.analyze(INVENTORY, FakeClient(),
                           on_plan=lambda checks, unresolved: seen.append((checks, unresolved)))
        self.assertEqual(len(seen), 1)
        check_count, unresolved_count = seen[0]
        # WEB-BADMODEL and WEB-BADFAMILY resolve locally; the rest collapse to 4 questions.
        self.assertEqual(unresolved_count, 2)
        self.assertEqual(check_count, 4)

    def test_on_plan_runs_before_any_advisory_request(self):
        client = FakeClient()
        asked_at_plan = []
        assessment.analyze(INVENTORY, client,
                           on_plan=lambda *_a: asked_at_plan.append(len(client.asked)))
        self.assertEqual(asked_at_plan, [0])

    def test_on_plan_check_count_equals_the_requests_actually_made(self):
        client = FakeClient()
        counts = []
        assessment.analyze(INVENTORY, client, on_plan=lambda c, _u: counts.append(c))
        self.assertEqual(counts[0], len(client.asked))

    def test_on_progress_is_called_once_per_check_with_a_1_based_index(self):
        calls = []
        assessment.analyze(INVENTORY, FakeClient(),
                           on_progress=lambda i, total, check: calls.append((i, total, check)))
        totals = {total for _i, total, _c in calls}
        self.assertEqual(totals, {len(calls)})
        self.assertEqual([i for i, _t, _c in calls], list(range(1, len(calls) + 1)))

    def test_analyze_works_with_no_callbacks_at_all(self):
        devices, partial = assessment.analyze(INVENTORY, FakeClient())
        self.assertIsNone(partial)
        self.assertEqual(len(devices), len(INVENTORY))


class CataloguesTests(unittest.TestCase):
    """A long-running consumer may hold catalogues rather than re-fetch them."""

    def test_supplied_catalogues_are_used_and_nothing_is_fetched(self):
        primed = FakeClient()
        catalogues = assessment.load_catalogues(
            primed, assessment.families_in(INVENTORY))

        client = FakeClient()
        devices, partial = assessment.analyze(INVENTORY, client, catalogues=catalogues)

        self.assertEqual(client.catalogue_calls, [])
        self.assertIsNone(partial)
        self.assertEqual(verdicts(devices), verdicts(
            assessment.analyze(INVENTORY, FakeClient())[0]))

    def test_catalogues_are_fetched_only_for_supported_families(self):
        client = FakeClient()
        assessment.analyze(INVENTORY, client)
        fetched = {os_type for _kind, os_type in client.catalogue_calls}
        self.assertEqual(fetched, {"ftd", "fmc", "asa"})
        self.assertNotIn("switch", fetched)

    def test_families_in_is_lowercased_deduplicated_and_ordered(self):
        self.assertEqual(assessment.families_in(INVENTORY),
                         ["ftd", "fmc", "asa", "switch"])

    def test_families_in_ignores_blank_families(self):
        self.assertEqual(
            assessment.families_in([device("X", "ISA-3000", "", "7.4.2.3"),
                                    device("Y", "ISA-3000", "   ", "7.4.2.3")]),
            [])


class FailureTests(unittest.TestCase):
    """Access failure must never be mistaken for a clean or merely-unassessable fleet."""

    def test_catalogue_auth_failure_raises_rather_than_returning_needs_review(self):
        client = FakeClient(
            catalogue_error=psirt.PsirtAuthError("Cisco rejected the credentials."))
        with self.assertRaises(psirt.PsirtAuthError):
            assessment.analyze(INVENTORY, client)
        self.assertEqual(client.asked, [])

    def test_catalogue_unreachable_raises(self):
        client = FakeClient(
            catalogue_error=psirt.PsirtUnreachableError("Cisco could not be reached."))
        with self.assertRaises(psirt.PsirtUnreachableError):
            assessment.analyze(INVENTORY, client)

    def test_failure_part_way_through_keeps_earlier_answers_and_reports_partial(self):
        devices, partial = assessment.analyze(INVENTORY, FakeClient(fail_after=1))

        self.assertIsNotNone(partial)
        self.assertIn("unreachable", partial.lower())
        self.assertEqual(len(devices), len(INVENTORY))

        got = verdicts(devices)
        # The first question was answered, so the devices behind it keep their verdict.
        self.assertEqual(got["WEB-IMPACT-1"], m.IMPACTED)
        self.assertEqual(got["WEB-IMPACT-2"], m.IMPACTED)
        # Everything never asked about is Needs review, never Not impacted.
        self.assertEqual(got["WEB-CLEAN"], m.NEEDS_REVIEW)

    def test_a_partial_run_never_yields_not_impacted_for_an_unasked_device(self):
        devices, partial = assessment.analyze(INVENTORY, FakeClient(fail_after=0))
        self.assertIsNotNone(partial)
        self.assertNotIn(m.NOT_IMPACTED, [d["verdict"] for d in devices])
        self.assertEqual(len(devices), len(INVENTORY))

    def test_every_needs_review_device_carries_a_reason(self):
        devices, _ = assessment.analyze(INVENTORY, FakeClient(fail_after=1))
        for entry in devices:
            if entry["verdict"] == m.NEEDS_REVIEW:
                self.assertIsInstance(entry["reason"], m.Reason)
                self.assertTrue(entry["reason"].kind)

    def test_an_empty_inventory_is_not_an_error(self):
        client = FakeClient()
        devices, partial = assessment.analyze([], client)
        self.assertEqual(devices, [])
        self.assertIsNone(partial)
        self.assertEqual(client.asked, [])


class DescribeCheckTests(unittest.TestCase):
    def test_includes_family_alias_and_release(self):
        self.assertEqual(assessment.describe_check(("ftd", "ISA3000", "7.4.2.3")),
                         "ftd/ISA3000/7.4.2.3")

    def test_a_family_without_a_platform_alias_shows_a_placeholder(self):
        self.assertEqual(assessment.describe_check(("fmc", None, "7.4.2.3")),
                         "fmc/-/7.4.2.3")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
