# External Interface Contract: Cisco PSIRT openVuln API

The contract the tool depends on. Every behaviour recorded here was observed against the live
API during the feasibility spike; where it differs from Cisco's published documentation, that
is called out, because the difference is what makes FR-009 implementable.

## Hosts

| Host | Purpose |
| --- | --- |
| `id.cisco.com` | Access-token issuance |
| `apix.cisco.com` | Advisory data and catalogues |

Both are **new** external endpoints for this tool. The constitution's Technology & Data
Constraints require an amendment before implementation — see `plan.md` § Constitution Check.

## Authentication

```
POST https://id.cisco.com/oauth2/default/v1/token
Content-Type: application/x-www-form-urlencoded

client_id=<id>&client_secret=<secret>&grant_type=client_credentials
```

Observed success response fields: `access_token`, `token_type` (`Bearer`), `expires_in`
(`3600`), `scope` (`customscope`).

Presented on every subsequent request as `Authorization: Bearer <access_token>`.

One token per run; re-request once if a request fails authentication mid-run (research
Decision 2).

## Endpoint 1 — advisories for a release on a platform

```
GET https://apix.cisco.com/security/advisories/v2/OSType/{osType}?version=<release>[&platformAlias=<alias>]
```

`osType` ∈ `asa` · `ftd` · `fmc` · `fxos` · `ios` · `iosxe` · `nxos` · `aci`.
`platformAlias` applies to `asa`, `ftd`, `fxos`, `nxos` only; it must be **omitted** for the
others (Decision 8).

### Responses

| Status | Body | Interpretation |
| --- | --- | --- |
| `200` | `{ "advisories": [ … ] }` | Advisories apply → Impacted |
| `404` | `{ "errorCode": "NO_DATA_FOUND", … }` | Query understood, nothing returned → **candidate** clean; requires catalogue confirmation |
| `406` | `{ "errorCode": "INVALID_ASA_VERSION" \| "INVALID_FTD_VERSION" \| … }` | Release string not in Cisco's catalogue |
| other | — | Undetermined |

> **Documentation divergence.** Cisco's reference describes a single `200` response whose
> `errorCode` conflates "no advisories affect this release" with "version not found"
> (`NO_IOS_AFFECTING_ADVISORIES_FOUND; INVALID_IOS_VERSION`). The live API separates them by
> status code, as verified with three ASA queries: `9.16.4.67` → `200` (24 advisories),
> `9.18.4.22` → `404 NO_DATA_FOUND`, `9.12.4.67` → `406 INVALID_ASA_VERSION`. The tool relies
> on the status code and `errorCode`, never on message text.

### Advisory object fields consumed

`advisoryId`, `advisoryTitle`, `sir`, `cvssBaseScore`, `cves`, `publicationUrl`, and
`platforms[]` — each entry of which carries `id`, `name`, `vulnerabilityState`, and
`firstFixes[]` of `{id, name}`.

Observed guarantees across 561 advisory-platform pairs (103 distinct advisories): every
platform entry had `vulnerabilityState == "vulnerable"`, every one carried a `firstFixes`
entry, and the response was scoped to the queried platform only. A returned advisory therefore
needs no client-side applicability filtering.

`summary` **contains raw HTML** in every advisory observed (tags seen: `a`, `br`, `div`, `em`,
`li`, `p`, `section`, `span`, `strong`). It is untrusted input; see the report contract.

## Endpoint 2 — platform aliases per family

```
GET https://apix.cisco.com/security/advisories/v2/platforms?OSType=<osType>
```

Returns entries of `{platformAlias, id, name}`. Observed counts: `asa` 9, `ftd` 8, `fxos` 2.
Not supported for `fmc`.

Used to validate a locally-mapped alias before it is sent (FR-019).

## Endpoint 3 — release catalogue per family

```
GET https://apix.cisco.com/security/advisories/v2/OS_version/OS_data?OSType=<osType>
```

Observed row counts: `asa` 947, `ftd` 436, `fmc` 68.

**Row shape is not uniform across families:**

| Family | Keys present |
| --- | --- |
| `asa`, `ftd` | `nos_version`, `nos_type`, `platform_name` |
| `fmc` | `nos_version`, `nos_type` — **no `platform_name`** |

A release appears once per platform it runs on, so the platform set for a release is obtained
by grouping rows on `nos_version`.

## Two known inconsistencies the tool must absorb

### Platform names disagree between endpoints 2 and 3

Alias `FPRNGFW` is named "Cisco Firepower NGFW Virtual" by `/platforms` but the same platform
appears as "Cisco Secure Firewall Threat Defense Virtual" in `/OS_version/OS_data`. Name
equality across the two endpoints is therefore **not** a reliable test. The tool must fail
closed: an unreconcilable name means the platform is *not confirmed*, yielding Needs review
rather than falling through to Not impacted (Decision 5).

### `/platforms` lags `/OS_version/OS_data`

Platforms present in the release catalogue with no alias available:

| Family | Unaliased platforms |
| --- | --- |
| `asa` | Secure Firewall 200, 1200, 4200, 6100 Series |
| `ftd` | Secure Firewall 200, 1200, 4200, 6100 Series, Threat Defense Virtual |

Cisco's own web Software Checker offers several of these in its picker, so the API's alias list
trails its web tool. Devices on those platforms cannot be queried with a platform today and
resolve to Needs review (`model_unmapped`). Fetching `/platforms` every run means the gap
closes on Cisco's schedule without a tool release (Decision 11).

## Quotas

Published: **5 requests/second, 30/minute, 5,000/day**. Exceeding a limit returns `429`.

The per-minute limit binds: pace at no more than one request every ~2.1 s (Decision 10).
Measured: 33 requests for the real 70-row inventory in ~83 s with no throttling.

A `429`, like any other unexpected status, resolves to Needs review — never to a verdict.

## Coverage limits inherited from Cisco

Cisco's Software Checker data — and therefore this API — holds vulnerability information for
**ASA, FMC, FTD and FXOS only from January 2022 onward**, and for NX-OS and NX-OS in ACI mode
from July 2019 onward. It also "does not account for enabled or disabled features".

Both limits bound what any verdict from this mode can mean, and both must be stated in every
report (FR-032).
