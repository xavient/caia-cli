"""Tests for per-advisory aggregation (spec 008). Pure — no network, no credentials.

The accounting invariant and the FR-027b invariants are the point of this module. They turn
Principle IV from a reviewer's judgement into arithmetic a test can check, so a device
silently dropped from a row fails here rather than rendering as clean.
"""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from caia import bundle as b
from caia import matching as m


def advisory(advisory_id, sir="Critical", cvss="10.0", cves=None, products=None,
             fixes=("7.4.4",), published="2026-03-04T16:00:00"):
    return {
        "advisoryId": advisory_id,
        "advisoryTitle": f"Title for {advisory_id}",
        "sir": sir,
        "cvssBaseScore": cvss,
        "cves": list(cves or ["CVE-2026-20079"]),
        "firstPublished": published,
        "publicationUrl": f"https://sec.cloudapps.cisco.com/{advisory_id}",
        "productNames": list(products or []),
        "platforms": [{"name": "Appliances",
                       "firstFixes": [{"name": f} for f in fixes]}],
    }


def device(name, family, verdict=m.IMPACTED, advisories=(), version="7.4.2.3",
           model="Secure FMC 4600", reason=None):
    return {"name": name, "model": model, "family": family, "version": version,
            "verdict": verdict, "reason": reason, "advisories": list(advisories)}


FMC_ADV = "cisco-sa-onprem-fmc-authbypass-5JPp45V2"
ASA_ADV = "cisco-sa-asa-dos-FCvLD6vR"
BOTH_ADV = "cisco-sa-asaftd-ikev2-dos-eBueGdEG"


def fleet():
    """3 FMC (impacted), 2 ASA (1 impacted by BOTH, 1 clean), 2 ASA undetermined."""
    fmc = [device(f"fmc-{i}", "FMC", advisories=[advisory(FMC_ADV, products=[
        "Cisco Secure Firewall Management Center (FMC) 7.4.2.3"])]) for i in range(3)]
    asa_hit = device("asa-hit", "ASA", advisories=[advisory(BOTH_ADV, products=[
        "Cisco Secure Firewall Adaptive Security Appliance (ASA) Software 9.18.4.24",
        "Cisco Secure Firewall Threat Defense (FTD) Software 7.4.2.3"])],
        version="9.18(4)24", model="ASA 5555")
    asa_clean = device("asa-clean", "ASA", verdict=m.NOT_IMPACTED,
                       version="9.16(4)67", model="ASA 5506")
    undet = [device(f"asa-und-{i}", "ASA", verdict=m.NEEDS_REVIEW,
                    reason=m.Reason(m.RELEASE_UNKNOWN, release="9.12.4.67",
                                    raw_release="9.12(4)67"),
                    version="9.12(4)67", model="ASA 5515") for i in range(2)]
    return fmc + [asa_hit, asa_clean] + undet


class FamilyDerivation(unittest.TestCase):
    def test_families_from_cisco_answers_alone(self):
        devices = fleet()
        index = b.index_advisories(devices)
        self.assertEqual(index[FMC_ADV]["families"], {"fmc"})
        self.assertEqual(index[BOTH_ADV]["families"], {"asa"})

    def test_families_named_in_product_list(self):
        record = advisory("x", products=[
            "Cisco Secure Firewall Management Center (FMC) 7.4.2.3",
            "Cisco Secure Firewall Threat Defense (FTD) Software 7.4.0"])
        self.assertEqual(b.families_named(record), {"fmc", "ftd"})

    def test_non_firewall_products_are_ignored(self):
        """Cisco lists products the inventory has no family for; they must not appear."""
        record = advisory("x", products=["Cisco Cyber Vision ",
                                         "Cisco UTD SNORT IPS Engine Software ",
                                         "Cisco Secure Firewall Threat Defense (FTD) 7.4.0"])
        self.assertEqual(b.families_named(record), {"ftd"})

    def test_union_of_both_sources(self):
        """A family with no impacted device in *this* inventory still widens the population."""
        devices = fleet()
        index = b.index_advisories(devices)
        families = b.covered_families(BOTH_ADV, index, None, devices)
        self.assertIn("asa", families)   # from Cisco's answer
        self.assertIn("ftd", families)   # from productNames only

    def test_fails_open_when_neither_source_yields_a_family(self):
        """An unknown advisory covers every queryable family, so nothing is omitted."""
        devices = fleet()
        families = b.covered_families("cisco-sa-unknown", b.index_advisories(devices),
                                      None, devices)
        self.assertEqual(families, b.queryable_families(devices))
        self.assertTrue(families)

    def test_record_supplied_separately_narrows_a_zero_impact_advisory(self):
        devices = fleet()
        records = {ASA_ADV: advisory(ASA_ADV, products=[
            "Cisco Secure Firewall Adaptive Security Appliance (ASA) Software 9.20.4.14"])}
        families = b.covered_families(ASA_ADV, b.index_advisories(devices), records, devices)
        self.assertEqual(families, {"asa"})


class Fr027bInvariants(unittest.TestCase):
    """Family scoping may only narrow which rows an *undetermined* device appears in."""

    def test_never_excludes_a_device_cisco_listed_as_impacted(self):
        devices = fleet()
        # Force a derivation that would wrongly exclude the impacted ASA device.
        row = b.build_row(BOTH_ADV, devices)
        self.assertIn("asa", row.families)
        names = {d["name"] for d in row.impacted}
        self.assertIn("asa-hit", names)

    def test_widening_restores_an_impacted_device_a_bad_derivation_would_drop(self):
        devices = fleet()
        widened = b._widen_for_impacted(BOTH_ADV, {"fmc"}, devices)
        self.assertIn("asa", widened)

    def test_never_manufactures_an_unaffected_device(self):
        """Unaffected comes from the device's own assessment, never from the family set."""
        devices = fleet()
        for row in b.build_rows([FMC_ADV, ASA_ADV, BOTH_ADV], devices):
            for d in row.unaffected:
                self.assertNotEqual(d["verdict"], m.NEEDS_REVIEW)
                self.assertNotIn(row.advisory_id, b.advisory_ids_of(d))

    def test_undetermined_devices_are_never_in_impacted_or_unaffected(self):
        devices = fleet()
        for row in b.build_rows([FMC_ADV, ASA_ADV, BOTH_ADV], devices):
            for d in row.undetermined:
                self.assertNotIn(d, row.impacted)
                self.assertNotIn(d, row.unaffected)


class RowAccounting(unittest.TestCase):
    def test_invariant_holds_for_every_row(self):
        devices = fleet()
        rows = b.build_rows([FMC_ADV, ASA_ADV, BOTH_ADV, "cisco-sa-unknown"], devices)
        for row in rows:
            self.assertTrue(row.accounts(),
                            f"{row.advisory_id}: {len(row.impacted)}+"
                            f"{len(row.unaffected)}+{len(row.undetermined)} != "
                            f"{len(row.population)}")

    def test_population_is_scoped_to_covered_families(self):
        devices = fleet()
        row = b.build_row(FMC_ADV, devices)
        self.assertEqual(row.families, ("fmc",))
        self.assertEqual(len(row.population), 3)
        self.assertEqual(len(row.undetermined), 0,
                         "ASA devices must not appear on an FMC-only row")

    def test_undetermined_devices_reach_rows_that_cover_their_family(self):
        devices = fleet()
        row = b.build_row(BOTH_ADV, devices)
        self.assertEqual(len(row.undetermined), 2)

    def test_zero_impact_row_still_has_a_population(self):
        devices = fleet()
        records = {ASA_ADV: advisory(ASA_ADV, products=[
            "Cisco Secure Firewall Adaptive Security Appliance (ASA) Software 9.20.4.14"])}
        row = b.build_row(ASA_ADV, devices, records=records)
        self.assertEqual(len(row.impacted), 0)
        self.assertEqual(len(row.population), 4)   # 2 ASA + 2 undetermined ASA
        self.assertEqual(len(row.undetermined), 2)
        self.assertTrue(row.accounts())

    def test_a_device_impacted_by_another_advisory_is_unaffected_here(self):
        devices = fleet()
        row = b.build_row(ASA_ADV, devices,
                          records={ASA_ADV: advisory(ASA_ADV, products=[
                              "Cisco Secure Firewall Adaptive Security Appliance (ASA) x"])})
        self.assertIn("asa-hit", {d["name"] for d in row.unaffected})


class ReleaseRollup(unittest.TestCase):
    def test_groups_impacted_devices_by_release(self):
        devices = [device("a", "FMC", advisories=[advisory(FMC_ADV)], version="7.4.2.3"),
                   device("b", "FMC", advisories=[advisory(FMC_ADV)], version="7.4.2.3"),
                   device("c", "FMC", advisories=[advisory(FMC_ADV)], version="7.4.2.4")]
        row = b.build_row(FMC_ADV, devices)
        rollup = row.release_rollup()
        self.assertEqual([r for r, _, _ in rollup], ["7.4.2.3", "7.4.2.4"])
        self.assertEqual([len(v) for _, v, _ in rollup], [2, 1])
        self.assertEqual(len(row.impacted), 3)

    def test_first_fix_absent_is_empty_never_inferred(self):
        devices = [device("a", "FMC", advisories=[advisory(FMC_ADV, fixes=())])]
        self.assertEqual(b.build_row(FMC_ADV, devices).first_fix(), "")

    def test_fix_is_per_device_not_per_row(self):
        """Cisco answers per release, so two devices in one row can differ (FR-023)."""
        devices = [
            device("old", "FMC", advisories=[advisory(FMC_ADV, fixes=("7.4.4",))],
                   version="7.4.2.3"),
            device("new", "FMC", advisories=[advisory(FMC_ADV, fixes=("7.6.2",))],
                   version="7.6.0"),
        ]
        row = b.build_row(FMC_ADV, devices)
        self.assertEqual(row.fix_for(devices[0]), "7.4.4")
        self.assertEqual(row.fix_for(devices[1]), "7.6.2")
        self.assertEqual(row.fixes(), ["7.4.4", "7.6.2"])
        # No single fix may be claimed for the row when its devices disagree.
        self.assertEqual(row.first_fix(), "")
        rollup = row.release_rollup()
        self.assertEqual([(r, f) for r, _, f in rollup],
                         [("7.4.2.3", "7.4.4"), ("7.6.0", "7.6.2")])

    def test_shared_fix_is_reported_once(self):
        devices = [device(n, "FMC", advisories=[advisory(FMC_ADV, fixes=("7.4.4",))],
                          version=v)
                   for n, v in (("a", "7.4.2.3"), ("b", "7.4.2.4"))]
        row = b.build_row(FMC_ADV, devices)
        self.assertEqual(row.first_fix(), "7.4.4")
        self.assertEqual(row.fixes(), ["7.4.4"])


class Ordering(unittest.TestCase):
    def test_severity_then_reach_then_identifier(self):
        devices = [
            device("a", "FMC", advisories=[advisory("cisco-sa-med", sir="Medium")]),
            device("b", "FMC", advisories=[advisory("cisco-sa-crit-1", sir="Critical")]),
            device("c", "FMC", advisories=[advisory("cisco-sa-crit-2", sir="Critical")]),
            device("d", "FMC", advisories=[advisory("cisco-sa-crit-2", sir="Critical")]),
        ]
        rows = b.build_rows(["cisco-sa-med", "cisco-sa-crit-1", "cisco-sa-crit-2"], devices)
        self.assertEqual([r.advisory_id for r in rows],
                         ["cisco-sa-crit-2", "cisco-sa-crit-1", "cisco-sa-med"])

    def test_order_is_stable_across_shuffled_input(self):
        devices = fleet()
        ids = [FMC_ADV, ASA_ADV, BOTH_ADV, "cisco-sa-unknown"]
        first = [r.advisory_id for r in b.build_rows(ids, devices)]
        second = [r.advisory_id for r in b.build_rows(list(reversed(ids)), devices)]
        self.assertEqual(first, second)

    def test_unknown_severity_sorts_last(self):
        devices = [device("a", "FMC", advisories=[advisory("cisco-sa-x", sir="")])]
        rows = b.build_rows(["cisco-sa-x", "cisco-sa-y"], devices)
        self.assertEqual(rows[0].advisory_id, "cisco-sa-x")


class BundleScope(unittest.TestCase):
    def test_one_row_per_bundle_advisory_including_zero_impact(self):
        devices = fleet()
        rows = b.build_rows([FMC_ADV, ASA_ADV, BOTH_ADV], devices)
        self.assertEqual(len(rows), 3)
        self.assertEqual({r.advisory_id for r in rows}, {FMC_ADV, ASA_ADV, BOTH_ADV})

    def test_advisories_outside_the_bundle_are_never_added(self):
        devices = fleet()
        rows = b.build_rows([FMC_ADV], devices)
        self.assertEqual([r.advisory_id for r in rows], [FMC_ADV])

    def test_suppressed_count_reports_out_of_bundle_findings(self):
        devices = fleet()
        self.assertEqual(b.suppressed_count([FMC_ADV], devices), 1)   # BOTH_ADV
        self.assertEqual(b.suppressed_count([FMC_ADV, BOTH_ADV], devices), 0)

    def test_missing_records_lists_only_advisories_no_device_answered_for(self):
        devices = fleet()
        self.assertEqual(b.missing_records([FMC_ADV, ASA_ADV, BOTH_ADV], devices),
                         [ASA_ADV])

    def test_run_totals(self):
        totals = b.run_totals([FMC_ADV], fleet(), questions_asked=7)
        self.assertEqual(totals["devices_assessed"], 7)
        self.assertEqual(totals["devices_undetermined"], 2)
        self.assertEqual(totals["questions_asked"], 7)
        self.assertEqual(totals["suppressed_advisories"], 1)


class HeadlessProperty(unittest.TestCase):
    def test_prints_nothing_and_does_not_exit(self):
        out, err = io.StringIO(), io.StringIO()
        devices = fleet()
        with redirect_stdout(out), redirect_stderr(err):
            b.build_rows([FMC_ADV, ASA_ADV, BOTH_ADV], devices)
            b.run_totals([FMC_ADV], devices)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")

    def test_does_not_mutate_the_callers_devices(self):
        devices = fleet()
        before = [dict(d) for d in devices]
        b.build_rows([FMC_ADV, ASA_ADV, BOTH_ADV, "cisco-sa-unknown"], devices)
        self.assertEqual([dict(d) for d in devices], before)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
