"""
Offline unit tests for per-user configuration (config.py): OS-appropriate directory
resolution, the env -> file -> default precedence, and owner-only file permissions.

Uses stdlib `unittest` with `unittest.mock` for OS/env patching. No network, and all files are
written under a temporary directory. Run with:  python -m unittest tests.test_config
"""

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from caia import config  # noqa: E402


class ConfigBaseDirTests(unittest.TestCase):
    """The OS-appropriate base directory logic (pure, no global os.name patching)."""

    def test_windows_uses_appdata(self):
        base = config._resolve_base(
            "nt", "win32", {"APPDATA": r"C:\Users\t\AppData\Roaming"}, r"C:\Users\t")
        self.assertEqual(base, r"C:\Users\t\AppData\Roaming")

    def test_windows_falls_back_without_appdata(self):
        base = config._resolve_base("nt", "win32", {}, "HOME")
        self.assertEqual(base, os.path.join("HOME", "AppData", "Roaming"))

    def test_macos_uses_application_support(self):
        base = config._resolve_base("posix", "darwin", {}, "/Users/t")
        self.assertEqual(base, os.path.join("/Users/t", "Library", "Application Support"))

    def test_linux_respects_xdg(self):
        base = config._resolve_base("posix", "linux", {"XDG_CONFIG_HOME": "/tmp/xdg"}, "/home/t")
        self.assertEqual(base, "/tmp/xdg")

    def test_linux_defaults_to_dot_config(self):
        base = config._resolve_base("posix", "linux", {}, "/home/t")
        self.assertEqual(base, os.path.join("/home/t", ".config"))

    def test_config_dir_ends_with_app_name(self):
        self.assertEqual(config.config_dir().name, config.APP_DIR_NAME)


class ResolvePrecedenceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "config"
        self.path.write_text("CISCO_CLIENT_ID=file-id\nCISCO_CLIENT_SECRET=file-secret\n",
                             encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_env_wins(self):
        with mock.patch.object(config, "config_path", return_value=self.path), \
             mock.patch.dict(os.environ, {"CISCO_CLIENT_ID": "env-id"}, clear=True):
            self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "env-id")

    def test_file_used_when_env_absent(self):
        with mock.patch.object(config, "config_path", return_value=self.path), \
             mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "file-id")
            self.assertEqual(config.resolve(config.CISCO_CLIENT_SECRET), "file-secret")

    def test_absent_everywhere_resolves_to_empty(self):
        """Nothing the product manages has a built-in default (spec 007)."""
        empty = Path(self._tmp.name) / "empty"
        empty.write_text("", encoding="utf-8")
        with mock.patch.object(config, "config_path", return_value=empty), \
             mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "")
            self.assertEqual(config.resolve(config.CISCO_CLIENT_SECRET), "")
            self.assertEqual(config.DEFAULTS, {})


class ObsoleteSettingsTests(unittest.TestCase):
    """Settings an earlier version managed are inert, and vanish on the next save.

    spec 007 FR-018/FR-019: no error, no warning, no effect — and no lingering lines once
    the user saves again.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.cfg_dir = Path(self._tmp.name) / config.APP_DIR_NAME
        self.cfg_dir.mkdir(parents=True)
        self.path = self.cfg_dir / "config"
        self.path.write_text(
            "# Cisco Advisory Impact Agent configuration.\n"
            "FUELIX_API_KEY=leftover-key\n"
            "FUELIX_MODEL=leftover-model\n"
            "FUELIX_BASE_URL=https://leftover.example\n"
            "CISCO_CLIENT_ID=keep-id\n"
            "CISCO_CLIENT_SECRET=keep-secret\n",
            encoding="utf-8")

    def test_obsolete_keys_are_not_managed(self):
        for key in ("FUELIX_API_KEY", "FUELIX_MODEL", "FUELIX_BASE_URL"):
            self.assertNotIn(key, config.KEYS)

    def test_reading_a_file_with_obsolete_keys_raises_nothing(self):
        with mock.patch.object(config, "config_path", return_value=self.path), \
             mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "keep-id")
            self.assertEqual(config.resolve(config.CISCO_CLIENT_SECRET), "keep-secret")

    def test_obsolete_environment_values_have_no_effect(self):
        with mock.patch.object(config, "config_path", return_value=self.path), \
             mock.patch.dict(os.environ, {"FUELIX_API_KEY": "from-env"}, clear=True):
            self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "keep-id")

    def test_saving_drops_the_obsolete_lines(self):
        with mock.patch.object(config, "config_dir", return_value=self.cfg_dir), \
             mock.patch.object(config, "config_path", return_value=self.path):
            config.save({config.CISCO_CLIENT_ID: "keep-id",
                         config.CISCO_CLIENT_SECRET: "keep-secret"})
        text = self.path.read_text(encoding="utf-8")
        self.assertNotIn("FUELIX", text)
        self.assertIn("CISCO_CLIENT_ID=keep-id", text)
        self.assertIn("CISCO_CLIENT_SECRET=keep-secret", text)
        self.assertIn("Cisco Advisory Impact Analyzer", text)
        if os.name != "nt":
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)


class SaveTests(unittest.TestCase):
    def test_save_roundtrip_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / config.APP_DIR_NAME
            with mock.patch.object(config, "config_dir", return_value=cfg_dir), \
                 mock.patch.object(config, "config_path", return_value=cfg_dir / "config"):
                path = config.save({
                    config.CISCO_CLIENT_ID: "an-id",
                    config.CISCO_CLIENT_SECRET: "a-secret",
                })
                self.assertTrue(path.exists())
                loaded = config.load_file()
                self.assertEqual(loaded[config.CISCO_CLIENT_ID], "an-id")
                self.assertEqual(loaded[config.CISCO_CLIENT_SECRET], "a-secret")
                if os.name != "nt":
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)


# --------------------------------------------------------------------------- #
# Cisco PSIRT credentials (spec 006)
# --------------------------------------------------------------------------- #
class CiscoCredentialStorageTests(unittest.TestCase):
    """The two Cisco values must persist and resolve exactly like the existing settings."""

    def test_keys_are_managed_by_save(self):
        self.assertIn(config.CISCO_CLIENT_ID, config.KEYS)
        self.assertIn(config.CISCO_CLIENT_SECRET, config.KEYS)

    def test_roundtrip_with_owner_only_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / config.APP_DIR_NAME
            with mock.patch.object(config, "config_dir", return_value=cfg_dir), \
                 mock.patch.object(config, "config_path", return_value=cfg_dir / "config"):
                path = config.save({
                    config.CISCO_CLIENT_ID: "the-client-id",
                    config.CISCO_CLIENT_SECRET: "the-client-secret",
                })
                loaded = config.load_file()
                self.assertEqual(loaded[config.CISCO_CLIENT_ID], "the-client-id")
                self.assertEqual(loaded[config.CISCO_CLIENT_SECRET], "the-client-secret")
                if os.name != "nt":
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_header_documents_the_new_env_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / config.APP_DIR_NAME
            with mock.patch.object(config, "config_dir", return_value=cfg_dir), \
                 mock.patch.object(config, "config_path", return_value=cfg_dir / "config"):
                path = config.save({config.CISCO_CLIENT_ID: "x"})
                text = path.read_text(encoding="utf-8")
                self.assertIn("CISCO_CLIENT_ID", text)
                self.assertIn("CISCO_CLIENT_SECRET", text)

    def test_environment_takes_precedence_over_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config"
            path.write_text("CISCO_CLIENT_ID=file-id\nCISCO_CLIENT_SECRET=file-secret\n",
                            encoding="utf-8")
            with mock.patch.object(config, "config_path", return_value=path), \
                 mock.patch.dict(os.environ, {"CISCO_CLIENT_ID": "env-id"}, clear=True):
                self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "env-id")
                self.assertEqual(config.resolve(config.CISCO_CLIENT_SECRET), "file-secret")

    def test_absent_resolves_to_empty_string(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config"
            path.write_text("", encoding="utf-8")
            with mock.patch.object(config, "config_path", return_value=path), \
                 mock.patch.dict(os.environ, {}, clear=True):
                self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "")
                self.assertEqual(config.resolve(config.CISCO_CLIENT_SECRET), "")

    def test_whitespace_only_is_treated_as_absent(self):
        # A blank-but-present value must never be sent to Cisco as-is (FR-047).
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config"
            path.write_text("CISCO_CLIENT_ID=   \n", encoding="utf-8")
            with mock.patch.object(config, "config_path", return_value=path), \
                 mock.patch.dict(os.environ, {"CISCO_CLIENT_SECRET": "  "}, clear=True):
                self.assertEqual(config.resolve(config.CISCO_CLIENT_ID), "")
                self.assertEqual(config.resolve(config.CISCO_CLIENT_SECRET), "")


class RunConfigTests(unittest.TestCase):
    """`caia --config` prompt behaviour and Cisco credential verification (spec 006)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.cfg_dir = Path(self._tmp.name) / config.APP_DIR_NAME
        self.cfg_path = self.cfg_dir / "config"

    @contextlib.contextmanager
    def _session(self, *, visible=None, secrets=None, existing=None, token=None,
                 confirm=True, isatty=True):
        """Drive run_config with scripted prompt answers and a scripted token check."""
        visible_answers = list(visible or [])
        secret_answers = list(secrets or [])
        buf = io.StringIO()
        # `ui.ask`/`ui.ask_secret` print their own prompt label, so mocking them hides it
        # from stdout. Record the labels instead so prompt assertions stay meaningful.
        self.prompted = {"visible": [], "secret": []}

        def fake_ask(label, default=None):
            self.prompted["visible"].append(label)
            return visible_answers.pop(0) if visible_answers else ""

        def fake_ask_secret(label):
            self.prompted["secret"].append(label)
            return secret_answers.pop(0) if secret_answers else ""

        def fake_fetch_token(client_id, client_secret, **_kw):
            if isinstance(token, Exception):
                raise token
            return token or "a-token"

        from caia import psirt

        with mock.patch.object(config, "config_dir", return_value=self.cfg_dir), \
             mock.patch.object(config, "config_path", return_value=self.cfg_path), \
             mock.patch.object(config, "load_file",
                               return_value=dict(existing or {})), \
             mock.patch.object(config.ui, "ask", side_effect=fake_ask), \
             mock.patch.object(config.ui, "ask_secret", side_effect=fake_ask_secret), \
             mock.patch.object(config.ui, "confirm", return_value=confirm), \
             mock.patch.object(psirt, "fetch_token",
                               side_effect=fake_fetch_token) as m_token, \
             mock.patch.object(config.sys.stdin, "isatty", return_value=isatty), \
             contextlib.redirect_stdout(buf):
            code = config.run_config()
        yield code, buf.getvalue(), m_token

    def _saved(self):
        return config.load_file.__wrapped__() if hasattr(config.load_file, "__wrapped__") \
            else _read_cfg(self.cfg_path)

    # --- prompts ---------------------------------------------------------- #
    def test_prompts_for_both_cisco_values(self):
        with self._session(visible=["the-id"], secrets=["the-secret"]) \
                as (code, _out, _t):
            self.assertEqual(code, 0)
        self.assertTrue(any("Cisco client ID" in p for p in self.prompted["visible"]),
                        f"visible prompts were {self.prompted['visible']}")
        self.assertTrue(any("Cisco client secret" in p for p in self.prompted["secret"]),
                        f"secret prompts were {self.prompted['secret']}")

    def test_client_id_uses_the_visible_prompt_and_the_secret_does_not(self):
        """FR-037: the identifier is not a secret, so showing it lets a paste be verified."""
        with self._session(visible=["visible-client-id"],
                           secrets=["hidden-secret-value"]) as (_c, out, _t):
            pass
        # The ID went through the echoing prompt; the secret through the hidden one.
        self.assertTrue(any("Cisco client ID" in p for p in self.prompted["visible"]))
        self.assertFalse(any("Cisco client ID" in p for p in self.prompted["secret"]))
        self.assertTrue(any("Cisco client secret" in p for p in self.prompted["secret"]))
        self.assertFalse(any("Cisco client secret" in p for p in self.prompted["visible"]))
        # And the secret value itself never reaches the terminal.
        self.assertNotIn("hidden-secret-value", out)

    def test_an_already_saved_client_id_is_displayed(self):
        with self._session(visible=[], secrets=[],
                           existing={config.CISCO_CLIENT_ID: "saved-client-id",
                                     config.CISCO_CLIENT_SECRET: "saved-secret"}) \
                as (_c, out, _t):
            self.assertIn("saved-client-id", out)
            self.assertNotIn("saved-secret", out)

    def test_secret_entry_confirms_the_captured_length(self):
        secret = "0123456789"
        with self._session(visible=["id"], secrets=[secret]) as (_c, out, _t):
            self.assertIn("10 characters", out)
            self.assertNotIn(secret, out)

    def test_empty_input_keeps_an_existing_value(self):
        existing = {config.CISCO_CLIENT_ID: "old-id",
                    config.CISCO_CLIENT_SECRET: "old-secret"}
        with self._session(visible=[], secrets=[], existing=existing) as (code, out, _t):
            self.assertEqual(code, 0)
            self.assertIn("left unchanged", out)
        saved = _read_cfg(self.cfg_path)
        self.assertEqual(saved[config.CISCO_CLIENT_ID], "old-id")
        self.assertEqual(saved[config.CISCO_CLIENT_SECRET], "old-secret")

    def test_skipping_every_prompt_still_completes(self):
        """Prompts stay skippable; the run itself is what refuses (spec 007 FR-007)."""
        with self._session(visible=[], secrets=[]) as (code, _out, m_token):
            self.assertEqual(code, 0)
            m_token.assert_not_called()          # no request when nothing was entered
        saved = _read_cfg(self.cfg_path)
        self.assertNotIn(config.CISCO_CLIENT_ID, saved)

    # --- verification ----------------------------------------------------- #
    def test_valid_credentials_are_reported_as_valid(self):
        with self._session(visible=["id"], secrets=["s"]) as (code, out, m_token):
            self.assertEqual(code, 0)
            m_token.assert_called_once()
            self.assertIn("accepted", out.lower())

    def test_rejected_credentials_show_ciscos_reason_and_are_not_saved(self):
        from caia import psirt
        err = psirt.PsirtAuthError("Cisco rejected the credentials (HTTP 401): "
                                   "invalid_client")
        with self._session(visible=["bad-id"], secrets=["bad-secret"],
                           token=err) as (code, out, _t):
            self.assertNotEqual(code, 0)
            self.assertIn("rejected", out.lower())
            self.assertIn("invalid_client", out)
            self.assertIn("--config", out)
        saved = _read_cfg(self.cfg_path)
        self.assertNotIn(config.CISCO_CLIENT_SECRET, saved)
        self.assertNotIn(config.CISCO_CLIENT_ID, saved)

    def test_rejection_preserves_previously_saved_cisco_values(self):
        from caia import psirt
        existing = {config.CISCO_CLIENT_ID: "good-old-id",
                    config.CISCO_CLIENT_SECRET: "good-old-secret"}
        with self._session(visible=["new-bad-id"], secrets=["new-bad-secret"],
                           existing=existing,
                           token=psirt.PsirtAuthError("rejected")) as (code, _out, _t):
            self.assertNotEqual(code, 0)
        saved = _read_cfg(self.cfg_path)
        self.assertEqual(saved[config.CISCO_CLIENT_ID], "good-old-id")
        self.assertEqual(saved[config.CISCO_CLIENT_SECRET], "good-old-secret")

    def test_unreachable_is_distinct_from_rejected_and_can_be_saved(self):
        """FR-043: a proxy outage must never block configuration."""
        from caia import psirt
        err = psirt.PsirtUnreachableError("Cisco could not be reached (URLError). "
                                         "This is a connectivity problem, not a "
                                         "credential problem.")
        with self._session(visible=["id"], secrets=["s"], token=err,
                           confirm=True) as (code, out, _t):
            self.assertEqual(code, 0)
            self.assertIn("could not", out.lower())
            self.assertNotIn("rejected", out.lower())
        saved = _read_cfg(self.cfg_path)
        self.assertEqual(saved[config.CISCO_CLIENT_SECRET], "s")

    def test_unreachable_declined_does_not_save(self):
        from caia import psirt
        with self._session(visible=["id"], secrets=["s"],
                           token=psirt.PsirtUnreachableError("offline"),
                           confirm=False) as (code, _out, _t):
            self.assertNotEqual(code, 0)
        saved = _read_cfg(self.cfg_path)
        self.assertNotIn(config.CISCO_CLIENT_SECRET, saved)

    def test_unreachable_in_a_non_interactive_session_saves_without_prompting(self):
        from caia import psirt
        with self._session(visible=["id"], secrets=["s"],
                           token=psirt.PsirtUnreachableError("offline"),
                           isatty=False) as (code, _out, _t):
            self.assertEqual(code, 0)
        self.assertEqual(_read_cfg(self.cfg_path)[config.CISCO_CLIENT_SECRET], "s")

    # --- hygiene ---------------------------------------------------------- #
    def test_no_credential_fragment_in_any_verification_message(self):
        from caia import psirt
        secret = "leak-me-if-you-can"
        outcomes = [None,
                    psirt.PsirtAuthError("rejected"),
                    psirt.PsirtUnreachableError("offline")]
        for token in outcomes:
            with self.subTest(token=type(token).__name__):
                with self._session(visible=["the-client-id"], secrets=[secret],
                                   token=token) as (_code, out, _t):
                    self.assertNotIn(secret, out)

    def test_saved_file_keeps_owner_only_permissions(self):
        with self._session(visible=["id"], secrets=["s"]):
            pass
        if os.name != "nt":
            self.assertEqual(self.cfg_path.stat().st_mode & 0o777, 0o600)


def _read_cfg(path):
    """Parse the on-disk config file without going through config.load_file (mocked)."""
    result = {}
    if not path.exists():
        return result
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result


if __name__ == "__main__":
    unittest.main()
