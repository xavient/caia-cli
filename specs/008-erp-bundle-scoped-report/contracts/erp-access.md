# External Interface Contract: Cisco Security Center Event Response pages

The second external interface this tool depends on, alongside the PSIRT API
(`contracts/psirt-access.md` in spec 006). Every behaviour recorded here was observed against the
live page on 2026-07-28 using ERP-75736.

## Host

| Host | Purpose |
| --- | --- |
| `sec.cloudapps.cisco.com` | Resolve a bundle to its advisory identifiers and its own identity |

This is a **new** external endpoint the analyzer itself contacts. The constitution's Technology &
Data Constraints require a reviewed change; the amendment is a blocking prerequisite (research
Decision 9).

## Request

```
GET https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-#####
Accept: text/html
```

- No authentication. This is a public page; it does **not** use the PSIRT credentials.
- **No inventory-derived data is transmitted.** The request carries only the bundle identifier the
  user supplied (FR-037, Principle V).
- Time-bounded, and issued before any advisory request (FR-013, research Decision 12).

Observed: **HTTP 200**, 181,576 bytes, **0.54 s**, with and without a browser user-agent.

> `curl` was observed to time out against this host while `urllib` succeeded on first attempt. The
> tool therefore makes no assumption that a browser engine or a particular user-agent is required.

## Response — what may be taken from it

The page is a **scope selector**, not an authority. This split is the contract's central rule.

| May be taken | Field | Why permitted |
| --- | --- | --- |
| ✅ | advisory identifiers | *which* advisories are in scope — the bundle's membership |
| ✅ | `Doc ID` | the bundle's own identity |
| ✅ | document title | the bundle's own name |
| ✅ | `First Published` | the bundle's own publication date |
| ✅ | `Version` | the bundle's own revision |

| MUST NOT be taken | Also displayed on the page | Authority instead |
| --- | --- | --- |
| ✖ | advisory titles | PSIRT API |
| ✖ | CVE identifiers | PSIRT API |
| ✖ | Security Impact Rating | PSIRT API |
| ✖ | CVSS base score | PSIRT API |
| ✖ | affected products / releases | PSIRT API |
| ✖ | fixing releases | PSIRT API |

The page displays every one of the forbidden fields in its table. Taking them would create a second
source for facts the API already owns, and two sources for one fact eventually disagree (FR-007,
FR-008).

## Extraction

Advisory identifiers come from `href` attributes of anchor elements, via the standard-library HTML
parser:

```
CiscoSecurityAdvisory/(cisco-sa-[A-Za-z0-9._-]+)
```

Observed on ERP-75736: **25 identifiers**, each appearing exactly once in the raw markup.

A lexical scan of the whole document returned the identical 25, so the two approaches agree today.
The parser is required anyway: an advisory identifier mentioned in prose rather than linked would
silently widen the bundle's scope, and scope is the one thing this page is trusted for.

> **The identifiers are not in the page's visible text.** They exist only in link targets. Text
> extraction alone yields advisory *titles* and returns zero identifiers — a failure mode that looks
> like an empty bundle rather than an error.

Bundle identity comes from the same parse pass, over the page's accumulated text:

| Value | Pattern | Observed |
| --- | --- | --- |
| `Doc ID` | `Doc ID:\s*(ERP-\d+)` | `ERP-75736` |
| `First Published` | `First Published:\s*(…)` | `2026 March 4 16:00 GMT` |
| `Version` | `Version:\s*([0-9.]+)` | `1.0` |
| title | document title element | `Cisco Event Response: March 2026 Cisco Secure Firewall ASA, Secure FMC, and Secure FTD Software Security Advisory Bundled Publication` |

## Cross-check

The extracted `Doc ID` MUST equal the `alertId` in the submitted URL. Observed: they agree.

Disagreement means the request was redirected to a different or generic page, and is a resolution
failure — otherwise the report would confidently name a bundle it did not analyse.

## Outcomes

| Outcome | Detection | Exit | Report |
| --- | --- | --- | --- |
| Resolved | ≥1 identifier, `Doc ID` agrees | `0` | written |
| Not a bundle address | rejected **before** any request | `2` | none |
| Unreachable | transport failure or timeout | `1` | none |
| No advisory identified | reachable, zero identifiers | `1` | none |
| `Doc ID` mismatch | cross-check fails | `1` | none |
| Interrupted | — | `130` | none |

The three failures are reported distinguishably (FR-010), and none produces a report (FR-011). An
empty bundle is an **error**, never an empty report — an empty report reads as good news.

## Trust

Everything retrieved is untrusted text. The bundle title and every other page-derived value is
escaped where it is interpolated into the report, and cannot alter its structure, styling, or
behaviour, nor become executable content (FR-012, research Decision 14). A scraped page is a
strictly less trustworthy input than an API response and inherits the stricter treatment the report
already applies to advisory content.

## Stability

Bundle membership is re-resolved on every run, so a revised page is picked up with no tool release,
and no bundle state is cached.

The dependency on Cisco's markup is real and is mitigated rather than eliminated: FR-009 shows the
resolved advisory count to the user *before* the run begins, so a parse that silently returns 24 of
25 is caught by the person who knows the answer. A publication-date cross-check was considered and
rejected — it cannot distinguish a missed advisory from a same-day publication the bundle
legitimately excludes (research Decision 4).

## What this interface is not

There is no bundle endpoint in Cisco's advisory API: `GET /security/advisories/v2/eventresponse/
ERP-75736` returns **HTTP 404**. A publication-date window over the API
(`/all/firstpublished?startDate=2026-03-04&endDate=2026-03-05`) returns 27 advisories — the
bundle's 25 plus two unrelated same-day publications — so it is a superset of a bundle, never a
substitute for one.
