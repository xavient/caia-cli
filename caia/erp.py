"""Cisco bundled-publication (Event Response) page access.

The only module that talks to Cisco's Security Center, and the second external interface
this tool depends on after the PSIRT API. Standard library only.

**This page is a scope selector, not an authority.** It may supply two things: *which*
advisories a bundle contains, and that bundle's own identity. It may never supply an
advisory fact — not a title, severity, score, CVE identifier, affected product, fixing
release, or an advisory's publication date. Every one of those is displayed on the page and
every one of them must come from the advisory API instead (constitution, Technology & Data
Constraints -> Scope selectors; see contracts/erp-access.md).

That boundary is why this module returns identifiers and bundle metadata and nothing else.
There is no code here to read the details table's other columns, deliberately: the cheapest
way to keep a rule is to leave no route to breaking it.

Two behaviours are load-bearing and were established against the live page rather than from
documentation:

* Advisory identifiers live **only** in link targets. The visible text carries advisory
  *titles*, so extracting text yields zero identifiers — a failure that looks like an empty
  bundle rather than an error. Matching on `href` also means an identifier merely mentioned
  in prose cannot silently widen the bundle's scope.
* `urllib` reaches the page in about half a second. An earlier `curl` timeout suggested a
  browser engine might be required; it is not, and nothing here assumes a user-agent.

Nothing about any device is sent. The only value that leaves the machine is the bundle
identifier the user supplied, over an unauthenticated request that never carries the API
credentials (Constitution V).
"""

from __future__ import annotations

import html.parser
import re
import urllib.error
import urllib.parse
import urllib.request

HOST = "sec.cloudapps.cisco.com"
PATH = "/security/center/viewErp.x"
PAGE_URL = f"https://{HOST}{PATH}?alertId=%s"

# Short by design: resolution happens before the run's expensive work, so an unresponsive
# page must fail fast and cheaply rather than stall a run that has spent nothing yet.
DEFAULT_TIMEOUT = 20

_BUNDLE_ID = re.compile(r"^ERP-\d+$", re.IGNORECASE)
_ADVISORY_HREF = re.compile(r"CiscoSecurityAdvisory/(cisco-sa-[A-Za-z0-9._-]+)")
_DOC_ID = re.compile(r"Doc\s*ID:\s*(ERP-\d+)", re.IGNORECASE)
_FIRST_PUBLISHED = re.compile(
    r"First\s+Published:\s*(\d{4}\s+\w+\s+\d{1,2}(?:\s+[\d:]+\s+\w+)?)", re.IGNORECASE)
_VERSION = re.compile(r"Version:\s*(\d+(?:\.\d+)*)", re.IGNORECASE)


class ErpError(Exception):
    """Base class. A bundle that cannot be resolved never becomes an empty bundle."""


class ErpNotABundleError(ErpError):
    """The value is not a Cisco bundled-publication address. Raised before any request."""


class ErpUnreachableError(ErpError):
    """Cisco's Security Center could not be reached (DNS, TCP, TLS, proxy, timeout)."""


class ErpNoAdvisoriesError(ErpError):
    """The page was reached but links no advisory. An error, never an empty scope."""


class ErpBundleMismatchError(ErpError):
    """The page identifies a different bundle than the one requested."""


class Bundle:
    """A resolved bundle: its identity, and the advisories it publishes.

    Held in memory for one run and never persisted — a revised page is picked up on the
    next run with no tool release, and no bundle state carries between runs.
    """

    __slots__ = ("bundle_id", "title", "published", "version", "url", "advisory_ids")

    def __init__(self, bundle_id, title, published, version, url, advisory_ids):
        self.bundle_id = bundle_id
        self.title = title
        self.published = published
        self.version = version
        self.url = url
        self.advisory_ids = tuple(advisory_ids)

    def __len__(self):
        return len(self.advisory_ids)

    def __contains__(self, advisory_id):
        return advisory_id in self.advisory_ids

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"Bundle({self.bundle_id!r}, {len(self.advisory_ids)} advisories)"


# --------------------------------------------------------------------------- #
# Reference normalisation (FR-004, FR-005)
# --------------------------------------------------------------------------- #
def normalize_reference(value):
    """Return (bundle_id, url) for a bundle reference, or raise ErpNotABundleError.

    Accepts the URL form Cisco publishes and a bare identifier such as `ERP-75736`. Every
    rejection happens here, before any network request exists to be made, so a typo costs
    nothing.
    """
    text = str(value or "").strip()
    if not text:
        raise ErpNotABundleError(
            "No bundle reference given. Expected a Cisco Event Response URL such as "
            f"{PAGE_URL % 'ERP-75736'} or a bare identifier such as ERP-75736.")

    if _BUNDLE_ID.match(text):
        bundle_id = text.upper()
        return bundle_id, PAGE_URL % bundle_id

    parsed = urllib.parse.urlsplit(text if "//" in text else "https://" + text)
    if parsed.hostname != HOST or parsed.path.rstrip("/") != PATH:
        raise ErpNotABundleError(
            f"{text!r} is not a Cisco Event Response address. Expected a URL on {HOST} "
            f"of the form {PAGE_URL % 'ERP-75736'}, or a bare identifier such as "
            "ERP-75736.")

    alert = urllib.parse.parse_qs(parsed.query).get("alertId", [""])[0].strip()
    if not _BUNDLE_ID.match(alert):
        raise ErpNotABundleError(
            f"{text!r} carries no usable bundle identifier. Expected an alertId of the "
            "form ERP-75736.")
    bundle_id = alert.upper()
    return bundle_id, PAGE_URL % bundle_id


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
class _BundlePageParser(html.parser.HTMLParser):
    """Collect advisory identifiers from link targets, and the page's own text.

    One pass yields both. `script` and `style` content is excluded from the text so a
    variable in an inline script cannot be mistaken for the page's own metadata.
    """

    _SKIP = ("script", "style")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.advisory_ids = []
        self.title = ""
        self._chunks = []
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
            return
        if tag == "title":
            self._in_title = True
            return
        if tag != "a":
            return
        for key, value in attrs:
            if key.lower() != "href" or not value:
                continue
            found = _ADVISORY_HREF.search(value)
            # Deduplicated here rather than by the caller: the same advisory linked twice
            # is one advisory, and order is the page's own (FR-014).
            if found and found.group(1) not in self.advisory_ids:
                self.advisory_ids.append(found.group(1))

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._in_title:
            self.title += data
        self._chunks.append(data)

    @property
    def text(self):
        return re.sub(r"\s+", " ", "".join(self._chunks)).strip()


def parse(markup):
    """Parse page markup into (advisory_ids, identity dict). Pure — no I/O.

    `identity` carries `doc_id`, `title`, `published` and `version`, each `""` when the page
    does not state it. Nothing else is extracted, by design.
    """
    parser = _BundlePageParser()
    parser.feed(markup)
    text = parser.text

    def first(pattern):
        found = pattern.search(text)
        return found.group(1).strip() if found else ""

    identity = {
        "doc_id": first(_DOC_ID).upper(),
        "title": re.sub(r"\s+", " ", parser.title).strip(),
        "published": first(_FIRST_PUBLISHED),
        "version": first(_VERSION),
    }
    return parser.advisory_ids, identity


# --------------------------------------------------------------------------- #
# Resolution
# --------------------------------------------------------------------------- #
def fetch(url, timeout=DEFAULT_TIMEOUT, opener=None):
    """Fetch page markup. Raises ErpUnreachableError; never returns partial content.

    Carries no inventory-derived data and no credentials — the URL's bundle identifier is
    the only value sent (Constitution V, FR-037).
    """
    request = urllib.request.Request(url, headers={"Accept": "text/html"})
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(request, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        code = getattr(exc, "code", "?")
        raise ErpUnreachableError(
            f"Cisco returned HTTP {code} for the bundle page. This is a problem reaching "
            "the page, not a problem with the bundle identifier.") from None
    except Exception as exc:  # noqa: BLE001 - URLError, timeout, ssl, proxy errors
        raise ErpUnreachableError(
            f"Cisco's Security Center could not be reached ({type(exc).__name__}). This is "
            "a connectivity problem, not an invalid bundle link.") from None


def resolve(reference, timeout=DEFAULT_TIMEOUT, opener=None):
    """Resolve a bundle reference to a `Bundle`.

    Raises, rather than returning anything empty or partial, on every failure path — so a
    caller can always tell "we could not ask" from "we asked and there is nothing"
    (FR-040). Prints nothing, prompts for nothing, writes nothing, exits nothing.
    """
    bundle_id, url = normalize_reference(reference)
    advisory_ids, identity = parse(fetch(url, timeout=timeout, opener=opener))

    # A redirect to a different or generic page would otherwise produce a confidently
    # labelled report about a bundle that was never analysed.
    if identity["doc_id"] and identity["doc_id"] != bundle_id:
        raise ErpBundleMismatchError(
            f"The page for {bundle_id} identifies itself as {identity['doc_id']}. The "
            "request may have been redirected; check the link.")

    if not advisory_ids:
        raise ErpNoAdvisoriesError(
            f"No advisories could be identified on the page for {bundle_id}. Either it is "
            "not a bundled publication, or Cisco has changed the page's structure. No "
            "report has been written, because an empty bundle would read as an all-clear.")

    return Bundle(
        bundle_id=bundle_id,
        title=identity["title"],
        published=identity["published"],
        version=identity["version"],
        url=url,
        advisory_ids=advisory_ids,
    )
