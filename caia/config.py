"""Per-user configuration: the Cisco PSIRT API credentials.

Stored in an OS-appropriate per-user location (not any working folder), readable by later runs
from any folder. Resolution precedence for every setting is: environment variable -> per-user
config file -> built-in default. Standard library only for path/file handling; the file is
owner-only where the OS supports it. See specs/007-decommission-ai-analyzer/contracts/config-file.md.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from caia import ui

APP_DIR_NAME = "caia"
CONFIG_FILE_NAME = "config"

# Keys managed here, mirroring the environment-variable names the app honors.
# The client id is an application identifier, not a secret; the client secret is a secret
# and is handled as one throughout (never echoed, logged, or written outside this file).
CISCO_CLIENT_ID = "CISCO_CLIENT_ID"
CISCO_CLIENT_SECRET = "CISCO_CLIENT_SECRET"
KEYS = (CISCO_CLIENT_ID, CISCO_CLIENT_SECRET)

# Nothing the product manages has a built-in default; an absent setting resolves to "".
# Settings an earlier version managed are not listed here, so they are never read and are
# dropped from the file the next time it is saved (spec 007 FR-018, FR-019).
DEFAULTS = {}


# --------------------------------------------------------------------------- #
# Location
# --------------------------------------------------------------------------- #
def _resolve_base(os_name, platform, environ, home):
    """Return the OS-appropriate per-user base directory (as a string).

    Pure and injectable so the OS logic is testable without patching `os.name` globally
    (which would change pathlib's Path flavour and break on the test host).
    """
    if os_name == "nt":
        return environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
    if platform == "darwin":
        return os.path.join(home, "Library", "Application Support")
    return environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")


def config_dir():
    """OS-appropriate per-user config directory for this tool."""
    base = _resolve_base(os.name, sys.platform, os.environ, str(Path.home()))
    return Path(base) / APP_DIR_NAME


def config_path():
    return config_dir() / CONFIG_FILE_NAME


# --------------------------------------------------------------------------- #
# File load / save
# --------------------------------------------------------------------------- #
def load_file():
    """Read the per-user config file into a dict (KEY=value). Missing file -> {}."""
    result = {}
    try:
        text = config_path().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return result
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        result[key.strip()] = val.strip().strip('"').strip("'")
    return result


def save(values):
    """Write the given settings to the per-user config file with owner-only permissions."""
    directory = config_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = config_path()

    lines = [
        "# Cisco Advisory Impact Analyzer configuration.",
        "# Managed by `caia --config`; you may edit values by hand.",
        "# Environment variables of the same name override every value below:",
        "#   CISCO_CLIENT_ID / CISCO_CLIENT_SECRET  - Cisco PSIRT API access",
    ]
    for key in KEYS:
        val = values.get(key)
        if val is not None and str(val) != "":
            lines.append(f"{key}={val}")
    text = "\n".join(lines) + "\n"

    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    _chmod_600(tmp)
    os.replace(tmp, path)
    _chmod_600(path)
    return path


def _chmod_600(path):
    try:
        os.chmod(path, 0o600)
    except (OSError, NotImplementedError):
        pass  # e.g. Windows without POSIX perms — rely on per-user profile ACLs.


# --------------------------------------------------------------------------- #
# Resolution (env -> file -> default)
# --------------------------------------------------------------------------- #
def resolve(key, file_values=None):
    """Resolve a setting: environment variable, then the config file, then the default."""
    env = os.environ.get(key)
    if env is not None and env.strip():
        return env.strip()
    values = load_file() if file_values is None else file_values
    val = values.get(key)
    if val is not None and str(val).strip():
        return str(val).strip()
    return DEFAULTS.get(key, "")


def load_local_env():
    """Load a `.env` from the current working folder into the environment (best-effort).

    Values are applied with setdefault so real environment variables still win. This keeps the
    automation path convenient without requiring a per-user config.
    """
    env_path = Path.cwd() / ".env"
    try:
        from dotenv import dotenv_values

        for key, val in dotenv_values(env_path).items():
            if val is not None:
                os.environ.setdefault(key, val)
        return
    except ImportError:
        pass
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


# --------------------------------------------------------------------------- #
# Interactive `--config`
# --------------------------------------------------------------------------- #
def _prompt_secret(label, existing_value):
    """Hidden prompt that keeps an existing value on empty input.

    Every prompt is skippable: a user of only one mode must be able to walk past the other
    mode's credentials without inventing one (spec 006 FR-035/FR-036).
    """
    if existing_value:
        ui.plain(f"{label} is already configured " + ui.dim("(hidden)."))
        entered = ui.ask_secret(f"New {label} (press Enter to keep the current one)")
        if not entered:
            ui.secret_captured(label, "")
            return existing_value
    else:
        entered = ui.ask_secret(f"{label} (press Enter to skip)")
    ui.secret_captured(label, entered)
    return entered


def _prompt_visible(label, existing_value):
    """Visible prompt for a non-secret identifier, keeping an existing value on empty."""
    if existing_value:
        ui.plain(f"{label} is already configured: " + ui.bold(existing_value))
        entered = ui.ask(f"New {label} (press Enter to keep the current one)")
        return entered or existing_value
    return ui.ask(f"{label} (press Enter to skip)")


def _verify_cisco(client_id, client_secret, interactive):
    """Check the Cisco credentials before saving. Returns True if they may be saved.

    Three outcomes, deliberately distinguished (spec 006 FR-041..FR-043):
      * accepted   - say so plainly, save
      * rejected   - show Cisco's reason, offer re-entry, do not silently save
      * unreachable- say so distinctly and offer to save unverified, because a proxy
                     outage must never leave a user with correct credentials unable to
                     finish setup

    No message here contains any part of a credential (FR-049).
    """
    from caia import psirt

    ui.plain()
    ui.system("Checking the Cisco credentials ...")
    try:
        psirt.fetch_token(client_id, client_secret)
    except psirt.PsirtAuthError as exc:
        ui.fail(f"Cisco rejected these credentials. {exc}")
        return False
    except psirt.PsirtUnreachableError as exc:
        ui.warn(f"Could not check the credentials: {exc}")
        ui.plain(ui.dim("They have not been shown to be wrong — Cisco simply could not be "
                        "reached. This is usually a proxy or connectivity issue."))
        if not interactive:
            return True
        return ui.confirm("Save them anyway, unverified?", default=True)
    ui.ok("Cisco accepted these credentials.")
    return True


def run_config():
    """Interactively set the Cisco credentials; persist to the per-user config file.

    One linear pass, every prompt skippable, so a user can walk past a value they intend to
    supply later (spec 007 FR-016, FR-017). Settings an earlier version managed are neither
    prompted for nor carried forward: `save` writes only the keys in `KEYS`, so they simply
    disappear from the file (FR-018).
    """
    existing = load_file()
    interactive = sys.stdin.isatty()
    ui.title("Configure Cisco Advisory Impact Analyzer")

    ui.system("Cisco PSIRT API — the source of every verdict.")
    ui.plain(ui.dim("Get your own client ID and secret from https://developer.cisco.com/psirt/"))
    # The client ID names the calling application and is not a secret, so it is echoed:
    # seeing it lets you confirm a paste landed. The secret is never displayed (FR-017).
    cisco_id = _prompt_visible("Cisco client ID", existing.get(CISCO_CLIENT_ID))
    cisco_secret = _prompt_secret("Cisco client secret", existing.get(CISCO_CLIENT_SECRET))

    # Verify only when both values are available for this session (FR-017).
    if cisco_id and cisco_secret:
        if not _verify_cisco(cisco_id, cisco_secret, interactive):
            ui.plain()
            ui.warn("The Cisco credentials were not saved. Re-run "
                    + ui.bold("caia --config") + " to enter them again.")
            path = save({CISCO_CLIENT_ID: existing.get(CISCO_CLIENT_ID, ""),
                         CISCO_CLIENT_SECRET: existing.get(CISCO_CLIENT_SECRET, "")})
            ui.plain(ui.dim(f"Previously saved values were kept in {path}."))
            return 1

    path = save({CISCO_CLIENT_ID: cisco_id, CISCO_CLIENT_SECRET: cisco_secret})
    ui.plain()
    ui.ok("Saved configuration to " + ui.bold(str(path)) + ".")
    if not (cisco_id and cisco_secret):
        ui.plain(ui.dim("Cisco credentials are incomplete, so caia will ask for "
                        "them when you run it."))
    return 0
