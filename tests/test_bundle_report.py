"""Tests for the bundle-scoped HTML report (spec 008). No network access.

The undetermined-rendering tests are the ones that matter most. A row reading "0 impacted"
without its undetermined devices is this feature's worst failure mode: it reads as an
all-clear for devices nobody assessed.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from caia import bundle as b
from caia import bundle_report as br
from caia import erp
from caia import matching as m
from tests.fixtures import erp_pages as fx
from tests.test_bundle import ASA_ADV, BOTH_ADV, FMC_ADV, advisory, device, fleet


def a_bundle(advisory_ids=(FMC_ADV, ASA_ADV, BOTH_ADV), title=fx.BUNDLE_TITLE):
    return erp.Bundle(bundle_id="ERP-75736", title=title,
                      published="2026 March 4 16:00 GMT", version="1.0",
                      url=erp.PAGE_URL % "ERP-75736", advisory_ids=advisory_ids)


def rendered(devices=None, bundle=None, records=None, questions_asked=32,
             partial_cause=None):
    devices = fleet() if devices is None else devices
    bundle = bundle or a_bundle()
    records = records if records is not None else {
        ASA_ADV: advisory(ASA_ADV, sir="High", products=[
            "Cisco Secure Firewall Adaptive Security Appliance (ASA) Software 9.20.4.14"])}
    rows = b.build_rows(bundle.advisory_ids, devices, records=records)
    totals = b.run_totals(bundle.advisory_ids, devices,
                          questions_asked=questions_asked, partial_cause=partial_cause)
    return br.render(bundle, rows, devices, totals,
                     generated_at=None, inventory_file="inventory.xlsx"), rows


class Structure(unittest.TestCase):
    def test_one_row_per_bundle_advisory(self):
        html, rows = rendered()
        self.assertEqual(len(rows), 3)
        self.assertEqual(html.count('<tr data-severity='), 3)

    def test_row_count_matches_a_full_bundle(self):
        bundle = a_bundle(advisory_ids=fx.ERP_75736_IDS)
        html, rows = rendered(bundle=bundle, records={})
        self.assertEqual(len(rows), 25)
        self.assertEqual(html.count('<tr data-severity='), 25)
        for advisory_id in fx.ERP_75736_IDS:
            self.assertIn(advisory_id, html)

    def test_identifies_the_bundle_and_says_it_is_bundle_scoped(self):
        html, _ = rendered()
        self.assertIn("ERP-75736", html)
        self.assertIn("scoped to one bundle", html)
        self.assertIn("2026 March 4 16:00 GMT", html)
        self.assertIn(erp.PAGE_URL % "ERP-75736", html)

    def test_states_run_totals_independently_of_any_row(self):
        html, _ = rendered()
        self.assertIn("Devices assessed", html)
        self.assertIn("Undetermined", html)
        self.assertIn("Questions asked", html)

    def test_reports_suppressed_out_of_bundle_advisories(self):
        html, _ = rendered(bundle=a_bundle(advisory_ids=(FMC_ADV,)))
        self.assertRegex(html, r"1 further advisory")
        self.assertIn("not a whole-fleet assessment", html.lower())

    def test_records_the_resolved_scope(self):
        html, _ = rendered()
        self.assertIn("Resolved scope", html)

    def test_advisory_published_date_is_shown(self):
        html, _ = rendered()
        self.assertIn("2026-03-04T16:00:00", html)

    def test_partial_run_is_stated(self):
        html, _ = rendered(partial_cause="Cisco became unreachable part-way through.")
        self.assertIn("This run was partial", html)
        self.assertIn("Cisco became unreachable part-way through.", html)
        self.assertIn("not known to be unaffected", html)


class Accounting(unittest.TestCase):
    def test_every_row_states_counts_that_sum_to_its_population(self):
        html, rows = rendered()
        for row in rows:
            self.assertTrue(row.accounts())
            self.assertIn(f"{len(row.impacted)} impacted", html)
        self.assertIn("not impacted", html)
        self.assertIn("undetermined", html)

    def test_each_row_states_its_population_and_families(self):
        html, _ = rendered()
        self.assertIn("Evaluated against", html)
        self.assertIn("FMC", html)

    def test_zero_impact_row_is_present_with_its_population(self):
        html, rows = rendered()
        zero = next(r for r in rows if not r.impacted)
        self.assertIn(zero.advisory_id, html)
        self.assertIn("No inventory device is impacted.", html)
        self.assertGreater(len(zero.population), 0)


class UndeterminedSafety(unittest.TestCase):
    """Principle IV: an undetermined device must never look clean, anywhere."""

    def test_undetermined_devices_are_named_in_the_row(self):
        html, rows = rendered()
        row = next(r for r in rows if r.undetermined)
        for d in row.undetermined:
            self.assertIn(d["name"], html)

    def test_meaning_survives_without_colour(self):
        """Labelled in words as well as yellow — greyscale, print, colour-blind readers."""
        html, _ = rendered()
        self.assertIn("undetermined", html)
        self.assertIn("<em>unknown</em>", html)
        self.assertIn("not counted as unaffected", html)
        # Strip every style rule and the statement must still be there.
        without_css = re.sub(r"<style>.*?</style>", "", html, flags=re.S)
        self.assertIn("devices undetermined", without_css)

    def test_never_described_as_unaffected(self):
        html, rows = rendered()
        for row in rows:
            names = {d["name"] for d in row.undetermined}
            for name in names:
                self.assertNotIn(f'{name}</span><span class="dev-meta">'
                                 f'</span></span></li><li class="d-una"', html)
        # No undetermined device may be counted in an unaffected figure.
        for row in rows:
            self.assertEqual(
                len([d for d in row.unaffected if d["verdict"] == m.NEEDS_REVIEW]), 0)

    def test_absent_from_a_row_whose_advisory_does_not_cover_its_family(self):
        html, rows = rendered()
        fmc_row = next(r for r in rows if r.advisory_id == FMC_ADV)
        self.assertEqual(fmc_row.undetermined, [])

    def test_appendix_lists_each_undetermined_device_once_with_a_reason(self):
        html, _ = rendered()
        self.assertIn("could not be assessed", html)
        for name in ("asa-und-0", "asa-und-1"):
            self.assertEqual(html.count(f">{name}</td>"), 1)
        self.assertIn("does not recognise release", html)

    def test_appendix_shows_recorded_and_queried_values(self):
        html, _ = rendered()
        self.assertIn("9.12(4)67", html)      # recorded
        self.assertIn("9.12.4.67", html)      # queried


class Fixes(unittest.TestCase):
    def test_first_fix_is_shown_for_impacted_devices(self):
        html, _ = rendered()
        self.assertIn("fixed in 7.4.4", html)

    def test_missing_fix_renders_as_explicitly_absent(self):
        devices = [device("a", "FMC", advisories=[advisory(FMC_ADV, fixes=())])]
        html, _ = rendered(devices=devices,
                           bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={})
        self.assertIn("no fixed release published", html)

    def test_release_rollup_is_shown(self):
        devices = [device("a", "FMC", advisories=[advisory(FMC_ADV)], version="7.4.2.3"),
                   device("b", "FMC", advisories=[advisory(FMC_ADV)], version="7.4.2.4")]
        html, _ = rendered(devices=devices,
                           bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={})
        self.assertIn("2 devices", html)
        self.assertIn("2 affected releases", html)
        self.assertIn("7.4.2.3, 7.4.2.4", html)
        self.assertIn("fixed in 7.4.4", html)

    def test_differing_fixes_are_shown_per_release_not_collapsed(self):
        """One fix shown for devices needing different targets would misdirect a patcher."""
        devices = [
            device("old", "FMC", advisories=[advisory(FMC_ADV, fixes=("7.4.4",))],
                   version="7.4.2.3"),
            device("new", "FMC", advisories=[advisory(FMC_ADV, fixes=("7.6.2",))],
                   version="7.6.0"),
        ]
        html, _ = rendered(devices=devices,
                           bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={})
        self.assertIn("7.4.2.3 → <span class=\"fix\">fixed in 7.4.4</span>", html)
        self.assertIn("7.6.0 → <span class=\"fix\">fixed in 7.6.2</span>", html)


class LongRows(unittest.TestCase):
    def test_a_long_device_list_is_collapsed_not_truncated(self):
        devices = [device(f"fw-{i:03d}", "FMC", advisories=[advisory(FMC_ADV)])
                   for i in range(50)]
        html, _ = rendered(devices=devices,
                           bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={})
        self.assertIn("<details", html)
        self.assertIn("50 devices", html)
        for i in range(50):
            self.assertIn(f"fw-{i:03d}", html)


class Escaping(unittest.TestCase):
    def test_hostile_bundle_title_cannot_execute(self):
        """The escaped text may still *read* as markup; what matters is that no tag forms.

        `onerror=alert(2)` survives as inert text once `<` and `"` are escaped, so asserting
        its absence would test the wrong thing. The properties that matter are that no tag is
        opened and no attribute can be broken out of.
        """
        html, _ = rendered(bundle=a_bundle(title=fx.HOSTILE_TITLE))
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("<img", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;img", html)
        # The quote that would have escaped an attribute context is neutralised.
        self.assertIn("&quot;", html)

    def test_hostile_advisory_fields_cannot_execute(self):
        hostile = advisory(FMC_ADV)
        hostile["advisoryTitle"] = "<script>alert(9)</script>"
        hostile["publicationUrl"] = '"><script>alert(8)</script>'
        devices = [device("a", "FMC", advisories=[hostile])]
        html, _ = rendered(devices=devices,
                           bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={})
        self.assertNotIn("<script>alert(9)</script>", html)
        self.assertNotIn("<script>alert(8)</script>", html)

    def test_hostile_device_values_cannot_execute(self):
        devices = [device("<img src=x onerror=alert(1)>", "FMC",
                          advisories=[advisory(FMC_ADV)])]
        html, _ = rendered(devices=devices,
                           bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={})
        self.assertNotIn("<img src=x onerror=alert(1)>", html)
        self.assertIn("&lt;img", html)


class SelfContained(unittest.TestCase):
    def test_no_external_resource_reference(self):
        html, _ = rendered()
        self.assertNotIn("<link", html)
        self.assertNotIn('src="http', html)
        self.assertNotIn("@import", html)
        # The only http(s) references are advisory links and the bundle page.
        for url in re.findall(r'href="(https?://[^"]+)"', html):
            self.assertIn("cisco.com", url)

    def test_advisory_links_open_in_a_new_tab_without_document_access(self):
        html, _ = rendered()
        links = re.findall(r'<a href="https://sec\.cloudapps\.cisco\.com[^"]*"[^>]*>', html)
        self.assertTrue(links)
        for link in links:
            self.assertIn('target="_blank"', link)
            self.assertIn("noopener", link)

    def test_filter_and_sort_controls_are_present(self):
        html, _ = rendered()
        self.assertIn('data-filter="impacting"', html)
        self.assertIn('id="sort-severity"', html)
        self.assertIn('id="sort-impacted"', html)

    def test_per_device_cross_reference_is_present(self):
        html, _ = rendered()
        self.assertIn("By device", html)
        self.assertIn("fmc-0", html)


class DeviceIndexTable(unittest.TestCase):
    """The 'By device' appendix — links, and stable geometry while disclosing."""

    def _index_section(self, html):
        start = html.index("<h2>By device</h2>")
        return html[start:html.index("</section>", start)]

    def test_advisory_ids_link_to_cisco_in_a_new_tab(self):
        section = self._index_section(rendered()[0])
        links = re.findall(r'<li><a href="([^"]+)"([^>]*)>(cisco-sa-[^<]+)</a></li>',
                           section)
        self.assertTrue(links, "advisory identifiers must be links")
        for url, attrs, label in links:
            self.assertIn("cisco.com", url)
            self.assertIn(label, url)
            self.assertIn('target="_blank"', attrs)
            self.assertIn("noopener", attrs)

    def test_every_advisory_for_a_device_is_linked(self):
        section = self._index_section(rendered()[0])
        listed = re.findall(r"<li>(?:<a[^>]*>)?(cisco-sa-[A-Za-z0-9._-]+)", section)
        linked = re.findall(r"<li><a[^>]*>(cisco-sa-[A-Za-z0-9._-]+)</a>", section)
        self.assertEqual(sorted(listed), sorted(linked),
                         "an unlinked identifier means a reader has to scroll back up")

    def test_an_advisory_without_a_url_still_renders(self):
        """A row whose facts could not be fetched must not lose its identifier."""
        bare = advisory(FMC_ADV)
        bare["publicationUrl"] = ""
        devices = [device("a", "FMC", advisories=[bare])]
        html, _ = rendered(devices=devices,
                           bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={})
        section = self._index_section(html)
        self.assertIn(FMC_ADV, section)
        self.assertNotIn('href=""', section)

    def test_columns_do_not_reflow_when_a_disclosure_opens(self):
        """Fixed layout: expanding one row must not shift the rows being compared."""
        html, _ = rendered()
        section = self._index_section(html)
        self.assertIn('class="plain table-fixed"', section)
        for css_class in ("col-dev", "col-model", "col-rel", "col-count", "col-which"):
            self.assertIn(css_class, section)
        self.assertIn("table-layout: fixed", html)

    def test_every_fixed_column_has_a_declared_width(self):
        html, _ = rendered()
        for css_class in ("col-dev", "col-model", "col-rel", "col-count",
                          "col-which", "col-why"):
            self.assertRegex(html, rf"\.{css_class}\s*\{{[^}}]*width:")

    def test_undetermined_table_is_also_fixed(self):
        """Same disclosure-reflow problem, same fix."""
        html, _ = rendered()
        start = html.index("could not be assessed")
        section = html[start:html.index("</section>", start)]
        self.assertIn("table-fixed", section)
        self.assertIn("col-why", section)

    def test_long_values_wrap_rather_than_widening_a_column(self):
        html, _ = rendered()
        self.assertIn("overflow-wrap: anywhere", html)

    def test_identifiers_are_not_broken_mid_token(self):
        """An identifier split across four lines is unreadable and uncopyable."""
        html, _ = rendered()
        self.assertRegex(html, r"\.idlist a\s*\{[^}]*overflow-wrap:\s*normal")
        self.assertRegex(html, r"\.idlist a\s*\{[^}]*word-break:\s*keep-all")

    def test_fixed_tables_have_a_minimum_width_and_scroll_when_narrower(self):
        """Fixed columns must not squeeze the advisory column on a narrow window.

        The longest identifier measures ~316px in this monospace at this size, so the
        advisory column needs ~334px including the list indent. 40% of the 900px floor
        gives 360px; anything much narrower wraps every identifier.
        """
        html, _ = rendered()
        self.assertRegex(html, r"table\.table-fixed\s*\{[^}]*min-width:\s*900px")
        self.assertRegex(html, r"\.tscroll\s*\{[^}]*overflow-x:\s*auto")
        section = self._index_section(html)
        self.assertIn('<div class="tscroll">', section)

    def test_each_fixed_table_column_set_sums_to_one_hundred_percent(self):
        """A set summing to anything else makes the declared widths advisory, not fixed."""
        html, _ = rendered()
        width = {}
        for name in ("col-dev", "col-model", "col-rel", "col-count", "col-which", "col-why"):
            found = re.search(rf"\.{name}\s*\{{[^}}]*width:\s*(\d+)%", html)
            self.assertIsNotNone(found, f"{name} has no percentage width")
            width[name] = int(found.group(1))
        device_index = ("col-dev", "col-model", "col-rel", "col-count", "col-which")
        undetermined = ("col-dev", "col-model", "col-rel", "col-why")
        self.assertEqual(sum(width[c] for c in device_index), 100)
        self.assertEqual(sum(width[c] for c in undetermined), 100)


class Output(unittest.TestCase):
    def test_filename_carries_the_bundle_and_keeps_the_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = br.report_path(tmp, "ERP-75736")
            self.assertTrue(path.name.startswith("impact_report_"))
            self.assertIn("ERP-75736", path.name)
            self.assertTrue(path.name.endswith(".html"))

    def test_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            devices = fleet()
            bundle = a_bundle()
            first = br.build_and_write(bundle, devices, records={}, output_dir=tmp)
            second = br.build_and_write(bundle, devices, records={}, output_dir=tmp)
            self.assertNotEqual(first, second)
            self.assertTrue(first.exists() and second.exists())

    def test_written_file_matches_the_rendered_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            devices = fleet()
            path = br.build_and_write(a_bundle(), devices, records={}, output_dir=tmp)
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("<!DOCTYPE html>"))
            self.assertIn("ERP-75736", text)


class Determinism(unittest.TestCase):
    def test_two_renders_are_identical(self):
        devices = fleet()
        one, _ = rendered(devices=devices)
        two, _ = rendered(devices=devices)
        self.assertEqual(one, two)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
