# Contract: Per-User Configuration File

**Feature**: [../spec.md](../spec.md) | **Date**: 2026-07-26

Supersedes the configuration contract in
[specs/004-uv-tool-distribution/contracts/config.md](../../004-uv-tool-distribution/contracts/config.md)
for the managed key set only. Location, format, permissions, and resolution order are unchanged.

---

## 1. Location and permissions — unchanged

| Platform | Path |
|---|---|
| Windows | `%APPDATA%\caia\config` |
| macOS | `~/Library/Application Support/caia/config` |
| Linux | `$XDG_CONFIG_HOME/caia/config`, else `~/.config/caia/config` |

Owner-only (`0600`) where the OS supports it; written atomically via a temp file and replace. Always
outside any working folder, so a run from any folder finds it.

## 2. Managed keys

| Key | Managed | Secret | Prompted |
|---|---|---|---|
| `CISCO_CLIENT_ID` | yes | no — echoed so a paste can be confirmed | visibly |
| `CISCO_CLIENT_SECRET` | yes | yes — never echoed or logged | hidden, with capture confirmation |

**No other key is managed.** `FUELIX_API_KEY`, `FUELIX_MODEL`, and `FUELIX_BASE_URL` were managed
before this feature and are not now.

## 3. Resolution order — unchanged

```text
environment variable  →  config file  →  default
```

The defaults map is now empty, so an absent setting resolves to the empty string. A working-folder
`.env` is still loaded for automation, applied with `setdefault` so real environment variables win;
only its AI variables are withdrawn.

## 4. File format

```text
# Cisco Advisory Impact Analyzer configuration.
# Managed by `caia --config`; you may edit values by hand.
# Environment variables of the same name override every value below:
#   CISCO_CLIENT_ID / CISCO_CLIENT_SECRET  - Cisco PSIRT API access
CISCO_CLIENT_ID=<value>
CISCO_CLIENT_SECRET=<value>
```

The comment header is regenerated on every save and must name the current product and only the
surviving overrides (FR-018). Empty values are omitted rather than written blank.

## 5. Behaviour with a file written by an earlier version

Given a file that still contains AI settings:

| Operation | Behaviour |
|---|---|
| Any run reads the file | Managed keys used; unmanaged keys parsed but never requested, so inert |
| Any run encounters unmanaged keys | **No error, no warning, no mention** (FR-019) |
| `caia --config` saves | File is rewritten from the managed key set: obsolete lines disappear, header regenerated, permissions reapplied |
| User never runs `--config` | Obsolete lines remain on disk indefinitely and stay harmless |

There is no migration step, no pruning pass, and no "first run after upgrade" detection. The drop is
a side effect of the save path building its output from the managed key set (research D5).

## 6. Interactive `caia --config`

One linear pass, every prompt skippable:

```text
Configure Cisco Advisory Impact Analyzer
  Cisco PSIRT API — https://developer.cisco.com/psirt/
  Cisco client ID      (visible prompt; existing value shown; Enter keeps it)
  Cisco client secret  (hidden prompt; capture length confirmed; Enter keeps it)
  → verify with Cisco when both values are available for the session
  → save, report the path
```

**Preserved exactly** (FR-017): visible identifier prompt, non-echoing secret prompt with capture
confirmation, skippable prompts, empty input keeps an existing value, verification before saving,
and the three-way outcome — accepted / rejected (show Cisco's reason, do not save) / unreachable
(distinguish from rejection, offer to save unverified). No message may contain any part of a
credential.

**Removed**: the FueliX section — API key prompt, model selection, and the base-URL note in the
completion output.

**Changed**: the screen title now names the current product; the trailing hints mention only Cisco.

## 7. Uninstall disclosure

After a successful uninstall the tool reports where the configuration was left. The wording must
name only credentials the product actually stores (FR-020) — the current text says "API key and
model", which describes the retired mode.
