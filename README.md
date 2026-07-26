<p align="center">
  <img src="docs/TELUS_Digital_logo.png" alt="TELUS Digital" width="360">
</p>

<h1 align="center">Cisco Advisory Impact Agent</h1>

<p align="center"><strong>Agentic firewall impact analysis for Cisco security advisories</strong></p>

---

Paste a Cisco **Event Response (ERP)** link and get back a spreadsheet telling you
**which of your firewalls are affected**.

Behind the scenes it finds every security advisory referenced by the ERP, downloads each
advisory's official data (CSAF), and uses AI (via **FueliX**) to compare the affected
products and software releases against **your firewall inventory**. The result is a
timestamped Excel file listing, per advisory, the impacted firewalls.

Installed as a **[uv](https://docs.astral.sh/uv/) tool**: one install command, then a single
`caia` command you can run from any folder. Works on **macOS,
Windows, and Linux**.

---

## Before you start — what you need

| # | Requirement | How to get it |
| - | ----------- | ------------- |
| 1 | **uv** (recommended) — or just **Python 3.9+** | It manages Python for you. Not sure if you have it? See [Get uv](#get-uv) below — check first, install only if needed. Can't install uv? See [Install without uv](#install-without-uv-python-only) — you only need Python. |
| 2 | **Git** | The uv install command below pulls the tool straight from GitHub, so Git must be installed first. Not sure if you have it? See [Get Git](#get-git) below. |
| 3 | **A FueliX API key** — for advisory mode | Get yours from <https://dev.fuelix.ai> — each person needs their own (steps below). |
| 4 | **Cisco PSIRT API credentials** — for inventory mode (`--api`) | A client ID and client secret from <https://developer.cisco.com/psirt/> — each person needs their own. |
| 5 | **Your firewall inventory** as an Excel `.xlsx` file in the folder you run from | You build this yourself (format below). |
| 6 | **Internet access** to `sec.cloudapps.cisco.com` and `api.fuelix.ai`, plus `apix.cisco.com` and `id.cisco.com` for `--api` | Usually already available; corporate proxies can block these. |

> Every credential is stored once, per user, via `caia --config`. You only need the ones
> for the mode you use: **advisory mode** needs the FueliX key, **inventory mode** needs the
> Cisco credentials. Each mode refuses to run without its own, and points you at `--config`.

### Get uv

First check whether uv is already installed — then install it only if it isn't.

**1. Check if it's installed.** Works the same on macOS, Windows, and Linux — it prints a
version number if uv is there, or says `command not found` (macOS/Linux) / errors (Windows)
if it isn't:

```bash
uv --version
```

**2. Not installed? Install it** for your operating system:

- **macOS / Linux** — official standalone installer (no admin/root needed):

  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

- **Windows** — official standalone installer, run in **PowerShell**:

  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

Prefer a package manager? Use `brew install uv` (macOS); `winget install --id=astral-sh.uv -e`
or `scoop install main/uv` (Windows); or `pipx install uv` / `pip install uv` (any OS).

After installing, open a **new** terminal and re-run `uv --version` to confirm. More methods
and details: <https://docs.astral.sh/uv/getting-started/installation/>.

### Get Git

The install command below (`uv tool install ... --from git+https://...`) fetches the tool
straight from GitHub, so **Git** needs to be installed first — uv uses it under the hood.

**1. Check if it's installed:**

```bash
git --version
```

**2. Not installed? Install it** for your operating system:

- **macOS** — running `git --version` with no Git installed prompts you to install the Xcode
  Command Line Tools (which include Git); accept that prompt. Or use Homebrew:
  `brew install git`.

- **Windows** — download the official installer from
  <https://git-scm.com/download/win>, or:

  ```powershell
  winget install --id Git.Git -e --source winget
  ```

- **Linux** — install via your distro's package manager, e.g.:

  ```bash
  sudo apt-get update && sudo apt-get install -y git
  ```

After installing, open a **new** terminal and re-run `git --version` to confirm. More details:
<https://git-scm.com/downloads>.

### Inventory format

Your inventory `.xlsx` must have a sheet named **`FW_List`** with these columns (header
names can vary slightly — matching is flexible):

| FirewallName | Model | Firewalltype | IOS version | Priority |
| ------------ | ----- | ------------ | ----------- | -------- |
| FWLOC1-001 | ISA-3000 | FTD | 7.4.2 | 2 |
| FWLOC3-004 | ASA 5506 | ASA | 9.16(4)67 | 1 |

`Firewalltype` should be `FTD`, `ASA`, or `ASAv`. Put the file in whatever folder you plan to
run the tool from; the report is written to an `output/` folder next to it.

---

## Install (one time)

With `uv` on your machine, install the tool straight from GitHub:

```bash
uv tool install caia-cli --from git+https://github.com/xavient/caia-cli
```

This puts a single **`caia`** command on your PATH. There is no
repository to clone and no virtual environment to create or activate.

> **Upgrading from the old name?** Before version 3.0.0 the tool installed as
> `cisco-advisory-impact-agent`. Both own the `caia` command, so remove the old one first — then
> run the install above:
>
> ```bash
> uv tool uninstall cisco-advisory-impact-agent
> ```
>
> Your saved credentials are stored outside the tool and are **not** touched by this, so there's
> no need to re-run `--config`. Note that `caia --update` cannot make this jump for you: the
> distribution name changed, so an old install has to be replaced with the command above.

Then set your FueliX API key once (stored per-user, used from any folder):

```bash
caia --config
```

`--config` asks for your API key (typing is hidden) and lets you pick the AI model from a short
list (default `claude-sonnet-5`). The values are saved to a per-user config file — see
[Configuration](#configuration-your-api-key) below.

---

## Install without uv (Python only)

If you **can't install uv** (e.g. a locked-down machine), you can install and run the tool with
just **Python 3.9 or newer** — the `venv` and `pip` modules that ship with Python. No admin
rights and no extra tools are needed.

**1. Get the code.** On the GitHub page, click the green **`Code`** button → **Download ZIP**,
and unzip it. (Or `git clone` the repo.) Open a terminal **inside** the unzipped folder.

**2. Create an isolated environment and install the tool into it:**

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install .
```

This installs the `caia` command **inside that environment**. From then
on it behaves exactly like the uv install — use it as described in [Run it](#run-it) and
[Configuration](#configuration-your-api-key) (`caia --config`, then
`caia` from your inventory folder).

**Notes for this path:**

- **Activate first, every session.** In each new terminal, re-run the activation command
  (`source .venv/bin/activate` on macOS/Linux, `.venv\Scripts\Activate.ps1` on Windows) before
  using the command. If you don't want to activate, call it by full path — e.g.
  `.venv/bin/caia` — or run `python -m caia.cli`.
- **Updating is manual here.** `--update` is uv-specific and will report that uv wasn't found. To
  update, download the newer ZIP and re-run `python -m pip install .` in your environment. Pass
  `--no-update-check` to skip the start-of-run version check.
- Everything else — `--config`, inventory discovery, the `output/` folder, `--dry-run`, and the
  analysis itself — works identically to the uv install.

---

## Run it

There are **two modes**, and they answer opposite questions. Pick the one that matches what
you're asking:

| | Advisory mode (default) | Inventory mode (`--api`) |
| --- | --- | --- |
| **Question** | "Given this advisory, which of my firewalls are affected?" | "Given my inventory, which firewalls are vulnerable right now, and to what?" |
| **You supply** | An ERP or advisory link | Nothing but the inventory |
| **Answer comes from** | AI reading the advisory's text | Cisco's own published data — no AI |
| **Output** | `analysis_output_<timestamp>.xlsx` | `impact_report_<timestamp>.html` |
| **Needs** | FueliX API key | Cisco PSIRT client ID + secret |

The output formats differ because the reports are read differently. The spreadsheet is one
row per advisory, which suits a per-advisory review. The HTML report is one row per firewall
with clickable advisory links, collapsible detail and filtering — which is what a
fleet-wide worklist needs, and what a spreadsheet handles badly once a single device has
dozens of advisories against it.

### Inventory mode — check everything at once

`cd` into the folder holding your inventory, then:

```bash
caia --api
```

No link needed. The tool asks Cisco which published advisories apply to each firewall's
software release on its exact hardware model, then writes
**`impact_report_<date>_<time>.html`** into the **`output`** folder. Open it in any browser.

Every firewall gets exactly one status:

| Status | Meaning |
| ------ | ------- |
| **Impacted** | Cisco lists at least one advisory for that release on that model. The report shows each advisory's severity, its CVEs, a link to Cisco, and **the release that fixes it**. |
| **Not impacted** | Cisco confirmed it recognises both the release *and* the model, and lists no advisories. |
| **Needs review** | No trustworthy answer was possible — and the report says why. Never a claim of safety. |

**`Needs review` is the one to pay attention to.** It usually means the inventory disagrees
with Cisco's data — a release Cisco has retired as end-of-support, or a model/release pair
Cisco never shipped (e.g. ASA 9.18 on 5500-X hardware). The tool names which, so the row
becomes a data-quality fix rather than a mystery. A device that could not be checked is
never reported as safe.

Two limits are stated in every report, and worth knowing up front:

- Cisco's data holds **no advisories published before January 2022** for ASA, FMC, FTD and
  FXOS. An `Impacted` list is not exhaustive, and `Not impacted` is narrower than it looks.
- A verdict does **not** know whether a vulnerable feature is switched on. `Impacted` means
  "listed as affected", not "exploitable".

A run paces itself to stay inside Cisco's request quota, so a large inventory takes a few
minutes; progress is printed as it goes. Add `--dry-run` to see exactly what would be asked
without contacting Cisco at all.

### Advisory mode — check one advisory

`cd` into the folder that holds your inventory `.xlsx`, then:

```bash
caia
```

The tool finds your inventory in that folder (if there's more than one candidate, it lists them
and lets you pick), then **prompts for the Cisco ERP link**, for example:

```
https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736
```

(A single advisory link — `.../CiscoSecurityAdvisory/cisco-sa-...` — also works.)

After you confirm, it analyzes each advisory against your inventory and writes a file named
**`analysis_output_<date>_<time>.xlsx`** into an **`output`** folder inside your current folder
(created automatically). Each run adds a new timestamped file, so previous reports are kept.

Press **Ctrl+C** at any time to cancel cleanly.

### Understanding the output

The spreadsheet has three columns:

| Column | What it means |
| ------ | ------------- |
| **Vendor Advisory#** | the advisory id (e.g. `cisco-sa-...`) |
| **Effected Product Description** | a short summary of the affected products |
| **Expected Assessment** | the impacted firewalls (one `FirewallName` per line), or `Indeterminate` / `Not Affected` |

- **A list of firewall names** — those devices match the affected product and software
  release; review them.
- **`Not Affected`** — the advisory applies to ASA/FTD, but none of your devices are on an
  affected release.
- **`Indeterminate`** — impact can't be decided from the inventory alone. Usually because
  it depends on runtime configuration you don't track (High Availability, VPN/SAML, file
  policy, Snort settings, …) or because it only affects products you don't have (FMC,
  cdFMC, SCC, Snort). These need a manual look.

---

## Keeping it up to date

New releases improve the advisory-matching logic, so it's worth staying current:

```bash
caia --version   # print your version; note if a newer one exists
caia --update    # update to the latest release via uv
```

`--update` checks the latest published release and, if newer, reinstalls the tool with `uv`
(pinned to that release). When you start a normal run and a newer version is available, the tool
also offers to update first — answer **yes** to update (it then asks you to re-run) or **no** to
continue on your current version. The version check is best-effort and time-bounded, so it never
blocks a run; skip it with `--no-update-check` or `CAIA_NO_UPDATE_CHECK=1`.

> On Windows, the running command can't overwrite itself while it's open. If an in-place update
> reports the file is in use, close the terminal and run the `uv tool install … --force` command
> it prints from a fresh shell.

---

## Uninstall

Remove the tool the same way it was installed — with one command:

```bash
caia --uninstall          # asks you to confirm first
caia --uninstall --yes    # skip the prompt (for scripts / fleet cleanup)
```

This removes the `caia` command and its uv-managed environment. **Your saved settings are kept** —
the per-user config file (see [Configuration](#configuration-your-api-key) for its exact location)
is never touched, so your API key is preserved; on success the tool prints the path and you can
delete that file yourself if you want it gone.

- `--uninstall` is uv-specific. If you installed [without uv](#install-without-uv-python-only), it
  reports there's nothing to uninstall — remove it with the Python tooling you used
  (e.g. `pip uninstall caia-cli`).
- If uv can't be found, it prints the exact manual command: `uv tool uninstall caia-cli`.
- On Windows, if the running command can't remove itself, close the terminal and run that manual
  command from a fresh shell.
- The exit status is script-friendly: `0` once the tool is gone (including when it was already not
  installed), non-zero when action is still needed (declined, uv missing, or removal failed).

---

## Configuration (your API keys)

`caia --config` stores your settings in a per-user file, so every run
in any folder can find them:

| OS | Config file |
| -- | ----------- |
| macOS | `~/Library/Application Support/caia/config` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/caia/config` |
| Windows | `%APPDATA%\caia\config` |

The file is `KEY=value` and looks like this (you may edit it by hand):

```
FUELIX_API_KEY=your-key-here
FUELIX_MODEL=claude-sonnet-5
FUELIX_BASE_URL=https://api.fuelix.ai/v1
CISCO_CLIENT_ID=your-cisco-client-id
CISCO_CLIENT_SECRET=your-cisco-client-secret
```

- **`FUELIX_API_KEY`** — your personal key from the Dev Portal (steps below). Needed by
  advisory mode only.
- **`FUELIX_MODEL`** (optional) — chosen from a menu during `--config`; default `claude-sonnet-5`.
- **`FUELIX_BASE_URL`** (optional) — the API endpoint; **not** prompted by `--config`. Change it
  only by editing the file or setting the environment variable, and only if told to.
- **`CISCO_CLIENT_ID`** / **`CISCO_CLIENT_SECRET`** — your personal Cisco PSIRT API
  credentials (steps below). Needed by inventory mode (`--api`) only.

`--config` walks through everything in one pass and **every prompt is skippable** — press
Enter to leave a value alone. If you only ever use one mode, you never have to invent a
credential for the other. Each mode checks only its own credentials at run time.

Two details of the Cisco prompts worth knowing:

- The **client ID is shown as you type or paste it** (it identifies the application; it isn't
  a secret), while the **client secret is never displayed**. After you enter the secret the
  tool confirms *how many characters* it captured — so a truncated paste is obvious without
  the value ever appearing on screen.
- `--config` then **checks the credentials against Cisco** before saving and tells you
  whether they work. If Cisco rejects them you see Cisco's own reason and nothing is saved.
  If Cisco simply can't be reached — a proxy or connectivity problem — it says so plainly and
  offers to save them unverified, so an outage never blocks setup.

Precedence for every setting is **environment variable → config file → built-in default**, so
the same names in the environment still work for automation. On macOS/Linux the config file is
created owner-only (`chmod 600`). Keep it private — it contains your keys.

### Getting your Cisco PSIRT API credentials

1. Go to **<https://developer.cisco.com/psirt/>** and sign in with your Cisco account.
2. Register an application to get a **client ID** and **client secret** for the openVuln API.
3. Copy both, and paste them when `caia --config` asks.

Each person uses **their own** credentials — don't share them.

### Getting your FueliX API key

1. Go to **<https://dev.fuelix.ai>** and log in.
2. You should already have a **Default** project. Click its **`...`** menu, then **View**.
3. Under **API keys**, a key should already be listed. **Copy** it.
4. Paste it when `caia --config` asks for it.

Each person uses **their own** key — don't share keys.

---

## Troubleshooting

- **`caia: command not found`** — the tool's bin directory isn't on
  your PATH. Run `uv tool update-shell` (or restart your terminal), or check
  `uv tool list`.
- **`No FueliX API key is configured`** — run `caia --config` to set
  your key, or export `FUELIX_API_KEY`.
- **`No valid inventory .xlsx found`** — run the tool from the folder that holds your inventory
  `.xlsx` (sheet `FW_List`), or pass `--inventory PATH`.
- **`--update` says uv wasn't found** — uv isn't on the tool's PATH. Re-run the
  `uv tool install … --from git+…` command from a shell where `uv` works.
- **Everything comes back `Indeterminate`** — either the advisories are genuinely
  config-dependent / FMC-only, or the tool couldn't reach `sec.cloudapps.cisco.com`. Run with
  `--dry-run` to see what was downloaded without calling the AI.
- **`FueliX API error` (4xx)** — check your API key is correct and that `FUELIX_MODEL` is a
  model your org has enabled (in the FueliX Dev Portal, <https://dev.fuelix.ai>).

---

## Advanced / automation

The analysis is fully flag-driven for scripting — supplying an input skips its prompt, and a
fully-specified run has no prompts at all (no update offer, no confirmation):

| Flag | Purpose |
| ---- | ------- |
| `--url <URL>` | supply the ERP/advisory URL instead of being prompted |
| `--inventory <PATH>` | use a specific inventory file, bypassing folder discovery |
| `--sheet <NAME>` | inventory sheet name (default `FW_List`) |
| `--output-dir <DIR>` | where to write the report (default: `./output`) |
| `--dry-run` | run everything **without** calling the AI (no API key needed) — handy to test setup |
| `--no-keep-temp` | delete the downloaded CSAF files when finished |
| `--no-update-check` | skip the start-of-run version check |

On startup the tool prints a splash banner. It is shown only on an interactive terminal, so
piped or redirected output (e.g. `caia --version > file`) stays clean; set `CAIA_NO_BANNER=1`
to suppress it everywhere.

---

## For maintainers

<details>
<summary>How it works & how to hand it out</summary>

**Package layout** (`caia/`)

| Module | Responsibility |
| ------ | -------------- |
| `cli.py` | single entry point; dispatches `--help`/`--version`/`--update`/`--uninstall`/`--config` and the run |
| `analyzer.py` | run flow + interactive prompts (working-folder inventory + `output/`) |
| `cisco.py` | fetch ERP/CSAF, discover advisories, extract sections + affected versions |
| `inventory.py` | read the inventory, collapse it into distinct model/type/version combos |
| `fuelix.py` | OpenAI-compatible FueliX client + per-advisory assessment |
| `report.py` | write the styled Excel report |
| `config.py` | per-user configuration (paths, precedence, `--config`) |
| `version.py` | installed version, GitHub release discovery, uv-based update |
| `ui.py` | terminal colors + prompts (no dependencies) |

The version is single-sourced from the committed `VERSION` file into the package metadata and
reported at runtime via `importlib.metadata`. To keep the AI prompt small and reliable, the
inventory rows are collapsed into distinct `(model, type, version)` combos; the AI returns which
combos are impacted and the tool expands them back into firewall names.

**Handing it to teammates:** point them at the install command above. Each teammate supplies
their own API key (`--config`) and inventory.

**Local development:** install from a checkout with `uv tool install --from . caia-cli --force`, and run the tests with `python -m unittest discover -s tests`. See `CONTRIBUTING.md` for the release process.

</details>
