"""Pure matching and verdict logic for the inventory-driven check (`--api`).

Everything here is side-effect free and does no I/O, so the whole decision table in
specs/006-api-inventory-check/data-model.md is provable by unit test without touching
Cisco's API. That boundary is deliberate: this module owns the feature's safety property.

The safety property (Constitution IV): a device is called `NOT_IMPACTED` only when Cisco
positively confirmed *both* that it recognises the release and that the release runs on
that device's platform. Every other path — an unmapped model, an unreconcilable platform
name, a failed request, an unrecognised response — falls to `NEEDS_REVIEW`. Local
heuristics can only ever reduce the number of `NEEDS_REVIEW` rows; none can produce a
`NOT_IMPACTED`.
"""

from __future__ import annotations

import re

# --------------------------------------------------------------------------- #
# Vocabulary
# --------------------------------------------------------------------------- #
IMPACTED = "Impacted"
NOT_IMPACTED = "Not impacted"
NEEDS_REVIEW = "Needs review"

# Reason kinds attached to every NEEDS_REVIEW verdict (data-model.md § Reason).
RELEASE_UNKNOWN = "release_unknown"
RELEASE_NOT_ON_PLATFORM = "release_not_on_platform"
MODEL_UNMAPPED = "model_unmapped"
FIELD_MISSING = "field_missing"
FAMILY_UNSUPPORTED = "family_unsupported"
CHECK_INCOMPLETE = "check_incomplete"

# Classified API outcomes. Defined here rather than in `psirt` so this module keeps no
# dependency on anything that performs I/O; `psirt` imports these.
HAS_ADVISORIES = "has_advisories"
NO_DATA = "no_data"
INVALID_VERSION = "invalid_version"
INCOMPLETE = "incomplete"

# Families Cisco's checker can answer for at all.
SUPPORTED_FAMILIES = ("asa", "ftd", "fmc", "fxos", "ios", "iosxe", "nxos", "aci")

# Families whose queries accept a platformAlias. The rest must omit it entirely
# (research Decision 8) — FMC catalogue rows carry no platform_name at all.
PLATFORM_FAMILIES = ("asa", "ftd", "fxos", "nxos")


# --------------------------------------------------------------------------- #
# Release normalisation (research Decision 6)
# --------------------------------------------------------------------------- #
def normalize_release(raw):
    """Reconcile an inventory release string with Cisco's canonical dotted form.

    Three ordered steps, then tidy-up:
      1. drop any companion-product annotation after "/"  (9.20(4)7/ASDM 7.22.1 -> 9.20(4)7)
      2. rewrite parenthetical shorthand                  (9.16(4)67           -> 9.16.4.67)
      3. strip a trailing build suffix                    (7.4.2.1-30          -> 7.4.2.1)

    Already-canonical input is returned unchanged, so the function is idempotent.
    """
    text = str(raw or "").strip()
    if not text:
        return ""
    text = text.split("/")[0].strip()
    text = re.sub(r"\((\d+)\)", r".\1.", text)
    text = re.sub(r"-\d+$", "", text)
    return re.sub(r"\.+", ".", text).strip(". ")


# --------------------------------------------------------------------------- #
# Model -> platform alias (research Decision 7)
# --------------------------------------------------------------------------- #
# Ordered; first match wins. Keyed on the hardware series, because the inventory records
# the same platform many ways ("Firepower 3120", "Cisco Secure Firewall 3140 Threat
# Defense"). A model that matches nothing is reported as unmapped rather than guessed.
_ALIAS_RULES = (
    (r"ISA[\s\-_]*3000", "ISA3000"),
    (r"\bASA\s*55\d\d", "ASA5500X"),
    (r"ASAv\b|Adaptive\s+Security\s+Virtual", "ASAV"),
    (r"(?:Firepower|Secure\s+Firewall)\s*1[01]\d\d", "FPR1000"),
    (r"(?:Firepower|Secure\s+Firewall)\s*21\d\d", "FPR2100"),
    (r"(?:Firepower|Secure\s+Firewall)\s*31\d\d", "FWL3100"),
    (r"(?:Firepower|Secure\s+Firewall)\s*41\d\d", "FPR4100"),
    (r"(?:Firepower|Secure\s+Firewall)\s*9\d{3}", "FPR9000"),
    # Virtual appliances carry no model number, so this must sit after the numbered rules.
    (r"VMware|Virtual|\bFTDv\b|\bNGFWv\b", "FPRNGFW"),
)

# The two catalogue endpoints disagree on some display names: /platforms calls FPRNGFW
# "Cisco Firepower NGFW Virtual" while /OS_version/OS_data calls the same platform "Cisco
# Secure Firewall Threat Defense Virtual" (research Decision 5). This set reconciles known
# mismatches. It is an optimisation that reduces false NEEDS_REVIEW — never a correctness
# dependency, because an unreconcilable name fails closed in `platform_confirmed`.
_ALIAS_NAME_EQUIVALENTS = {
    "FPRNGFW": (
        "Cisco Firepower NGFW Virtual",
        "Cisco Secure Firewall Threat Defense Virtual",
    ),
}


def family_takes_platform(family):
    """True when Cisco accepts a platformAlias for this product family."""
    return str(family or "").strip().lower() in PLATFORM_FAMILIES


def family_supported(family):
    """True when this mode can query Cisco about the family at all."""
    return str(family or "").strip().lower() in SUPPORTED_FAMILIES


def platform_alias_for(model, family):
    """Map an inventory model to a Cisco platform alias.

    Returns the alias, or None when the model matches no known series. Callers must treat
    None as "unidentified model" (never as "no platform needed"); use
    `family_takes_platform` to decide whether a platform is required at all.

    Family-aware: the same 5500-X hardware is ASA5500X under ASA software and ASA5500
    under FTD software, which is how Cisco's own catalogues name them.
    """
    text = str(model or "").strip()
    if not text:
        return None
    fam = str(family or "").strip().lower()
    for pattern, alias in _ALIAS_RULES:
        if re.search(pattern, text, re.IGNORECASE):
            if alias == "ASA5500X" and fam == "ftd":
                return "ASA5500"
            return alias
    return None


# --------------------------------------------------------------------------- #
# Catalogues (fetched from Cisco each run; indexed here)
# --------------------------------------------------------------------------- #
def index_platforms(rows):
    """Index /platforms rows into {platformAlias: display name}."""
    out = {}
    for row in rows or []:
        alias = (row.get("platformAlias") or "").strip()
        if alias:
            out[alias] = (row.get("name") or "").strip()
    return out


def index_releases(rows):
    """Index /OS_version/OS_data rows into {release: set(platform names)}.

    A release Cisco knows is always a key, even when it has no platform names — FMC rows
    carry no `platform_name` field at all, so the empty set is the correct answer there
    rather than a missing key or a crash.
    """
    out = {}
    for row in rows or []:
        release = (row.get("nos_version") or "").strip()
        if not release:
            continue
        names = out.setdefault(release, set())
        platform = (row.get("platform_name") or "").strip()
        if platform:
            names.add(platform)
    return out


class Catalogues:
    """Per-run platform and release catalogues, keyed by family. Never persisted."""

    def __init__(self):
        self.platforms = {}   # {os_type: {alias: display name}}
        self.releases = {}    # {os_type: {release: set(platform names)}}

    def add_platforms(self, os_type, rows):
        self.platforms[os_type] = index_platforms(rows)

    def add_releases(self, os_type, rows):
        self.releases[os_type] = index_releases(rows)

    def known_alias(self, os_type, alias):
        """True when Cisco currently offers this alias for this family.

        A locally-mapped alias Cisco does not list means the model is unusable for a
        query — e.g. the Secure Firewall 4200 series, which appears in the release
        catalogue but has no alias yet (research Decision 9).
        """
        return alias in self.platforms.get(os_type, {})

    def release_known(self, os_type, release):
        return release in self.releases.get(os_type, {})

    def release_platforms(self, os_type, release):
        """Platform display names Cisco lists for a release (empty set if none)."""
        return self.releases.get(os_type, {}).get(release, set())

    def platform_confirmed(self, os_type, release, alias):
        """True only when the release is *definitely* listed for the alias's platform.

        Fails closed: if the alias cannot be reconciled to any name in the release
        catalogue, this returns False and the caller records NEEDS_REVIEW rather than
        falling through to NOT_IMPACTED.
        """
        listed = self.release_platforms(os_type, release)
        if not listed:
            return False
        candidates = set(_ALIAS_NAME_EQUIVALENTS.get(alias, ()))
        name = self.platforms.get(os_type, {}).get(alias)
        if name:
            candidates.add(name)
        if not candidates:
            return False
        return bool(candidates & listed)


# --------------------------------------------------------------------------- #
# Reasons
# --------------------------------------------------------------------------- #
class Reason:
    """Why a device could not be assessed. Attached to every NEEDS_REVIEW verdict."""

    __slots__ = ("kind", "detail")

    def __init__(self, kind, **detail):
        self.kind = kind
        self.detail = detail

    def __eq__(self, other):
        return (isinstance(other, Reason)
                and self.kind == other.kind and self.detail == other.detail)

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"Reason({self.kind!r}, {self.detail!r})"


# --------------------------------------------------------------------------- #
# Device resolution (outcome table rows 1-3, resolved locally, no request)
# --------------------------------------------------------------------------- #
def resolve_device(device, catalogues, validate_alias=True):
    """Resolve a device to the Cisco query it needs, or to a local NEEDS_REVIEW reason.

    Returns (check, reason) with exactly one of the two set. `check` is the
    (os_type, platform_alias, release) tuple identifying the question to ask.

    `validate_alias=False` skips the check that Cisco currently lists the mapped alias.
    Only the offline dry run uses that, because it has no catalogues to validate against;
    a real run always validates, so a platform Cisco has not aliased yet cannot silently
    become a query.
    """
    family = str(device.get("family") or "").strip()
    model = str(device.get("model") or "").strip()
    release = normalize_release(device.get("version"))

    # Row 1 - a required field is blank.
    if not release:
        return None, Reason(FIELD_MISSING, field="software release")
    if not model and family_takes_platform(family):
        return None, Reason(FIELD_MISSING, field="model")

    # Row 2 - a family this mode cannot query.
    if not family_supported(family):
        return None, Reason(FAMILY_UNSUPPORTED, family=family or "(blank)")

    os_type = family.lower()

    # Row 3 - the model maps to no alias, or to one Cisco does not list.
    if family_takes_platform(os_type):
        alias = platform_alias_for(model, os_type)
        unknown = alias is None or (validate_alias
                                    and not catalogues.known_alias(os_type, alias))
        if unknown:
            return None, Reason(MODEL_UNMAPPED, model=model or "(blank)")
    else:
        alias = None

    return (os_type, alias, release), None


# --------------------------------------------------------------------------- #
# Verdict derivation (outcome table rows 4-10)
# --------------------------------------------------------------------------- #
def verdict_from_outcome(check, catalogues, outcome, advisories=None, raw_release=None):
    """Derive a verdict from a classified API outcome. Returns (verdict, reason).

    `raw_release` is the release exactly as the inventory recorded it. It is carried into
    the reason so a reader can see both what they wrote and what was asked for — the
    difference is usually what tells them which field to correct.
    """
    os_type, alias, release = check
    raw = raw_release if raw_release not in (None, "") else release

    # Row 4 - Cisco returned advisories for this release on this platform.
    if outcome == HAS_ADVISORIES and advisories:
        return IMPACTED, None

    # Row 5 - Cisco does not hold this release string at all.
    if outcome == INVALID_VERSION:
        return NEEDS_REVIEW, Reason(RELEASE_UNKNOWN, release=release, raw_release=raw)

    if outcome == NO_DATA:
        # Row 6 - "nothing found", but the release is absent from the catalogue: the
        # negative says nothing about this device.
        if not catalogues.release_known(os_type, release):
            return NEEDS_REVIEW, Reason(RELEASE_UNKNOWN, release=release, raw_release=raw)
        # Row 7 - release is real but Cisco does not list it for this platform.
        if alias is not None and not catalogues.platform_confirmed(os_type, release, alias):
            listed = sorted(catalogues.release_platforms(os_type, release))
            return NEEDS_REVIEW, Reason(RELEASE_NOT_ON_PLATFORM,
                                        release=release, platforms=listed)
        # Row 8 - the only path to NOT_IMPACTED. Release and platform both confirmed.
        return NOT_IMPACTED, None

    # Rows 9 and 10 - auth/quota/transport failure, an unparseable body, or anything the
    # classifier did not recognise. Never a verdict.
    return NEEDS_REVIEW, Reason(CHECK_INCOMPLETE)


def build_checks(devices, catalogues, validate_alias=True):
    """Collapse devices into the distinct questions Cisco needs to be asked.

    Returns (checks, unresolved) where `checks` is an ordered {check tuple: [device, ...]}
    mapping and `unresolved` is [(device, reason), ...] for devices that never reach the
    API. Deduplication is what makes the feature viable: the team's real 70-row inventory
    collapses to 27 checks, so identical devices cost one request between them (FR-020).
    """
    checks = {}
    unresolved = []
    for device in devices:
        check, reason = resolve_device(device, catalogues, validate_alias=validate_alias)
        if reason is not None:
            unresolved.append((device, reason))
            continue
        checks.setdefault(check, []).append(device)
    return checks, unresolved


def classify(device, catalogues, outcome=None, advisories=None):
    """Full outcome table for one device. Returns (verdict, reason).

    Rows 1-3 resolve locally (no request needed); rows 4-10 need `outcome`. A device that
    resolves to a check but has no outcome yet is CHECK_INCOMPLETE, which is what makes a
    partially-completed run safe.
    """
    check, reason = resolve_device(device, catalogues)
    if reason is not None:
        return NEEDS_REVIEW, reason
    if outcome is None:
        return NEEDS_REVIEW, Reason(CHECK_INCOMPLETE)
    return verdict_from_outcome(check, catalogues, outcome, advisories,
                                raw_release=device.get("version"))
