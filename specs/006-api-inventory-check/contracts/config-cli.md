# CLI Contract: `caia --config` (extended for Cisco credentials)

## What changes

`caia --config` keeps its single linear pass and gains two prompts. It also loses one
behaviour: the AI service key is no longer mandatory, because a user of `--api` only never
needs one (FR-035, FR-036).

| Setting | Prompt style | Before | After |
| --- | --- | --- | --- |
| AI service key | hidden | prompted; **empty rejected in a retry loop** | prompted; **empty allowed** (skip) |
| AI model | menu | prompted | unchanged |
| Cisco client identifier | **visible** | — | prompted |
| Cisco client secret | hidden + length confirmation | — | prompted |
| AI base URL | not prompted | preserved | unchanged |

The change to the AI key prompt is a deliberate behaviour change, not an oversight: the
current implementation loops until a non-empty value is supplied, which would force a
`--api`-only user to invent one.

## Prompt sequence and rules

1. **AI service key** — hidden. Empty submission skips it. If a value is already saved, say so
   and treat empty as "keep".
2. **AI model** — existing curated menu, unchanged.
3. **Cisco client identifier** — **displayed as entered** (FR-037). It names the calling
   application and is not a secret; showing it lets the user confirm a paste landed. Empty
   skips; empty when a value exists keeps it (FR-040).
4. **Cisco client secret** — **not displayed in readable form** (FR-037). Immediately after
   entry, confirm that a value was captured and how many characters it held, without revealing
   any part of it (FR-038). Empty skips; empty when a value exists keeps it (FR-040).

Every prompt is skippable. Completing the flow having supplied nothing is valid and changes
nothing (FR-035).

Per-keystroke masking is **not** implemented in this feature; the non-echoing prompt is
FR-039's documented fallback. See research Decision 13 for why.

## Verification

Attempted only when **both** Cisco values are available for the session — whether newly
entered or kept from storage. If either is absent, no request is made to Cisco (FR-044).

Three distinct outcomes (FR-041, FR-042, FR-043):

| Outcome | Message intent | Saved? |
| --- | --- | --- |
| **Accepted** | State plainly that the credentials are valid | yes |
| **Rejected** | Surface the reason Cisco gave; offer to enter them again | not without re-entry or explicit choice |
| **Unreachable** | State that Cisco could not be reached — explicitly *not* the same as invalid; offer to save unverified with a warning | yes, if the user chooses |

Distinguishing rejection from unreachability is load-bearing. Collapsing them would present a
proxy outage or blocked egress as "your credentials are invalid", leaving a user holding
correct credentials with no way to finish setup. The run itself re-validates (FR-014), so
saving unverified is safe.

A non-interactive session cannot answer a re-entry prompt; there, a rejection reports and
exits non-zero rather than looping.

## Storage

Saved to the existing per-user configuration file, alongside the AI settings, written with the
same owner-only permissions and the same atomic replace the file already uses (FR-045).
Location is unchanged and remains outside any working folder.

Resolution order for every setting stays as it is today: environment variable, then config
file, then built-in default (FR-046). `caia --config` remains the documented and expected path
for a person; the environment remains available for automation.

## Invariants

- No part of any credential value is displayed, logged, or written anywhere but the config file
  — including in verification success, failure, and warning messages (FR-049, FR-028 of the
  BRD lineage, Principle V).
- Cisco's error text is surfaced without echoing request parameters, since token endpoints
  commonly reflect input back in error bodies.
- Empty or whitespace-only input is treated as "not supplied", never sent to Cisco (FR-047).
- The config file remains hand-editable, and its comment header is updated to mention the new
  keys and that environment variables override them.
- Declining or skipping everything leaves the existing file byte-identical.

## Test-observable assertions

| Assertion | Maps to |
| --- | --- |
| Both Cisco prompts appear in the flow | FR-034, US4 §1 |
| Identifier prompt echoes; secret prompt does not | FR-037, US4 §2 |
| After secret entry, a confirmation states the captured length and contains no fragment of the value | FR-038, SC-017, US4 §3 |
| Empty submission with a saved value leaves it unchanged | FR-040, US4 §4 |
| Valid credentials → explicit "valid" message | FR-041, US4 §5 |
| Rejected credentials → Cisco's reason shown, re-entry offered, values not silently saved | FR-042, US4 §6 |
| Unreachable Cisco → distinct message, save-unverified offered | FR-043, SC-016, US4 §7 |
| Skipped Cisco prompts → zero requests to Cisco | FR-044, US4 §8 |
| Empty AI key accepted; flow completes; advisory-driven mode still usable | FR-035, FR-036, US4 §11 |
| Saved file permissions match the existing config file's | FR-045, Principle V |
| No credential fragment in any emitted message across all three outcomes | FR-049, SC-011 |
