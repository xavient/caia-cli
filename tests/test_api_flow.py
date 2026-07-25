"""End-to-end tests for the `--api` run flow (spec 006). No network access.

`psirt.Client` is replaced with a scripted fake, so the whole path — inventory loading,
catalogue indexing, deduplication, verdict derivation, report writing — is exercised
against the fixture inventory.

The gate assertion for this feature lives here: no device whose release or platform Cisco
cannot confirm may ever be labelled Not impacted (SC-003, Constitution IV).
"""

from __future__ import annotations

import contextlib
import io
import re
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from cisco_advisory_impact_agent import analyzer
from cisco_advisory_impact_agent import matching as m
from cisco_advisory_impact_agent import psirt
from tests.fixtures import psirt_responses as fx
from tests.fixtures.inventory import ROWS, usable_row_count, write_fixture_inventory


class FakeClient:
    """Answers from the fixtures, recording every question asked."""

    def __init__(self, *_args, fail_after=None, auth_fail=False, **_kwargs):
        self.asked = []
        self.fail_after = fail_after
        self.auth_fail = auth_fail
        self.request_count = 0

    def get_platforms(self, os_type):
        if self.auth_fail:
            raise psirt.PsirtAuthError("Cisco rejected the credentials (HTTP 401).")
        return fx.PLATFORMS.get(os_type, [])

    def get_os_data(self, os_type):
        return fx.OS_DATA.get(os_type, [])

    def get_advisories(self, os_type, release, platform_alias=None):
        self.asked.append((os_type, platform_alias, release))
        self.request_count += 1
        if self.fail_after is not None and len(self.asked) > self.fail_after:
            raise psirt.PsirtUnreachableError("Cisco became unreachable (URLError).")

        # 9.14.x is absent from Cisco's catalogue entirely -> 406-equivalent.
        if os_type == "asa" and release.startswith("9.14."):
            return m.INVALID_VERSION, []
        # 9.18.4.22 is real but not for the 5500-X series -> 404-equivalent.
        if os_type == "asa" and release == "9.18.4.22":
            return m.NO_DATA, []
        # A release nobody has an advisory for -> genuinely clean.
        if release == "7.9.9":
            return m.NO_DATA, []
        plat_name = _platform_display_name(os_type, platform_alias)
        return m.HAS_ADVISORIES, fx.advisories_response(2, platform_name=plat_name)["advisories"]


def _platform_display_name(os_type, alias):
    for row in fx.PLATFORMS.get(os_type, []):
        if row["platformAlias"] == alias:
            return row["name"]
    return "Cisco Secure Firewall Management Center (FMC) Appliances"


class _ApiRunBase(unittest.TestCase):
    """Shared harness. Holds no test methods, so subclasses do not re-run each other's."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.workdir = Path(self._tmp.name)
        self.inv_path = write_fixture_inventory(self.workdir)
        self.outdir = self.workdir / "output"

    def _args(self, **over):
        base = dict(api=True, url=None, inventory=str(self.inv_path), sheet="FW_List",
                    output_dir=str(self.outdir), dry_run=False, keep_temp=False,
                    no_update_check=True, yes=True)
        base.update(over)
        return types.SimpleNamespace(**base)

    @contextlib.contextmanager
    def _run(self, client=None, creds=("id", "secret"), **over):
        client = client or FakeClient()
        buf = io.StringIO()
        with mock.patch.object(analyzer.psirt, "Client", return_value=client), \
             mock.patch.object(analyzer.config, "resolve",
                               side_effect=lambda key, *a, **k: {
                                   analyzer.config.CISCO_CLIENT_ID: creds[0],
                                   analyzer.config.CISCO_CLIENT_SECRET: creds[1],
                               }.get(key, "")), \
             mock.patch.object(analyzer.config, "load_local_env"), \
             mock.patch("sys.stdin.isatty", return_value=False), \
             contextlib.redirect_stdout(buf):
            try:
                code = analyzer.run_api(self._args(**over))
            except SystemExit as exc:
                code = exc.code
            yield code, buf.getvalue(), client

    def _report(self):
        reports = sorted(self.outdir.glob("impact_report_*.html"))
        self.assertTrue(reports, "no report was written")
        return reports[-1].read_text(encoding="utf-8")


class ApiRunTests(_ApiRunBase):
    # --- happy path ------------------------------------------------------- #
    def test_run_writes_a_report_and_reports_its_path(self):
        with self._run() as (code, out, _client):
            self.assertEqual(code, 0)
            self.assertIn("impact_report_", out)
        self.assertTrue(list(self.outdir.glob("impact_report_*.html")))

    def test_every_inventory_row_appears_exactly_once(self):
        with self._run() as (code, _out, _client):
            self.assertEqual(code, 0)
        text = self._report()
        for row in ROWS:
            name = row[0]
            if name:
                self.assertEqual(text.count(f"{name}</td>"), 1, f"{name} not present once")

    def test_row_count_matches_the_inventory(self):
        with self._run():
            pass
        text = self._report()
        # Body rows are the ones carrying a verdict attribute.
        self.assertEqual(text.count("<tr data-verdict="), usable_row_count())

    def test_impacted_devices_list_their_advisories(self):
        with self._run():
            pass
        text = self._report()
        self.assertIn(m.IMPACTED, text)
        self.assertIn("cisco-sa-fixture-00", text)

    # --- deduplication ---------------------------------------------------- #
    def test_identical_devices_cost_one_request(self):
        with self._run() as (_code, _out, client):
            pass
        # FW-IMPACT-1 and FW-IMPACT-2 share (ftd, ISA3000, 7.4.2.3).
        shared = [q for q in client.asked if q == ("ftd", "ISA3000", "7.4.2.3")]
        self.assertEqual(len(shared), 1, "shared check was asked more than once")

    def test_fewer_checks_than_devices(self):
        with self._run() as (_code, _out, client):
            pass
        self.assertLess(len(client.asked), usable_row_count())

    def test_fmc_is_asked_without_a_platform_alias(self):
        with self._run() as (_code, _out, client):
            pass
        fmc = [q for q in client.asked if q[0] == "fmc"]
        self.assertTrue(fmc)
        for _ost, alias, _rel in fmc:
            self.assertIsNone(alias)

    def test_shorthand_release_is_normalised_before_asking(self):
        with self._run() as (_code, _out, client):
            pass
        releases = {q[2] for q in client.asked}
        self.assertIn("9.16.4.67", releases)      # from 9.16(4)67
        self.assertIn("9.20.4.7", releases)       # from 9.20(4)7/ASDM 7.22.1
        self.assertIn("7.4.2.1", releases)        # from 7.4.2.1-30
        for release in releases:
            self.assertNotIn("(", release)
            self.assertNotIn("/", release)

    # --- the gate --------------------------------------------------------- #
    def test_no_unanswerable_device_is_ever_labelled_not_impacted(self):
        """SC-003. The single assertion this whole feature exists to guarantee."""
        with self._run():
            pass
        text = self._report()
        unanswerable = ["FW-RELUNKNOWN", "FW-NOTONPLAT", "FW-BADMODEL",
                        "FW-NOVERSION", "FW-NOMODEL", "FW-BADFAMILY"]
        for name in unanswerable:
            row = _row_for(text, name)
            self.assertIn(m.NEEDS_REVIEW, row, f"{name} should be Needs review")
            self.assertNotIn(m.NOT_IMPACTED, row, f"{name} was labelled safe!")

    def test_a_genuinely_clean_device_is_not_impacted(self):
        with self._run():
            pass
        row = _row_for(self._report(), "FW-CLEAN")
        self.assertIn(m.NOT_IMPACTED, row)

    def test_all_needs_review_run_still_succeeds(self):
        """FR-053: a wholly inconclusive run is a completed run, not a failure."""
        class AllIncomplete(FakeClient):
            def get_advisories(self, os_type, release, platform_alias=None):
                self.asked.append((os_type, platform_alias, release))
                return m.INCOMPLETE, []

        with self._run(client=AllIncomplete()) as (code, _out, _client):
            self.assertEqual(code, 0)
        text = self._report()
        self.assertIn(m.NEEDS_REVIEW, text)
        # Assert per row: the filter controls legitimately name every verdict.
        for row in ROWS:
            if row[0]:
                self.assertNotIn(m.NOT_IMPACTED, _row_for(text, row[0]))

    # --- credentials ------------------------------------------------------ #
    def test_missing_credentials_refuses_before_any_request(self):
        client = FakeClient()
        with self._run(client=client, creds=("", "")) as (code, out, _c):
            self.assertNotEqual(code, 0)
            self.assertIn("CISCO_CLIENT_ID", out)
            self.assertIn("--config", out)
        self.assertEqual(client.asked, [])
        self.assertFalse(list(self.outdir.glob("*.html")))

    def test_missing_secret_only_is_named(self):
        with self._run(creds=("an-id", "")) as (code, out, _c):
            self.assertNotEqual(code, 0)
            self.assertIn("CISCO_CLIENT_SECRET", out)

    def test_rejected_credentials_produce_no_verdicts(self):
        with self._run(client=FakeClient(auth_fail=True)) as (code, out, _c):
            self.assertNotEqual(code, 0)
            self.assertIn("rejected", out.lower())
        self.assertFalse(list(self.outdir.glob("*.html")))

    def test_ai_service_key_is_never_consulted(self):
        with mock.patch.object(analyzer, "fuelix") as fake_fuelix:
            with self._run() as (code, _out, _c):
                self.assertEqual(code, 0)
            fake_fuelix.assert_not_called()
            self.assertFalse(fake_fuelix.method_calls)

    # --- credential hygiene ----------------------------------------------- #
    def test_no_credential_value_appears_in_output_or_report(self):
        secret = "sup3r-s3cret-value"
        with self._run(creds=("the-client-id", secret)) as (code, out, _c):
            self.assertEqual(code, 0)
            self.assertNotIn(secret, out)
        text = self._report()
        self.assertNotIn(secret, text)
        self.assertNotIn("the-client-id", text)
        for path in self.outdir.glob("*"):
            self.assertNotIn(secret, path.name)


class CrossCuttingTests(_ApiRunBase):
    """Partial runs, interrupt, dry run, and the failure paths (Phase 8)."""

    def test_partial_run_still_writes_a_report_and_exits_zero(self):
        """FR-016: answers already obtained are kept; the rest become Needs review."""
        with self._run(client=FakeClient(fail_after=2)) as (code, out, client):
            self.assertEqual(code, 0)
            self.assertIn("partial", out.lower())
        self.assertEqual(len(client.asked), 3)   # two answered, the third raised
        text = self._report()
        self.assertIn("This run was partial", text)
        self.assertIn("did not complete", text)

    def test_partial_run_never_marks_an_unreached_device_clean(self):
        with self._run(client=FakeClient(fail_after=1)):
            pass
        text = self._report()
        for row in ROWS:
            if row[0]:
                self.assertNotIn(m.NOT_IMPACTED, _row_for(text, row[0]))

    def test_interrupt_propagates_so_the_cli_can_exit_130(self):
        class Interrupting(FakeClient):
            def get_advisories(self, os_type, release, platform_alias=None):
                raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            with self._run(client=Interrupting()):
                pass
        self.assertFalse(list(self.outdir.glob("*.html")), "no report on interrupt")

    def test_dry_run_contacts_nothing_and_writes_nothing(self):
        client = FakeClient()
        with self._run(client=client, dry_run=True, creds=("", "")) as (code, out, _c):
            self.assertEqual(code, 0)
            self.assertIn("Cisco is not contacted", out)
            self.assertIn("No report written", out)
        self.assertEqual(client.asked, [])
        self.assertFalse(list(self.outdir.glob("*.html")))

    def test_dry_run_shows_the_normalised_checks(self):
        with self._run(dry_run=True, creds=("", "")) as (_code, out, _c):
            self.assertIn("9.16.4.67", out)      # normalised from 9.16(4)67
            self.assertIn("ftd/ISA3000/7.4.2.3", out)

    def test_dry_run_separates_checks_from_locally_resolved_devices(self):
        """A device that would never reach Cisco must not be listed as a check."""
        with self._run(dry_run=True, creds=("", "")) as (_code, out, _c):
            asked, _, not_asked = out.partition("Would not reach Cisco")
            self.assertTrue(not_asked, "expected a locally-resolved section")
            # Blank release, blank model and an out-of-scope family produce no question.
            for kind in ("field_missing", "family_unsupported", "model_unmapped"):
                self.assertIn(kind, not_asked)
            # ...and none of them appear as something Cisco would be asked.
            for bogus in ("switch/", "/?", "ISA3000/ "):
                self.assertNotIn(bogus, asked)

    def test_dry_run_distinguishes_no_platform_from_unmapped(self):
        with self._run(dry_run=True, creds=("", "")) as (_code, out, _c):
            asked = out.partition("Would not reach Cisco")[0]
            # FMC genuinely needs no platform and is asked about.
            self.assertIn("fmc/(no platform)/", asked)
            # An unmappable model is not asked about at all.
            self.assertNotIn("asa/(no platform)/", asked)

    def test_unwritable_output_directory_reports_the_path(self):
        blocker = self.workdir / "blocked"
        blocker.write_text("not a directory", encoding="utf-8")
        with self._run(output_dir=str(blocker)) as (code, out, _c):
            self.assertNotEqual(code, 0)
            self.assertIn("blocked", out)

    def test_empty_inventory_exits_nonzero_without_a_report(self):
        import openpyxl
        empty = self.workdir / "empty.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "FW_List"
        ws.append(["FirewallName", "Model", "Firewalltype", " IOS version"])
        wb.save(empty)
        with self._run(inventory=str(empty)) as (code, out, _c):
            self.assertNotEqual(code, 0)
            self.assertIn("no firewall rows", out.lower())
        self.assertFalse(list(self.outdir.glob("*.html")))


class ReasonDetailTests(_ApiRunBase):
    """US2: every unanswerable device carries a specific, correctable reason."""

    def _reason_row(self, name):
        with self._run():
            pass
        return _row_for(self._report(), name)

    def test_release_unknown_names_both_forms_of_the_release(self):
        # ASA 9.14 is end-of-support and purged from Cisco's catalogue.
        row = self._reason_row("FW-RELUNKNOWN")
        self.assertIn("does not recognise release", row)
        self.assertIn("9.14(4)24", row)        # as the inventory wrote it
        self.assertIn("9.14.4.24", row)        # as it was checked

    def test_release_not_on_platform_names_the_platforms_cisco_does_list(self):
        row = self._reason_row("FW-NOTONPLAT")
        self.assertIn("does not list it for this model", row)
        self.assertIn("9.18.4.22", row)
        # FR-012: at least one platform Cisco does list must be named.
        self.assertIn("Cisco Firepower 1000 Series", row)
        # ...and the platform it is NOT listed for must not appear as if it were.
        self.assertNotIn("Cisco ASA 5500-X Series Firewalls", row)

    def test_model_unmapped_names_the_model(self):
        row = self._reason_row("FW-BADMODEL")
        self.assertIn("could not be matched to a Cisco hardware platform", row)
        self.assertIn("Unknown Appliance 9", row)

    def test_field_missing_names_the_field(self):
        row = self._reason_row("FW-NOVERSION")
        self.assertIn("blank in the inventory", row)
        self.assertIn("software release", row)

    def test_family_unsupported_names_the_family(self):
        row = self._reason_row("FW-BADFAMILY")
        self.assertIn("outside what this check covers", row)
        self.assertIn("SWITCH", row)

    def test_check_incomplete_does_not_read_as_clean(self):
        class AllIncomplete(FakeClient):
            def get_advisories(self, os_type, release, platform_alias=None):
                self.asked.append((os_type, platform_alias, release))
                return m.INCOMPLETE, []

        with self._run(client=AllIncomplete()):
            pass
        row = _row_for(self._report(), "FW-IMPACT-1")
        self.assertIn("did not complete", row)
        self.assertIn("not a statement that it is unaffected", row)

    def test_every_needs_review_row_has_non_empty_reason_text(self):
        with self._run():
            pass
        text = self._report()
        for row in ROWS:
            name = row[0]
            if not name:
                continue
            chunk = _row_for(text, name)
            if m.NEEDS_REVIEW in chunk:
                self.assertIn('class="reason"', chunk, f"{name} has no reason block")
                # A reason must say something beyond the generic fallback.
                self.assertNotIn("Could not be assessed.</div>", chunk)

    def test_reasons_contain_no_status_codes_or_internal_identifiers(self):
        with self._run():
            pass
        text = self._report()
        for token in ("errorCode", "NO_DATA_FOUND", "INVALID_ASA_VERSION",
                      "HTTP 404", "HTTP 406", "release_unknown",
                      "model_unmapped", "check_incomplete"):
            self.assertNotIn(token, text, f"internal token {token!r} leaked into the report")


def _row_for(html_text, device_name):
    """The <tr> block containing a device, so per-row assertions cannot leak across rows.

    Scoping matters: the report's filter controls name every verdict, so a whole-document
    assertion about "Not impacted" would always pass or always fail regardless of the row.
    """
    for chunk in re.split(r"<tr\b", html_text):
        if f"{device_name}</td>" in chunk:
            return chunk
    raise AssertionError(f"no row found for {device_name}")


if __name__ == "__main__":
    unittest.main()
