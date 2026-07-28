"""Single command-line entry point for the Cisco Advisory Impact Analyzer.

Installed as the `caia` console script (see pyproject.toml). Refuses any withdrawn option
first (see `refuse_removed_options`), then dispatches
`--help`/`--version`/`--update`/`--uninstall`/`--config` and, with no other flag, the
inventory-driven check. Ctrl+C anywhere exits 130 with no traceback (Constitution III).
"""

from __future__ import annotations

import argparse
import os
import sys

from caia import analyzer, config, ui, version


# Options this tool used to accept, with what to do instead. Checked before the parser is
# built, because argparse gives `--help` precedence over a merely-absent option: with `--api`
# simply removed, `caia --api --help` would print help and exit 0, and
# `caia --uninstall --dry-run` would really uninstall. A withdrawn option must outrank
# everything else so a stale command line can never trigger an unintended action
# (spec 007 FR-010, FR-011; research D1).
_RUN_INSTEAD = "Just run: " + "caia"
REMOVED_OPTIONS = {
    "--api": ("Checking your whole inventory against Cisco's published advisory data is now "
              "what caia does by default. " + _RUN_INSTEAD),
    "--url": ("The advisory-driven analysis no longer exists; caia now checks your whole "
              "inventory against Cisco's published advisory data. " + _RUN_INSTEAD),
    "--keep-temp": "caia no longer downloads advisory files, so there is nothing to keep.",
    "--no-keep-temp": "caia no longer downloads advisory files, so there is nothing to delete.",
    "--dry-run": ("caia no longer offers a preview; every run contacts Cisco and needs your "
                  "credentials."),
}


def refuse_removed_options(argv):
    """Refuse a withdrawn option before anything else happens. Returns an exit code or None.

    Matching is exact — including the `--url=VALUE` form — so an abbreviation or misspelling
    such as `--dry` still reaches argparse and gets the ordinary unrecognised-argument error.
    That keeps this message meaningful: it appears only for options that genuinely existed
    (spec 007 FR-012; research D2). The exit status is argparse's own for an argument error,
    since that is what this is (FR-010; research D3).
    """
    for arg in argv:
        name = arg.split("=", 1)[0] if arg.startswith("--") and "=" in arg else arg
        guidance = REMOVED_OPTIONS.get(name)
        if guidance is None:
            continue
        ui.fail(f"{name} has been removed.")
        ui.plain(ui.dim(guidance))
        return 2
    return None


class _Parser(argparse.ArgumentParser):
    """ArgumentParser whose `--help` omits the `usage:` synopsis.

    Every flag is already spelled out under the options section, and the splash banner sits
    above it, so the compact synopsis is pure duplication in `--help`. Argument *errors* still
    print usage (via the unchanged `format_usage()`), where it's the only hint offered.
    """

    def format_help(self):
        # argparse's own format_help(), minus the leading formatter.add_usage(...) call.
        formatter = self._get_formatter()
        formatter.add_text(self.description)
        for group in self._action_groups:
            formatter.start_section(group.title)
            formatter.add_text(group.description)
            formatter.add_arguments(group._group_actions)
            formatter.end_section()
        formatter.add_text(self.epilog)
        return formatter.format_help()

    def error(self, message):
        # On a bad argument, show the error in red first (right below the splash), then the
        # same options list as --help. Exit code stays 2 (argparse's convention) for scripts.
        # Output goes to stdout, like the banner and the rest of the app, so it reliably lands
        # after the hero rather than racing the banner on a separate stream.
        ui.plain(ui.red(f"{self.prog}: error: {message}"))
        ui.plain()
        self.print_help()
        raise SystemExit(2)


def build_parser():
    ap = _Parser(
        prog="caia",
        description="Checks a Cisco advisory bundle (ERP) against your firewall "
                    "inventory and writes an HTML impact report naming the devices "
                    "and software releases it impacts.",
    )
    # Mode flags (handled in precedence order; not combined).
    ap.add_argument("--version", action="store_true",
                    help="Print the installed version and check for a newer one")
    ap.add_argument("--update", action="store_true",
                    help="Update to the latest published version via uv")
    ap.add_argument("--uninstall", action="store_true",
                    help="Remove caia via uv (your saved config is kept)")
    ap.add_argument("--config", dest="do_config", action="store_true",
                    help="Set your Cisco PSIRT API credentials (stored per-user)")
    ap.add_argument("--yes", "-y", dest="yes", action="store_true",
                    help="Skip the uninstall confirmation (for scripted/unattended use)")
    # Analysis flags (a supplied flag skips its interactive prompt).
    ap.add_argument("--inventory",
                    help="Path to an inventory .xlsx (else discovered in the current folder)")
    ap.add_argument("--sheet", default="FW_List", help="Inventory sheet name")
    ap.add_argument("--erp", dest="erp", default=None, metavar="URL|ERP-#####",
                    help="Scope the report to one Cisco advisory bundle, one row per "
                         "advisory (else you are asked; press Enter to skip)")
    ap.add_argument("--output-dir", dest="output_dir", default=None,
                    help="Where to write the report (default: ./output in the current folder)")
    ap.add_argument("--no-update-check", dest="no_update_check", action="store_true",
                    help="Skip the start-of-run check for a newer version")
    return ap


def _dispatch(argv):
    args = build_parser().parse_args(argv)
    if args.version:
        return cmd_version()
    if args.update:
        return cmd_update()
    if args.uninstall:
        return cmd_uninstall(args)
    if args.do_config:
        return config.run_config()
    return cmd_run(args)


# --------------------------------------------------------------------------- #
# --version
# --------------------------------------------------------------------------- #
def cmd_version():
    installed = version.read_installed_version() or "unknown"
    ui.plain(installed)
    newer = version.passive_check(timeout=2)  # best-effort, ~2s bound (FR-006, SC-008)
    if newer:
        ui.info(f"A newer version ({ui.bold(newer)}) is available. "
                "Update with: " + ui.bold("caia --update"))
    return 0


# --------------------------------------------------------------------------- #
# --update
# --------------------------------------------------------------------------- #
def cmd_update():
    result = version.check_update()
    installed = result["installed"] or "unknown"
    status = result["status"]

    if status == "latest_unknown":
        ui.fail("Could not determine the latest version (GitHub unreachable or rate-limited).")
        ui.plain(ui.dim(f"Check your connection/proxy and try again. Installed: {installed}"))
        return 3
    if status == "up_to_date":
        ui.ok(f"Already up to date ({installed}).")
        return 0
    if status == "ahead":
        ui.ok(f"Installed {installed} is ahead of latest {result['latest']}; nothing to do.")
        return 0

    tag = result["latest"]
    ui.system(f"Update available: {ui.bold(installed)} {ui.dim('->')} {ui.bold(tag)}")
    try:
        ui.info("Reinstalling via uv ...")
        version.perform_update(tag)
    except version.UpdateError as e:
        ui.fail(f"Update failed: {e}")
        return 4
    ui.ok(f"Updated to {ui.bold(tag)}. "
          "Run " + ui.bold("caia") + " again to use it.")
    return 0


# --------------------------------------------------------------------------- #
# --uninstall
# --------------------------------------------------------------------------- #
def _report_preserved_config():
    """Tell the user where their saved settings remain (never deleted; contents never read)."""
    path = config.config_path()
    if path.exists():
        ui.plain("Your saved Cisco credentials were left untouched at:")
        ui.plain("    " + ui.bold(str(path)))
        ui.plain(ui.dim("Delete that file yourself if you want it gone."))
    else:
        ui.plain(ui.dim("No saved configuration was found, so nothing was left behind."))


def cmd_uninstall(args):
    """Remove the uv-installed tool. Exit 0 iff caia ends up not installed as a uv tool
    (removed, or already absent); non-zero when action is still needed (declined, uv missing,
    or removal failed). The per-user config is always preserved and its location disclosed.
    """
    kind = version.classify_uninstall()

    # Not a uv tool -> idempotent no-op (source checkout or pip install). Exit 0. (FR-007)
    if kind in (version.NOT_INSTALLED, version.PIP_OR_SOURCE):
        ui.info("caia is not installed as a uv tool, so there is nothing to uninstall.")
        if kind == version.PIP_OR_SOURCE:
            ui.plain(ui.dim("This looks like a source or pip install; remove it with the Python "
                            "tooling you installed it with."))
        else:
            ui.plain(ui.dim("You appear to be running from a source checkout."))
        return 0

    # Installed as a distribution but uv cannot be located -> manual step required. (FR-008)
    if kind == version.UNKNOWN_UV_ABSENT:
        ui.fail("uv was not found on PATH, so caia cannot uninstall itself automatically.")
        ui.plain("Remove it manually with:\n    "
                 + ui.bold(f"uv tool uninstall {version.DIST_NAME}"))
        return 4

    # kind == UV_MANAGED: gate on confirmation, then remove.
    if not args.yes:
        if not sys.stdin.isatty():
            ui.fail("Refusing to uninstall without confirmation in a non-interactive session.")
            ui.plain("Re-run with " + ui.bold("--yes") + " to skip the prompt.")
            return 2
        ui.warn("This will remove caia (the uv tool and its command).")
        if not ui.confirm("Uninstall caia now?", default=False):
            ui.info("Cancelled. Nothing was removed.")
            return 1

    ui.info("Removing caia via uv ...")
    try:
        version.perform_uninstall()
    except version.UninstallError as e:
        ui.fail(f"Uninstall failed: {e}")
        return 4
    ui.ok("caia has been uninstalled.")
    _report_preserved_config()
    return 0


# --------------------------------------------------------------------------- #
# Run (no mode flag)
# --------------------------------------------------------------------------- #
def _start_of_run_update_nudge(args):
    """Best-effort, non-blocking update offer at the start of an interactive run (FR-013).

    Skipped when --no-update-check / CAIA_NO_UPDATE_CHECK is set, or when not attached to a
    TTY. Which analysis options were supplied is irrelevant: the TTY check already excludes
    unattended runs, and an interactive user is exactly who should hear about an update
    (spec 007 FR-015). Answering yes updates and exits (the running process is the old
    code); answering no continues on the current version.
    """
    if args.no_update_check or os.environ.get("CAIA_NO_UPDATE_CHECK"):
        return
    if not sys.stdin.isatty():
        return
    newer = version.passive_check(timeout=2)
    if not newer:
        return
    installed = version.read_installed_version() or "unknown"
    ui.info(f"A new version {ui.bold(newer)} is available (you have {installed}).")
    if not ui.confirm("Do you want to update now?", default=False):
        return
    try:
        version.perform_update(newer)
    except version.UpdateError as e:
        ui.fail(f"Update failed: {e}")
        ui.warn("Continuing with the current version.")
        return
    ui.ok(f"Updated to {ui.bold(newer)}. "
          "Please re-run " + ui.bold("caia") + " to use the new version.")
    raise SystemExit(0)


def cmd_run(args):
    """Run the inventory-driven check — the tool's only analysis behaviour."""
    _start_of_run_update_nudge(args)
    return analyzer.run(args)


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def main(argv=None):
    """Console-script entry point. Returns a process exit code."""
    try:
        ui.banner()  # splash shown once per invocation (interactive TTY only; see CAIA_NO_BANNER)
        removed = refuse_removed_options(sys.argv[1:] if argv is None else argv)
        if removed is not None:
            return removed
        return _dispatch(argv)
    except KeyboardInterrupt:
        print()
        ui.warn("Cancelled.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
