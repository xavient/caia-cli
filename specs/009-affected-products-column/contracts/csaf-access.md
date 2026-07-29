# External Interface Contract: Cisco's published per-advisory advisory documents (CSAF)

The third external interface this tool depends on, alongside the PSIRT API
(`specs/006-api-inventory-check/contracts/psirt-access.md`) and the bundle page
(`specs/008-erp-bundle-scoped-report/contracts/erp-access.md`). Every behaviour recorded here was
observed against live Cisco sources on 2026-07-28 across 29 advisories.

## Host

| Host | Purpose |
| --- | --- |
| `sec.cloudapps.cisco.com` | Read one advisory's `Vulnerable Products` and `Products Confirmed Not Vulnerable` statements |

Not a new host — it was admitted for bundle resolution in constitution 3.2.0 — but a **new resource
on it**, which 3.2.0's Networking bullet did not permit ("read *solely* to resolve a bundle…").
Constitution **3.3.0** admits it via the *Advisory scope statements* bullet. That amendment is
already enacted on this branch; it is not outstanding work.

## How the location is obtained

**The URL is never constructed.** It is taken from the `csafUrl` field of the advisory record the
report already holds (FR-019).

```
csafUrl = https://sec.cloudapps.cisco.com/security/center/contentjson/
          CiscoSecurityAdvisory/<advisory-id>/csaf/<advisory-id>.json
```

Observed present in **100%** of advisory records checked: 6 of 6 from one device-scoped question, 28
of 28 from another, 1 of 1 from a direct advisory lookup. Every value matched the pattern above.

> Two published paths serve **byte-identical** documents: `/content/…` and `/contentjson/…`. The API
> publishes the `contentjson` form. Because the tool follows the supplied pointer, it never needs to
> know that — which is the point of FR-019.

This costs **zero additional advisory-API requests** (FR-024): an impacting advisory's record is
already on the device result, and a zero-impact advisory's record already arrives via the
`get_advisory()` lookup the bundle report performs today.

## Request

```
GET <csafUrl>
Accept: application/json
```

- **No authentication.** It MUST NOT carry the PSIRT credentials (FR-022).
- **No inventory-derived data.** The only value sent is the advisory identifier already inside the
  URL — not a device name, and not the family/platform/release triple the advisory API is permitted
  (FR-023).
- **Sequential, with a small fixed courtesy delay** between requests; never a concurrent burst
  (FR-046). Cisco publishes no request allowance for this host, so none is assumed.
- **Time-bounded per attempt.** A timeout counts as a transport failure (FR-039).
- **One retry, transport failures only** (FR-043). Attempts never exceed two.

## Response — observed characteristics

| Property | Observed |
| --- | --- |
| Status (document exists) | `200` |
| Status (unknown advisory) | **`200` with a zero-length body** — *not* `404` |
| `Content-Type` | `application/download;charset=UTF-8` — *not* a JSON type |
| `Content-Encoding` | absent — served uncompressed, `--compressed` makes no difference |
| `ETag` / `Last-Modified` / `Cache-Control` | **all absent** — conditional requests are not possible |
| Size | 20,351 B – 1,785,362 B; 12,889,422 B for the 25-advisory reference bundle |
| Latency | 0.24 s – 0.79 s per document |

> **Neither the status code nor the content type can detect absence.** A missing document is a
> success with an empty body, and the content type declares a generic download for a JSON payload.
> Classification MUST come from the body (FR-027). This mirrors the divergence already recorded for
> the advisory API, where the tool keys on status and `errorCode` rather than message text — here the
> status carries no information at all, so the body is the only signal.

## Reading only what is needed

The response is streamed and reading stops as soon as the top-level `document` object parses
completely (FR-040). `json.JSONDecoder().raw_decode(text, index)` raises `ValueError` while the value
is incomplete, so the loop is *accumulate → attempt → read more*. No JSON repair and no brace
counting.

Verified across all 25 reference-bundle documents:

- `document` is the **first top-level key** in all 25.
- `document.notes` precedes `product_tree` in all 25.
- `document` contains **both** `notes` and `tracking` in all 25 — one read satisfies the statements
  (FR-008), the identity check (FR-020) and the revision (FR-035).

| | Full documents | `document` only |
| --- | --- | --- |
| Reference bundle | 12,579,885 B | 423,632 B (**3.4%**) |
| Largest advisory | 1,740,490 B | 22,931 B |

**3.4% is the floor, not the measured transfer.** It is the size of the `document` objects themselves.
A chunked reader necessarily over-reads by up to one chunk per document, so the delivered figure sits
a little above it: a live 6-advisory run measured **131,072 B against 2,527,829 B — 5.2%** — at a 16
KB chunk size, with all 6 advisories yielding both statements in 0.48 s each. The gap is chunk
granularity and nothing else; it narrows as documents get larger, because the fixed overhead is
amortised. Either way the saving is ~95%, and the constraint it removes — 12.9 MB per bundle review
over a corporate proxy — is gone.

Verified live: three advisories read in 16,384 / 32,768 / 32,768 B in 0.29–0.46 s, with matching
identity and both statements present. Re-verified against the largest advisory with a hostile
997-byte chunk size: 22,931 B, text intact.

**Required safeguards.**

- Decode the accumulated buffer **strictly**; treat `UnicodeDecodeError` as "read more". Decoding
  with `errors="ignore"` would silently drop a multi-byte character split across a chunk boundary and
  corrupt the very text this feature exists to render faithfully. No scope statement in the sample
  contains non-ASCII, so this path is currently unexercised — which is why it is a rule here rather
  than a discovery later.
- Cap the buffer. If `document` has not parsed by the cap, fall back to reading the whole body; if
  that also fails, the cause is `unreadable`.

## What may be taken from the document

The document is a **bounded source**, not an authority. This table is the contract's central rule.

| | Field | Why |
| --- | --- | --- |
| ✅ | `document.notes[title="Vulnerable Products"].text` | The permitted statement (FR-008) |
| ✅ | `document.notes[title="Products Confirmed Not Vulnerable"].text` | The permitted statement (FR-008) |
| ✅ | `document.tracking.id` | Identity cross-check only (FR-020) |
| ✅ | `document.tracking.version` | Revision record only (FR-035) |
| ❌ | `document.title` | Advisory title — **the API owns it** |
| ❌ | `document.notes[title="Summary"]` and every other note | FR-010 |
| ❌ | `document.tracking.initial_release_date` / `current_release_date` | Publication date — **the API owns it** |
| ❌ | `product_tree` | Affected products/releases — **the API owns it** |
| ❌ | `vulnerabilities[]` | CVEs, scores, remediations — **the API owns it** |

A disagreement between this document and the advisory API is resolved **in the API's favour, without
exception** (constitution 3.3.0, *Advisory scope statements*).

Notes are always present in the sample under exactly these titles — 9 titles in every document
(`Summary`, `Vulnerable Products`, `Products Confirmed Not Vulnerable`, `Workarounds`, `Fixed
Software`, `Vulnerability Policy`, `Exploitation and Public Announcements`, `Source`, `Legal
Disclaimer`) plus `Details` in 8 of 25. Both required titles were present in **29 of 29** documents,
including four from outside the reference bundle published between April 2024 and March 2026.

## Text characteristics the caller must handle

| Property | Observed | Consequence |
| --- | --- | --- |
| Line endings | `\r\n` throughout; no bare `\n`, no tabs | Split on `\r\n` |
| Paragraphs | Blank-line separated | Preserve (FR-017) |
| Lists | One item per line, **no** blank line between items | Line breaks are significant (FR-017) |
| Sub-headings | Marked **only** by 2+ leading spaces; in 13 of 25 `Vulnerable Products` | The sole structural signal |
| Inline links | `Text ["#fs"]` and `Text ["https://…"]`; in 25 of 25 | Removed, link text retained (FR-014) |
| Raw `<`, `>`, `&` | In 7 of 25 — `<interface_name>`, `Devices > VPN > Remote Access` | Escaping is a **correctness** requirement: unescaped, a browser deletes the placeholder and the text after it (FR-018) |
| Real markup tags | None observed | Handled as text, never rendered as markup |
| Non-ASCII | None observed | Strict decoding still required (above) |
| Length | `Vulnerable Products` 217–4,783 chars, median 1,016; `Products Confirmed Not Vulnerable` 218–818, median 320 | Two-paragraph form in only 6 of 25 (FR-031) |

## Failure classification

| Condition | Cause reported |
| --- | --- |
| Transport error or timeout, after the FR-043 retry | `unreachable` |
| Zero-length body | `no-content` |
| `document.notes` carries no entry with that title | `no-content` (per statement — FR-028) |
| Body unparseable, or no `document` within the cap | `unreadable` |
| `document.tracking.id` ≠ advisory asked for | `identity-mismatch` |
| Run ended before this advisory | `not-reached` |

Every failure is **non-fatal** (FR-029): the report is still written and no device verdict, reason or
count changes. No retrieved document is written to disk and no temporary folder is created (FR-025).

## Headless contract

`csaf` is on the shared surface (constitution 3.3.1 — Principle VI). It MUST NOT print, prompt,
consult the working folder, write a file, or exit the process (FR-038). Progress is reported through
a caller-supplied callback, exactly as `assessment.analyze` does (FR-047); the terminal layer owns
the output.
