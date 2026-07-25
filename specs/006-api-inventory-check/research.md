# Phase 0 Research: Inventory-Driven Vulnerability Check via the Cisco PSIRT API

All findings below were verified against the live Cisco PSIRT openVuln API with real
credentials and the team's real inventory (70 rows) during a feasibility spike, not taken
from documentation alone. Where the API's documented behaviour and its observed behaviour
differ, the observed behaviour is recorded and cited.

---

## Decision 1 — The API endpoint set, and that it *is* the Software Checker

**Decision.** Use the openVuln v2 API at `https://apix.cisco.com/security/advisories/v2`
with exactly three endpoints:

| Purpose | Endpoint |
| --- | --- |
| Advisories for a release on a platform | `GET /OSType/{osType}?version=<release>[&platformAlias=<alias>]` |
| Valid platform aliases per family | `GET /platforms?OSType=<osType>` |
| Valid releases + the platforms each runs on | `GET /OS_version/OS_data?OSType=<osType>` |

**Rationale.** Cisco states the API "integrates with Cisco Software Checker"; the `/OSType`
endpoint is the programmatic form of the web checker's product + platform + release query,
which is precisely the manual exercise this feature replaces. The other two endpoints supply
the catalogues that let the tool tell an unrecognised release apart from a clean one
(FR-019).

**Alternatives considered.** Continuing to parse CSAF documents per advisory (what the
existing mode does) — rejected because it inverts the wrong way: it requires knowing the
advisory first, and it re-derives by inference an answer Cisco publishes directly. Scraping
the web Software Checker — rejected outright; the constitution forbids scraped sources.

---

## Decision 2 — Authentication: client-credentials token, fetched once per run

**Decision.** `POST https://id.cisco.com/oauth2/default/v1/token`, form-encoded, with
`client_id`, `client_secret`, `grant_type=client_credentials`. Present the result as
`Authorization: Bearer <token>` on every API call. Fetch one token per run (and per
`--config` verification) and re-fetch once on an authentication failure mid-run.

**Rationale.** Observed: `token_type=Bearer`, `expires_in=3600`, `scope=customscope`. One
hour comfortably covers a full-inventory run (worst case ~33 min, Decision 10), so
per-request token fetching would waste quota for no benefit. A single re-fetch on a 401
covers the boundary case of a token expiring inside a long run.

**Alternatives considered.** Caching the token across runs on disk — rejected; it is a
bearer credential and writing it to disk multiplies exposure for at most one saved request.

---

## Decision 3 — The three-way outcome is carried by HTTP status, not by message text

**Decision.** Classify each check from the status code and `errorCode`, never by
string-matching the human-readable message:

| Observed response | Meaning | Contributes to |
| --- | --- | --- |
| `200` with a non-empty `advisories` array | Cisco lists advisories for this release on this platform | **Impacted** |
| `404` with `errorCode: NO_DATA_FOUND` | Cisco recognises the query but returns nothing | **candidate** Not impacted — requires Decision 4's confirmation |
| `406` with `errorCode: INVALID_<FAMILY>_VERSION` | The release string is not in Cisco's catalogue | **Needs review** — release unknown |
| Any other status, transport error, or unparseable body | Undetermined | **Needs review** — check did not complete |

**Rationale.** This corrects the API documentation, which describes a *single* 200 response
conflating "no advisories affect this release" with "version not found" under one
`errorCode`. The live API separates them by status code — verified with
`asa/ASA5500X/9.16.4.67` → 200 with 24 advisories, `asa/ASA5500X/9.18.4.22` → 404
`NO_DATA_FOUND`, and `asa/ASA5500X/9.12.4.67` → 406 `INVALID_ASA_VERSION`. Had the
documented behaviour held, FR-009 would have been unimplementable without the catalogue
cross-check alone.

**Alternatives considered.** Treating every non-200 as Needs review — rejected; it would
make Not impacted unreachable and the report useless for confirming safety.

---

## Decision 4 — `404` alone never means "safe"; Not impacted needs positive confirmation

**Decision.** A `404 NO_DATA_FOUND` becomes **Not impacted** only when *both* hold:

1. the normalised release appears in that family's release catalogue, **and**
2. the device's platform is confirmed present among the platforms the catalogue lists for
   that release.

If either cannot be established, the verdict is **Needs review**, with the reason naming
which condition failed and — for condition 2 — the platforms Cisco does list.

**Rationale.** This is the single most important finding of the spike. Of the team's 70
inventory rows, 15 returned an "empty" answer, and **every one of them was a data problem
rather than a clean device**:

- 7 rows — release absent from Cisco's catalogue entirely. ASA `9.12(4)67` and `9.14(4)24`
  normalise correctly but Cisco's 947-release ASA catalogue contains **zero** 9.12.x or
  9.14.x entries; those trains are end-of-support and have been purged. FTD `7.3.2.3` never
  existed (Cisco ships 7.3.0, 7.3.1, 7.3.1.1, 7.3.1.2).
- 8 rows — release real, but never shipped on that model. `9.18.4.22`, `9.18.4.24` and
  `9.19.1.24` are all catalogued for ISA3000, ASAv, FPR1000/2100/4100/9000 and Secure
  Firewall 3100 — but **not** for the ASA 5500-X series, which ASA 9.18 dropped. Likewise
  FTD `7.4.0` is catalogued only for the Secure Firewall 4200 series, not the ISA-3000 the
  inventory pairs it with.

Zero of the 70 rows were genuinely clean. Reporting those 15 as Not impacted — including
`DCVPNCORE01` and `DCVPNCORE02` — would have been a false all-clear on a fifth of the
fleet. Principle IV makes this non-negotiable, and this decision is how the spec's FR-009
and FR-010 are satisfied.

**Alternatives considered.** Trusting `404` as clean because "Cisco answered the question" —
rejected on the evidence above.

---

## Decision 5 — Local heuristics may only *reduce* Needs review, never produce Not impacted

**Decision.** Two pieces of matching logic are necessarily local: the inventory model →
platform-alias mapping, and the reconciliation of an alias to the platform name used in the
release catalogue. Both are structured so that **any failure degrades to Needs review**.
Neither can turn an unconfirmed device into Not impacted.

**Rationale.** This resolves the tension in FR-019 (catalogues must come from Cisco at run
time, not a built-in list). The *catalogues* are always Cisco's; only the *matching* is
local, and it is validated against the live catalogue — a mapped alias that is absent from
`/platforms` for that family is treated as an unidentified model.

It also contains a real hazard the spike exposed: **the two endpoints disagree on platform
display names.** Alias `FPRNGFW` is named "Cisco Firepower NGFW Virtual" by `/platforms`,
while the same platform appears as "Cisco Secure Firewall Threat Defense Virtual" in
`/OS_version/OS_data`. A naive name equality check would therefore have concluded "this
release does not run on this platform" for every FTD-virtual device — a false Needs review
if the query 404'd, and worse, evidence that name matching cannot be the load-bearing part
of a safety decision. Because condition 2 of Decision 4 fails *closed*, an unreconcilable
name costs a Needs review and never a false all-clear. A small documented alias↔name
equivalence set is therefore an optimisation that reduces noise, not a correctness
dependency.

**Alternatives considered.** Hardcoding the full platform and release catalogues — rejected;
it violates FR-019 and would silently stop matching devices as Cisco publishes new
platforms. Matching purely on Cisco's display names with no alias table — rejected; the
`FPRNGFW` mismatch above shows it is unreliable.

---

## Decision 6 — Release normalisation: parenthetical shorthand to dotted canonical form

**Decision.** Normalise each inventory release with three ordered, side-effect-free steps:
drop any trailing companion-product annotation after `/`; rewrite `(n)` as `.n.`; strip a
trailing `-nn` build suffix; then collapse repeated dots and trim.

**Rationale.** Cisco's canonical form is dotted. Verified two ways: a real ASA/FTD advisory's
CSAF product tree enumerates `9.8.4.33`, `9.16.4.67`, `9.19.1.24`, `7.4.2.3`; and
`/OS_version/OS_data?OSType=asa` returns `9.16.4.92`, `9.18.1.3` and similar. The team's
inventory records the operational `show version` shorthand instead. The transform on the
real inventory:

| Inventory | Normalised | Accepted by Cisco |
| --- | --- | --- |
| `9.16(4)67` | `9.16.4.67` | yes — 24 advisories returned |
| `9.20(3)7` | `9.20.3.7` | yes — 26 advisories returned |
| `9.20(4)` | `9.20.4` | yes — 10 advisories returned |
| `9.20(4)7/ASDM 7.22.1` | `9.20.4.7` | yes — 10 advisories returned |
| `7.4.2.1-30` | `7.4.2.1` | yes — 36 advisories returned |

**Alternatives considered.** Falling back to a shorter release when the normalised one is
absent (e.g. asking about `9.12.4` when `9.12.4.67` is unknown) — **rejected**, and this is
FR-013. Asking Cisco about a release the device is not running and then reporting that answer
as the device's verdict is exactly the guess Principle IV forbids. It would also not have
helped the observed cases: ASA 9.12 and 9.14 are absent from the catalogue at *every* depth.
The cost is accepted — end-of-support releases stay Needs review.

---

## Decision 7 — Model → platform alias mapping, validated against the live catalogue

**Decision.** Map the inventory's model string to a platform alias with ordered pattern
rules keyed on the hardware series, then require the result to be present in
`/platforms?OSType=<family>` before use. No match, or a match Cisco does not list, →
Needs review ("model could not be identified").

The mapping must be family-aware: the same hardware carries a different alias depending on
the software family. Verified from the live catalogues — ASA offers `ASA5500X` while FTD
offers `ASA5500` for the same 5500-X hardware.

Applied to all 22 distinct models in the real inventory, this mapped **100%** with no
unmatched models:

| Inventory model (examples) | Family | Alias |
| --- | --- | --- |
| `ISA-3000` | FTD | `ISA3000` |
| `ASA 5506`, `ASA 5515`, `ASA 5525`, `ASA 5555` | ASA | `ASA5500X` |
| `Firepower 1010`, `Firepower 1150`, `Cisco Firepower 1120 Threat Defense` | ASA / FTD | `FPR1000` |
| `Firepower 2110`, `Firepower 2130`, `Cisco Firepower 2120 Threat Defense` | ASA / FTD | `FPR2100` |
| `Firepower 3120`, `Cisco Secure Firewall 3140 Threat Defense` | ASA / FTD | `FWL3100` |
| `Firepower 4110`, `Cisco Firepower 4112 Threat Defense` | ASA / FTD | `FPR4100` |
| `Cisco Firepower Threat Defense for VMware` | FTD | `FPRNGFW` |
| `Secure FMC 1600`, `Secure FMC 4600` | FMC | *(none — see Decision 8)* |

**Alternatives considered.** Querying without a platform alias when the model cannot be
mapped — rejected as FR-013's second clause. The "Any Platform" option does exist in the API
and the web UI, but its answer may reflect hardware the device is not, so reporting it as
that device's verdict would overstate or understate risk.

---

## Decision 8 — FMC is queried without a platform; families differ in platform support

**Decision.** Only `asa`, `ftd`, `fxos` and `nxos` accept a platform alias. `fmc` (and
`ios`, `iosxe`, `aci`) are queried by release alone, and for those families condition 2 of
Decision 4 is satisfied by the release being catalogued.

**Rationale.** Verified: `/platforms?OSType=fmc` is not a supported query, and
`/OS_version/OS_data?OSType=fmc` returns rows carrying only `nos_version`/`nos_type` with
**no** `platform_name` field at all — unlike the asa and ftd rows. The spike's two FMC checks
(`7.4.2.3`, `7.4.2.4`) each returned 6 advisories with no alias supplied. Code that assumes
`platform_name` is always present will fail on FMC.

---

## Decision 9 — Known coverage gap: platforms Cisco has not yet given an alias

**Decision.** Accept, document in the report, and treat as Needs review: devices whose
platform exists in the release catalogue but has no alias in `/platforms`.

**Rationale.** The two catalogues are out of step. Comparing them for the families in scope:

| Family | Aliases offered | Platforms in the release catalogue with **no** alias |
| --- | --- | --- |
| `asa` | 9 | Secure Firewall 200, 1200, 4200, 6100 Series |
| `ftd` | 8 | Secure Firewall 200, 1200, 4200, 6100 Series, Threat Defense Virtual |

Cisco's *web* Software Checker offers the newer Secure Firewall series in its platform
picker, so the API's alias list lags its own web tool. A device on a Secure Firewall 4200,
for example, cannot be asked about with a platform at all today. The team's current inventory
contains none of these, so nothing is lost now — but the gap will bite as they refresh
hardware, and it must be visible in the report rather than silently degrading. This is the
strongest argument for fetching `/platforms` per run (Decision 11): the gap closes on
Cisco's schedule, with no tool release needed.

---

## Decision 10 — Pacing: one request per ~2.1 s, deduplicated by check

**Decision.** Collapse the inventory to distinct (family, alias, release) checks, ask Cisco
once per check, and pace requests at no more than one per 2.1 seconds.

**Rationale.** The published quota is 5/second, 30/minute and 5,000/day; 30/minute is the
binding constraint at roughly one request every two seconds. Deduplication is what makes the
feature viable — the real 70-row inventory collapses to **27 checks**, plus 5 catalogue
requests and 1 token request: 33 requests, ~70 seconds. Measured end-to-end at 2.5 s spacing
during the spike: ~83 seconds, no throttling.

Scaling honestly: a 1,000-row inventory whose rows collapse the same way (~2.6 rows per
check) needs ~385 checks ≈ 14 minutes. The pathological case — 1,000 rows all distinct —
needs 1,000 checks ≈ 35 minutes, still far inside the daily cap. Both are acceptable for an
operator-initiated run, but neither is acceptable *silently*, which is why FR-051 requires
progress reporting.

**Alternatives considered.** Bursting to the 5/second ceiling — rejected; it exhausts the
30/minute budget in six seconds and then stalls, making progress reporting misleading and
risking `429`s. Parallel requests — rejected for the same reason, plus it buys nothing
against a per-minute cap.

---

## Decision 11 — Catalogues fetched fresh each run, not cached between runs

**Decision.** Fetch `/platforms` and `/OS_version/OS_data` for each family present in the
inventory at the start of every run. Do not persist them.

**Rationale.** The cost is a fixed 5 requests regardless of inventory size — about 4% of a
70-row run and under 2% of a realistic 1,000-row run. In exchange, a newly published release
or a newly aliased platform (Decision 9) is picked up immediately, and there is no cache
invalidation question, no staleness bug class, and nothing new written to the user's disk.
Caching would trade a correctness risk for a rounding error of quota.

---

## Decision 12 — Report generation: standard library only, escaping is load-bearing

**Decision.** Generate the HTML report with standard-library string composition and
`html.escape`, inlining all CSS and JavaScript into a single file. Escape every
Cisco-supplied value at the point of interpolation, including advisory titles and any
summary text.

**Rationale.** Principle I is satisfied with no new dependency — a template engine would buy
nothing here. Escaping is not hygiene theatre: **all 103 distinct advisories returned by the
spike carried raw HTML in their `summary` field.** The observed tag set across them is
`a`, `br`, `div`, `em`, `li`, `p`, `section`, `span`, `strong`, and one summary begins
literally `\r\n<p>A vulnerability in the Internet Key Exchange...`. Interpolating that into a
file an analyst opens in a browser would render externally-authored markup, including anchor
tags pointing wherever Cisco's CMS put them. FR-033 exists for this reason, and the safest
form is to not render Cisco summaries as markup at all — strip or escape, never pass through.

Inlining is what makes FR-030 true: no CDN reference, so the report survives being emailed,
archived, opened offline, or opened behind a restrictive proxy.

**Alternatives considered.** Jinja2 or similar — rejected under Principle I; nothing in this
report needs it. Linking a stylesheet or a table-sort library from a CDN — rejected; it breaks
offline use and rots.

---

## Decision 13 — Secret entry: length confirmation now, per-keystroke masking deferred

**Decision.** Keep the existing non-echoing prompt (`ui.ask_secret`, `getpass`-backed) for
the client secret and add an immediate confirmation of how many characters were captured.
Do not implement per-keystroke masking in this feature; the fallback clause of FR-039 is
satisfied by the non-echoing prompt.

**Rationale.** `getpass` cannot display a masking character — it disables echo wholesale.
Per-keystroke masking requires reading the terminal raw (`termios`/`tty` on macOS and Linux,
`msvcrt.getwch` on Windows) and then owning backspace, `Ctrl-C`, bracketed-paste escape
sequences and the no-TTY fallback on three platforms. That is precisely the class of
divergence Principle II treats as a correctness bug, and it is disproportionate to the need.
The stated need is "did my paste land?", and a length confirmation answers it exactly —
a truncated or empty paste is obvious immediately — on every terminal, in a few lines of
code, with no platform-specific input handling. FR-038 (the MUST) is met; FR-039 (the SHOULD)
is met by its documented fallback.

**Alternatives considered.** Raw-terminal masking now — deferred, not refused; it can be
added later behind the same interface without changing any other behaviour. Echoing the secret
in clear text — rejected; it is a credential.

---

## Decision 14 — Verify credentials at setup, distinguishing rejection from unreachability

**Decision.** After collecting both Cisco values, request a token. Report three distinct
outcomes: accepted (state they are valid), rejected (surface Cisco's own reason, offer
re-entry, do not save), unreachable (say so explicitly and offer to save unverified with a
warning).

**Rationale.** A token request is the cheapest possible proof and costs one request against a
5,000/day budget. Separating rejection from unreachability is not a nicety: collapsing them
would mean a proxy outage or blocked egress presents as "your credentials are invalid",
leaving a user with correct credentials no way to complete setup. Failing closed on
*configuration* would be a worse outcome than saving an unverified value with a clear
warning, since the run itself re-validates anyway (FR-014).

Cisco's error body must be surfaced without echoing request parameters — token endpoints
commonly reflect input in error responses, and FR-049 forbids any credential fragment in
output.

---

## Decision 15 — Module boundaries

**Decision.** Three new modules, mirroring the existing one-concern-per-module layout, plus
edits to three existing ones:

| Module | Concern |
| --- | --- |
| `psirt.py` (new) | Token acquisition, paced requests, the three endpoints, status→outcome classification. The only module that talks to Cisco's API. |
| `matching.py` (new) | Pure functions: release normalisation, model→alias mapping, catalogue lookups, verdict derivation. No I/O, so it is exhaustively unit-testable. |
| `html_report.py` (new) | Report rendering and escaping. |
| `analyzer.py` | Add the `--api` run flow beside the existing `run()`; reuse inventory loading and output-folder handling. |
| `config.py` | Cisco credential keys, prompts, verification call-out. |
| `cli.py` | `--api` flag, mutual-exclusion check, dispatch. |

**Rationale.** Putting the verdict logic in a pure module is the difference between a feature
that can be tested and one that can only be tested against Cisco's live API. Every rule from
Decisions 3–9 becomes a table-driven unit test with no network. `psirt.py` parallels the
existing `cisco.py` (CSAF/ERP) and `fuelix.py` (AI) — one module per external service, which
is the layout the project already uses.
