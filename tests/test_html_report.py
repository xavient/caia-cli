"""Tests for the HTML report writer (spec 006). No network access.

The escaping tests here are not boilerplate: every advisory Cisco returned during the
feasibility spike carried raw HTML in its `summary`, so unescaped interpolation would
render externally-authored markup inside the tool's own output.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from cisco_advisory_impact_agent import html_report as hr
from cisco_advisory_impact_agent import matching as m
from tests.fixtures import psirt_responses as fx


def _device(name="fw-1", verdict=m.IMPACTED, reason=None, advisories=None, priority=1,
            model="ISA-3000", version="7.4.2.3"):
    return {
        "name": name, "model": model, "family": "FTD", "version": version,
        "priority": priority,
        "raw": {"FirewallName": name, "Model": model, "Firewalltype": "FTD",
                " IOS version": version, "Priority* (1-High 3-Low)": priority},
        "verdict": verdict, "reason": reason,
        "advisories": advisories if advisories is not None else [],
    }


class FilenameTests(unittest.TestCase):
    def test_name_matches_the_contracted_pattern(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = hr.write_report([_device()], None, tmp)
            self.assertRegex(path.name, r"^impact_report_\d{8}_\d{6}(_\d+)?\.html$")

    def test_a_second_report_in_the_same_second_does_not_overwrite(self):
        import datetime as dt
        fixed = dt.datetime(2026, 7, 25, 12, 0, 0)
        with tempfile.TemporaryDirectory() as tmp:
            first = hr.write_report([_device()], None, tmp, now=fixed)
            original = first.read_bytes()
            second = hr.write_report([_device(name="fw-2")], None, tmp, now=fixed)
            self.assertNotEqual(first, second)
            self.assertTrue(first.exists() and second.exists())
            self.assertEqual(first.read_bytes(), original, "first report was modified")

    def test_output_directory_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "output"
            path = hr.write_report([_device()], None, str(target))
            self.assertTrue(path.exists())


class StructureTests(unittest.TestCase):
    def test_every_device_appears_once(self):
        devices = [_device(name=f"fw-{i}") for i in range(7)]
        text = hr.render(devices)
        # Body rows are the ones carrying a verdict; the header row has none.
        self.assertEqual(text.count("<tr data-verdict="), 7)
        for i in range(7):
            self.assertEqual(text.count(f"fw-{i}</td>"), 1)

    def test_original_inventory_columns_are_reproduced(self):
        text = hr.render([_device()])
        for title in ("FirewallName", "Model", "Firewalltype", "IOS version",
                      "Priority* (1-High 3-Low)"):
            self.assertIn(hr.esc(title), text)

    def test_verdict_column_present_for_each_verdict(self):
        devices = [
            _device(name="a", verdict=m.IMPACTED, advisories=[fx.advisory()]),
            _device(name="b", verdict=m.NOT_IMPACTED),
            _device(name="c", verdict=m.NEEDS_REVIEW,
                    reason=m.Reason(m.RELEASE_UNKNOWN, release="9.14.4.24")),
        ]
        text = hr.render(devices)
        for verdict in (m.IMPACTED, m.NOT_IMPACTED, m.NEEDS_REVIEW):
            self.assertIn(verdict, text)

    def test_verdicts_are_distinguishable_without_colour(self):
        # Survives greyscale printing and colour-vision deficiency.
        text = hr.render([
            _device(name="a", verdict=m.IMPACTED, advisories=[fx.advisory()]),
            _device(name="b", verdict=m.NOT_IMPACTED),
            _device(name="c", verdict=m.NEEDS_REVIEW, reason=m.Reason(m.CHECK_INCOMPLETE)),
        ])
        for mark in hr._VERDICT_MARK.values():
            self.assertIn(mark, text)

    def test_document_is_wellformed_enough_to_parse(self):
        text = hr.render([_device()])
        self.assertTrue(text.startswith("<!DOCTYPE html>"))
        self.assertIn("</html>", text)


class SelfContainmentTests(unittest.TestCase):
    def test_no_external_resource_references(self):
        # FR-030: must render offline, after being emailed, behind a restrictive proxy.
        text = hr.render([_device(advisories=[fx.advisory()])])
        for pattern in (r'<link[^>]+href=', r'<script[^>]+src=',
                        r'@import', r'url\(\s*https?:'):
            self.assertIsNone(re.search(pattern, text, re.IGNORECASE),
                              f"external reference matched {pattern!r}")

    def test_css_is_inlined(self):
        self.assertIn("<style>", hr.render([_device()]))


class EscapingTests(unittest.TestCase):
    """FR-033: Cisco-supplied content is text and cannot alter the document."""

    def test_script_in_advisory_title_is_inert(self):
        hostile = dict(fx.advisory())
        hostile["advisoryTitle"] = "<script>alert(1)</script>"
        hostile["advisoryId"] = "<script>alert(2)</script>"
        text = hr.render([_device(advisories=[hostile])])
        self.assertNotIn("<script>alert(1)</script>", text)
        self.assertNotIn("<script>alert(2)</script>", text)
        self.assertIn("&lt;script&gt;", text)

    def test_anchor_in_cisco_content_is_not_a_live_link(self):
        hostile = dict(fx.advisory())
        hostile["advisoryId"] = '<a href="https://evil.invalid">click</a>'
        text = hr.render([_device(advisories=[hostile])])
        self.assertNotIn('<a href="https://evil.invalid"', text)

    def test_raw_html_summary_never_reaches_the_document_as_markup(self):
        # The real shape: every spike advisory had <p>/<strong>/<a> in its summary.
        text = hr.render([_device(advisories=[fx.advisory()])])
        self.assertNotIn("<p>A vulnerability", text)
        self.assertNotIn('href="https://example.invalid/x"', text)

    def test_hostile_inventory_values_are_escaped(self):
        device = _device(name='<img src=x onerror=alert(1)>')
        device["raw"]["FirewallName"] = '<img src=x onerror=alert(1)>'
        text = hr.render([device])
        self.assertNotIn("<img src=x", text)
        self.assertIn("&lt;img", text)

    def test_esc_handles_none_and_quotes(self):
        self.assertEqual(hr.esc(None), "")
        self.assertIn("&quot;", hr.esc('a "quoted" value'))


class AdvisoryDetailTests(unittest.TestCase):
    """US3: the report is a worklist, not just a list of problems."""

    def test_advisory_id_links_to_ciscos_published_page(self):
        adv = fx.advisory(advisory_id="cisco-sa-example-AbC123")
        text = hr.render([_device(advisories=[adv])])
        self.assertIn('href="https://sec.cloudapps.cisco.com/security/center/content/'
                      'CiscoSecurityAdvisory/cisco-sa-example-AbC123"', text)
        self.assertIn("cisco-sa-example-AbC123</a>", text)

    def test_severity_and_title_are_shown(self):
        text = hr.render([_device(advisories=[fx.advisory(sir="Critical")])])
        self.assertIn("Critical", text)
        self.assertIn("Command Injection Vulnerability", text)

    def test_fixed_release_is_shown(self):
        text = hr.render([_device(advisories=[fx.advisory(first_fix="7.4.3")])])
        self.assertIn("fixed in 7.4.3", text)

    def test_missing_fixed_release_is_stated_not_inferred(self):
        text = hr.render([_device(advisories=[fx.advisory(first_fix=None)])])
        self.assertIn("no fixed release published", text)
        self.assertNotIn("fixed in ", text)

    def test_first_fix_of_reads_the_nested_shape(self):
        self.assertEqual(hr.first_fix_of(fx.advisory(first_fix="9.16.4.85")), "9.16.4.85")
        self.assertEqual(hr.first_fix_of({"platforms": []}), "")
        self.assertEqual(hr.first_fix_of({}), "")

    def test_cve_identifiers_are_shown(self):
        text = hr.render([_device(advisories=[fx.advisory()])])
        self.assertIn("CVE-2026-20012", text)

    def test_advisories_are_ordered_most_severe_first(self):
        advisories = [
            fx.advisory(advisory_id="cisco-sa-low", sir="Low"),
            fx.advisory(advisory_id="cisco-sa-crit", sir="Critical"),
            fx.advisory(advisory_id="cisco-sa-med", sir="Medium"),
        ]
        text = hr.render([_device(advisories=advisories)])
        self.assertLess(text.index("cisco-sa-crit"), text.index("cisco-sa-med"))
        self.assertLess(text.index("cisco-sa-med"), text.index("cisco-sa-low"))

    def test_long_advisory_list_is_collapsed_not_truncated(self):
        # The spike saw one device with 82 advisories (FR-025).
        advisories = [fx.advisory(advisory_id=f"cisco-sa-{i:03d}") for i in range(82)]
        text = hr.render([_device(advisories=advisories)])
        self.assertIn("<details", text)
        self.assertIn("82 advisories", text)
        for i in range(82):
            self.assertIn(f"cisco-sa-{i:03d}", text, "advisory list was truncated")

    def test_single_advisory_is_not_pluralised(self):
        text = hr.render([_device(advisories=[fx.advisory()])])
        self.assertIn("1 advisory<", text)


class ControlLegibilityRegressionTests(unittest.TestCase):
    """The filter buttons were once white-on-white until pressed. Guard both causes."""

    def _rule(self, selector):
        """The declaration block for an exact selector in the inlined stylesheet."""
        match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", hr._CSS)
        self.assertIsNotNone(match, f"no CSS rule found for {selector!r}")
        return match.group(1)

    def test_buttons_set_an_explicit_text_colour(self):
        # `font: inherit` does not carry colour, so leaving it to the user agent is what
        # allowed the text to match the background.
        block = self._rule(".controls button")
        self.assertRegex(block, r"(^|;|\s)color\s*:",
                         "'.controls button' must set an explicit color")

    def test_button_colour_differs_from_its_background(self):
        block = self._rule(".controls button")
        colours = dict(re.findall(r"(background|color)\s*:\s*([^;]+)", block))
        self.assertIn("color", colours)
        self.assertIn("background", colours)
        self.assertNotEqual(colours["color"].strip().lower(),
                            colours["background"].strip().lower())

    def test_report_does_not_advertise_dark_mode_it_does_not_implement(self):
        # The page hardcodes light body colours; claiming `light dark` made the browser
        # style form controls for dark mode against a light background.
        self.assertNotIn("color-scheme: light dark", hr._CSS)
        self.assertIn("color-scheme: light", hr._CSS)

    def test_pressed_and_unpressed_states_are_visually_distinct(self):
        unpressed = self._rule(".controls button")
        pressed = self._rule('.controls button[aria-pressed="true"]')
        self.assertNotEqual(
            re.search(r"background\s*:\s*([^;]+)", unpressed).group(1).strip(),
            re.search(r"background\s*:\s*([^;]+)", pressed).group(1).strip())


class AdvisoryLinkTargetTests(unittest.TestCase):
    """Advisory links must open in a new tab and not leak a handle back to the report."""

    def test_advisory_link_opens_in_a_new_tab(self):
        text = hr.render([_device(advisories=[fx.advisory()])])
        self.assertIn('target="_blank"', text)

    def test_every_advisory_link_has_a_target(self):
        advisories = [fx.advisory(advisory_id=f"cisco-sa-{i:02d}") for i in range(5)]
        text = hr.render([_device(advisories=advisories)])
        anchors = re.findall(r"<a\s[^>]*>", text)
        self.assertEqual(len(anchors), 5)
        for anchor in anchors:
            self.assertIn('target="_blank"', anchor)

    def test_new_tab_links_carry_noopener_and_noreferrer(self):
        # Required alongside target="_blank": denies the opened page window.opener.
        text = hr.render([_device(advisories=[fx.advisory()])])
        for anchor in re.findall(r"<a\s[^>]*>", text):
            self.assertIn("noopener", anchor)
            self.assertIn("noreferrer", anchor)

    def test_an_advisory_without_a_url_renders_no_anchor(self):
        adv = dict(fx.advisory())
        adv["publicationUrl"] = ""
        text = hr.render([_device(advisories=[adv])])
        self.assertEqual(re.findall(r"<a\s[^>]*>", text), [])
        self.assertIn(adv["advisoryId"], text)


class InteractivityTests(unittest.TestCase):
    def test_filter_controls_exist_for_each_verdict(self):
        devices = [
            _device(name="a", verdict=m.IMPACTED, advisories=[fx.advisory()]),
            _device(name="b", verdict=m.NOT_IMPACTED),
            _device(name="c", verdict=m.NEEDS_REVIEW, reason=m.Reason(m.CHECK_INCOMPLETE)),
        ]
        text = hr.render(devices)
        for verdict in (m.IMPACTED, m.NOT_IMPACTED, m.NEEDS_REVIEW):
            self.assertIn(f'data-filter="{verdict}"', text)
        self.assertIn('data-filter="all"', text)

    def test_rows_carry_their_verdict_for_filtering(self):
        text = hr.render([_device(verdict=m.IMPACTED, advisories=[fx.advisory()])])
        self.assertIn(f'data-verdict="{m.IMPACTED}"', text)

    def test_columns_are_sortable_including_priority(self):
        text = hr.render([_device()])
        self.assertIn('class="sortable"', text)
        # The priority column header must itself be sortable.
        idx = text.index("Priority")
        self.assertIn("sortable", text[max(0, idx - 60):idx])

    def test_expand_all_control_exists(self):
        text = hr.render([_device(advisories=[fx.advisory()])])
        self.assertIn('id="expand-all"', text)

    def test_javascript_is_inlined_and_builds_no_markup_from_cisco_strings(self):
        text = hr.render([_device(advisories=[fx.advisory()])])
        self.assertIn("<script>", text)
        script = text.split("<script>")[1].split("</script>")[0]
        for sink in ("innerHTML", "outerHTML", "document.write", "insertAdjacentHTML"):
            self.assertNotIn(sink, script, f"{sink} would allow markup injection")

    def test_still_no_external_references_after_adding_script(self):
        text = hr.render([_device(advisories=[fx.advisory()])])
        self.assertIsNone(re.search(r'<script[^>]+src=', text, re.IGNORECASE))


class SummaryAndCoverageTests(unittest.TestCase):
    """US5: a second-hand reader can calibrate before acting."""

    def _summary(self, **over):
        import datetime as dt
        base = dict(generated_at=dt.datetime(2026, 7, 25, 14, 30, 5),
                    inventory_file="inventory.xlsx", device_count=3,
                    counts={}, partial_cause=None)
        base.update(over)
        return base

    def _devices(self):
        return [
            _device(name="a", verdict=m.IMPACTED, advisories=[fx.advisory()]),
            _device(name="b", verdict=m.NOT_IMPACTED),
            _device(name="c", verdict=m.NEEDS_REVIEW,
                    reason=m.Reason(m.CHECK_INCOMPLETE)),
        ]

    def test_run_provenance_is_shown(self):
        text = hr.render(self._devices(), self._summary())
        self.assertIn("2026-07-25 14:30:05", text)
        self.assertIn("inventory.xlsx", text)
        self.assertIn("Firewalls assessed", text)

    def test_counts_per_verdict_match_the_table(self):
        devices = self._devices()
        text = hr.render(devices, self._summary())
        summary_block = text.split('class="summary"')[1].split("</section>")[0]
        for verdict in (m.IMPACTED, m.NOT_IMPACTED, m.NEEDS_REVIEW):
            self.assertIn(verdict, summary_block)
            expected = sum(1 for d in devices if d["verdict"] == verdict)
            actual = text.count(f'<tr data-verdict="{verdict}"')
            self.assertEqual(actual, expected)

    def test_needs_review_count_is_visible_in_the_summary(self):
        devices = [_device(name=f"n{i}", verdict=m.NEEDS_REVIEW,
                           reason=m.Reason(m.CHECK_INCOMPLETE)) for i in range(4)]
        text = hr.render(devices, self._summary(device_count=4))
        block = text.split('class="facts"')[1].split("</dl>")[0]
        self.assertIn(m.NEEDS_REVIEW, block)
        self.assertIn(">4</dd>", block)

    def test_both_coverage_statements_are_present(self):
        text = hr.render(self._devices(), self._summary())
        self.assertIn("January 2022", text)
        self.assertIn("does not account for", text)
        self.assertIn("listed as affected", text)

    def test_coverage_notes_appear_in_every_report_even_without_a_summary(self):
        text = hr.render([_device()])
        for note in hr.COVERAGE_NOTES:
            self.assertIn(hr.esc(note), text)

    def test_needs_review_is_explicitly_not_a_safety_claim(self):
        text = hr.render(self._devices(), self._summary())
        self.assertIn("not a statement of safety", text)

    def test_partial_run_is_disclosed(self):
        text = hr.render(self._devices(),
                         self._summary(partial_cause="Cisco became unreachable."))
        self.assertIn("This run was partial", text)
        self.assertIn("Cisco became unreachable.", text)
        self.assertIn("not known to be unaffected", text)

    def test_complete_run_carries_no_partial_notice(self):
        text = hr.render(self._devices(), self._summary())
        self.assertNotIn("This run was partial", text)

    def test_missing_summary_does_not_crash(self):
        text = hr.render([_device()], None)
        self.assertIn("Firewalls assessed", text)


class CredentialHygieneTests(unittest.TestCase):
    def test_no_credential_value_can_appear_in_the_report(self):
        # The writer is given devices only; there is no path for a credential to reach it.
        text = hr.render([_device(advisories=[fx.advisory()])])
        for forbidden in ("client_secret", "CISCO_CLIENT_SECRET", "Bearer "):
            self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
