# Data Model: Decommission the FueliX AI Analyzer

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-07-26

This feature removes far more data structures than it changes. The section that matters most is the
second one — the entities that must **not** change — because behavioural equivalence (FR-006) is
the constraint most at risk during a deletion that runs through shared code.

---

## 1. Entities that change

### Per-user configuration record

The stored settings the product manages, in an OS-appropriate per-user location outside any working
folder. Format is unchanged (`KEY=value` lines, `#` comments, owner-only permissions); only the
managed key set shrinks. Full format in [contracts/config-file.md](./contracts/config-file.md).

| Field | Before | After | Notes |
|---|---|---|---|
| `CISCO_CLIENT_ID` | managed | **managed** | not a secret; prompted visibly |
| `CISCO_CLIENT_SECRET` | managed | **managed** | secret; never echoed or logged |
| `FUELIX_API_KEY` | managed | *unmanaged* | ignored on read; dropped on next save |
| `FUELIX_MODEL` | managed | *unmanaged* | ignored on read; dropped on next save |
| `FUELIX_BASE_URL` | managed | *unmanaged* | ignored on read; dropped on next save |

**Validation rules**

- A value is resolved as: environment variable → config file → default. Unchanged.
- The defaults map becomes empty; an absent setting resolves to the empty string.
- Both Cisco values are optional at configuration time (prompts stay skippable) and required at run
  time (FR-007 refuses, naming what is missing).
- Unmanaged keys present in the file are neither an error nor a warning (FR-019).

**Lifecycle**

```text
written by an older version   ─┐
                               ├─→ read: managed keys used, unmanaged keys inert
                               └─→ saved by --config: file rewritten from the managed
                                    key set only; unmanaged keys disappear, permissions
                                    and comment header regenerated
```

There is no migration step and no pruning pass. The drop is a side effect of `save()` building its
output from the managed key set, not a dedicated operation.

### Removed-option registry

New. A fixed mapping from a withdrawn option name to the explanation shown when someone uses it.
Consulted by the guard before argument parsing (research D1); it is a constant, not persisted state.

| Attribute | Description |
|---|---|
| Option name | Exact spelling, e.g. `--dry-run`. Matched exactly; abbreviations are not members (research D2) |
| Replacement guidance | What the product does instead, stated in the refusal |

Members: `--api`, `--url`, `--keep-temp`, `--no-keep-temp`, `--dry-run`. Messages are specified in
[contracts/cli-surface.md](./contracts/cli-surface.md).

### Canonical product copy

Not runtime data, but it has exactly one authoritative value per string and multiple copies that
must agree, which is what makes it worth modelling. Defined in
[contracts/product-copy.md](./contracts/product-copy.md).

| String | Authoritative value | Appears on |
|---|---|---|
| Product name | Cisco Advisory Impact Analyzer | banner, README, landing page, constitution, config header |
| Tagline | Fleet-wide firewall impact analysis, straight from Cisco | banner (with attribution suffix), package metadata, README, landing page |
| One-line description | Checks every firewall in your inventory against Cisco's published advisory data, and writes an HTML impact report. | command help |

---

## 2. Entities that must NOT change

These carry the surviving check's behaviour. FR-006 forbids any observable change to them, and
SC-003 measures it. They are listed here so a reviewer can check the diff against a stated
expectation rather than an impression.

| Entity | Owner | Why it is at risk |
|---|---|---|
| **Device record** (name, model, family, version, priority, raw column map) | `inventory.load_inventory` | The same module loses `build_combos`/`expand_combo_ids`; the loader sits next to them |
| **Check tuple** (os_type, alias, release) | `matching.build_checks` | The module has a parameter removed (research D6); anything beyond that is out of scope |
| **Verdict** (Impacted / Not impacted / Needs review) | `matching.verdict_from_outcome` | Principle IV governs it; untouched by this feature |
| **Reason** (kind + human-readable detail) | `matching` | Reason text appears in the report; a reworded reason is an observable change |
| **Advisory record** (id, title, severity, CVEs, first fixed, URL) | `psirt.Client` | Untouched; only the module docstring changes |
| **Run summary** (generated-at, inventory file, device count, per-verdict counts, partial cause) | `analyzer._build_summary` | Lives in the file being halved |
| **Impact report** (structure, styling, filter/sort behaviour, coverage disclosure) | `html_report` | Untouched; its heading stays "Cisco Advisory Impact Report" (spec Assumptions) |

**Deleted entirely** (no consumer survives): the advisory extraction record (id, title, vulnerable
products, not-vulnerable products, affected versions) from `cisco.py`; the inventory combo (id,
model, family, version, count) and its id→names map from `inventory.py`; the AI assessment result
(category, impacted combo ids, summary, reasoning) from `fuelix.py`; the spreadsheet report row
(advisory id, description, assessment) from `report.py`.

---

## 3. State transitions

Only one flow in this feature has states worth drawing: what a user meets after upgrading.

```text
                    ┌──────────────────────────────────────────┐
  upgrade to 4.0.0  │ config holds Cisco creds                 │──→ `caia` runs normally
        ─────────→  │ config holds only obsolete AI settings   │──→ refuses, names the missing
                    │ config absent                            │    Cisco credential, points at
                    │                                          │    `caia --config`
                    └──────────────────────────────────────────┘
                                      │
                    runs an old command line (`--api`, `--url`, …)
                                      │
                                      ▼
                    refusal naming the option, exit 2, nothing else happens
```

No state is persisted about the upgrade itself: the product does not record that it once had
another mode, and does not detect "first run after upgrade". The refusal messages are the entire
migration mechanism.
