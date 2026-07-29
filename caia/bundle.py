"""Pure per-advisory aggregation for a bundle-scoped report.

Side-effect free and does no I/O, mirroring `matching`, so the whole layout is provable by
unit test with no credentials and no network. This module owns one safety property, and it
is worth stating plainly before the code:

**A device whose assessment reached no conclusion has no advisory list at all.** Cisco was
never able to answer for it, so its status against any *specific* advisory is genuinely
unknown. It cannot be asserted as impacted, and it cannot be excluded as clean. Everything
here follows from that (Constitution IV).

Two mechanisms enforce it rather than leaving it to reviewer vigilance:

* **The accounting invariant.** For every row, `impacted + unaffected + undetermined ==
  population`. A device silently dropped from a row breaks arithmetic that a test asserts,
  instead of quietly rendering as clean. This is also why the *device* is the unit of count:
  a release-based denominator cannot close, because an undetermined device frequently has no
  release Cisco recognises and so cannot be placed in one.
* **Fail-open family scoping.** An advisory's covered families are unioned from two sources
  and widen to *every* family when neither yields anything, so the worst outcome of a failed
  derivation is a noisier report — never a suppressed device. `_widen_for_impacted` then
  guarantees the direction of the guarantee absolutely: scoping may only narrow which rows
  an *undetermined* device appears in, and can never exclude a device Cisco positively
  listed nor manufacture an unaffected one.
"""

from __future__ import annotations

from caia import matching as m

# Product-family markers as they appear in Cisco's own `productNames` strings. Ordered for
# readability only; every match contributes, because one advisory covers several families.
# Non-firewall products Cisco also lists (Cyber Vision, UTD SNORT IPS Engine, and so on)
# match nothing here and are correctly ignored — the inventory has no such families.
_FAMILY_MARKERS = (
    ("(fmc)", "fmc"),
    ("management center", "fmc"),
    ("(ftd)", "ftd"),
    ("threat defense", "ftd"),
    ("(asa)", "asa"),
    ("adaptive security appliance", "asa"),
    ("(fxos)", "fxos"),
    ("firepower extensible", "fxos"),
    ("firepower exextensible", "fxos"),
    ("nx-os", "nxos"),
    ("ios xe", "iosxe"),
)


def _family_of(device):
    return str(device.get("family") or "").strip().lower()


def advisory_ids_of(device):
    """The advisory identifiers Cisco returned for this device. Empty unless Impacted."""
    return {str(a.get("advisoryId") or "") for a in (device.get("advisories") or [])
            if a.get("advisoryId")}


# --------------------------------------------------------------------------- #
# Covered families (FR-027a)
# --------------------------------------------------------------------------- #
def families_named(advisory):
    """Firewall families Cisco names in an advisory's own published product list.

    Interpretation of display strings, so it is never the only source — see
    `covered_families`.
    """
    found = []
    for name in (advisory or {}).get("productNames") or []:
        lowered = str(name).lower()
        for marker, family in _FAMILY_MARKERS:
            if marker in lowered and family not in found:
                found.append(family)
    return set(found)


def index_advisories(devices):
    """Index a completed assessment by advisory identifier.

    Returns `{advisory_id: {"record": advisory, "families": set()}}` where `families` are
    the families whose family-scoped question returned that advisory. That set is Cisco's
    own answer, not an inference, which is what makes it the primary source.
    """
    index = {}
    for device in devices:
        if device.get("verdict") != m.IMPACTED:
            continue
        family = _family_of(device)
        for advisory in device.get("advisories") or []:
            advisory_id = str(advisory.get("advisoryId") or "")
            if not advisory_id:
                continue
            entry = index.setdefault(advisory_id, {"record": advisory, "families": set()})
            if family:
                entry["families"].add(family)
    return index


def queryable_families(devices):
    """Families present in the inventory that this check can query at all."""
    return {f for f in (_family_of(d) for d in devices)
            if f and m.family_supported(f)}


def covered_families(advisory_id, index, records, devices):
    """The families an advisory covers: the union of Cisco's answers and its product list.

    Fails **open**: when neither source yields a family, every queryable family is covered,
    so an undetermined device is included rather than omitted (FR-027a).
    """
    entry = index.get(advisory_id) or {}
    families = set(entry.get("families") or ())
    record = entry.get("record") or (records or {}).get(advisory_id)
    families |= families_named(record)
    return families or queryable_families(devices)


# --------------------------------------------------------------------------- #
# Rows
# --------------------------------------------------------------------------- #
class Row:
    """One advisory in the bundle, as the report presents it.

    `population` is the devices of the families this advisory covers; every one of them
    lands in exactly one of `impacted`, `unaffected`, `undetermined`.
    """

    __slots__ = ("advisory_id", "record", "families", "population",
                 "impacted", "unaffected", "undetermined")

    def __init__(self, advisory_id, record, families, population,
                 impacted, unaffected, undetermined):
        self.advisory_id = advisory_id
        self.record = record or {}
        self.families = tuple(sorted(families))
        self.population = population
        self.impacted = impacted
        self.unaffected = unaffected
        self.undetermined = undetermined

    # -- advisory facts, all from Cisco's API, never from the bundle page -- #
    @property
    def title(self):
        return str(self.record.get("advisoryTitle") or "")

    @property
    def published(self):
        return str(self.record.get("firstPublished") or "")

    @property
    def severity(self):
        return str(self.record.get("sir") or "")

    @property
    def cvss(self):
        return str(self.record.get("cvssBaseScore") or "")

    @property
    def cves(self):
        return [str(c) for c in (self.record.get("cves") or []) if c]

    @property
    def url(self):
        return str(self.record.get("publicationUrl") or "")

    @property
    def csaf_url(self):
        """Where Cisco publishes this advisory's machine-readable document.

        Read from the record, never constructed from the identifier. That is what keeps the scope
        statements a *followed reference* rather than a second source the tool went looking for —
        the basis on which the constitution admits them at all (spec 009 FR-019).
        """
        return str(self.record.get("csafUrl") or "")

    def accounts(self):
        """True when the row's three groupings account for its population exactly once."""
        return (len(self.impacted) + len(self.unaffected) + len(self.undetermined)
                == len(self.population))

    def release_rollup(self):
        """Impacted devices grouped by affected release (FR-022a).

        Presentation derived from `impacted`, never a denominator. Returns
        `[(release, [device, ...], fix), ...]` ordered by release, where `fix` is the fixing
        release Cisco gave *for that group*.
        """
        groups = {}
        for device in self.impacted:
            release = m.normalize_release(device.get("version")) or "(not recorded)"
            groups.setdefault(release, []).append(device)
        return [(release, devices, self.fix_for(devices[0]))
                for release, devices in sorted(groups.items())]

    def fix_for(self, device):
        """The release Cisco lists as first fixing this advisory *for this device*.

        Per device rather than per row, because Cisco answers per release: two devices in one
        row can sit on different releases and be given different upgrade targets. Taking one
        fix for the whole row would show one of them the wrong release to move to, which is
        the field an engineer actually acts on (FR-023).

        Never inferred — an advisory with no published fix yields "".
        """
        for advisory in device.get("advisories") or []:
            if str(advisory.get("advisoryId") or "") != self.advisory_id:
                continue
            for platform in advisory.get("platforms") or []:
                for fix in platform.get("firstFixes") or []:
                    name = (fix or {}).get("name")
                    if name:
                        return str(name)
        return ""

    def fixes(self):
        """The distinct fixing releases across this row's impacted devices, ordered."""
        return sorted({self.fix_for(d) for d in self.impacted if self.fix_for(d)})

    def first_fix(self):
        """One fixing release for the row, when every impacted device shares it.

        Returns "" when the row has none, or when its devices disagree — in which case the
        per-release rollup is the only honest presentation.
        """
        found = self.fixes()
        return found[0] if len(found) == 1 else ""

    def __repr__(self):  # pragma: no cover - debugging aid
        return (f"Row({self.advisory_id!r}, pop={len(self.population)}, "
                f"imp={len(self.impacted)}, und={len(self.undetermined)})")


def _widen_for_impacted(advisory_id, families, devices):
    """Guarantee FR-027b's direction: never exclude a device Cisco listed as impacted.

    Family derivation cannot reach this state today, because the families that answered are
    always in the union. It is enforced anyway so that a future change to derivation cannot
    turn a positively-listed device into an omission — the one outcome that would breach
    Principle IV rather than merely add noise.
    """
    widened = set(families)
    for device in devices:
        if device.get("verdict") == m.IMPACTED and advisory_id in advisory_ids_of(device):
            family = _family_of(device)
            if family:
                widened.add(family)
    return widened


def build_row(advisory_id, devices, index=None, records=None):
    """Build one advisory row from a completed assessment. Pure."""
    index = index if index is not None else index_advisories(devices)
    families = covered_families(advisory_id, index, records, devices)
    families = _widen_for_impacted(advisory_id, families, devices)

    population, impacted, unaffected, undetermined = [], [], [], []
    for device in devices:
        if _family_of(device) not in families:
            continue
        population.append(device)
        if device.get("verdict") == m.NEEDS_REVIEW:
            # No advisory list exists for this device, so its status here is unknown. It is
            # never silently absent and never counted as clean.
            undetermined.append(device)
        elif advisory_id in advisory_ids_of(device):
            impacted.append(device)
        else:
            # Cisco answered for this device and did not return this advisory: a positive
            # confirmation, which is the only route to "unaffected" (Principle IV).
            unaffected.append(device)

    record = (index.get(advisory_id) or {}).get("record") or (records or {}).get(advisory_id)
    return Row(advisory_id, record, families, population,
               impacted, unaffected, undetermined)


# --------------------------------------------------------------------------- #
# Ordering (FR-029)
# --------------------------------------------------------------------------- #
# Reuses the whole-fleet report's severity ranking so both layouts agree on what severity
# means; unknown sorts last.
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}


def row_sort_key(row):
    """Severity, then descending impacted count, then identifier.

    The identifier makes the order *total*, which is what makes it reproducible: without it
    two rows of equal severity and equal reach could order arbitrarily between runs.
    """
    severity = SEVERITY_ORDER.get(row.severity.strip().lower(), 9)
    return (severity, -len(row.impacted), row.advisory_id)


# --------------------------------------------------------------------------- #
# The whole thing
# --------------------------------------------------------------------------- #
def missing_records(bundle_advisory_ids, devices):
    """Bundle advisories that appear in no device's result, so have no facts available.

    These are exactly the advisories a caller must look up individually before rendering —
    the only additional requests a bundle-scoped run makes (FR-008, FR-017).
    """
    index = index_advisories(devices)
    return [a for a in bundle_advisory_ids if a not in index]


def scope_targets(bundle_advisory_ids, devices, records=None):
    """`{advisory_id: csaf_url}` for every advisory in the bundle. Pure (spec 009 FR-019).

    Lets the terminal layer retrieve the scope statements before rendering, so the report module
    never performs network I/O.

    Every bundle advisory gets an entry, including one whose record is missing — it maps to `""`,
    which the retrieval resolves to an explicit "Cisco published no content" rather than dropping the
    advisory. An advisory silently absent from this mapping would render as a blank cell, and a blank
    cell reads as "no products affected" (FR-026).
    """
    index = index_advisories(devices)
    targets = {}
    for advisory_id in bundle_advisory_ids:
        record = ((index.get(advisory_id) or {}).get("record")
                  or (records or {}).get(advisory_id) or {})
        targets[advisory_id] = str(record.get("csafUrl") or "")
    return targets


def suppressed_count(bundle_advisory_ids, devices):
    """Distinct advisories affecting the inventory that this bundle does not list (FR-016).

    A count, not an itemisation: it exists so the report cannot be mistaken for a whole-fleet
    assessment, not to smuggle the whole-fleet result back in.
    """
    in_bundle = set(bundle_advisory_ids)
    found = set()
    for device in devices:
        found |= advisory_ids_of(device)
    return len(found - in_bundle)


def run_totals(bundle_advisory_ids, devices, questions_asked=None, partial_cause=None):
    """Whole-run figures, stated once and independent of any row's population (FR-026a)."""
    return {
        "devices_assessed": len(devices),
        "devices_undetermined": sum(1 for d in devices
                                    if d.get("verdict") == m.NEEDS_REVIEW),
        "devices_impacted_any": sum(1 for d in devices
                                    if d.get("verdict") == m.IMPACTED),
        "questions_asked": questions_asked,
        "suppressed_advisories": suppressed_count(bundle_advisory_ids, devices),
        "partial_cause": partial_cause,
    }


def build_rows(bundle_advisory_ids, devices, records=None):
    """One row per bundle advisory, ordered deterministically.

    Every advisory the bundle lists gets a row, including advisories that impact nothing
    (FR-017, FR-019). No advisory outside the bundle is ever added, however it affects the
    inventory (FR-018).
    """
    index = index_advisories(devices)
    rows = [build_row(a, devices, index=index, records=records)
            for a in bundle_advisory_ids]
    return sorted(rows, key=row_sort_key)
