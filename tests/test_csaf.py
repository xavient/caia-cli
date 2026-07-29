"""Tests for `caia.csaf` — retrieval, classification, and the two permitted normalisations.

Every test runs with no credentials and no network access, from documents recorded on 2026-07-28
(`tests/fixtures/csaf_documents.py`). The constitution requires that: the tool offers no offline
preview, so this suite is the only way to verify a change to what the report attributes to Cisco.

Two obligations shape the normalisation tests. The constitution's Tests gate requires a test *per*
normalisation plus a further test asserting **no other alteration occurs** — because "we tidied it
slightly" is how a security advisory gets silently edited. FR-013 restates it.
"""

from __future__ import annotations

import io
import json
import sys
import unittest
import urllib.error

from caia import csaf
from tests.fixtures import csaf_documents as F

URL = "https://sec.cloudapps.cisco.com/security/center/contentjson/x/csaf/x.json"


# --------------------------------------------------------------------------- #
# Fake openers
# --------------------------------------------------------------------------- #
class _Response(io.BytesIO):
    """A urlopen-like response that records how much of it was actually read."""

    def __init__(self, body):
        super().__init__(body)
        self.status = 200
        self.bytes_served = 0

    def read(self, size=-1):
        chunk = super().read(size) if size and size > 0 else super().read()
        self.bytes_served += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def serving(body, record=None):
    """An opener that serves `body`, appending each captured request to `record`."""
    def opener(request, timeout=None):
        if record is not None:
            record.append(request)
        response = _Response(body)
        if record is not None:
            record[-1].response = response
        return response
    return opener


def failing(error, attempts=None):
    def opener(request, timeout=None):
        if attempts is not None:
            attempts.append(request)
        raise error
    return opener


def failing_then(error, body, attempts):
    def opener(request, timeout=None):
        attempts.append(request)
        if len(attempts) == 1:
            raise error
        return _Response(body)
    return opener


# --------------------------------------------------------------------------- #
# Normalisation 1 — link markup (FR-014)
# --------------------------------------------------------------------------- #
class LinkMarkupNormalisation(unittest.TestCase):

    def test_removes_intra_advisory_anchor_and_keeps_link_text(self):
        got = csaf.strip_link_markup(
            'see the Fixed Software ["#fs"] section of this advisory.')
        self.assertEqual(got, "see the Fixed Software section of this advisory.")

    def test_removes_external_url_and_keeps_link_text(self):
        got = csaf.strip_link_markup(
            'see the Snort website ["https://www.snort.org/"].')
        self.assertEqual(got, "see the Snort website.")

    def test_leaves_text_without_markup_untouched(self):
        plain = "This vulnerability affects Cisco Secure FMC Software."
        self.assertEqual(csaf.strip_link_markup(plain), plain)

    def test_every_recorded_statement_loses_all_bracket_markup(self):
        for name, text in (("worked", F.WORKED_EXAMPLE_VULNERABLE),
                           ("product", F.PRODUCT_HEADINGS_VULNERABLE),
                           ("procedure", F.PROCEDURE_HEADINGS_VULNERABLE),
                           ("angle", F.ANGLE_BRACKETS_VULNERABLE)):
            with self.subTest(name):
                self.assertIn('["', text, "fixture should carry markup to remove")
                self.assertNotIn('["', csaf.strip_link_markup(text))


# --------------------------------------------------------------------------- #
# Normalisation 2 — navigational sentences (FR-015)
# --------------------------------------------------------------------------- #
class NavigationalNormalisation(unittest.TestCase):
    """The half of this rule that is easy to get wrong is the half that KEEPS text.

    31 sentences in the reference bundle are pure directions and must go. 25 more name a section
    while making a substantive claim about which products are affected, and must stay. A pattern
    that keys on "mentions a section" would delete all 56.
    """

    def test_drops_the_fixed_software_direction(self):
        got = csaf.drop_navigational(
            'For information about which Cisco software releases are vulnerable, see the Fixed '
            'Software ["#fs"] section of this advisory.')
        self.assertEqual(got, "")

    def test_drops_the_for_more_information_variant(self):
        got = csaf.drop_navigational(
            'For more information, see the Fixed Software ["#fs"] section of this advisory.')
        self.assertEqual(got, "")

    def test_keeps_the_substantive_only_products_listed_sentence(self):
        sentence = ('Only products listed in the Vulnerable Products ["#vp"] section of this '
                    'advisory are known to be affected by this vulnerability.')
        self.assertEqual(csaf.drop_navigational(sentence), sentence)

    def test_keeps_a_substantive_sentence_and_drops_a_direction_beside_it(self):
        got = csaf.drop_navigational(
            'This vulnerability affects Cisco Secure FMC Software. For information about which '
            'Cisco software releases are vulnerable, see the Fixed Software ["#fs"] section of '
            'this advisory.')
        self.assertEqual(got, "This vulnerability affects Cisco Secure FMC Software.")

    def test_keeps_a_sentence_naming_a_section_without_an_anchor(self):
        # No `["#…"]` anchor, so it is prose about a section rather than a link to one.
        sentence = "See the Details section in the bug IDs at the top of this advisory."
        self.assertEqual(csaf.drop_navigational(sentence), sentence)

    def test_every_recorded_statement_keeps_its_only_products_listed_claim(self):
        for name, text in (("worked", F.WORKED_EXAMPLE_NOT_VULNERABLE),
                           ("product", F.PRODUCT_HEADINGS_NOT_VULNERABLE),
                           ("procedure", F.PROCEDURE_HEADINGS_NOT_VULNERABLE),
                           ("angle", F.ANGLE_BRACKETS_NOT_VULNERABLE)):
            with self.subTest(name):
                rendered = csaf.statement(csaf.NOT_VULNERABLE_TITLE, text).text()
                self.assertIn("Only products listed in the Vulnerable Products section",
                              rendered)


# --------------------------------------------------------------------------- #
# No other alteration (FR-013, constitution Tests gate)
# --------------------------------------------------------------------------- #
class NoOtherAlteration(unittest.TestCase):
    """Reconstruct each statement by applying ONLY the two documented normalisations, and assert the
    module's output is identical. Any third transformation — case, punctuation, whitespace
    collapsing, reordering, truncation — shows up here as a mismatch."""

    def _reference(self, text):
        lines = []
        for line in text.split("\r\n"):
            body = csaf.strip_link_markup(csaf.drop_navigational(line)).strip()
            lines.append(body)
        out, previous_blank = [], False
        for body in lines:
            if not body:
                if out and not previous_blank:
                    out.append("")
                previous_blank = True
            else:
                out.append(body)
                previous_blank = False
        while out and not out[-1]:
            out.pop()
        return "\n".join(out)

    def test_output_is_exactly_the_two_normalisations_and_nothing_more(self):
        for name, text in (("worked-vp", F.WORKED_EXAMPLE_VULNERABLE),
                           ("worked-nv", F.WORKED_EXAMPLE_NOT_VULNERABLE),
                           ("product-vp", F.PRODUCT_HEADINGS_VULNERABLE),
                           ("product-nv", F.PRODUCT_HEADINGS_NOT_VULNERABLE),
                           ("procedure-vp", F.PROCEDURE_HEADINGS_VULNERABLE),
                           ("procedure-nv", F.PROCEDURE_HEADINGS_NOT_VULNERABLE),
                           ("angle-vp", F.ANGLE_BRACKETS_VULNERABLE),
                           ("angle-nv", F.ANGLE_BRACKETS_NOT_VULNERABLE)):
            with self.subTest(name):
                self.assertEqual(csaf.statement("t", text).text(), self._reference(text))

    def test_no_word_present_in_cisco_text_is_invented_or_lost(self):
        """Every word surviving the two normalisations appears in the output, and no word appears
        that Cisco did not publish."""
        for name, text in (("product-vp", F.PRODUCT_HEADINGS_VULNERABLE),
                           ("procedure-vp", F.PROCEDURE_HEADINGS_VULNERABLE)):
            with self.subTest(name):
                rendered = set(csaf.statement("t", text).text().split())
                allowed = set(self._reference(text).split())
                self.assertEqual(rendered - allowed, set(), "invented words")
                self.assertEqual(allowed - rendered, set(), "lost words")


# --------------------------------------------------------------------------- #
# The worked example, character for character (SC-003)
# --------------------------------------------------------------------------- #
EXPECTED_WORKED_EXAMPLE = """Vulnerable Products:
This vulnerability affects Cisco Secure FMC Software, regardless of device configuration.

Products Confirmed Not Vulnerable:
Only products listed in the Vulnerable Products section of this advisory are known to be affected by this vulnerability.

Cisco has confirmed that this vulnerability does not affect the following Cisco products:

Cloud-Delivered FMC (cdFMC)
Secure Firewall Adaptive Security Appliance (ASA) Software
Secure Firewall Threat Defense (FTD) Software
Security Cloud Control (SCC), formerly Defense Orchestrator"""


class WorkedExample(unittest.TestCase):

    def test_renders_exactly_the_expected_text(self):
        scope = csaf.retrieve(
            F.WORKED_EXAMPLE_ID, URL,
            opener=serving(F.as_body(F.worked_example())), sleep=lambda _s: None)
        got = (f"{scope.vulnerable.title}:\n{scope.vulnerable.text()}\n\n"
               f"{scope.not_vulnerable.title}:\n{scope.not_vulnerable.text()}")
        self.assertEqual(got, EXPECTED_WORKED_EXAMPLE)


# --------------------------------------------------------------------------- #
# Structure (FR-017)
# --------------------------------------------------------------------------- #
class StructurePreserved(unittest.TestCase):

    def test_indented_line_becomes_a_heading(self):
        blocks = csaf.parse_blocks("Lead paragraph.\r\n  Cisco IOS XE Software\r\nBody.")
        self.assertEqual([b.kind for b in blocks],
                         [csaf.Block.TEXT, csaf.Block.HEADING, csaf.Block.TEXT])
        self.assertEqual(blocks[1].text, "Cisco IOS XE Software")

    def test_blank_line_becomes_one_break_however_many_there_are(self):
        blocks = csaf.parse_blocks("First.\r\n\r\n\r\n\r\nSecond.")
        self.assertEqual([b.kind for b in blocks],
                         [csaf.Block.TEXT, csaf.Block.BREAK, csaf.Block.TEXT])

    def test_one_item_per_line_list_is_not_run_together(self):
        """Each named product occupies its own line, and they stay consecutive.

        Asserting on the *joined* text would be vacuous — joining with a space recreates the
        concatenation the test claims to reject. The line positions are the real evidence.
        """
        statement = csaf.statement(csaf.NOT_VULNERABLE_TITLE,
                                   F.WORKED_EXAMPLE_NOT_VULNERABLE)
        lines = statement.text().split("\n")
        products = ["Cloud-Delivered FMC (cdFMC)",
                    "Secure Firewall Adaptive Security Appliance (ASA) Software",
                    "Secure Firewall Threat Defense (FTD) Software",
                    "Security Cloud Control (SCC), formerly Defense Orchestrator"]
        for product in products:
            self.assertIn(product, lines, f"{product!r} is not on a line of its own")
        positions = [lines.index(p) for p in products]
        self.assertEqual(positions, list(range(positions[0], positions[0] + 4)),
                         "the four products must occupy four consecutive lines")

    def test_leading_and_trailing_breaks_are_dropped(self):
        blocks = csaf.parse_blocks("\r\n\r\nOnly line.\r\n\r\n")
        self.assertEqual([b.kind for b in blocks], [csaf.Block.TEXT])

    def test_recorded_multi_section_statement_keeps_its_headings(self):
        blocks = csaf.statement("t", F.PRODUCT_HEADINGS_VULNERABLE).blocks
        headings = [b.text for b in blocks if b.kind == csaf.Block.HEADING]
        self.assertGreaterEqual(len(headings), 3)
        self.assertIn("Cisco IOS XE Software", headings)


# --------------------------------------------------------------------------- #
# FR-016 — normalisation cannot empty a non-empty statement
# --------------------------------------------------------------------------- #
class NeverEmptied(unittest.TestCase):

    def test_statement_of_only_navigational_sentences_falls_back_to_the_original(self):
        only_directions = ('For information about which Cisco software releases are vulnerable, '
                           'see the Fixed Software ["#fs"] section of this advisory.')
        result = csaf.statement(csaf.VULNERABLE_TITLE, only_directions)
        self.assertTrue(result.available)
        self.assertIn("Fixed Software", result.text())

    def test_genuinely_empty_text_is_no_content_not_an_empty_statement(self):
        for value in ("", "   ", "\r\n\r\n", None):
            with self.subTest(repr(value)):
                result = csaf.statement(csaf.VULNERABLE_TITLE, value)
                self.assertFalse(result.available)
                self.assertEqual(result.unavailable, csaf.NO_CONTENT)

    def test_no_recorded_statement_is_emptied(self):
        for text in (F.WORKED_EXAMPLE_VULNERABLE, F.WORKED_EXAMPLE_NOT_VULNERABLE,
                     F.PRODUCT_HEADINGS_VULNERABLE, F.PRODUCT_HEADINGS_NOT_VULNERABLE,
                     F.PROCEDURE_HEADINGS_VULNERABLE, F.PROCEDURE_HEADINGS_NOT_VULNERABLE,
                     F.ANGLE_BRACKETS_VULNERABLE, F.ANGLE_BRACKETS_NOT_VULNERABLE):
            self.assertTrue(csaf.statement("t", text).text().strip())


# --------------------------------------------------------------------------- #
# Extract selection (FR-031, FR-048)
# --------------------------------------------------------------------------- #
class ExtractSelection(unittest.TestCase):

    def test_a_short_statement_is_returned_whole_with_no_remainder(self):
        blocks = csaf.statement("t", F.WORKED_EXAMPLE_VULNERABLE).blocks
        extract, remainder = csaf.split_extract(blocks)
        self.assertEqual(len(extract), len(blocks))
        self.assertEqual(remainder, ())

    def test_no_recorded_not_vulnerable_statement_is_ever_collapsed(self):
        """Its substance is the list of products Cisco rules out, and that list follows a
        boilerplate opener present in 25 of 25 advisories. Collapsing it would show the boilerplate
        and hide the list."""
        for name, text in (("worked", F.WORKED_EXAMPLE_NOT_VULNERABLE),
                           ("product", F.PRODUCT_HEADINGS_NOT_VULNERABLE),
                           ("procedure", F.PROCEDURE_HEADINGS_NOT_VULNERABLE),
                           ("angle", F.ANGLE_BRACKETS_NOT_VULNERABLE)):
            with self.subTest(name):
                blocks = csaf.statement(csaf.NOT_VULNERABLE_TITLE, text).blocks
                _, remainder = csaf.split_extract(blocks)
                self.assertEqual(remainder, (), "a not-vulnerable statement was collapsed")

    def test_the_worked_examples_ruled_out_products_are_all_visible(self):
        blocks = csaf.statement(csaf.NOT_VULNERABLE_TITLE,
                                F.WORKED_EXAMPLE_NOT_VULNERABLE).blocks
        extract, _ = csaf.split_extract(blocks)
        visible = " ".join(b.text for b in extract)
        for product in ("Cloud-Delivered FMC (cdFMC)",
                        "Secure Firewall Adaptive Security Appliance (ASA) Software",
                        "Secure Firewall Threat Defense (FTD) Software",
                        "Security Cloud Control (SCC), formerly Defense Orchestrator"):
            self.assertIn(product, visible)

    def test_the_threshold_is_a_stated_number(self):
        self.assertIsInstance(csaf.COLLAPSE_ABOVE_CHARS, int)
        self.assertGreater(csaf.COLLAPSE_ABOVE_CHARS, 818,
                           "must exceed the longest recorded not-vulnerable statement")
        self.assertLess(csaf.COLLAPSE_ABOVE_CHARS, 3594,
                        "must collapse the long multi-section scope statements")

    def test_extract_carries_headings_but_never_their_bodies(self):
        blocks = csaf.statement("t", F.PRODUCT_HEADINGS_VULNERABLE).blocks
        extract, remainder = csaf.split_extract(blocks)
        all_headings = {b.text for b in blocks if b.kind == csaf.Block.HEADING}
        self.assertEqual({b.text for b in extract if b.kind == csaf.Block.HEADING},
                         all_headings)
        self.assertTrue(remainder, "a multi-section statement must have hidden text")
        self.assertFalse(any(b.kind == csaf.Block.HEADING for b in remainder))

    def test_procedure_headings_advisory_keeps_its_scope_claim(self):
        """The case that broke the original FR-031 rule.

        Its sub-headings are diagnostic procedures and its scope claim sits above the first one. An
        extract built from "every heading plus its opening paragraph" dropped the claim and showed
        five "Determine whether…" steps instead.
        """
        blocks = csaf.statement("t", F.PROCEDURE_HEADINGS_VULNERABLE).blocks
        extract, _ = csaf.split_extract(blocks)
        text = "\n".join(b.text for b in extract)
        self.assertIn("At the time of publication, this vulnerability affected Cisco products",
                      text)
        self.assertNotIn("To determine if Snort 3 is running", text)

    def test_extract_and_remainder_together_lose_no_content_block(self):
        for text in (F.PRODUCT_HEADINGS_VULNERABLE, F.PROCEDURE_HEADINGS_VULNERABLE,
                     F.ANGLE_BRACKETS_VULNERABLE, F.WORKED_EXAMPLE_NOT_VULNERABLE):
            with self.subTest(text[:30]):
                blocks = csaf.statement("t", text).blocks
                extract, remainder = csaf.split_extract(blocks)
                content = [b for b in blocks if b.kind != csaf.Block.BREAK]
                split = ([b for b in extract if b.kind != csaf.Block.BREAK]
                         + [b for b in remainder if b.kind != csaf.Block.BREAK])
                self.assertEqual(len(split), len(content))
                self.assertEqual({b.text for b in split}, {b.text for b in content})


# --------------------------------------------------------------------------- #
# Incremental document-only read (FR-040)
# --------------------------------------------------------------------------- #
class IncrementalRead(unittest.TestCase):

    def test_stops_reading_once_document_is_complete(self):
        body = F.as_body(F.worked_example())          # `document` first, then bulk
        record = []
        csaf.fetch_document(URL, opener=serving(body, record), chunk_bytes=4096)
        served = record[0].response.bytes_served
        self.assertLess(served, len(body) // 2,
                        f"read {served} of {len(body)} bytes — the early stop did not happen")

    def test_tiny_chunks_still_yield_the_whole_document(self):
        document = csaf.fetch_document(
            URL, opener=serving(F.as_body(F.product_headings())), chunk_bytes=97)
        titles = [n["title"] for n in document["notes"]]
        self.assertIn(csaf.VULNERABLE_TITLE, titles)
        self.assertIn(csaf.NOT_VULNERABLE_TITLE, titles)

    def test_multibyte_character_split_across_a_chunk_boundary_survives(self):
        """Decoding a partial buffer with errors="ignore" would drop the character silently.

        The chunk size is chosen so the boundary lands inside the em dash's UTF-8 bytes.
        """
        marker = "Cisco Secure Firewall — ASA Software"
        document = F.document("cisco-sa-x", marker, "Not vulnerable.")
        body = F.as_body(document, trailing=False)
        cut = body.index("—".encode("utf-8")) + 1
        got = csaf.fetch_document(URL, opener=serving(body), chunk_bytes=cut)
        text = got["notes"][0]["text"] if got["notes"][0]["title"] == csaf.VULNERABLE_TITLE \
            else got["notes"][1]["text"]
        self.assertEqual(text, marker)
        self.assertNotIn("�", text)

    def test_falls_back_to_the_whole_body_when_document_is_not_first(self):
        body = json.dumps({"product_tree": {"x": 1},
                           "document": F.worked_example()}).encode("utf-8")
        document = csaf.fetch_document(URL, opener=serving(body), chunk_bytes=64,
                                       buffer_cap=128)
        self.assertEqual(document["tracking"]["id"], F.WORKED_EXAMPLE_ID)


# --------------------------------------------------------------------------- #
# Classification into the closed cause set (FR-027, FR-044, FR-045)
# --------------------------------------------------------------------------- #
class Classification(unittest.TestCase):

    def _cause(self, opener, advisory_id=F.WORKED_EXAMPLE_ID):
        scope = csaf.retrieve(advisory_id, URL, opener=opener, sleep=lambda _s: None)
        self.assertEqual(scope.vulnerable.unavailable, scope.not_vulnerable.unavailable)
        return scope.vulnerable.unavailable

    def test_empty_body_is_no_content_not_a_statement_with_no_content(self):
        """Cisco serves a document that does not exist as HTTP 200 with zero bytes. Classifying on
        the status code would read that as success."""
        self.assertEqual(self._cause(serving(F.EMPTY_BODY)), csaf.NO_CONTENT)

    def test_truncated_json_is_unreadable(self):
        self.assertEqual(self._cause(serving(F.UNPARSEABLE_BODY)), csaf.UNREADABLE)

    def test_html_error_page_is_unreadable(self):
        self.assertEqual(self._cause(serving(F.NOT_JSON_BODY)), csaf.UNREADABLE)

    def test_payload_without_a_document_section_is_unreadable(self):
        self.assertEqual(self._cause(serving(F.NO_DOCUMENT_BODY)), csaf.UNREADABLE)

    def test_transport_failure_is_unreachable(self):
        self.assertEqual(self._cause(failing(urllib.error.URLError("no route"))),
                         csaf.UNREACHABLE)

    def test_http_error_is_unreachable_not_unreadable(self):
        error = urllib.error.HTTPError(URL, 503, "busy", None, None)
        self.assertEqual(self._cause(failing(error)), csaf.UNREACHABLE)

    def test_document_for_another_advisory_is_identity_mismatch(self):
        body = F.mismatched_body(F.WORKED_EXAMPLE_ID, "cisco-sa-someone-else-AAAA")
        self.assertEqual(self._cause(serving(body)), csaf.IDENTITY_MISMATCH)

    def test_missing_url_is_no_content(self):
        scope = csaf.retrieve(F.WORKED_EXAMPLE_ID, "", sleep=lambda _s: None)
        self.assertEqual(scope.vulnerable.unavailable, csaf.NO_CONTENT)

    def test_every_cause_is_in_the_closed_set(self):
        self.assertEqual(len(csaf.CAUSES), 5)
        for cause in (csaf.UNREACHABLE, csaf.NO_CONTENT, csaf.UNREADABLE,
                      csaf.IDENTITY_MISMATCH, csaf.NOT_REACHED):
            self.assertIn(cause, csaf.CAUSES)

    def test_a_statement_cannot_carry_an_invented_cause(self):
        with self.assertRaises(ValueError):
            csaf.ScopeStatement("t", unavailable="probably-fine")

    def test_a_statement_is_never_both_present_and_unavailable_nor_neither(self):
        with self.assertRaises(ValueError):
            csaf.ScopeStatement("t")
        with self.assertRaises(ValueError):
            csaf.ScopeStatement("t", blocks=(csaf.Block(csaf.Block.TEXT, "x"),),
                                unavailable=csaf.NO_CONTENT)


class IdentityCheck(unittest.TestCase):

    def test_no_text_from_a_mismatched_document_reaches_the_result(self):
        body = F.mismatched_body(F.WORKED_EXAMPLE_ID, "cisco-sa-someone-else-AAAA")
        scope = csaf.retrieve(F.WORKED_EXAMPLE_ID, URL, opener=serving(body),
                              sleep=lambda _s: None)
        self.assertEqual(scope.vulnerable.blocks, ())
        self.assertEqual(scope.not_vulnerable.blocks, ())
        self.assertNotIn("Secure FMC Software", repr(scope))

    def test_a_document_that_states_no_identity_is_accepted(self):
        document = F.worked_example()
        document["tracking"].pop("id")
        scope = csaf.retrieve(F.WORKED_EXAMPLE_ID, URL,
                              opener=serving(F.as_body(document, trailing=False)),
                              sleep=lambda _s: None)
        self.assertTrue(scope.vulnerable.available)


class StatementSelection(unittest.TestCase):

    def test_only_the_two_permitted_notes_are_read(self):
        document = F.worked_example()
        titles = [n["title"] for n in document["notes"]]
        self.assertIn("Summary", titles, "fixture must carry notes we must ignore")
        self.assertIn("Fixed Software", titles)
        vulnerable, not_vulnerable, _ = csaf.statements(document, F.WORKED_EXAMPLE_ID)
        rendered = vulnerable.text() + not_vulnerable.text()
        for note in document["notes"]:
            if note["title"] not in (csaf.VULNERABLE_TITLE, csaf.NOT_VULNERABLE_TITLE):
                self.assertNotIn(note["text"][:60], rendered)

    def test_a_document_missing_one_statement_marks_only_that_one(self):
        document = F.document(F.WORKED_EXAMPLE_ID, F.WORKED_EXAMPLE_VULNERABLE, None)
        vulnerable, not_vulnerable, _ = csaf.statements(document, F.WORKED_EXAMPLE_ID)
        self.assertTrue(vulnerable.available)
        self.assertEqual(not_vulnerable.unavailable, csaf.NO_CONTENT)

    def test_revision_is_captured(self):
        vulnerable, _, revision = csaf.statements(F.worked_example(), F.WORKED_EXAMPLE_ID)
        self.assertEqual(revision, F.WORKED_EXAMPLE_REVISION)
        self.assertTrue(vulnerable.available)

    def test_absent_revision_is_empty_not_invented(self):
        document = F.worked_example()
        document["tracking"].pop("version")
        _, _, revision = csaf.statements(document, F.WORKED_EXAMPLE_ID)
        self.assertEqual(revision, "")

    def test_the_document_title_is_never_used(self):
        document = F.worked_example()
        vulnerable, not_vulnerable, _ = csaf.statements(document, F.WORKED_EXAMPLE_ID)
        self.assertNotIn("must NOT take from here",
                         vulnerable.text() + not_vulnerable.text())


# --------------------------------------------------------------------------- #
# Retry (FR-043)
# --------------------------------------------------------------------------- #
class Retry(unittest.TestCase):

    def test_transport_failure_is_retried_once_and_can_succeed(self):
        attempts = []
        opener = failing_then(urllib.error.URLError("flaky proxy"),
                              F.as_body(F.worked_example(), trailing=False), attempts)
        scope = csaf.retrieve(F.WORKED_EXAMPLE_ID, URL, opener=opener, sleep=lambda _s: None)
        self.assertEqual(len(attempts), 2)
        self.assertTrue(scope.vulnerable.available)

    def test_transport_failure_twice_gives_up_at_two_attempts(self):
        attempts = []
        csaf.retrieve(F.WORKED_EXAMPLE_ID, URL,
                      opener=failing(urllib.error.URLError("down"), attempts),
                      sleep=lambda _s: None)
        self.assertEqual(len(attempts), 2)

    def test_deterministic_failures_are_never_retried(self):
        """An empty body, unreadable content, and an identity mismatch fail identically on a second
        attempt, so retrying only spends time."""
        cases = {
            "empty": F.EMPTY_BODY,
            "unparseable": F.UNPARSEABLE_BODY,
            "no-document": F.NO_DOCUMENT_BODY,
            "mismatch": F.mismatched_body(F.WORKED_EXAMPLE_ID, "cisco-sa-other-BBBB"),
        }
        for name, body in cases.items():
            with self.subTest(name):
                record = []
                csaf.retrieve(F.WORKED_EXAMPLE_ID, URL, opener=serving(body, record),
                              sleep=lambda _s: None)
                self.assertEqual(len(record), 1)

    def test_attempts_never_exceed_two_for_any_failure(self):
        for name, opener_factory in (
                ("transport", lambda rec: failing(urllib.error.URLError("x"), rec)),
                ("empty", lambda rec: serving(F.EMPTY_BODY, rec)),
                ("unreadable", lambda rec: serving(F.NOT_JSON_BODY, rec))):
            with self.subTest(name):
                record = []
                csaf.retrieve(F.WORKED_EXAMPLE_ID, URL, opener=opener_factory(record),
                              sleep=lambda _s: None)
                self.assertLessEqual(len(record), 2)


# --------------------------------------------------------------------------- #
# Pacing (FR-046)
# --------------------------------------------------------------------------- #
class Pacing(unittest.TestCase):

    def test_requests_are_sequential_and_separated_by_a_delay(self):
        slept = []
        targets = {f"cisco-sa-{n}": URL for n in range(4)}
        csaf.retrieve_many(targets, opener=serving(F.EMPTY_BODY), sleep=slept.append)
        self.assertEqual(len(slept), 3, "one delay between each pair, none before the first")
        self.assertTrue(all(s == csaf.COURTESY_DELAY for s in slept))

    def test_single_target_waits_for_nothing(self):
        slept = []
        csaf.retrieve_many({"cisco-sa-1": URL}, opener=serving(F.EMPTY_BODY),
                           sleep=slept.append)
        self.assertEqual(slept, [])

    def test_the_delay_sits_inside_the_band_the_spec_requires(self):
        self.assertGreaterEqual(csaf.COURTESY_DELAY, 0.150)
        self.assertLessEqual(csaf.COURTESY_DELAY, 0.250)

    def test_the_delay_is_resolved_at_call_time_not_bound_as_a_default(self):
        """A default argument would capture COURTESY_DELAY at import, so adjusting the constant
        would silently do nothing — which is how a test suite ends up sleeping for real."""
        import unittest.mock as _mock
        distinctive = 0.037
        slept = []
        with _mock.patch.object(csaf, "COURTESY_DELAY", distinctive):
            csaf.retrieve_many({"a": URL, "b": URL, "c": URL},
                               opener=serving(F.EMPTY_BODY), sleep=slept.append)
        self.assertEqual(slept, [distinctive, distinctive],
                         "the adjusted constant was ignored — it is bound as a default")

    def test_a_zero_delay_skips_the_wait_entirely(self):
        slept = []
        csaf.retrieve_many({"a": URL, "b": URL}, opener=serving(F.EMPTY_BODY),
                           sleep=slept.append, delay=0)
        self.assertEqual(slept, [])

    def test_the_delay_is_not_the_advisory_api_interval(self):
        """2.1 s satisfies a published per-minute quota this host does not have; using it would put
        25 retrievals past 50 s and breach FR-039."""
        from caia import psirt
        self.assertLess(csaf.COURTESY_DELAY, psirt.MIN_INTERVAL / 4)


# --------------------------------------------------------------------------- #
# retrieve_many, progress, and the headless property (FR-038, FR-047)
# --------------------------------------------------------------------------- #
class RetrieveMany(unittest.TestCase):

    def test_every_target_gets_exactly_one_entry(self):
        targets = {f"cisco-sa-{n}": URL for n in range(5)}
        scopes = csaf.retrieve_many(targets, opener=serving(F.EMPTY_BODY),
                                    sleep=lambda _s: None)
        self.assertEqual(set(scopes), set(targets))

    def test_progress_is_reported_through_the_callback(self):
        seen = []
        targets = {"cisco-sa-a": URL, "cisco-sa-b": URL}
        csaf.retrieve_many(targets, on_progress=lambda i, t, a: seen.append((i, t, a)),
                           opener=serving(F.EMPTY_BODY), sleep=lambda _s: None)
        self.assertEqual(seen, [(1, 2, "cisco-sa-a"), (2, 2, "cisco-sa-b")])

    def test_prints_nothing_and_does_not_exit(self):
        out, err = io.StringIO(), io.StringIO()
        saved = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out, err
        try:
            csaf.retrieve_many({"cisco-sa-a": URL, "cisco-sa-b": ""},
                               opener=serving(F.NOT_JSON_BODY), sleep=lambda _s: None)
        finally:
            sys.stdout, sys.stderr = saved
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")

    def test_writes_no_file_and_creates_no_temporary_folder(self):
        import tempfile
        from pathlib import Path
        before_cwd = set(Path.cwd().iterdir())
        before_tmp = set(Path(tempfile.gettempdir()).iterdir())
        csaf.retrieve_many({"cisco-sa-a": URL},
                           opener=serving(F.as_body(F.product_headings())),
                           sleep=lambda _s: None)
        self.assertEqual(set(Path.cwd().iterdir()), before_cwd)
        self.assertEqual(set(Path(tempfile.gettempdir()).iterdir()) - before_tmp, set())

    def test_missing_count_treats_an_absent_advisory_as_missing(self):
        scopes = {"a": csaf.unavailable_scope("a", csaf.UNREACHABLE)}
        self.assertEqual(csaf.missing_count(scopes, ["a", "b"]), 2)

    def test_missing_count_is_zero_when_everything_is_available(self):
        body = F.as_body(F.worked_example(), trailing=False)
        scopes = csaf.retrieve_many({F.WORKED_EXAMPLE_ID: URL}, opener=serving(body),
                                    sleep=lambda _s: None)
        self.assertEqual(csaf.missing_count(scopes, [F.WORKED_EXAMPLE_ID]), 0)


# --------------------------------------------------------------------------- #
# Data locality (FR-022, FR-023, SC-010)
# --------------------------------------------------------------------------- #
class DataLocality(unittest.TestCase):
    """The request must carry no credential and nothing inventory-derived. Asserted against the
    whole captured request — URL, headers and body — so a header added later cannot slip past."""

    def _request(self):
        record = []
        csaf.retrieve_many({F.WORKED_EXAMPLE_ID: URL},
                           opener=serving(F.as_body(F.worked_example()), record),
                           sleep=lambda _s: None)
        self.assertEqual(len(record), 1)
        return record[0]

    def test_no_authorization_header_is_sent(self):
        request = self._request()
        keys = {k.lower() for k in request.headers}
        self.assertNotIn("authorization", keys)
        self.assertNotIn("cookie", keys)
        self.assertNotIn("proxy-authorization", keys)

    def test_nothing_credential_shaped_appears_anywhere_in_the_request(self):
        request = self._request()
        blob = " ".join([request.full_url, json.dumps(dict(request.headers)),
                         (request.data or b"").decode("utf-8", "replace")]).lower()
        for token in ("bearer", "client_id", "client_secret", "token", "password", "apikey"):
            self.assertNotIn(token, blob)

    def test_no_inventory_derived_value_is_sent(self):
        """Not a device name, and not even the family/platform/release triple the advisory API is
        permitted — the only value leaving the machine is the advisory identifier in the URL."""
        request = self._request()
        blob = " ".join([request.full_url, json.dumps(dict(request.headers)),
                         (request.data or b"").decode("utf-8", "replace")]).lower()
        for token in ("fw-", "fwloc", "asa", "ftd", "fmc", "firepower",
                      "7.4.2.3", "9.16", "isa3000", "platformalias", "ostype"):
            self.assertNotIn(token, blob, f"{token!r} must not leave the machine")

    def test_the_request_body_is_empty(self):
        self.assertIn(self._request().data, (None, b""))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
