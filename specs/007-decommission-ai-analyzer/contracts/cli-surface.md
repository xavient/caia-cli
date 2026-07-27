# Contract: Command-Line Surface

**Feature**: [../spec.md](../spec.md) | **Date**: 2026-07-26

The complete `caia` command surface after this feature. This is the tool's public contract with its
users and their scripts; anything not listed here is not offered.

---

## 1. Invocation

```text
caia [--inventory PATH] [--sheet NAME] [--output-dir DIR] [--no-update-check]
caia --config
caia --version | --update | --uninstall [--yes]
caia --help
```

Invoked with no options, `caia` performs the inventory-driven check: it discovers the inventory in
the current folder, asks Cisco which advisories apply to each distinct family/platform/release, and
writes one timestamped HTML report into `./output`.

## 2. Surviving options

| Option | Behaviour | Description shown in help |
|---|---|---|
| `-h`, `--help` | Show options and exit 0 | *(argparse default)* |
| `--version` | Print installed version; best-effort newer-version notice | Print the installed version and check for a newer one |
| `--update` | Reinstall the latest published version via uv | Update to the latest published version via uv |
| `--uninstall` | Remove the uv-installed tool; per-user config is preserved | Remove caia via uv (your saved config is kept) |
| `--config` | Interactive setup for Cisco credentials | **Set your Cisco PSIRT API credentials (stored per-user)** |
| `--yes`, `-y` | Skip the uninstall confirmation | **Skip the uninstall confirmation (for scripted/unattended use)** |
| `--inventory PATH` | Use this inventory file instead of discovering one | Path to an inventory .xlsx (else discovered in the current folder) |
| `--sheet NAME` | Inventory sheet name (default `FW_List`) | Inventory sheet name |
| `--output-dir DIR` | Where to write the report (default `./output`) | Where to write the report (default: ./output in the current folder) |
| `--no-update-check` | Skip the start-of-run check for a newer version | Skip the start-of-run check for a newer version |

**Bolded descriptions change** in this feature (FR-013, FR-014). The rest are unchanged and must
stay unchanged.

**Parser description** (shown under the banner in `--help`):

> Checks every firewall in your inventory against Cisco's published advisory data, and writes an
> HTML impact report.

## 3. Removed options

Each of these was previously accepted and is now refused. The guard matches the option name
**exactly** (research D2); `--url=<value>` is also matched, and the value is never inspected.

| Option | Refusal message |
|---|---|
| `--api` | `--api has been removed. Checking your whole inventory against Cisco's published advisory data is now what caia does by default — just run: caia` |
| `--url` | `--url has been removed. The advisory-driven analysis no longer exists; caia now checks your whole inventory against Cisco's published advisory data. Just run: caia` |
| `--keep-temp` | `--keep-temp has been removed. caia no longer downloads advisory files, so there is nothing to keep.` |
| `--no-keep-temp` | `--no-keep-temp has been removed. caia no longer downloads advisory files, so there is nothing to delete.` |
| `--dry-run` | `--dry-run has been removed. caia no longer offers a preview; every run contacts Cisco and needs your credentials.` |

Message requirements (FR-010): each names the option, states what the product does instead, and is
distinguishable from argparse's generic `unrecognized arguments` text.

## 4. Precedence

**The removed-option guard runs first — before the parser is built, before the banner logic, before
any file is read or any request is made.**

```text
argv
 │
 ├─ contains a removed option?  ──yes──→  print refusal, exit 2, do nothing else
 │
 no
 │
 ▼
banner → parse args → dispatch (--version / --update / --uninstall / --config / run)
```

Consequences, all required by FR-011:

| Command line | Result |
|---|---|
| `caia --api --help` | refusal naming `--api`, exit 2 — **not** help |
| `caia --help --api` | refusal naming `--api`, exit 2 |
| `caia --uninstall --dry-run` | refusal naming `--dry-run`, exit 2 — **does not uninstall** |
| `caia --version --url X` | refusal naming `--url`, exit 2 |
| `caia --api --inventory fw.xlsx` | refusal naming `--api`, exit 2, inventory never loaded |
| `caia --dry` | argparse's generic unrecognised-argument error, exit 2 — **not** a removal message |
| `caia --urls X` | argparse's generic unrecognised-argument error, exit 2 |

When more than one removed option is present, refusing on the first one encountered is sufficient;
the contract does not require listing them all.

## 5. Exit codes

Unchanged from the current tool except that removed options join the argument-error case.

| Code | Meaning |
|---|---|
| `0` | Success (including `--help`, and an update/uninstall that had nothing to do) |
| `1` | User declined a confirmation |
| `2` | Argument error — unrecognised option, invalid combination, **or a removed option** |
| `3` | Version lookup failed (GitHub unreachable or rate-limited) |
| `4` | Update or uninstall failed |
| `130` | Interrupted (Ctrl+C), no traceback |

No new exit code is introduced (research D3).

## 6. Credential requirement

Every invocation that performs the check requires Cisco credentials; there is no offline path.

- Missing credentials → refuse **before any request**, naming which value is absent and directing
  the user to `caia --config` (FR-007). Exit non-zero.
- The refusal must not mention any AI credential, and must not be affected by AI values present in
  the environment or in the configuration file (FR-004, FR-019).

## 7. Environment variables

| Variable | Effect |
|---|---|
| `CISCO_CLIENT_ID`, `CISCO_CLIENT_SECRET` | Override the stored credentials |
| `CAIA_NO_UPDATE_CHECK` | Skip the start-of-run update check |
| `CAIA_NO_BANNER` | Suppress the splash banner |
| `FUELIX_*` | **No effect.** Not read, not reported, not an error |

## 8. Start-of-run update offer

Appears when *all* of: the installed version is out of date, stdin is a TTY, and neither
`--no-update-check` nor `CAIA_NO_UPDATE_CHECK` is set. Which analysis options were supplied is
irrelevant (FR-015, research D4). Answering yes updates and exits; answering no continues.
