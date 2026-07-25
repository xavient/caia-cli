"""Tests for the pure matching / verdict logic (spec 006).

The decisive assertion in this file is that no path other than outcome-table row 8 can
produce NOT_IMPACTED. Everything else is detail.
"""

from __future__ import annotations

import unittest

from cisco_advisory_impact_agent import matching as m
from tests.fixtures import psirt_responses as fx


def _catalogues():
    cat = m.Catalogues()
    for ost in ("asa", "ftd"):
        cat.add_platforms(ost, fx.PLATFORMS[ost])
    for ost in ("asa", "ftd", "fmc"):
        cat.add_releases(ost, fx.OS_DATA[ost])
    return cat


def _device(name="fw", model="ISA-3000", family="FTD", version="7.4.2.3"):
    return {"name": name, "model": model, "family": family, "version": version}


class NormalizeReleaseTests(unittest.TestCase):
    def test_transforms_from_research_decision_6(self):
        cases = {
            "9.16(4)67": "9.16.4.67",
            "9.12(4)67": "9.12.4.67",
            "9.20(3)7": "9.20.3.7",
            "9.20(4)": "9.20.4",
            "9.20(4)7/ASDM 7.22.1": "9.20.4.7",
            "7.4.2.1-30": "7.4.2.1",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(m.normalize_release(raw), expected)

    def test_already_canonical_is_unchanged(self):
        for value in ("9.19.1.24", "7.4.2.3", "7.0.1", "9.20.4"):
            self.assertEqual(m.normalize_release(value), value)

    def test_is_idempotent(self):
        for raw in ("9.16(4)67", "9.20(4)7/ASDM 7.22.1", "7.4.2.1-30"):
            once = m.normalize_release(raw)
            self.assertEqual(m.normalize_release(once), once)

    def test_blank_and_none(self):
        for raw in ("", "   ", None):
            self.assertEqual(m.normalize_release(raw), "")

    def test_surrounding_whitespace_is_trimmed(self):
        self.assertEqual(m.normalize_release("  9.16(4)67  "), "9.16.4.67")


class PlatformAliasTests(unittest.TestCase):
    def test_every_real_inventory_model_maps(self):
        # The 22 distinct models in the team's real inventory (research Decision 7).
        cases = [
            ("ISA-3000", "FTD", "ISA3000"),
            ("ASA 5506", "ASA", "ASA5500X"),
            ("ASA 5515", "ASA", "ASA5500X"),
            ("ASA 5525", "ASA", "ASA5500X"),
            ("ASA 5555", "ASA", "ASA5500X"),
            ("Firepower 1010", "ASA", "FPR1000"),
            ("Firepower 1150", "ASA", "FPR1000"),
            ("Cisco Firepower 1010 Threat Defense", "FTD", "FPR1000"),
            ("Cisco Firepower 1120 Threat Defense", "FTD", "FPR1000"),
            ("Firepower 2110", "ASA", "FPR2100"),
            ("Firepower 2130", "ASA", "FPR2100"),
            ("Cisco Firepower 2110 Threat Defense", "FTD", "FPR2100"),
            ("Cisco Firepower 2120 Threat Defense", "FTD", "FPR2100"),
            ("Firepower 3120", "ASA", "FWL3100"),
            ("Cisco Firepower 3130 Threat Defense", "FTD", "FWL3100"),
            ("Cisco Secure Firewall 3120 Threat Defense", "FTD", "FWL3100"),
            ("Cisco Secure Firewall 3140 Threat Defense", "FTD", "FWL3100"),
            ("Firepower 4110", "ASA", "FPR4100"),
            ("Cisco Firepower 4112 Threat Defense", "FTD", "FPR4100"),
            ("Cisco Firepower Threat Defense for VMware", "FTD", "FPRNGFW"),
        ]
        for model, family, expected in cases:
            with self.subTest(model=model, family=family):
                self.assertEqual(m.platform_alias_for(model, family), expected)

    def test_asa_ftd_asymmetry_for_5500x_hardware(self):
        # Cisco's own catalogues name the same hardware differently per family.
        self.assertEqual(m.platform_alias_for("ASA 5515", "ASA"), "ASA5500X")
        self.assertEqual(m.platform_alias_for("ASA 5515", "FTD"), "ASA5500")

    def test_unmappable_model_returns_none(self):
        for model in ("Unknown Appliance 9", "Catalyst 9300 Switch Stack", "", None):
            self.assertIsNone(m.platform_alias_for(model, "ASA"))

    def test_newer_series_without_an_alias_is_unmapped(self):
        # Secure Firewall 200/1200/4200/6100 exist in the release catalogue but Cisco
        # publishes no alias for them yet (research Decision 9).
        for model in ("Cisco Secure Firewall 4225 Threat Defense",
                      "Cisco Secure Firewall 1210 Threat Defense"):
            self.assertIsNone(m.platform_alias_for(model, "FTD"))

    def test_family_platform_support(self):
        for family in ("asa", "ftd", "fxos", "nxos", "ASA", "FTD"):
            self.assertTrue(m.family_takes_platform(family))
        for family in ("fmc", "FMC", "ios", "iosxe", "aci", "", None):
            self.assertFalse(m.family_takes_platform(family))

    def test_family_supported(self):
        self.assertTrue(m.family_supported("FMC"))
        self.assertFalse(m.family_supported("SWITCH"))
        self.assertFalse(m.family_supported(""))


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.cat = _catalogues()

    def test_platform_index(self):
        self.assertEqual(self.cat.platforms["asa"]["ASA5500X"],
                         "Cisco ASA 5500-X Series Firewalls")
        self.assertTrue(self.cat.known_alias("asa", "ASA5500X"))
        self.assertFalse(self.cat.known_alias("asa", "ASA5500"))   # FTD-only alias
        self.assertTrue(self.cat.known_alias("ftd", "ASA5500"))

    def test_release_index_groups_platforms(self):
        plats = self.cat.release_platforms("asa", "9.16.4.67")
        self.assertIn("Cisco ASA 5500-X Series Firewalls", plats)
        self.assertIn("Cisco Firepower 1000 Series", plats)

    def test_fmc_rows_without_platform_name_do_not_crash(self):
        # FMC catalogue rows carry no platform_name key at all (research Decision 8).
        self.assertTrue(self.cat.release_known("fmc", "7.4.2.3"))
        self.assertEqual(self.cat.release_platforms("fmc", "7.4.2.3"), set())

    def test_purged_release_is_not_known(self):
        # ASA 9.14 is end-of-support; Cisco holds no rows for it.
        self.assertFalse(self.cat.release_known("asa", "9.14.4.24"))

    def test_platform_confirmed_true_when_listed(self):
        self.assertTrue(self.cat.platform_confirmed("asa", "9.16.4.67", "ASA5500X"))

    def test_platform_confirmed_false_when_not_listed(self):
        # ASA 9.18 dropped the 5500-X series.
        self.assertFalse(self.cat.platform_confirmed("asa", "9.18.4.22", "ASA5500X"))

    def test_platform_confirmed_reconciles_the_fprngfw_name_mismatch(self):
        # /platforms says "Cisco Firepower NGFW Virtual"; OS_data says "Cisco Secure
        # Firewall Threat Defense Virtual". Same platform (research Decision 5).
        self.assertTrue(self.cat.platform_confirmed("ftd", "7.4.2.3", "FPRNGFW"))

    def test_platform_confirmed_fails_closed_for_unknown_alias(self):
        self.assertFalse(self.cat.platform_confirmed("asa", "9.16.4.67", "NOSUCHALIAS"))


class OutcomeTableTests(unittest.TestCase):
    """One case per row of data-model.md § Check outcome -> Verdict state map."""

    def setUp(self):
        self.cat = _catalogues()

    def test_row1_missing_release(self):
        verdict, reason = m.classify(_device(version=""), self.cat)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.FIELD_MISSING)
        self.assertEqual(reason.detail["field"], "software release")

    def test_row1_missing_model(self):
        verdict, reason = m.classify(_device(model=""), self.cat)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.FIELD_MISSING)
        self.assertEqual(reason.detail["field"], "model")

    def test_row2_unsupported_family(self):
        verdict, reason = m.classify(_device(family="SWITCH", model="Catalyst 9300"),
                                     self.cat)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.FAMILY_UNSUPPORTED)
        self.assertEqual(reason.detail["family"], "SWITCH")

    def test_row3_unmapped_model(self):
        verdict, reason = m.classify(_device(model="Unknown Appliance 9", family="ASA",
                                             version="9.16.4.67"), self.cat)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.MODEL_UNMAPPED)
        self.assertEqual(reason.detail["model"], "Unknown Appliance 9")

    def test_row3_alias_cisco_does_not_list(self):
        # ASA5500 is an FTD-only alias; asking ASA about it must be treated as unmapped.
        cat = m.Catalogues()
        cat.add_platforms("asa", [])          # Cisco lists no aliases for asa
        cat.add_releases("asa", fx.OS_DATA["asa"])
        verdict, reason = m.classify(_device(model="ASA 5515", family="ASA",
                                             version="9.16.4.67"), cat)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.MODEL_UNMAPPED)

    def test_row4_impacted(self):
        verdict, reason = m.classify(_device(), self.cat, m.HAS_ADVISORIES,
                                     advisories=[fx.advisory()])
        self.assertEqual(verdict, m.IMPACTED)
        self.assertIsNone(reason)

    def test_row5_invalid_version(self):
        verdict, reason = m.classify(_device(family="ASA", model="ASA 5525",
                                             version="9.14(4)24"),
                                     self.cat, m.INVALID_VERSION)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.RELEASE_UNKNOWN)
        self.assertEqual(reason.detail["release"], "9.14.4.24")

    def test_release_unknown_carries_both_raw_and_normalised(self):
        # The difference between the two is usually what tells a reader what to fix.
        _verdict, reason = m.classify(_device(family="ASA", model="ASA 5525",
                                              version="9.14(4)24"),
                                      self.cat, m.INVALID_VERSION)
        self.assertEqual(reason.detail["raw_release"], "9.14(4)24")
        self.assertEqual(reason.detail["release"], "9.14.4.24")

    def test_row6_no_data_but_release_absent_from_catalogue(self):
        verdict, reason = m.classify(_device(family="ASA", model="ASA 5525",
                                             version="9.14(4)24"),
                                     self.cat, m.NO_DATA)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.RELEASE_UNKNOWN)

    def test_row7_release_not_listed_for_platform(self):
        verdict, reason = m.classify(_device(family="ASA", model="ASA 5515",
                                             version="9.18(4)22"),
                                     self.cat, m.NO_DATA)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.RELEASE_NOT_ON_PLATFORM)
        self.assertEqual(reason.detail["release"], "9.18.4.22")
        self.assertTrue(reason.detail["platforms"], "must name the platforms Cisco lists")
        self.assertNotIn("Cisco ASA 5500-X Series Firewalls", reason.detail["platforms"])

    def test_row8_not_impacted_is_the_only_clean_path(self):
        verdict, reason = m.classify(_device(version="7.9.9"), self.cat, m.NO_DATA)
        self.assertEqual(verdict, m.NOT_IMPACTED)
        self.assertIsNone(reason)

    def test_row8_for_a_platformless_family(self):
        # FMC takes no alias, so a known release with no advisories is clean.
        verdict, reason = m.classify(_device(model="Secure FMC 1600", family="FMC",
                                             version="7.4.2.4"),
                                     self.cat, m.NO_DATA)
        self.assertEqual(verdict, m.NOT_IMPACTED)
        self.assertIsNone(reason)

    def test_row9_incomplete_check(self):
        verdict, reason = m.classify(_device(), self.cat, m.INCOMPLETE)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.CHECK_INCOMPLETE)

    def test_row10_unrecognised_outcome(self):
        verdict, reason = m.classify(_device(), self.cat, "something-cisco-changed")
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.CHECK_INCOMPLETE)

    def test_no_outcome_yet_is_incomplete_not_clean(self):
        # A device never reached during a partial run must not read as safe.
        verdict, reason = m.classify(_device(), self.cat, outcome=None)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.CHECK_INCOMPLETE)

    def test_has_advisories_outcome_with_empty_list_is_not_impacted_claim(self):
        # Defensive: HAS_ADVISORIES with nothing attached must not assert Impacted.
        verdict, _ = m.classify(_device(), self.cat, m.HAS_ADVISORIES, advisories=[])
        self.assertNotEqual(verdict, m.IMPACTED)


class SafetyPropertyTests(unittest.TestCase):
    """Constitution IV: NOT_IMPACTED requires positive confirmation of release AND platform."""

    def setUp(self):
        self.cat = _catalogues()

    def test_unreconcilable_platform_name_never_yields_not_impacted(self):
        # A release Cisco knows, on a platform whose display name cannot be reconciled to
        # any name in the release catalogue: must be NEEDS_REVIEW, never NOT_IMPACTED.
        cat = m.Catalogues()
        cat.add_platforms("ftd", [{"platformAlias": "ISA3000", "name": "Totally Renamed"}])
        cat.add_releases("ftd", [{"nos_version": "7.4.2.3", "nos_type": "FTD",
                                  "platform_name": "Cisco 3000 Series Industrial "
                                                   "Security Appliances (ISA)"}])
        verdict, reason = m.classify(_device(version="7.4.2.3"), cat, m.NO_DATA)
        self.assertEqual(verdict, m.NEEDS_REVIEW)
        self.assertEqual(reason.kind, m.RELEASE_NOT_ON_PLATFORM)

    def test_no_outcome_or_failure_ever_yields_not_impacted(self):
        for outcome in (None, m.INCOMPLETE, m.INVALID_VERSION, "garbage", ""):
            with self.subTest(outcome=outcome):
                verdict, _ = m.classify(_device(), self.cat, outcome)
                self.assertNotEqual(verdict, m.NOT_IMPACTED)

    def test_every_needs_review_carries_a_reason(self):
        devices = [
            _device(version=""),
            _device(model=""),
            _device(family="SWITCH", model="Catalyst 9300"),
            _device(model="Unknown Appliance 9", family="ASA", version="9.16.4.67"),
            _device(family="ASA", model="ASA 5525", version="9.14(4)24"),
            _device(family="ASA", model="ASA 5515", version="9.18(4)22"),
        ]
        for dev in devices:
            for outcome in (None, m.NO_DATA, m.INVALID_VERSION, m.INCOMPLETE):
                verdict, reason = m.classify(dev, self.cat, outcome)
                if verdict == m.NEEDS_REVIEW:
                    self.assertIsNotNone(reason, f"{dev} / {outcome}")
                    self.assertTrue(reason.kind)


if __name__ == "__main__":
    unittest.main()
