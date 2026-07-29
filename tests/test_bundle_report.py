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
from caia import csaf
from caia import erp
from caia import matching as m
from tests.fixtures import csaf_documents as F
from tests.fixtures import erp_pages as fx
from tests.test_bundle import ASA_ADV, BOTH_ADV, FMC_ADV, advisory, device, fleet


def a_bundle(advisory_ids=(FMC_ADV, ASA_ADV, BOTH_ADV), title=fx.BUNDLE_TITLE):
    return erp.Bundle(bundle_id="ERP-75736", title=title,
                      published="2026 March 4 16:00 GMT", version="1.0",
                      url=erp.PAGE_URL % "ERP-75736", advisory_ids=advisory_ids)


def rendered(devices=None, bundle=None, records=None, questions_asked=32,
             partial_cause=None, scopes=None):
    devices = fleet() if devices is None else devices
    bundle = bundle or a_bundle()
    records = records if records is not None else {
        ASA_ADV: advisory(ASA_ADV, sir="High", products=[
            "Cisco Secure Firewall Adaptive Security Appliance (ASA) Software 9.20.4.14"])}
    rows = b.build_rows(bundle.advisory_ids, devices, records=records)
    totals = b.run_totals(bundle.advisory_ids, devices,
                          questions_asked=questions_asked, partial_cause=partial_cause)
    return br.render(bundle, rows, devices, totals,
                     generated_at=None, inventory_file="inventory.xlsx",
                     scopes=scopes), rows


def scope_of(advisory_id, vulnerable, not_vulnerable, revision="1.0.0"):
    """An AdvisoryScope built from raw Cisco-shaped text, as retrieval would produce it."""
    return csaf.AdvisoryScope(
        advisory_id,
        csaf.statement(csaf.VULNERABLE_TITLE, vulnerable),
        csaf.statement(csaf.NOT_VULNERABLE_TITLE, not_vulnerable),
        revision)


def worked_scopes(advisory_ids=(FMC_ADV, ASA_ADV, BOTH_ADV)):
    """Every advisory carrying the recorded worked-example statements."""
    return {a: scope_of(a, F.WORKED_EXAMPLE_VULNERABLE, F.WORKED_EXAMPLE_NOT_VULNERABLE)
            for a in advisory_ids}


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


# --------------------------------------------------------------------------- #
# Columns (spec 009 FR-001 - FR-006)
# --------------------------------------------------------------------------- #
class Columns(unittest.TestCase):

    def test_the_three_column_titles(self):
        html, _ = rendered(scopes=worked_scopes())
        self.assertIn(">Advisory</th>", html)
        self.assertIn(">Affected Products</th>", html)
        self.assertIn(">Your impacted devices</th>", html)

    def test_no_published_column_remains(self):
        html, _ = rendered(scopes=worked_scopes())
        self.assertNotIn(">Published</th>", html)
        self.assertNotIn('class="c-date"', html)

    def test_third_column_is_not_titled_impacted_products(self):
        """Two adjacent near-synonyms is the confusion this rename removes (FR-006)."""
        html, _ = rendered(scopes=worked_scopes())
        self.assertNotIn(">Impacted products</th>", html)

    def test_publication_date_sits_beside_the_cvss_score(self):
        html, _ = rendered(scopes=worked_scopes())
        match = re.search(r'<span class="cvss">CVSS [^<]*</span>\s*'
                          r'<span class="pubdate">published '
                          r'<span class="pubval">([^<]*)</span></span>', html)
        self.assertIsNotNone(match, "the date is not rendered next to the score")
        self.assertEqual(match.group(1), "2026-03-04T16:00:00")

    def test_the_date_is_ciscos_value_not_a_trimmed_one(self):
        html, _ = rendered(scopes=worked_scopes())
        self.assertIn('<span class="pubval">2026-03-04T16:00:00</span>', html)

    def test_the_timestamp_cannot_break_across_lines(self):
        """`published 2026-03-` / `04T16:00:00` reads as two different facts."""
        html, _ = rendered(scopes=worked_scopes())
        self.assertIn(".pubval { white-space: nowrap; }", html)

    def test_an_advisory_without_a_date_says_so_rather_than_inventing_one(self):
        record = advisory(FMC_ADV)
        record["firstPublished"] = ""
        devices = [device("FW-1", "fmc", advisories=[record])]
        html, _ = rendered(devices=devices, bundle=a_bundle(advisory_ids=(FMC_ADV,)),
                           records={}, scopes=worked_scopes((FMC_ADV,)))
        self.assertIn("publication date not stated", html)
        # Scoped to the row: the bundle header legitimately carries the *bundle's* own
        # publication date, which is not the advisory's.
        cell = html.split('<td class="c-aff">')[0].split("<tbody>")[1]
        self.assertNotIn('<span class="pubdate">published', cell)


# --------------------------------------------------------------------------- #
# The Affected Products cell (FR-007 - FR-009, FR-017)
# --------------------------------------------------------------------------- #
class AffectedProductsCell(unittest.TestCase):

    def test_both_statements_appear_under_their_own_headings_vulnerable_first(self):
        html, _ = rendered(scopes=worked_scopes())
        first = html.index(f'<div class="aff-head">{csaf.VULNERABLE_TITLE}</div>')
        second = html.index(f'<div class="aff-head">{csaf.NOT_VULNERABLE_TITLE}</div>')
        self.assertLess(first, second)

    def test_ciscos_words_are_rendered(self):
        html, _ = rendered(scopes=worked_scopes())
        self.assertIn("This vulnerability affects Cisco Secure FMC Software, regardless of "
                      "device configuration.", html)
        self.assertIn("Cloud-Delivered FMC (cdFMC)", html)

    def test_navigational_sentence_is_absent_and_substantive_one_is_present(self):
        html, _ = rendered(scopes=worked_scopes())
        self.assertNotIn("see the Fixed Software section of this advisory", html)
        self.assertIn("Only products listed in the Vulnerable Products section of this advisory",
                      html)

    def test_every_advisory_has_a_cell_including_ones_impacting_nothing(self):
        clean = "cisco-sa-impacts-nothing"
        bundle = a_bundle(advisory_ids=(FMC_ADV, clean))
        html, rows = rendered(bundle=bundle, records={clean: advisory(clean)},
                              scopes=worked_scopes((FMC_ADV, clean)))
        self.assertEqual(html.count(f'<div class="aff-head">{csaf.VULNERABLE_TITLE}</div>'),
                         len(rows))

    def test_the_column_states_it_is_ciscos_statement_not_a_finding_about_your_fleet(self):
        html, _ = rendered(scopes=worked_scopes())
        self.assertIn("is Cisco's own published statement", html)
        self.assertIn("not</em> a finding about your inventory", html)

    def test_a_product_list_stays_one_item_per_line(self):
        html, _ = rendered(scopes=worked_scopes())
        for product in ("Cloud-Delivered FMC (cdFMC)",
                        "Secure Firewall Threat Defense (FTD) Software"):
            self.assertIn(f'<div class="aff-line">{product}</div>', html)

    def test_sub_headings_are_marked_up_differently_from_body_text(self):
        scopes = {FMC_ADV: scope_of(FMC_ADV, F.PRODUCT_HEADINGS_VULNERABLE,
                                   F.PRODUCT_HEADINGS_NOT_VULNERABLE)}
        html, _ = rendered(bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={},
                           scopes=scopes)
        self.assertIn('<div class="aff-sub">Cisco IOS XE Software</div>', html)

    def test_no_other_cisco_note_is_rendered(self):
        """The document also carries Summary, Fixed Software and a legal disclaimer (FR-010)."""
        html, _ = rendered(scopes=worked_scopes())
        for note in F.WORKED_EXAMPLE_OTHER_NOTES:
            self.assertNotIn(note["text"][:50], html)


# --------------------------------------------------------------------------- #
# Escaping (FR-018, SC-005)
# --------------------------------------------------------------------------- #
class Escaping(unittest.TestCase):
    """The failure this guards against is text DISAPPEARING, not text looking wrong.

    An unescaped `<interface_name>` is treated by a browser as an unknown tag: the placeholder and
    everything up to the next `>` vanish, with nothing to show the report is incomplete. A test that
    only checks the placeholder is present would pass while the report silently omitted Cisco's
    scope, so each of these asserts on the text that FOLLOWS the placeholder.
    """

    def _html_with(self, text):
        scopes = {FMC_ADV: scope_of(FMC_ADV, text, "Nothing else is affected.")}
        html, _ = rendered(bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={},
                           scopes=scopes)
        return html

    def test_cli_placeholder_and_the_text_after_it_both_survive(self):
        html = self._html_with(
            "crypto ikev2 enable <interface_name> and then reload the device.")
        self.assertIn("&lt;interface_name&gt;", html)
        self.assertIn("and then reload the device.", html)
        self.assertNotIn("<interface_name>", html)

    def test_interface_path_written_with_angle_brackets_survives(self):
        html = self._html_with(
            "Enabled from Devices > VPN > Remote Access in the FMC console, as shown.")
        self.assertIn("Devices &gt; VPN &gt; Remote Access", html)
        self.assertIn("as shown.", html)

    def test_ampersand_is_escaped(self):
        html = self._html_with("Policy A & B applies to this release.")
        self.assertIn("A &amp; B applies to this release.", html)

    def test_recorded_statement_with_raw_angle_brackets_loses_no_trailing_text(self):
        scopes = {FMC_ADV: scope_of(FMC_ADV, F.ANGLE_BRACKETS_VULNERABLE,
                                    F.ANGLE_BRACKETS_NOT_VULNERABLE)}
        html, _ = rendered(bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={},
                           scopes=scopes)
        # The recorded statement ends well after its last `<…>` placeholder. If escaping were
        # missing, a browser would eat the tail — so assert the tail is in the document.
        tail = csaf.statement("t", F.ANGLE_BRACKETS_VULNERABLE).text().split("\n")[-1]
        self.assertIn(br.esc(tail), html)
        self.assertNotIn("<interface_name>", html)
        self.assertNotIn("<IPv4_address>", html)

    def test_statement_content_cannot_alter_structure_or_execute(self):
        hostile = ('<script>alert(1)</script> and <img src=x onerror=alert(2)> '
                   'and </td></tr><tr><td>injected')
        html = self._html_with(hostile)
        # Asserted inside the cell: the report legitimately emits its own <script> block for the
        # filter and sort controls, so a document-wide check would fail on the report's own code
        # while telling us nothing about the statement.
        cell = html.split('<td class="c-aff">')[1].split("</td>")[0]
        self.assertNotIn("<script", cell)
        self.assertNotIn("<img", cell)
        self.assertNotIn("</td>", cell)
        self.assertNotIn("<tr>", cell)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", cell)
        self.assertIn("onerror=alert(2)&gt;", cell)
        # Only one row exists, so an injected </tr><tr> would have created a second.
        self.assertEqual(html.count("<tr data-severity="), 1)

    def test_a_hostile_cause_cannot_reach_the_document_unescaped(self):
        """Belt and braces: the cause set is closed, but the renderer escapes anyway."""
        html, _ = rendered(scopes={FMC_ADV: csaf.unavailable_scope(FMC_ADV,
                                                                  csaf.UNREACHABLE)})
        self.assertIn("Cisco could not be reached to ask.", html)


# --------------------------------------------------------------------------- #
# Extract and disclosure (FR-031, FR-032, FR-048)
# --------------------------------------------------------------------------- #
class ExtractAndDisclosure(unittest.TestCase):

    def _one(self, vulnerable):
        scopes = {FMC_ADV: scope_of(FMC_ADV, vulnerable, "Nothing else is affected.")}
        html, _ = rendered(bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={},
                           scopes=scopes)
        return html

    def test_the_ruled_out_product_list_is_visible_not_hidden(self):
        """The not-vulnerable statement's substance is the list, and it follows a boilerplate
        opener. An unconditional extract showed the boilerplate and hid the list (FR-031)."""
        scopes = {FMC_ADV: scope_of(FMC_ADV, F.WORKED_EXAMPLE_VULNERABLE,
                                    F.WORKED_EXAMPLE_NOT_VULNERABLE)}
        html, _ = rendered(bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={},
                           scopes=scopes)
        visible = html.split('<td class="c-aff">')[1].split('<details')[0]
        for product in ("Cloud-Delivered FMC (cdFMC)",
                        "Secure Firewall Adaptive Security Appliance (ASA) Software",
                        "Secure Firewall Threat Defense (FTD) Software",
                        "Security Cloud Control (SCC), formerly Defense Orchestrator"):
            self.assertIn(product, visible)

    def test_a_short_statement_carries_no_disclosure_at_all(self):
        """So the control's presence always means text is hidden (FR-031)."""
        html = self._one(F.WORKED_EXAMPLE_VULNERABLE)
        # Asserted on the markup, not the class name: the class name also appears in the
        # stylesheet, which sits above the table.
        cell = html.split('<td class="c-aff">')[1].split("</td>")[0]
        self.assertNotIn('<details class="aff-more">', cell)
        self.assertNotIn("show full statement", cell)

    def test_a_long_statement_shows_an_extract_and_a_disclosure(self):
        html = self._one(F.PRODUCT_HEADINGS_VULNERABLE)
        self.assertIn('<details class="aff-more">', html)
        self.assertIn("show full statement", html)

    def test_the_extract_leads_with_the_scope_claim_for_procedure_headings(self):
        """The case that broke the original FR-031 rule — its scope claim sits above the first
        sub-heading, and an extract built from heading bodies dropped it entirely."""
        html = self._one(F.PROCEDURE_HEADINGS_VULNERABLE)
        extract = html.split('<details class="aff-more">')[0]
        self.assertIn("At the time of publication, this vulnerability affected Cisco products",
                      extract)
        self.assertNotIn("To determine if Snort 3 is running", extract)

    def test_hidden_text_stays_in_the_document_for_search_and_print(self):
        html = self._one(F.PRODUCT_HEADINGS_VULNERABLE)
        hidden = html.split('<details class="aff-more">')[1]
        self.assertIn("VBA macro decompression is not enabled by default.", hidden)
        # And it is in the document as a whole, which is what browser search and print see.
        self.assertIn("VBA macro decompression is not enabled by default.", html)

    def test_no_content_is_lost_between_extract_and_remainder(self):
        for text in (F.PRODUCT_HEADINGS_VULNERABLE, F.PROCEDURE_HEADINGS_VULNERABLE):
            with self.subTest(text[:30]):
                html = self._one(text)
                for line in csaf.statement("t", text).text().split("\n"):
                    if line.strip():
                        self.assertIn(br.esc(line), html)

    def test_the_expand_all_control_targets_these_disclosures(self):
        html = self._one(F.PRODUCT_HEADINGS_VULNERABLE)
        self.assertIn("querySelectorAll('details')", html)
        self.assertIn('<details class="aff-more">', html)

    def test_columns_have_fixed_widths_so_expanding_cannot_reflow_neighbours(self):
        html = self._one(F.PRODUCT_HEADINGS_VULNERABLE)
        self.assertIn("#advisories { table-layout: fixed; }", html)
        for cls in (".c-adv", ".c-aff", ".c-prod"):
            self.assertRegex(html, re.escape(cls) + r"\s*\{[^}]*width:")


# --------------------------------------------------------------------------- #
# Unavailability (FR-026 - FR-030, FR-044, FR-045, SC-002, SC-007, SC-012)
# --------------------------------------------------------------------------- #
class Unavailability(unittest.TestCase):

    def test_every_cause_renders_a_distinct_sentence_in_words(self):
        seen = set()
        for cause in csaf.CAUSES:
            with self.subTest(cause):
                html, _ = rendered(scopes={a: csaf.unavailable_scope(a, cause)
                                           for a in (FMC_ADV, ASA_ADV, BOTH_ADV)})
                sentence = br.CAUSE_TEXT[cause]
                self.assertIn(br.esc(sentence), html)
                seen.add(sentence)
        self.assertEqual(len(seen), len(csaf.CAUSES), "causes must be distinguishable")

    def test_cause_text_is_total_over_the_closed_set(self):
        """An unmapped cause would render an empty cell, which reads as an all-clear."""
        self.assertEqual(set(br.CAUSE_TEXT), set(csaf.CAUSES))

    def test_an_unavailable_cell_is_never_blank_and_never_says_none(self):
        html, _ = rendered(scopes={a: csaf.unavailable_scope(a, csaf.UNREACHABLE)
                                   for a in (FMC_ADV, ASA_ADV, BOTH_ADV)})
        self.assertIn("could not be shown", html)
        self.assertIn("<strong>unknown</strong>", html)
        self.assertNotIn('<td class="c-aff"></td>', html)

    def test_it_says_it_is_not_a_statement_that_none_are_affected(self):
        html, _ = rendered(scopes={FMC_ADV: csaf.unavailable_scope(FMC_ADV,
                                                                  csaf.NO_CONTENT)})
        self.assertIn("not a statement that none are affected", html)

    def test_omitting_scopes_entirely_renders_unavailable_not_blank(self):
        html, rows = rendered(scopes=None)
        self.assertEqual(html.count("could not be shown"), len(rows) * 2)

    def test_one_statement_available_and_the_other_not(self):
        scope = csaf.AdvisoryScope(
            FMC_ADV,
            csaf.statement(csaf.VULNERABLE_TITLE, F.WORKED_EXAMPLE_VULNERABLE),
            csaf.ScopeStatement(csaf.NOT_VULNERABLE_TITLE, unavailable=csaf.NO_CONTENT))
        html, _ = rendered(bundle=a_bundle(advisory_ids=(FMC_ADV,)), records={},
                           scopes={FMC_ADV: scope})
        self.assertIn("This vulnerability affects Cisco Secure FMC Software", html)
        self.assertEqual(html.count("could not be shown"), 1)

    def test_the_advisory_link_survives_on_an_unavailable_row(self):
        html, _ = rendered(scopes={a: csaf.unavailable_scope(a, csaf.UNREACHABLE)
                                   for a in (FMC_ADV, ASA_ADV, BOTH_ADV)})
        self.assertIn(f'>{FMC_ADV}</a>', html)

    def test_header_states_the_missing_count(self):
        html, _ = rendered(scopes={FMC_ADV: csaf.unavailable_scope(FMC_ADV,
                                                                  csaf.UNREACHABLE)})
        self.assertIn("Scope statements missing", html)
        self.assertRegex(html, r"Scope statements missing</dt><dd>3</dd>")

    def test_header_states_zero_when_nothing_is_missing(self):
        """A stated zero is evidence; an omitted zero is just an absence (FR-030)."""
        html, _ = rendered(scopes=worked_scopes())
        self.assertRegex(html, r"Scope statements missing</dt><dd>0</dd>")

    def test_colour_is_not_the_only_carrier_of_meaning(self):
        html, _ = rendered(scopes={FMC_ADV: csaf.unavailable_scope(FMC_ADV,
                                                                  csaf.UNREACHABLE)})
        self.assertIn("▲", html)
        self.assertIn("could not be shown", html)


# --------------------------------------------------------------------------- #
# Provenance (FR-035)
# --------------------------------------------------------------------------- #
class Provenance(unittest.TestCase):

    def test_the_document_revision_is_recorded(self):
        html, _ = rendered(scopes=worked_scopes())
        self.assertIn("Scope statement provenance", html)
        self.assertIn("<td>1.0.0</td>", html)

    def test_two_revisions_are_distinguishable(self):
        one, _ = rendered(scopes={a: scope_of(a, F.WORKED_EXAMPLE_VULNERABLE,
                                             F.WORKED_EXAMPLE_NOT_VULNERABLE, "1.0.0")
                                  for a in (FMC_ADV, ASA_ADV, BOTH_ADV)})
        two, _ = rendered(scopes={a: scope_of(a, F.WORKED_EXAMPLE_VULNERABLE,
                                             F.WORKED_EXAMPLE_NOT_VULNERABLE, "2.1.0")
                                  for a in (FMC_ADV, ASA_ADV, BOTH_ADV)})
        self.assertIn("<td>1.0.0</td>", one)
        self.assertIn("<td>2.1.0</td>", two)
        self.assertNotIn("<td>2.1.0</td>", one)

    def test_an_absent_revision_is_shown_as_not_stated_rather_than_invented(self):
        html, _ = rendered(scopes={a: scope_of(a, F.WORKED_EXAMPLE_VULNERABLE,
                                              F.WORKED_EXAMPLE_NOT_VULNERABLE, "")
                                   for a in (FMC_ADV, ASA_ADV, BOTH_ADV)})
        self.assertIn("not stated", html)

    def test_unavailable_statements_are_named_in_the_provenance_table(self):
        html, _ = rendered(scopes={a: csaf.unavailable_scope(a, csaf.UNREADABLE)
                                   for a in (FMC_ADV, ASA_ADV, BOTH_ADV)})
        self.assertIn("unavailable:", html)


# --------------------------------------------------------------------------- #
# Nothing else changed (FR-011, FR-036, SC-011)
# --------------------------------------------------------------------------- #
class ScopeChangesNothingElse(unittest.TestCase):

    def test_row_order_is_identical_with_and_without_scopes(self):
        devices = fleet()
        without, rows_a = rendered(devices=devices, scopes=None)
        with_scopes, rows_b = rendered(devices=devices, scopes=worked_scopes())
        self.assertEqual([r.advisory_id for r in rows_a], [r.advisory_id for r in rows_b])
        order = re.compile(r'data-order="(\d+)"')
        self.assertEqual(order.findall(without), order.findall(with_scopes))

    def test_impacted_counts_are_identical_with_and_without_scopes(self):
        devices = fleet()
        counts = re.compile(r'data-impacted="(\d+)"')
        without, _ = rendered(devices=devices, scopes=None)
        with_scopes, _ = rendered(devices=devices, scopes=worked_scopes())
        self.assertEqual(counts.findall(without), counts.findall(with_scopes))

    def test_every_row_still_accounts_for_its_population(self):
        _, rows = rendered(scopes=worked_scopes())
        for row in rows:
            self.assertTrue(row.accounts())

    def test_filter_and_sort_controls_are_unchanged_by_scopes(self):
        devices = fleet()
        without, _ = rendered(devices=devices, scopes=None)
        with_scopes, _ = rendered(devices=devices, scopes=worked_scopes())
        controls = re.compile(r'data-filter="(\w+)" aria-pressed="(\w+)">([^<]*)<')
        self.assertEqual(controls.findall(without), controls.findall(with_scopes))
        for button in ("sort-severity", "sort-impacted", "expand-all"):
            self.assertIn(button, with_scopes)

    def test_the_report_references_no_external_asset(self):
        """Self-containment: it must render with no network at all (FR-036)."""
        html, _ = rendered(scopes=worked_scopes())
        for pattern in (r'<link[^>]+href=', r'<script[^>]+src=', r'<img[^>]+src=',
                        r'url\(\s*https?:'):
            self.assertIsNone(re.search(pattern, html), f"external reference: {pattern}")

    def test_only_advisory_links_point_outward_and_they_are_safe(self):
        html, _ = rendered(scopes=worked_scopes())
        for href in re.findall(r'<a href="([^"]+)"', html):
            self.assertTrue(href.startswith("https://sec.cloudapps.cisco.com"), href)
        for anchor in re.findall(r'<a [^>]*>', html):
            self.assertIn('rel="noreferrer noopener"', anchor)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
