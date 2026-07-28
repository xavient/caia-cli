#!/usr/bin/env bash
#
# Clean-room test of the uv install + run flow in a fresh Docker container.
#
# Spins up a throwaway container with no prior copy of the tool, installs uv, runs the
# documented `uv tool install` command, drops in a sample inventory, and either runs
# automated smoke checks or hands you an interactive shell. Your local .venv, config, and
# credentials never enter the container unless you explicitly mount them.
#
# Usage:
#   tools/install-test.sh                  # automated checks against the current working tree
#   tools/install-test.sh --shell          # install, then drop into a shell for manual testing
#   tools/install-test.sh --live           # install the latest PUBLISHED RELEASE from GitHub
#   tools/install-test.sh --git            # install from git+<repo>@<current-branch>
#   tools/install-test.sh --git main       # install from a specific branch/tag/commit
#   tools/install-test.sh --inventory FILE # use your own .xlsx instead of the generated sample
#   tools/install-test.sh --image python:3.12-slim   # different base image (default 3.9)
#
# Modes are about WHAT gets installed:
#   (default)  the working tree you have right now  -- use this to test unreleased work
#   --live     the latest published GitHub release  -- what a real user gets today
#   --git REF  a specific branch/tag/commit
#
# For a live run you need Cisco PSIRT credentials. Run `caia --config`
# inside the container (--shell mode) and paste them; they live only in that container and
# vanish when it exits, so you re-enter them each run. That is the trade for never having
# host credentials inside a test container.
#
# Requires Docker. Local mode works offline against your tree; the container still needs
# network to fetch uv, to install (in --live/--git mode), and to reach Cisco for a real run.
set -euo pipefail

REPO_URL="https://github.com/xavient/caia-cli"
RELEASES_API="https://api.github.com/repos/xavient/caia-cli/releases/latest"
IMAGE="python:3.9-slim"   # 3.9 is the minimum supported Python — install on the floor
MODE="local"
GIT_REF=""
SHELL_MODE=0
INVENTORY=""

usage() { awk 'NR==1{next} /^#/{sub(/^# ?/,""); print; next} {exit}' "$0"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --live) MODE="live" ;;
    --git)
      MODE="git"
      if [ $# -gt 1 ] && [ "${2#--}" = "$2" ]; then GIT_REF="$2"; shift; fi
      ;;
    --shell) SHELL_MODE=1 ;;
    --inventory) INVENTORY="${2:?--inventory needs a path to an .xlsx}"; shift ;;
    --image) IMAGE="${2:?--image needs a value}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument '$1'" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

command -v docker >/dev/null 2>&1 || { echo "error: Docker is required but not found on PATH." >&2; exit 1; }

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if [ -n "$INVENTORY" ] && [ ! -f "$INVENTORY" ]; then
  echo "error: --inventory file not found: $INVENTORY" >&2; exit 1
fi

# Resolve what uv will install from, and (local mode) stage a clean copy of the tree.
STAGE=""
MOUNT_ARGS=()
case "$MODE" in
  live)
    GIT_REF="$(curl -fsSL "$RELEASES_API" 2>/dev/null \
      | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1 || true)"
    [ -n "$GIT_REF" ] || { echo "error: could not determine the latest release from GitHub." >&2; exit 1; }
    INSTALL_FROM="git+${REPO_URL}@${GIT_REF}"
    echo ">> Mode: live  (latest published release: ${GIT_REF})"
    LOCAL_VERSION="$(cat "$ROOT/VERSION" 2>/dev/null || echo '?')"
    if [ "$GIT_REF" != "$LOCAL_VERSION" ]; then
      echo ">> NOTE: your working tree is ${LOCAL_VERSION}, the latest release is ${GIT_REF}."
      echo ">>       Anything not yet released will be ABSENT in this container."
      echo ">>       To test unreleased work, run without --live."
    fi
    ;;
  git)
    [ -n "$GIT_REF" ] || GIT_REF="$(git -C "$ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)"
    INSTALL_FROM="git+${REPO_URL}@${GIT_REF}"
    echo ">> Mode: git  (uv tool install ... --from ${INSTALL_FROM})"
    echo ">>       Note: this fetches from GitHub, so unpushed local commits are not included."
    ;;
  *)
    STAGE="$(mktemp -d)"
    trap 'rm -rf "$STAGE"' EXIT
    # Copy the working tree minus local/build junk, so the container sees a clean source.
    tar -C "$ROOT" \
      --exclude='./.git' --exclude='./.venv' --exclude='./build' --exclude='./dist' \
      --exclude='./output' --exclude='./inventory' --exclude='./.update-backup' \
      --exclude='*.egg-info' --exclude='__pycache__' \
      -cf - . | tar -C "$STAGE" -xf -
    INSTALL_FROM="/src"
    # Read-write: it's a disposable copy, and setuptools writes egg-info into the tree at build.
    MOUNT_ARGS=(-v "${STAGE}:/src")
    echo ">> Mode: local  (uv tool install ... --from /src  <- current working tree)"
    ;;
esac

# An explicit inventory is mounted read-only, so the container cannot alter your file.
if [ -n "$INVENTORY" ]; then
  INVENTORY_ABS="$(cd "$(dirname "$INVENTORY")" && pwd)/$(basename "$INVENTORY")"
  MOUNT_ARGS+=(-v "${INVENTORY_ABS}:/seed/inventory.xlsx:ro")
  echo ">> Inventory: ${INVENTORY_ABS} (mounted read-only)"
else
  echo ">> Inventory: generated sample (covers every verdict path)"
fi

echo ">> Base image: ${IMAGE}"

# Scripts run inside the container. SETUP is shared; then either the automated CHECKS
# (default) or an interactive SHELL (--shell) is appended and run as one `bash -c`.
SETUP_SCRIPT='
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
echo "== installing prerequisites (curl, git) =="
apt-get update -qq >/dev/null
apt-get install -y -qq curl ca-certificates git >/dev/null

echo "== installing uv =="
curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
export PATH="$HOME/.local/bin:$PATH"
uv --version

echo "== uv tool install (the documented command) =="
uv tool install caia-cli --from "$INSTALL_FROM"

echo "== prepare a working folder with an inventory =="
mkdir -p /work && cd /work
if [ -f /seed/inventory.xlsx ]; then
  cp /seed/inventory.xlsx /work/inventory.xlsx
  echo "using the mounted inventory"
else
  # Synthetic sample. Deliberately exercises every path the inventory-driven check can
  # take, including states a real fleet may not contain (a genuinely clean device, and
  # each Needs-review reason). No real fleet data, so this is safe to keep in the repo.
  uv run --with openpyxl python - <<PY
import openpyxl
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "FW_List"
ws.append(["FirewallName", "Model", "Firewalltype", " IOS version",
           "Priority* (1-High 3-Low)"])
rows = [
    # --- expected Impacted: real release/platform pairs Cisco has advisories for ------
    ("sample-fw-01", "ISA-3000",                            "FTD",  "7.0.1",     1),
    ("sample-fw-02", "ISA-3000",                            "FTD",  "7.0.1",     2),  # dedupe
    ("sample-fw-03", "Cisco Firepower 1010 Threat Defense", "FTD",  "7.4.2.1",   1),
    ("sample-fw-04", "Firepower 2110",                      "ASA",  "9.20(3)7",  2),  # ( ) form
    ("sample-fw-05", "ASA 5525",                            "ASA",  "9.16(4)67", 3),
    ("sample-fw-06", "Cisco Secure Firewall 3130 Threat Defense", "FTD", "7.4.2.3", 1),
    ("sample-fw-07", "Cisco Firepower Threat Defense for VMware", "FTD", "7.4.2.3", 3),
    ("sample-fw-08", "Secure FMC 1600",                     "FMC",  "7.4.2.3",   2),  # no platform
    ("sample-fw-09", "ASAv",                                "ASAv", "9.20(4)",   3),  # ASAv -> ASA
    ("sample-fw-10", "Firepower 4110",                      "ASA",  "9.20(4)7/ASDM 7.22.1", 2),
    ("sample-fw-11", "Cisco Firepower 1120 Threat Defense", "FTD",  "7.4.2.1-30", 2),  # build suffix
    # --- expected Needs review, one per reason ---------------------------------------
    ("sample-fw-12", "ASA 5515",   "ASA",    "9.12(4)67", 3),  # release purged by Cisco
    ("sample-fw-13", "ASA 5515",   "ASA",    "9.18(4)22", 3),  # release not on this model
    ("sample-fw-14", "Widget 9000","ASA",    "9.16(4)67", 2),  # model unmappable
    ("sample-fw-15", "ISA-3000",   "FTD",    "",          1),  # blank release
    ("sample-fw-16", "",           "FTD",    "7.4.2.3",   3),  # blank model
    ("sample-fw-17", "Catalyst 9300","SWITCH","17.9.4",   3),  # family out of scope
    # --- expected Not impacted: a release Cisco knows with no advisories against it ---
    # (may become Impacted later if Cisco publishes one; that is correct behaviour)
    ("sample-fw-18", "Cisco Secure Firewall 3130 Threat Defense", "FTD", "7.6.0", 2),
]
for r in rows:
    ws.append(list(r))
wb.save("inventory.xlsx")
print(f"wrote inventory.xlsx ({len(rows)} firewalls)")
PY
fi
'

CHECK_SCRIPT='
echo "== command is on PATH =="
command -v caia

echo "== --version =="
caia --version

echo "== --help works and advertises no removed option =="
caia --help >/dev/null && echo "help OK"
for opt in --api --url --dry-run --keep-temp --no-keep-temp; do
  caia --help | grep -q -- "$opt" && { echo "FAIL: $opt is still advertised"; exit 1; }
done
echo "no removed options in help OK"

echo "== --erp is advertised and takes a value =="
caia --help | grep -q -- "--erp" || { echo "FAIL: --erp is not advertised"; exit 1; }
if caia --erp --no-update-check 2>/dev/null; then
  echo "FAIL: --erp with no value should have exited non-zero"; exit 1
fi
echo "--erp surface OK"

echo "== a removed option is refused by name, and does not act =="
for opt in --api --url=X --dry-run --keep-temp --no-keep-temp; do
  if caia "$opt" --no-update-check; then
    echo "FAIL: $opt should have exited non-zero"; exit 1
  fi
done
echo "removed-option guard OK (each exited non-zero)"

echo "== a removed option outranks --uninstall (must not uninstall) =="
if caia --uninstall --dry-run --yes; then
  echo "FAIL: expected non-zero and no uninstall"; exit 1
fi
command -v caia >/dev/null || { echo "FAIL: the tool uninstalled itself"; exit 1; }
echo "precedence OK (still installed)"

echo "== no Cisco credentials must exit non-zero and name --config =="
if caia --inventory inventory.xlsx --no-update-check; then
  echo "FAIL: expected non-zero exit with no Cisco credentials"; exit 1
fi
echo "credential gate OK (exited non-zero)"

echo "== a refused run writes no report =="
ls output/impact_report_*.html >/dev/null 2>&1 && { echo "FAIL: a refused run must not write a report"; exit 1; }
echo "no-report-on-refusal OK"

echo
echo "ALL CHECKS PASSED"
'

# --shell: after setup, hand control to an interactive bash (fresh shell, no set -e) so the
# credential gates and other non-zero exits do not kill your session. You land in /work.
SHELL_SCRIPT='
echo
echo "======================================================================"
echo "  Ready: caia is installed, and /work has an inventory.xlsx."
echo
echo "  Offline checks (no credentials needed):"
echo "    caia --version"
echo "    caia --help                                        # --erp is listed"
echo "    caia --inventory inventory.xlsx --no-update-check   # refuses: no credentials"
echo
echo "  Live checks (need Cisco PSIRT credentials):"
echo "    caia --config      # paste the Cisco client ID + secret"
echo
echo "    # 1. whole-fleet report — press Enter at the bundle prompt"
echo "    caia --inventory inventory.xlsx --no-update-check"
echo
echo "    # 2. bundle-scoped report — one row per advisory in the bundle"
echo "    caia --inventory inventory.xlsx --no-update-check \\"
echo "         --erp ERP-75736"
echo
echo "    # 3. the failure paths (each writes NO report)"
echo "    caia --inventory inventory.xlsx --no-update-check --erp nonsense   # exits 2"
echo "    caia --inventory inventory.xlsx --no-update-check --erp ERP-00000  # exits 1"
echo
echo "    ls -l output/    # impact_report_<date>.html vs impact_report_ERP-75736_<date>.html"
echo
echo "  Note: the credential gate fires before bundle validation, so --erp failures"
echo "  only show their own exit codes once credentials are configured."
echo
echo "  Credentials you enter live only in this container and vanish on exit."
echo "  Type  exit  to leave (the container is discarded)."
echo "======================================================================"
echo
exec bash
'

# The ${arr[@]+"${arr[@]}"} guard keeps an empty MOUNT_ARGS (git/live mode without an
# explicit inventory) from tripping `set -u` on bash 3.2 (macOS's default).
if [ "$SHELL_MODE" = "1" ]; then
  echo ">> Interactive shell mode (type 'exit' to tear down the container)."
  docker run --rm -it ${MOUNT_ARGS[@]+"${MOUNT_ARGS[@]}"} -e INSTALL_FROM="$INSTALL_FROM" \
    "$IMAGE" bash -c "${SETUP_SCRIPT}${SHELL_SCRIPT}"
else
  docker run --rm ${MOUNT_ARGS[@]+"${MOUNT_ARGS[@]}"} -e INSTALL_FROM="$INSTALL_FROM" \
    "$IMAGE" bash -c "${SETUP_SCRIPT}${CHECK_SCRIPT}"
  echo
  echo ">> install-test succeeded (${MODE} mode, ${IMAGE})."
fi
