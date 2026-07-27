# Contract: Canonical Product Copy

**Feature**: [../spec.md](../spec.md) | **Date**: 2026-07-26

FR-023 requires the tagline and one-line description to be used **verbatim** wherever they appear.
No language shares a string across Python, TOML, Markdown, and HTML, so this file is the single
source the copies are taken from and checked against.

---

## 1. The strings

### Product name

```text
Cisco Advisory Impact Analyzer
```

Replaces "Cisco Advisory Impact Agent". The `caia` command, the `caia-cli` distribution name, and
the `xavient/caia-cli` repository name are **unchanged** (FR-021).

### Tagline

```text
Fleet-wide firewall impact analysis, straight from Cisco
```

72 characters including the attribution suffix below — one shorter than the current tagline, so no
banner layout risk at 80 columns.

### Attribution suffix (banner only)

```text
 · TELUS Digital
```

Appended to the tagline **only** on the startup banner, which is how the current banner reads. The
package description, README tagline, and landing-page tagline carry the tagline alone. This
asymmetry is deliberate — do not "fix" it.

### One-line command description

```text
Checks every firewall in your inventory against Cisco's published advisory data, and writes an HTML impact report.
```

## 2. Where each appears

| Surface | Location | String |
|---|---|---|
| Startup banner | `caia/ui.py` → `_NAME` | Product name |
| Startup banner | `caia/ui.py` → `_SLOGAN` | Tagline + attribution suffix |
| Command help | `caia/cli.py` → parser `description` | One-line description |
| Package metadata | `pyproject.toml` → `[project] description` | Tagline |
| Package docstring | `caia/__init__.py` | Product name + tagline (prose) |
| README heading | `README.md` → `<h1>` | Product name |
| README tagline | `README.md` → centred `<strong>` | Tagline |
| Landing page title | `docs/index.html` → `<title>` | Product name |
| Landing page hero | `docs/index.html` → `<h1>` | Product name |
| Landing page tagline | `docs/index.html` → `.tagline` | Tagline (or a hero line consistent with it) |
| Configuration screen | `caia/config.py` → `run_config` title | Product name |
| Configuration file header | `caia/config.py` → `save` | Product name |
| Constitution | `.specify/memory/constitution.md` | Product name — **already done** (v3.0.0) |

## 3. Prohibited content

No surface in the table above may contain (FR-022):

- Any claim of AI-driven, AI-assisted, or agentic analysis
- The word "Agent" as part of the product name
- Any reference to an AI provider or model
- A characterisation of the result as a binary affected/unaffected answer (FR-024) — the product
  returns three verdicts, and Needs review is a third of the point

## 4. Unchanged by this contract

The impact report's own heading and document title remain:

```text
Cisco Advisory Impact Report
```

It carries no AI claim and no "Agent", so it does not track the product's new name (spec
Assumptions). Leave `caia/html_report.py` untouched.

## 5. Verification

The tagline and description each appear the same number of times as rows in the table above, with
identical wording. A search for the old tagline, the old product name, or any AI-provider name
across the product, its documentation, its samples, and its tests returns nothing outside historical
`specs/` and `brds/` records and the constitution's amendment history (SC-005).

Note that `tests/test_banner.py` asserts the product name literally, so the rename has a failing
test until the banner is updated — intentional.
