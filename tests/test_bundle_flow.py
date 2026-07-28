"""End-to-end tests for the bundle-scoped run (spec 008). No network, no credentials.

Reuses the run harness from `test_api_flow`, so the only thing varying is the bundle scope.
`erp.fetch` is patched rather than `erp.resolve`, which keeps the real page parsing in the
path being tested.
"""

from __future__ import annotations

import contextlib
import io
import types
import unittest
from unittest import mock

from caia import analyzer
from caia import erp
from caia import matching as m
from tests.fixtures import erp_pages as epx
from tests.fixtures import psirt_responses as fx
from tests.test_api_flow import FakeClient, _ApiRunBase

# The advisory identifiers the FakeClient returns for every impacted device.
FIXTURE_IDS = ("cisco-sa-fixture-00", "cisco-sa-fixture-01")


class BundleClient(FakeClient):
    """Adds the per-advisory lookup a bundle run needs for its clean advisories."""

    def __init__(self, *args, advisory_records=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.advisory_lookups = []
        self._records = advisory_records or {}

    def get_advisory(self, advisory_id):
        self.advisory_lookups.append(advisory_id)
        self.request_count += 1
        return self._records.get(advisory_id)


def bundle_page(advisory_ids=FIXTURE_IDS, **kwargs):
    return epx.page(advisory_ids=advisory_ids, **kwargs)


class _BundleRunBase(_ApiRunBase):
    """Harness that can scope a run to a bundle, interactively or by flag."""

    def _args(self, **over):
        base = dict(inventory=str(self.inv_path), sheet="FW_List",
                    output_dir=str(self.outdir), no_update_check=True, yes=True,
                    erp=None)
        base.update(over)
        return types.SimpleNamespace(**base)

    @contextlib.contextmanager
    def _run_bundle(self, client=None, page=None, fetch_error=None, fetch_pages=None,
                    answers=None, interactive=False, creds=("id", "secret"), **over):
        """Run with the bundle page stubbed at the `fetch` boundary.

        `fetch_error` must be an `ErpError` — the real `fetch` is what translates a transport
        failure into one, and that translation is covered in `test_erp`. `fetch_pages` gives
        a per-call sequence, where an entry may be an exception to raise.
        """
        client = client or BundleClient()
        buf = io.StringIO()
        fetched = []
        sequence = list(fetch_pages or [])

        def fake_fetch(url, timeout=None, opener=None):
            fetched.append(url)
            if sequence:
                item = sequence.pop(0)
                if isinstance(item, Exception):
                    raise item
                return item
            if fetch_error is not None:
                raise fetch_error
            return bundle_page() if page is None else page

        prompts = list(answers or [])

        def fake_ask(label, default=None):
            return prompts.pop(0) if prompts else ""

        with mock.patch.object(analyzer.psirt, "Client", return_value=client), \
             mock.patch.object(analyzer.erp, "fetch", side_effect=fake_fetch), \
             mock.patch.object(analyzer.ui, "ask", side_effect=fake_ask), \
             mock.patch.object(analyzer.config, "resolve",
                               side_effect=lambda key, *a, **k: {
                                   analyzer.config.CISCO_CLIENT_ID: creds[0],
                                   analyzer.config.CISCO_CLIENT_SECRET: creds[1],
                               }.get(key, "")), \
             mock.patch.object(analyzer.config, "load_local_env"), \
             mock.patch("sys.stdin.isatty", return_value=interactive), \
             contextlib.redirect_stdout(buf):
            try:
                code = analyzer.run(self._args(**over))
            except SystemExit as exc:
                code = exc.code
            yield code, buf.getvalue(), client, fetched

    def _bundle_report_text(self):
        reports = sorted(self.outdir.glob("impact_report_ERP-*.html"))
        self.assertTrue(reports, "no bundle report was written")
        return reports[-1].read_text(encoding="utf-8")


class Us1InteractiveBundle(_BundleRunBase):
    """US1 — paste a bundle URL, get one row per advisory in it."""

    def test_pasting_a_bundle_url_writes_a_bundle_report(self):
        with self._run_bundle(interactive=True,
                              answers=[erp.PAGE_URL % "ERP-75736"]) as (code, out, _c, _f):
            self.assertEqual(code, 0)
            self.assertIn("ERP-75736", out)
        text = self._bundle_report_text()
        self.assertIn("bundle ERP-75736", text)

    def test_announces_the_bundle_before_asking_cisco(self):
        """A wrong link must be caught before the run spends anything (FR-009)."""
        with self._run_bundle(interactive=True,
                              answers=["ERP-75736"]) as (code, out, _c, _f):
            self.assertEqual(code, 0)
            announce = out.index("2 advisories")
            first_check = out.index("distinct checks")
            self.assertLess(announce, first_check)

    def test_one_row_per_bundle_advisory(self):
        with self._run_bundle(interactive=True, answers=["ERP-75736"]):
            pass
        text = self._bundle_report_text()
        self.assertEqual(text.count("<tr data-severity="), len(FIXTURE_IDS))
        for advisory_id in FIXTURE_IDS:
            self.assertIn(advisory_id, text)

    def test_bundle_advisory_that_impacts_nothing_gets_a_row_and_one_lookup(self):
        extra = "cisco-sa-fixture-99"
        page = bundle_page(advisory_ids=FIXTURE_IDS + (extra,))
        records = {extra: fx.advisory(advisory_id=extra)}
        client = BundleClient(advisory_records=records)
        with self._run_bundle(client=client, page=page, interactive=True,
                              answers=["ERP-75736"]) as (code, _out, c, _f):
            self.assertEqual(code, 0)
            self.assertEqual(c.advisory_lookups, [extra])
        text = self._bundle_report_text()
        self.assertEqual(text.count("<tr data-severity="), 3)
        self.assertIn(extra, text)
        self.assertIn("No inventory device is impacted.", text)

    def test_undetermined_devices_appear_and_are_never_unaffected(self):
        with self._run_bundle(interactive=True, answers=["ERP-75736"]):
            pass
        text = self._bundle_report_text()
        self.assertIn("undetermined", text)
        self.assertIn("not counted as unaffected", text)
        self.assertIn("could not be assessed", text)
        # The needs-review fixture devices are named in the report.
        self.assertIn("FW-RELUNKNOWN", text)

    def test_report_states_it_is_bundle_scoped_and_what_was_suppressed(self):
        with self._run_bundle(interactive=True, answers=["ERP-75736"]):
            pass
        text = self._bundle_report_text()
        self.assertIn("scoped to one bundle", text)
        self.assertIn("not a whole-fleet assessment", text.lower())

    def test_filename_distinguishes_the_layout(self):
        with self._run_bundle(interactive=True, answers=["ERP-75736"]):
            pass
        names = [p.name for p in self.outdir.glob("*.html")]
        self.assertTrue(any(n.startswith("impact_report_ERP-75736_") for n in names), names)


class Us2Unattended(_BundleRunBase):
    """US2 — supply the bundle up front; never prompt; act on the exit code."""

    def test_erp_flag_suppresses_the_prompt(self):
        asked = []

        def fake_ask(label, default=None):  # pragma: no cover - must not be called
            asked.append(label)
            return ""

        with mock.patch.object(analyzer.ui, "ask", side_effect=fake_ask):
            with self._run_bundle(interactive=True, erp="ERP-75736") as (code, _o, _c, _f):
                self.assertEqual(code, 0)
        self.assertEqual(asked, [])

    def test_non_interactive_with_flag_writes_the_bundle_report(self):
        with self._run_bundle(interactive=False, erp="ERP-75736") as (code, _o, _c, _f):
            self.assertEqual(code, 0)
        self.assertIn("bundle ERP-75736", self._bundle_report_text())

    def test_bad_value_exits_2_and_makes_no_request(self):
        with self._run_bundle(interactive=False,
                              erp="https://example.invalid/x") as (code, _o, _c, fetched):
            self.assertEqual(code, 2)
            self.assertEqual(fetched, [])
        self.assertEqual(list(self.outdir.glob("*.html")), [])

    def test_unreachable_exits_1_and_writes_no_report(self):
        unreachable = erp.ErpUnreachableError(
            "Cisco's Security Center could not be reached (URLError). This is a "
            "connectivity problem, not an invalid bundle link.")
        with self._run_bundle(interactive=False, erp="ERP-75736",
                              fetch_error=unreachable) as (code, out, _c, _f):
            self.assertEqual(code, 1)
            self.assertIn("connectivity", out.lower())
        self.assertEqual(list(self.outdir.glob("*.html")), [])

    def test_no_advisories_exits_1_and_writes_no_report(self):
        with self._run_bundle(interactive=False, erp="ERP-75736",
                              page=epx.no_advisories_page()) as (code, out, _c, _f):
            self.assertEqual(code, 1)
            self.assertIn("No advisories could be identified", out)
        self.assertEqual(list(self.outdir.glob("*.html")), [])

    def test_bundle_mismatch_exits_1_and_writes_no_report(self):
        page = bundle_page(doc_id="ERP-99999")
        with self._run_bundle(interactive=False, erp="ERP-75736",
                              page=page) as (code, out, _c, _f):
            self.assertEqual(code, 1)
            self.assertIn("ERP-99999", out)
        self.assertEqual(list(self.outdir.glob("*.html")), [])

    def test_non_interactive_without_a_bundle_never_prompts(self):
        asked = []

        def fake_ask(label, default=None):  # pragma: no cover - must not be called
            asked.append(label)
            return ""

        with mock.patch.object(analyzer.ui, "ask", side_effect=fake_ask):
            with self._run_bundle(interactive=False, erp=None) as (code, _o, _c, fetched):
                self.assertEqual(code, 0)
                self.assertEqual(fetched, [])
        self.assertEqual(asked, [])


class Us3DeclineKeepsTodaysReport(_BundleRunBase):
    """US3 — bundle scoping is an addition, not a tax."""

    def test_declining_produces_the_whole_fleet_report(self):
        with self._run_bundle(interactive=True, answers=[""]) as (code, _o, _c, fetched):
            self.assertEqual(code, 0)
            self.assertEqual(fetched, [], "no bundle page may be fetched when declined")
        reports = sorted(self.outdir.glob("impact_report_*.html"))
        self.assertEqual(len(reports), 1)
        text = reports[0].read_text(encoding="utf-8")
        self.assertIn("<tr data-verdict=", text)          # the per-device layout
        self.assertNotIn("<tr data-severity=", text)
        self.assertNotIn("ERP-", reports[0].name)

    def test_declining_keeps_the_pre_change_verdicts(self):
        with self._run_bundle(interactive=True, answers=[""]):
            pass
        text = sorted(self.outdir.glob("impact_report_*.html"))[0].read_text("utf-8")
        for verdict in (m.IMPACTED, m.NOT_IMPACTED, m.NEEDS_REVIEW):
            self.assertIn(verdict, text)

    def test_declining_exits_zero(self):
        with self._run_bundle(interactive=True, answers=[""]) as (code, _o, _c, _f):
            self.assertEqual(code, 0)


class Us5Recovery(_BundleRunBase):
    """US5 — a bad link is recoverable and never silently produces an empty report."""

    def test_bad_address_is_reported_and_reprompts(self):
        with self._run_bundle(interactive=True,
                              answers=["nonsense", "ERP-75736"]) as (code, out, _c, fetched):
            self.assertEqual(code, 0)
            self.assertIn("not a Cisco Event Response address", out)
            self.assertEqual(len(fetched), 1, "the rejected value must not be fetched")
        self.assertIn("bundle ERP-75736", self._bundle_report_text())

    def test_connectivity_failure_is_named_as_such_then_recovered(self):
        unreachable = erp.ErpUnreachableError(
            "Cisco's Security Center could not be reached (URLError). This is a "
            "connectivity problem, not an invalid bundle link.")
        with self._run_bundle(interactive=True,
                              fetch_pages=[unreachable, bundle_page()],
                              answers=["ERP-75736", "ERP-75736"]) as (code, out, _c, f):
            self.assertEqual(code, 0)
            self.assertIn("connectivity", out.lower())
            self.assertEqual(len(f), 2, "the second attempt must be made")
        self.assertIn("bundle ERP-75736", self._bundle_report_text())

    def test_declining_after_a_failure_falls_back_to_the_whole_fleet_report(self):
        with self._run_bundle(interactive=True, answers=["nonsense", ""],
                              ) as (code, out, _c, _f):
            self.assertEqual(code, 0)
        reports = sorted(self.outdir.glob("impact_report_*.html"))
        self.assertEqual(len(reports), 1)
        self.assertNotIn("ERP-", reports[0].name)

    def test_a_page_yielding_no_advisories_never_becomes_an_empty_report(self):
        with self._run_bundle(interactive=True, page=epx.no_advisories_page(),
                              answers=["ERP-75736", ""]) as (code, out, _c, _f):
            self.assertEqual(code, 0)
            self.assertIn("No advisories could be identified", out)
        # Fell back to the whole-fleet report rather than writing an empty bundle report.
        self.assertEqual(list(self.outdir.glob("impact_report_ERP-*.html")), [])


class PartialRuns(_BundleRunBase):
    def test_a_partial_run_still_writes_a_bundle_report_and_says_so(self):
        client = BundleClient(fail_after=1)
        with self._run_bundle(client=client, interactive=False,
                              erp="ERP-75736") as (code, out, _c, _f):
            self.assertEqual(code, 0)
        text = self._bundle_report_text()
        self.assertIn("This run was partial", text)
        self.assertIn("not known to be unaffected", text)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
