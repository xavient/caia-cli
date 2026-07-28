"""Cisco PSIRT openVuln API access for the inventory-driven check (`--api`).

The only module that talks to Cisco's advisory API, and the source of every verdict.
Standard library only.

Two behaviours here are load-bearing and were established against the live API rather
than from its documentation (see contracts/psirt-access.md):

* Outcomes are classified from the HTTP status and `errorCode`, never from message text.
  The published reference describes a single 200 conflating "no advisories affect this
  release" with "version not found"; the live API separates them by status code. Both
  shapes are handled, so the classifier survives Cisco reverting to the documented form.
* Nothing sent to Cisco identifies a device. Only the derived product family, platform
  alias and release go over the wire — never a firewall name (Constitution, Networking).
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from caia.matching import (
    HAS_ADVISORIES,
    INCOMPLETE,
    INVALID_VERSION,
    NO_DATA,
    family_takes_platform,
)

TOKEN_URL = "https://id.cisco.com/oauth2/default/v1/token"
API_BASE = "https://apix.cisco.com/security/advisories/v2"

# Published quota is 5/second, 30/minute, 5000/day. The per-minute limit binds, so pace at
# one request per ~2.1s (research Decision 10). Bursting to the per-second ceiling would
# exhaust the minute budget in six seconds and then stall.
MIN_INTERVAL = 2.1

DEFAULT_TIMEOUT = 45


class PsirtError(Exception):
    """Base class. Messages never contain any part of a credential."""


class PsirtAuthError(PsirtError):
    """Cisco rejected the credentials. Distinct from unreachable — see FR-042/FR-043."""


class PsirtUnreachableError(PsirtError):
    """Cisco could not be reached at all (DNS, TCP, TLS, proxy, timeout)."""


# --------------------------------------------------------------------------- #
# Token
# --------------------------------------------------------------------------- #
def fetch_token(client_id, client_secret, timeout=30, opener=None):
    """Exchange client credentials for a bearer token.

    Raises PsirtAuthError when Cisco rejects them and PsirtUnreachableError when Cisco
    cannot be reached. Keeping those apart is what lets `--config` avoid telling a user
    behind a proxy outage that their correct credentials are invalid.
    """
    body = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
    }).encode("ascii")
    request = urllib.request.Request(
        TOKEN_URL, data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Accept": "application/json"},
    )
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raise PsirtAuthError(_auth_error_detail(exc)) from None
    except Exception as exc:  # noqa: BLE001 - URLError, socket.timeout, ssl, proxy errors
        raise PsirtUnreachableError(_unreachable_detail(exc)) from None

    token = (payload or {}).get("access_token")
    if not token:
        raise PsirtAuthError("Cisco did not return an access token.")
    return token


def _auth_error_detail(exc):
    """Cisco's own reason for a rejection, with no request parameters echoed back.

    Token endpoints commonly reflect submitted values in error bodies, so only the two
    known-safe description fields are surfaced (FR-049).
    """
    reason = ""
    try:
        payload = json.loads(exc.read().decode("utf-8", "replace"))
        if isinstance(payload, dict):
            reason = str(payload.get("error_description")
                         or payload.get("errorMessage")
                         or payload.get("error") or "").strip()
    except Exception:  # noqa: BLE001 - a non-JSON or unreadable body is fine
        reason = ""
    code = getattr(exc, "code", "?")
    return f"Cisco rejected the credentials (HTTP {code}){': ' + reason if reason else '.'}"


def _unreachable_detail(exc):
    return (f"Cisco could not be reached ({type(exc).__name__}). "
            "This is a connectivity problem, not a credential problem.")


# --------------------------------------------------------------------------- #
# Client
# --------------------------------------------------------------------------- #
class Client:
    """Paced, authenticated access to the three endpoints this feature needs.

    One token per run, re-fetched at most once if it is rejected mid-run (a long run can
    outlive the one-hour token). `sleep`/`clock` are injectable so tests can assert the
    pacing without waiting.
    """

    def __init__(self, client_id, client_secret, min_interval=MIN_INTERVAL,
                 timeout=DEFAULT_TIMEOUT, opener=None, sleep=None, clock=None):
        self._client_id = client_id
        self._client_secret = client_secret
        self._min_interval = min_interval
        self._timeout = timeout
        self._opener = opener or urllib.request.urlopen
        self._sleep = sleep or time.sleep
        self._clock = clock or time.monotonic
        self._token = None
        self._last_request_at = None
        self._reauth_used = False
        self.request_count = 0

    # -- internals -------------------------------------------------------- #
    def _ensure_token(self):
        if self._token is None:
            self._token = fetch_token(self._client_id, self._client_secret,
                                      timeout=self._timeout, opener=self._opener)
        return self._token

    def _pace(self):
        """Hold to the per-minute quota before issuing a request."""
        if self._last_request_at is not None:
            elapsed = self._clock() - self._last_request_at
            remaining = self._min_interval - elapsed
            if remaining > 0:
                self._sleep(remaining)
        self._last_request_at = self._clock()

    def _raw_get(self, path, params):
        url = f"{API_BASE}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {self._ensure_token()}",
                          "Accept": "application/json"})
        self._pace()
        self.request_count += 1
        with self._opener(request, timeout=self._timeout) as response:
            status = getattr(response, "status", None) or response.getcode()
            return status, response.read().decode("utf-8", "replace")

    def _get(self, path, params):
        """Return (status, payload). Retries once with a fresh token on a 401/403."""
        for attempt in (1, 2):
            try:
                status, text = self._raw_get(path, params)
            except urllib.error.HTTPError as exc:
                status = getattr(exc, "code", 0)
                if status in (401, 403) and attempt == 1 and not self._reauth_used:
                    # The token may simply have aged out during a long run.
                    self._reauth_used = True
                    self._token = None
                    continue
                try:
                    text = exc.read().decode("utf-8", "replace")
                except Exception:  # noqa: BLE001
                    text = ""
            except PsirtError:
                raise
            except Exception as exc:  # noqa: BLE001 - URLError, timeout, ssl
                raise PsirtUnreachableError(_unreachable_detail(exc)) from None

            try:
                payload = json.loads(text) if text.strip() else {}
            except ValueError:
                payload = None  # unparseable -> caller classifies as INCOMPLETE
            return status, payload
        raise PsirtUnreachableError("Cisco could not be reached.")  # pragma: no cover

    # -- catalogues ------------------------------------------------------- #
    def get_platforms(self, os_type):
        """Platform aliases Cisco currently offers for a family.

        Returns [] for families that take no platform, so callers need no special case.
        """
        if not family_takes_platform(os_type):
            return []
        status, payload = self._get("/platforms", {"OSType": os_type})
        if status in (401, 403):
            raise PsirtAuthError("Cisco rejected the access token.")
        if status != 200:
            raise PsirtUnreachableError(
                f"Cisco returned HTTP {status} for the platform catalogue of {os_type}.")
        return _rows(payload, "platforms")

    def get_os_data(self, os_type):
        """Releases Cisco recognises, with the platforms each runs on."""
        status, payload = self._get("/OS_version/OS_data", {"OSType": os_type})
        if status in (401, 403):
            raise PsirtAuthError("Cisco rejected the access token.")
        if status != 200:
            raise PsirtUnreachableError(
                f"Cisco returned HTTP {status} for the release catalogue of {os_type}.")
        return _rows(payload, "OSData")

    # -- one advisory's own facts ----------------------------------------- #
    def get_advisory(self, advisory_id):
        """Facts about one advisory, by identifier. Returns the record, or None.

        Needed only for an advisory that impacts nothing in the inventory: such an advisory
        is returned by no device-scoped question, so its title, severity and publication
        date are not otherwise available — and a bundle-scoped report still owes it a row
        (spec 008 FR-008, FR-017). Every advisory that *does* impact something already
        carries these fields in the payload `get_advisories` returned, so this costs one
        request per clean advisory and nothing at all in the common case.

        `productNames` on the returned record is also the fallback source for which product
        families an advisory covers, when no device answered for it.
        """
        status, payload = self._get(f"/advisory/{urllib.parse.quote(str(advisory_id))}",
                                   None)
        if status in (401, 403):
            raise PsirtAuthError("Cisco rejected the access token.")
        if status != 200:
            # Not fatal: a row without facts is still a row, and inventing them is worse
            # than leaving them absent (Principle IV).
            return None
        rows = _rows(payload, "advisories")
        return rows[0] if rows else None

    # -- the advisory question -------------------------------------------- #
    def get_advisories(self, os_type, release, platform_alias=None):
        """Ask Cisco which advisories apply. Returns (outcome, advisories).

        `platform_alias` is omitted from the query for families that do not accept one
        (research Decision 8) — sending it would be rejected.
        """
        params = {"version": release}
        if platform_alias and family_takes_platform(os_type):
            params["platformAlias"] = platform_alias
        status, payload = self._get(f"/OSType/{os_type}", params)
        return classify_response(status, payload)


def _rows(payload, wrapper_key):
    """Accept a bare JSON list (what the API returns today) or a wrapped object."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        value = payload.get(wrapper_key)
        if isinstance(value, list):
            return value
    return []


def classify_response(status, payload):
    """Map an HTTP status and body to (outcome, advisories).

    Classification keys on the status code and `errorCode` only — never on message text,
    which Cisco is free to reword.
    """
    body = payload if isinstance(payload, dict) else {}
    error_code = str(body.get("errorCode") or "").upper()

    if status == 200:
        advisories = body.get("advisories")
        if isinstance(advisories, list) and advisories:
            return HAS_ADVISORIES, advisories
        # Defensive: the published reference describes a 200 whose errorCode conflates
        # "no advisories" with "version not found" (NO_IOS_AFFECTING_ADVISORIES_FOUND;
        # INVALID_IOS_VERSION). Honour that shape if Cisco ever reverts to it.
        if "INVALID" in error_code:
            return INVALID_VERSION, []
        if error_code or isinstance(advisories, list):
            return NO_DATA, []
        # A 200 carrying neither advisories nor an errorCode is a shape we do not know.
        return INCOMPLETE, []

    if status == 404:
        if error_code == "NO_DATA_FOUND":
            return NO_DATA, []
        # e.g. VERSION_ID_IS_MANDATORY or an advisory id that does not exist.
        return INCOMPLETE, []

    if status == 406 and "INVALID" in error_code and "VERSION" in error_code:
        return INVALID_VERSION, []

    # 429 (quota), 5xx, and anything unrecognised are never a verdict.
    return INCOMPLETE, []
