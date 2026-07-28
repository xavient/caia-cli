"""Tests for the Cisco PSIRT API client (spec 006). No network access.

`urlopen` is replaced with a scripted fake, so pacing, token handling and status
classification are all asserted without waiting or reaching Cisco.
"""

from __future__ import annotations

import io
import json
import unittest
import urllib.error

from caia import matching as m
from caia import psirt
from tests.fixtures import psirt_responses as fx


class _Response(io.BytesIO):
    """Minimal stand-in for the object urlopen returns."""

    def __init__(self, payload, status=200):
        super().__init__(json.dumps(payload).encode("utf-8"))
        self.status = status

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def _http_error(status, payload):
    return urllib.error.HTTPError(
        "https://apix.cisco.com/x", status, "err", {},
        io.BytesIO(json.dumps(payload).encode("utf-8")))


class _Opener:
    """Scripted opener. `script` is a list of responses/exceptions to hand back in turn."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def __call__(self, request, timeout=None):
        self.calls.append(request)
        item = self.script.pop(0) if self.script else _Response({})
        if isinstance(item, Exception):
            raise item
        return item


class _Clock:
    """Monotonic clock that only advances when sleep() is called."""

    def __init__(self):
        self.t = 0.0
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.t += seconds

    def now(self):
        return self.t


def _client(script, clock=None):
    clk = clock or _Clock()
    opener = _Opener(script)
    client = psirt.Client("id-value", "secret-value", opener=opener,
                          sleep=clk.sleep, clock=clk.now)
    return client, opener, clk


class FetchTokenTests(unittest.TestCase):
    def test_returns_access_token(self):
        opener = _Opener([_Response(fx.TOKEN)])
        token = psirt.fetch_token("id", "secret", opener=opener)
        self.assertEqual(token, "fixture-token-value")

    def test_posts_form_encoded_client_credentials(self):
        opener = _Opener([_Response(fx.TOKEN)])
        psirt.fetch_token("the-id", "the-secret", opener=opener)
        body = opener.calls[0].data.decode()
        self.assertIn("grant_type=client_credentials", body)
        self.assertIn("client_id=the-id", body)

    def test_rejection_raises_auth_error_with_ciscos_reason(self):
        err = _http_error(401, {"error_description": "invalid_client"})
        with self.assertRaises(psirt.PsirtAuthError) as ctx:
            psirt.fetch_token("id", "secret", opener=_Opener([err]))
        self.assertIn("invalid_client", str(ctx.exception))

    def test_unreachable_raises_distinct_error(self):
        with self.assertRaises(psirt.PsirtUnreachableError) as ctx:
            psirt.fetch_token("id", "secret",
                              opener=_Opener([urllib.error.URLError("proxy refused")]))
        # The message must say connectivity, not credentials (FR-043).
        self.assertIn("connectivity", str(ctx.exception).lower())

    def test_auth_and_unreachable_are_distinguishable(self):
        self.assertTrue(issubclass(psirt.PsirtAuthError, psirt.PsirtError))
        self.assertTrue(issubclass(psirt.PsirtUnreachableError, psirt.PsirtError))
        self.assertFalse(issubclass(psirt.PsirtUnreachableError, psirt.PsirtAuthError))

    def test_missing_token_in_response_is_an_auth_error(self):
        with self.assertRaises(psirt.PsirtAuthError):
            psirt.fetch_token("id", "secret", opener=_Opener([_Response({"scope": "x"})]))

    def test_no_credential_value_appears_in_any_error(self):
        secret = "s3cr3t-do-not-leak"
        cases = [
            _http_error(401, {"error_description": "invalid_client",
                              # Cisco echoing the submitted value back at us:
                              "client_secret": secret}),
            urllib.error.URLError("boom"),
        ]
        for item in cases:
            with self.subTest(item=type(item).__name__):
                try:
                    psirt.fetch_token("the-id", secret, opener=_Opener([item]))
                except psirt.PsirtError as exc:
                    self.assertNotIn(secret, str(exc))
                    self.assertNotIn("the-id", str(exc))


class ClassifyResponseTests(unittest.TestCase):
    def test_200_with_advisories(self):
        outcome, advisories = psirt.classify_response(200, fx.advisories_response(2))
        self.assertEqual(outcome, m.HAS_ADVISORIES)
        self.assertEqual(len(advisories), 2)

    def test_200_with_empty_advisory_list_is_no_data(self):
        outcome, advisories = psirt.classify_response(200, {"advisories": []})
        self.assertEqual(outcome, m.NO_DATA)
        self.assertEqual(advisories, [])

    def test_404_no_data_found(self):
        outcome, _ = psirt.classify_response(404, fx.NO_DATA_FOUND)
        self.assertEqual(outcome, m.NO_DATA)

    def test_404_other_error_code_is_incomplete(self):
        outcome, _ = psirt.classify_response(404, {"errorCode": "VERSION_ID_IS_MANDATORY"})
        self.assertEqual(outcome, m.INCOMPLETE)

    def test_406_invalid_version(self):
        for payload in (fx.INVALID_ASA_VERSION, fx.INVALID_FTD_VERSION):
            outcome, _ = psirt.classify_response(406, payload)
            self.assertEqual(outcome, m.INVALID_VERSION)

    def test_429_is_incomplete_never_a_verdict(self):
        outcome, _ = psirt.classify_response(429, fx.TOO_MANY_REQUESTS)
        self.assertEqual(outcome, m.INCOMPLETE)

    def test_5xx_and_unparseable_are_incomplete(self):
        self.assertEqual(psirt.classify_response(500, {})[0], m.INCOMPLETE)
        self.assertEqual(psirt.classify_response(200, None)[0], m.INCOMPLETE)

    def test_documented_conflated_200_shape_is_honoured(self):
        # The published reference describes this shape; the live API uses status codes.
        # Either must classify as "release unknown", never as clean.
        payload = {"errorCode": "NO_IOS_AFFECTING_ADVISORIES_FOUND; INVALID_IOS_VERSION",
                   "errorMessage": "IOS version not found"}
        outcome, _ = psirt.classify_response(200, payload)
        self.assertEqual(outcome, m.INVALID_VERSION)

    def test_classification_ignores_message_text(self):
        # Same status and errorCode, reworded message -> same outcome.
        a = psirt.classify_response(404, {"errorCode": "NO_DATA_FOUND",
                                          "errorMessage": "No advisories found"})
        b = psirt.classify_response(404, {"errorCode": "NO_DATA_FOUND",
                                          "errorMessage": "Completely different wording"})
        self.assertEqual(a[0], b[0])


class ClientTests(unittest.TestCase):
    def test_get_platforms_accepts_a_bare_list(self):
        client, _, _ = _client([_Response(fx.TOKEN), _Response(fx.PLATFORMS["asa"])])
        rows = client.get_platforms("asa")
        self.assertEqual(len(rows), 9)

    def test_get_platforms_accepts_a_wrapped_object(self):
        client, _, _ = _client([_Response(fx.TOKEN),
                                _Response({"platforms": fx.PLATFORMS["ftd"]})])
        self.assertEqual(len(client.get_platforms("ftd")), 8)

    def test_get_platforms_skips_the_request_for_platformless_families(self):
        client, opener, _ = _client([])
        self.assertEqual(client.get_platforms("fmc"), [])
        self.assertEqual(opener.calls, [])

    def test_get_advisory_returns_the_record(self):
        """Needed only for a bundle advisory that impacts nothing (spec 008 FR-008)."""
        payload = {"advisories": [fx.advisory(advisory_id="cisco-sa-x")]}
        client, opener, _ = _client([_Response(fx.TOKEN), _Response(payload)])
        record = client.get_advisory("cisco-sa-x")
        self.assertEqual(record["advisoryId"], "cisco-sa-x")
        self.assertIn("/advisory/cisco-sa-x", opener.calls[-1].full_url)

    def test_get_advisory_accepts_a_bare_list(self):
        payload = [fx.advisory(advisory_id="cisco-sa-y")]
        client, _, _ = _client([_Response(fx.TOKEN), _Response(payload)])
        self.assertEqual(client.get_advisory("cisco-sa-y")["advisoryId"], "cisco-sa-y")

    def test_get_advisory_returns_none_rather_than_inventing_facts(self):
        """A row without facts beats a row with guessed ones (Principle IV)."""
        client, _, _ = _client([_Response(fx.TOKEN),
                                _http_error(404, {"errorCode": "NO_DATA_FOUND"})])
        self.assertIsNone(client.get_advisory("cisco-sa-missing"))

    def test_get_advisory_surfaces_an_auth_failure(self):
        client, _, _ = _client([_Response(fx.TOKEN),
                                _http_error(401, {"errorCode": "UNAUTHORIZED"}),
                                _Response(fx.TOKEN),
                                _http_error(401, {"errorCode": "UNAUTHORIZED"})])
        with self.assertRaises(psirt.PsirtAuthError):
            client.get_advisory("cisco-sa-x")

    def test_get_advisory_surfaces_unreachable(self):
        client, _, _ = _client([_Response(fx.TOKEN), urllib.error.URLError("down")])
        with self.assertRaises(psirt.PsirtUnreachableError):
            client.get_advisory("cisco-sa-x")

    def test_get_advisory_is_paced_like_every_other_request(self):
        payload = {"advisories": [fx.advisory(advisory_id="cisco-sa-x")]}
        client, _, clk = _client([_Response(fx.TOKEN), _Response(payload),
                                  _Response(payload)])
        client.get_advisory("cisco-sa-x")
        client.get_advisory("cisco-sa-x")
        self.assertTrue(clk.slept, "the second lookup must be paced")

    def test_get_os_data_returns_rows(self):
        client, _, _ = _client([_Response(fx.TOKEN), _Response(fx.OS_DATA["fmc"])])
        rows = client.get_os_data("fmc")
        self.assertEqual(len(rows), 2)
        self.assertNotIn("platform_name", rows[0])

    def test_advisories_query_includes_the_platform_alias(self):
        client, opener, _ = _client([_Response(fx.TOKEN),
                                     _Response(fx.advisories_response(1))])
        outcome, advisories = client.get_advisories("ftd", "7.4.2.3", "ISA3000")
        self.assertEqual(outcome, m.HAS_ADVISORIES)
        self.assertEqual(len(advisories), 1)
        url = opener.calls[-1].full_url
        self.assertIn("platformAlias=ISA3000", url)
        self.assertIn("version=7.4.2.3", url)
        self.assertIn("/OSType/ftd", url)

    def test_advisories_query_omits_alias_for_fmc(self):
        client, opener, _ = _client([_Response(fx.TOKEN), _Response(fx.NO_DATA_FOUND)])
        client.get_advisories("fmc", "7.4.2.3", "SHOULD-BE-IGNORED")
        self.assertNotIn("platformAlias", opener.calls[-1].full_url)

    def test_no_inventory_identifier_is_ever_sent(self):
        # Constitution Networking clause: only family, platform and release go over the wire.
        client, opener, _ = _client([_Response(fx.TOKEN), _Response(fx.NO_DATA_FOUND)])
        client.get_advisories("ftd", "7.4.2.3", "ISA3000")
        url = opener.calls[-1].full_url
        for param in urllib_query_keys(url):
            self.assertIn(param, {"version", "platformAlias"})

    def test_token_is_fetched_once_for_many_requests(self):
        script = [_Response(fx.TOKEN)] + [_Response(fx.NO_DATA_FOUND) for _ in range(3)]
        client, opener, _ = _client(script)
        for _ in range(3):
            client.get_advisories("ftd", "7.4.2.3", "ISA3000")
        token_calls = [c for c in opener.calls if c.full_url == psirt.TOKEN_URL]
        self.assertEqual(len(token_calls), 1)

    def test_token_is_refetched_once_on_a_rejected_token(self):
        script = [
            _Response(fx.TOKEN),                       # initial token
            _http_error(401, {"errorMessage": "expired"}),  # first attempt rejected
            _Response(fx.TOKEN),                       # re-auth
            _Response(fx.advisories_response(1)),      # retry succeeds
        ]
        client, opener, _ = _client(script)
        outcome, _adv = client.get_advisories("ftd", "7.4.2.3", "ISA3000")
        self.assertEqual(outcome, m.HAS_ADVISORIES)
        token_calls = [c for c in opener.calls if c.full_url == psirt.TOKEN_URL]
        self.assertEqual(len(token_calls), 2)

    def test_a_second_rejection_is_not_retried_again(self):
        script = [
            _Response(fx.TOKEN),
            _http_error(401, {}), _Response(fx.TOKEN), _http_error(401, {}),
            _http_error(401, {}),
        ]
        client, _, _ = _client(script)
        outcome, _adv = client.get_advisories("ftd", "7.4.2.3", "ISA3000")
        self.assertEqual(outcome, m.INCOMPLETE)   # never a verdict

    def test_requests_are_paced_within_quota(self):
        script = [_Response(fx.TOKEN)] + [_Response(fx.NO_DATA_FOUND) for _ in range(3)]
        clock = _Clock()
        client, _, _ = _client(script, clock=clock)
        for _ in range(3):
            client.get_advisories("ftd", "7.4.2.3", "ISA3000")
        # First request is immediate; each later one waits out the interval.
        self.assertTrue(clock.slept, "expected pacing sleeps")
        for waited in clock.slept:
            self.assertAlmostEqual(waited, psirt.MIN_INTERVAL, places=5)

    def test_transport_failure_raises_unreachable(self):
        client, _, _ = _client([_Response(fx.TOKEN),
                                urllib.error.URLError("connection reset")])
        with self.assertRaises(psirt.PsirtUnreachableError):
            client.get_advisories("ftd", "7.4.2.3", "ISA3000")

    def test_catalogue_failure_raises_rather_than_returning_empty(self):
        # A silently-empty catalogue would turn every device into Needs review with a
        # misleading reason, so this must fail loudly.
        client, _, _ = _client([_Response(fx.TOKEN), _http_error(500, {})])
        with self.assertRaises(psirt.PsirtError):
            client.get_os_data("asa")

    def test_request_count_is_tracked(self):
        script = [_Response(fx.TOKEN)] + [_Response(fx.NO_DATA_FOUND) for _ in range(2)]
        client, _, _ = _client(script)
        client.get_advisories("ftd", "7.4.2.3", "ISA3000")
        client.get_advisories("ftd", "7.4.2.1", "FPR1000")
        self.assertEqual(client.request_count, 2)


def urllib_query_keys(url):
    import urllib.parse as up
    return set(up.parse_qs(up.urlparse(url).query).keys())


if __name__ == "__main__":
    unittest.main()
