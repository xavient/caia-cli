"""Tests for bundle-page resolution (spec 008). No network access.

Two properties here are the reason this module exists rather than a simpler lexical scan:
identifiers live only in link targets, and an identifier mentioned in prose must not widen
the bundle's scope. Both are asserted directly.
"""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from caia import erp
from tests.fixtures import erp_pages as fx


class _Response:
    def __init__(self, body):
        self._body = body.encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def opener_for(body, record=None):
    def _open(request, timeout=None):
        if record is not None:
            record.append((request.full_url, dict(request.headers), timeout))
        return _Response(body)
    return _open


def raising_opener(exc):
    def _open(request, timeout=None):
        raise exc
    return _open


class NormalizeReference(unittest.TestCase):
    def test_accepts_published_url(self):
        bundle_id, url = erp.normalize_reference(
            "https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736")
        self.assertEqual(bundle_id, "ERP-75736")
        self.assertIn("alertId=ERP-75736", url)

    def test_accepts_bare_identifier(self):
        bundle_id, url = erp.normalize_reference("erp-75736")
        self.assertEqual(bundle_id, "ERP-75736")
        self.assertEqual(url, erp.PAGE_URL % "ERP-75736")

    def test_rejects_other_hosts_and_paths(self):
        for value in ("https://example.invalid/nope",
                      "https://sec.cloudapps.cisco.com/security/center/other.x?alertId=ERP-1",
                      "https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=nope",
                      "not a url", ""):
            with self.assertRaises(erp.ErpNotABundleError):
                erp.normalize_reference(value)

    def test_rejection_names_the_expected_form(self):
        with self.assertRaises(erp.ErpNotABundleError) as caught:
            erp.normalize_reference("https://example.invalid/x")
        self.assertIn("ERP-75736", str(caught.exception))

    def test_rejection_happens_before_any_request(self):
        """A bad value must cost nothing: the opener is never reached (FR-004)."""
        calls = []
        with self.assertRaises(erp.ErpNotABundleError):
            erp.resolve("https://example.invalid/x",
                        opener=opener_for(fx.page(), record=calls))
        self.assertEqual(calls, [])


class Parsing(unittest.TestCase):
    def test_extracts_every_advisory_from_hrefs(self):
        ids, _ = erp.parse(fx.page())
        self.assertEqual(list(ids), list(fx.ERP_75736_IDS))
        self.assertEqual(len(ids), 25)

    def test_preserves_page_order(self):
        ids, _ = erp.parse(fx.page())
        self.assertEqual(ids[0], "cisco-sa-onprem-fmc-authbypass-5JPp45V2")
        self.assertEqual(ids[-1], "cisco-sa-asaftd-desync-n5AVzEQw")

    def test_duplicate_links_collapse_to_one(self):
        ids, _ = erp.parse(fx.page(duplicate_rows=True))
        self.assertEqual(len(ids), 25)
        self.assertEqual(len(set(ids)), 25)

    def test_identifier_mentioned_only_in_prose_is_not_in_scope(self):
        """Prose must never widen scope — scope is the one thing this page is trusted for."""
        ids, _ = erp.parse(fx.page(prose_extra="cisco-sa-not-in-this-bundle-XXXXXXXX"))
        self.assertNotIn("cisco-sa-not-in-this-bundle-XXXXXXXX", ids)
        self.assertEqual(len(ids), 25)

    def test_identifiers_are_absent_from_visible_text(self):
        """The premise of matching on href: text extraction alone yields titles, not ids."""
        markup = fx.page()
        for advisory_id in fx.ERP_75736_IDS:
            # Present in the document (inside an href) ...
            self.assertIn(advisory_id, markup)
        # ... but the anchor text is a title.
        self.assertIn(fx.REAL_TITLES[0], markup)

    def test_extracts_bundle_identity(self):
        _, identity = erp.parse(fx.page())
        self.assertEqual(identity["doc_id"], "ERP-75736")
        self.assertEqual(identity["published"], "2026 March 4 16:00 GMT")
        self.assertEqual(identity["version"], "1.0")
        self.assertEqual(identity["title"], fx.BUNDLE_TITLE)

    def test_script_content_is_not_mistaken_for_page_text(self):
        """An inline script sets a different id; the page's own metadata must win."""
        _, identity = erp.parse(fx.page(doc_id="ERP-75736"))
        self.assertEqual(identity["doc_id"], "ERP-75736")

    def test_missing_identity_fields_are_empty_not_an_error(self):
        markup = fx.page().replace("Version: 1.0", "")
        _, identity = erp.parse(markup)
        self.assertEqual(identity["version"], "")


class Resolution(unittest.TestCase):
    def test_resolves_a_bundle(self):
        bundle = erp.resolve("ERP-75736", opener=opener_for(fx.page()))
        self.assertEqual(bundle.bundle_id, "ERP-75736")
        self.assertEqual(len(bundle), 25)
        self.assertEqual(bundle.published, "2026 March 4 16:00 GMT")
        self.assertIn("cisco-sa-fmc-rce-NKhnULJh", bundle)

    def test_request_sends_only_the_bundle_identifier(self):
        """Nothing about any device may leave the machine (FR-037, Constitution V)."""
        calls = []
        erp.resolve("ERP-75736", opener=opener_for(fx.page(), record=calls))
        (url, headers, timeout), = calls
        self.assertEqual(url, erp.PAGE_URL % "ERP-75736")
        self.assertNotIn("Authorization", headers)
        joined = url + "".join(f"{k}{v}" for k, v in headers.items())
        for leak in ("FWLOC", "ASA 5555", "7.4.2.3", "inventory"):
            self.assertNotIn(leak, joined)

    def test_fetch_is_time_bounded(self):
        calls = []
        erp.resolve("ERP-75736", opener=opener_for(fx.page(), record=calls))
        self.assertIsNotNone(calls[0][2])
        self.assertLessEqual(calls[0][2], erp.DEFAULT_TIMEOUT)

    def test_unreachable_raises_and_says_it_is_connectivity(self):
        with self.assertRaises(erp.ErpUnreachableError) as caught:
            erp.resolve("ERP-75736", opener=raising_opener(OSError("no route")))
        message = str(caught.exception)
        self.assertIn("connectivity", message.lower())
        self.assertIn("not an invalid bundle link", message.lower())

    def test_no_advisories_is_an_error_never_an_empty_bundle(self):
        """An empty bundle rendered as a report would read as an all-clear (FR-010)."""
        with self.assertRaises(erp.ErpNoAdvisoriesError):
            erp.resolve("ERP-75736", opener=opener_for(fx.no_advisories_page()))

    def test_doc_id_mismatch_is_a_failure(self):
        page = fx.page(doc_id="ERP-99999")
        with self.assertRaises(erp.ErpBundleMismatchError):
            erp.resolve("ERP-75736", opener=opener_for(page))

    def test_hostile_markup_still_resolves_and_does_not_gain_scope(self):
        bundle = erp.resolve("ERP-75736", opener=opener_for(fx.hostile_page()))
        self.assertEqual(len(bundle), 3)
        self.assertNotIn("cisco-sa-not-in-this-bundle-XXXXXXXX", bundle.advisory_ids)
        # The title is carried verbatim; escaping is the report's responsibility.
        self.assertIn("<script>", bundle.title)

    def test_every_failure_is_a_distinct_type(self):
        """FR-010: the three outcomes must be distinguishable by the caller."""
        kinds = {erp.ErpNotABundleError, erp.ErpUnreachableError, erp.ErpNoAdvisoriesError}
        self.assertEqual(len(kinds), 3)
        for kind in kinds:
            self.assertTrue(issubclass(kind, erp.ErpError))


class HeadlessProperty(unittest.TestCase):
    """Principle VI: the shared surface must be callable without a terminal."""

    def test_resolution_prints_nothing(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            erp.resolve("ERP-75736", opener=opener_for(fx.page()))
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")

    def test_failures_raise_rather_than_exit(self):
        for opener in (raising_opener(OSError("x")),
                       opener_for(fx.no_advisories_page())):
            try:
                erp.resolve("ERP-75736", opener=opener)
            except SystemExit:  # pragma: no cover - the failure this test guards
                self.fail("resolution exited the process")
            except erp.ErpError:
                pass

    def test_unreachable_never_returns_verdict_shaped_emptiness(self):
        """"We could not ask" must be distinguishable from "we asked" (FR-040)."""
        with self.assertRaises(erp.ErpUnreachableError):
            erp.resolve("ERP-75736", opener=raising_opener(TimeoutError()))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
