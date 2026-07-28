"""
Offline unit tests for the CLI argument parser.

Verifies that `--help` omits the redundant `usage:` synopsis (the flags are already listed
under the options section) while argument errors still surface usage.

Run with:  python -m unittest tests.test_cli
"""

import contextlib
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from caia import cli, config, version  # noqa: E402


class HelpTests(unittest.TestCase):
    def test_help_omits_usage_synopsis(self):
        text = cli.build_parser().format_help()
        self.assertNotIn("usage:", text)

    def test_help_still_lists_options(self):
        text = cli.build_parser().format_help()
        for flag in ("--config", "--version", "--inventory", "--output-dir"):
            self.assertIn(flag, text)

    def test_errors_still_show_usage(self):
        # Argument errors rely on the (unchanged) usage line as their only hint.
        self.assertTrue(cli.build_parser().format_usage().startswith("usage:"))


class ErrorOutputTests(unittest.TestCase):
    def _run_bad_arg(self):
        buf = io.StringIO()
        with self.assertRaises(SystemExit) as cm, contextlib.redirect_stdout(buf):
            cli.build_parser().parse_args(["--nope"])
        return cm.exception.code, buf.getvalue()

    def test_unknown_arg_exits_2(self):
        code, _ = self._run_bad_arg()
        self.assertEqual(code, 2)

    def test_error_message_then_options(self):
        _, out = self._run_bad_arg()
        # The error line comes first, then the same options list as --help.
        self.assertIn("error: unrecognized arguments: --nope", out)
        self.assertLess(out.index("error:"), out.index("--config"))
        for flag in ("--config", "--version", "--inventory"):
            self.assertIn(flag, out)


class UninstallTests(unittest.TestCase):
    """Behavioral tests for `caia --uninstall` (cli.cmd_uninstall)."""

    def setUp(self):
        # A real, existing path to stand in for a saved config file, and a guaranteed-missing one.
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.existing_cfg = Path(self._tmp.name) / "config"
        self.existing_cfg.write_text("CISCO_CLIENT_ID=x\n", encoding="utf-8")
        self.missing_cfg = Path(self._tmp.name) / "nope"

    def _run(self, yes=False):
        args = types.SimpleNamespace(yes=yes)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.cmd_uninstall(args)
        return code, buf.getvalue()

    @contextlib.contextmanager
    def _env(self, kind, *, isatty=True, cfg=None, perform=None, confirm=None):
        """Patch the collaborators cmd_uninstall touches."""
        cfg = cfg if cfg is not None else self.existing_cfg
        perform = perform if perform is not None else mock.DEFAULT
        with mock.patch.object(cli.version, "classify_uninstall", return_value=kind), \
             mock.patch.object(cli.config, "config_path", return_value=cfg), \
             mock.patch.object(cli.sys.stdin, "isatty", return_value=isatty), \
             mock.patch.object(cli.version, "perform_uninstall") as m_perform, \
             mock.patch.object(cli.ui, "confirm",
                               return_value=(True if confirm is None else confirm)) as m_confirm:
            if perform is not mock.DEFAULT:
                m_perform.side_effect = perform
            yield m_perform, m_confirm

    # --- US1: happy path + config disclosure ---------------------------------
    def test_us1_yes_removes_and_discloses_config(self):
        with self._env(version.UV_MANAGED, cfg=self.existing_cfg) as (perform, confirm):
            code, out = self._run(yes=True)
        self.assertEqual(code, 0)
        perform.assert_called_once()
        confirm.assert_not_called()
        self.assertIn(str(self.existing_cfg), out)
        self.assertIn("uninstalled", out.lower())

    def test_us1_interactive_confirm_removes(self):
        with self._env(version.UV_MANAGED, isatty=True, confirm=True) as (perform, confirm):
            code, _ = self._run(yes=False)
        self.assertEqual(code, 0)
        perform.assert_called_once()
        confirm.assert_called_once()

    def test_us1_interactive_decline_removes_nothing(self):
        with self._env(version.UV_MANAGED, isatty=True, confirm=False) as (perform, _):
            code, out = self._run(yes=False)
        self.assertNotEqual(code, 0)
        perform.assert_not_called()
        self.assertIn("nothing was removed", out.lower())

    def test_us1_config_absent_message(self):
        with self._env(version.UV_MANAGED, cfg=self.missing_cfg) as (perform, _):
            code, out = self._run(yes=True)
        self.assertEqual(code, 0)
        perform.assert_called_once()
        self.assertIn("no saved configuration", out.lower())

    # --- US2: --yes gating, non-interactive refusal, idempotence -------------
    def test_us2_yes_skips_prompt(self):
        with self._env(version.UV_MANAGED) as (perform, confirm):
            code, _ = self._run(yes=True)
        self.assertEqual(code, 0)
        confirm.assert_not_called()
        perform.assert_called_once()

    def test_us2_non_interactive_without_yes_refuses(self):
        with self._env(version.UV_MANAGED, isatty=False) as (perform, confirm):
            code, out = self._run(yes=False)
        self.assertNotEqual(code, 0)
        perform.assert_not_called()
        confirm.assert_not_called()
        self.assertIn("--yes", out)

    def test_us2_not_installed_is_idempotent_zero(self):
        with self._env(version.NOT_INSTALLED) as (perform, _):
            code, out = self._run(yes=True)
        self.assertEqual(code, 0)
        perform.assert_not_called()
        self.assertIn("nothing to uninstall", out.lower())

    def test_us2_pip_or_source_is_idempotent_zero(self):
        with self._env(version.PIP_OR_SOURCE) as (perform, _):
            code, _ = self._run(yes=True)
        self.assertEqual(code, 0)
        perform.assert_not_called()

    def test_us2_repeat_run_stays_zero(self):
        for _ in range(2):
            with self._env(version.NOT_INSTALLED) as (perform, _):
                code, _ = self._run(yes=True)
            self.assertEqual(code, 0)
            perform.assert_not_called()

    # --- US3: clear explanations when removal can't proceed ------------------
    def test_us3_uv_absent_prints_manual_command(self):
        with self._env(version.UNKNOWN_UV_ABSENT) as (perform, _):
            code, out = self._run(yes=True)
        self.assertNotEqual(code, 0)
        perform.assert_not_called()
        self.assertIn(f"uv tool uninstall {version.DIST_NAME}", out)

    def test_us3_removal_failure_surfaces_actionable_error(self):
        err = version.UninstallError(
            "uv exited with code 1; the tool may not be fully removed.\n"
            f"If you are on Windows, close this command and run:\n    "
            f"uv tool uninstall {version.DIST_NAME}")
        with self._env(version.UV_MANAGED, perform=err) as (perform, _):
            code, out = self._run(yes=True)
        self.assertNotEqual(code, 0)
        perform.assert_called_once()
        self.assertIn("failed", out.lower())
        self.assertNotIn("has been uninstalled", out.lower())  # no false success

    def test_us3_pip_or_source_message_is_clear(self):
        with self._env(version.PIP_OR_SOURCE) as (_perform, _):
            _code, out = self._run(yes=True)
        self.assertIn("source or pip", out.lower())


# --------------------------------------------------------------------------- #
# Default run dispatch (spec 007)
# --------------------------------------------------------------------------- #
class DefaultRunTests(unittest.TestCase):
    """With one mode left, `caia` and no options runs the inventory-driven check."""

    def _args(self, **over):
        base = dict(inventory=None, sheet="FW_List", output_dir=None,
                    no_update_check=True, yes=False)
        base.update(over)
        return types.SimpleNamespace(**base)

    def _run(self, args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.cmd_run(args)
        return code, buf.getvalue()

    def test_no_options_dispatches_to_the_check(self):
        with mock.patch.object(cli.analyzer, "run", return_value=0) as run, \
             mock.patch.object(cli, "_start_of_run_update_nudge"):
            code, _out = self._run(self._args())
        self.assertEqual(code, 0)
        run.assert_called_once()

    def test_removed_options_are_absent_from_the_parser(self):
        """FR-008: none of the retired options may be accepted or advertised."""
        help_text = cli.build_parser().format_help()
        for opt in ("--api", "--url", "--dry-run", "--keep-temp", "--no-keep-temp"):
            self.assertNotIn(opt, help_text, f"{opt} still advertised")
            with self.assertRaises(SystemExit):
                cli.build_parser().parse_args([opt])

    def test_surviving_options_still_parse(self):
        args = cli.build_parser().parse_args(
            ["--inventory", "fw.xlsx", "--sheet", "S", "--output-dir", "out",
             "--no-update-check", "--yes"])
        self.assertEqual(args.inventory, "fw.xlsx")
        self.assertEqual(args.sheet, "S")
        self.assertEqual(args.output_dir, "out")
        self.assertTrue(args.no_update_check)
        self.assertTrue(args.yes)


# --------------------------------------------------------------------------- #
# Bundle scope (spec 008 FR-002, FR-005)
# --------------------------------------------------------------------------- #
class ErpOptionTests(unittest.TestCase):
    """Principle III: the capability must be reachable without a prompt."""

    def test_erp_defaults_to_none(self):
        self.assertIsNone(cli.build_parser().parse_args([]).erp)

    def test_erp_accepts_a_url(self):
        url = "https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736"
        self.assertEqual(cli.build_parser().parse_args(["--erp", url]).erp, url)

    def test_erp_accepts_a_bare_identifier(self):
        self.assertEqual(cli.build_parser().parse_args(["--erp", "ERP-75736"]).erp,
                         "ERP-75736")

    def test_erp_is_advertised_in_help(self):
        help_text = cli.build_parser().format_help()
        self.assertIn("--erp", help_text)
        self.assertIn("bundle", help_text.lower())

    def test_erp_composes_with_the_other_analysis_options(self):
        args = cli.build_parser().parse_args(
            ["--erp", "ERP-75736", "--inventory", "fw.xlsx", "--sheet", "S",
             "--output-dir", "out"])
        self.assertEqual(args.erp, "ERP-75736")
        self.assertEqual(args.inventory, "fw.xlsx")
        self.assertEqual(args.sheet, "S")
        self.assertEqual(args.output_dir, "out")

    def test_erp_requires_a_value(self):
        with self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["--erp"])


# --------------------------------------------------------------------------- #
# Removed-option guard (spec 007 FR-010..FR-012)
# --------------------------------------------------------------------------- #
class RemovedOptionGuardTests(unittest.TestCase):
    """A withdrawn option refuses by name, before anything else happens."""

    REMOVED = ("--api", "--url", "--keep-temp", "--no-keep-temp", "--dry-run")

    def _main(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), \
             mock.patch.object(cli.ui, "banner"):
            try:
                code = cli.main(argv)
            except SystemExit as exc:
                code = exc.code
        return code, buf.getvalue()

    def test_each_removed_option_is_refused_by_name(self):
        for opt in self.REMOVED:
            with self.subTest(opt=opt):
                code, out = self._main([opt])
                self.assertEqual(code, 2, f"{opt} should exit 2")
                self.assertIn(opt, out)
                self.assertIn("has been removed", out)

    def test_the_value_form_of_a_removed_option_is_refused(self):
        code, out = self._main(["--url=https://example.test/x"])
        self.assertEqual(code, 2)
        self.assertIn("--url", out)
        self.assertIn("has been removed", out)

    def test_refusal_states_what_to_run_instead(self):
        _code, out = self._main(["--api"])
        self.assertIn("caia", out)

    def test_a_removed_option_outranks_help(self):
        """FR-011: argparse would print help and exit 0; the guard must not let it."""
        for argv in (["--api", "--help"], ["--help", "--api"]):
            with self.subTest(argv=argv):
                code, out = self._main(argv)
                self.assertEqual(code, 2)
                self.assertIn("--api", out)
                self.assertNotIn("show this help message", out)

    def test_a_removed_option_outranks_uninstall_and_does_not_uninstall(self):
        """The footgun this rule exists for: --dry-run must not mean "really uninstall"."""
        with mock.patch.object(cli.version, "perform_uninstall") as remove, \
             mock.patch.object(cli.version, "classify_uninstall") as classify:
            code, out = self._main(["--uninstall", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("--dry-run", out)
        remove.assert_not_called()
        classify.assert_not_called()

    def test_a_removed_option_outranks_version_and_config(self):
        for other in ("--version", "--config"):
            with self.subTest(other=other):
                with mock.patch.object(cli.config, "run_config") as run_config, \
                     mock.patch.object(cli.version, "read_installed_version") as read:
                    code, _out = self._main([other, "--api"])
                self.assertEqual(code, 2)
                run_config.assert_not_called()
                read.assert_not_called()

    def test_a_resembling_option_gets_the_ordinary_error(self):
        """FR-012: an abbreviation or typo must not claim the option was removed."""
        for opt in ("--dry", "--urls", "--ap"):
            with self.subTest(opt=opt):
                code, out = self._main([opt])
                self.assertEqual(code, 2)
                self.assertNotIn("has been removed", out)
                self.assertIn("unrecognized arguments", out)

    def test_a_clean_command_line_is_untouched_by_the_guard(self):
        self.assertIsNone(cli.refuse_removed_options([]))
        self.assertIsNone(cli.refuse_removed_options(["--inventory", "fw.xlsx"]))
        self.assertIsNone(cli.refuse_removed_options(["--no-update-check"]))


if __name__ == "__main__":
    unittest.main()
