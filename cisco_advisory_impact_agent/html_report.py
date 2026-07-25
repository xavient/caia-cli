"""HTML report writer for the inventory-driven check (`--api`).

One self-contained file per run: all CSS and JavaScript are inlined and nothing is fetched
at render time, so the report survives being emailed, archived, or opened behind a
restrictive proxy with no network at all (FR-030).

Escaping is load-bearing, not hygiene theatre. Every advisory Cisco returned during the
feasibility spike carried raw HTML in its `summary` — `<a>` anchors included — so any
Cisco-supplied value interpolated here without escaping would render externally-authored
markup inside a security tool's own output (FR-033). Everything from Cisco goes through
`esc()`.

Standard library only (Constitution I): string composition and `html.escape`.
"""

from __future__ import annotations

import datetime as _dt
import html
from pathlib import Path

from cisco_advisory_impact_agent import matching as m

FILENAME_PREFIX = "impact_report_"

_VERDICT_CLASS = {
    m.IMPACTED: "v-impacted",
    m.NOT_IMPACTED: "v-clean",
    m.NEEDS_REVIEW: "v-review",
}

# Marks shown alongside the verdict text so the table stays readable when printed in
# greyscale or read by someone with a colour-vision deficiency (FR-029 spirit).
_VERDICT_MARK = {
    m.IMPACTED: "●",       # filled circle
    m.NOT_IMPACTED: "○",   # hollow circle
    m.NEEDS_REVIEW: "▲",   # triangle
}


def esc(value):
    """Escape any value for HTML text or attribute context. Never returns None."""
    return html.escape("" if value is None else str(value), quote=True)


# --------------------------------------------------------------------------- #
# Output path
# --------------------------------------------------------------------------- #
def report_path(output_dir, now=None):
    """A timestamped path that does not already exist.

    Never overwrites: a collision (two runs inside the same second) gets a numeric
    suffix, mirroring how the spreadsheet report already behaves (FR-023).
    """
    stamp = (now or _dt.datetime.now()).strftime("%Y%m%d_%H%M%S")
    directory = Path(output_dir)
    path = directory / f"{FILENAME_PREFIX}{stamp}.html"
    n = 1
    while path.exists():
        path = directory / f"{FILENAME_PREFIX}{stamp}_{n}.html"
        n += 1
    return path


# --------------------------------------------------------------------------- #
# Cell rendering
# --------------------------------------------------------------------------- #
def _columns(devices):
    """Original inventory column titles, in the sheet's own order."""
    for device in devices:
        raw = device.get("raw")
        if raw:
            return list(raw.keys())
    return ["FirewallName", "Model", "Firewalltype", "IOS version"]


def _detail_cell(device):
    """The Detail column: advisories for Impacted, the reason for Needs review."""
    verdict = device.get("verdict")
    if verdict == m.IMPACTED:
        return _advisories_html(device.get("advisories") or [])
    if verdict == m.NEEDS_REVIEW:
        return f'<div class="reason">{esc(reason_text(device.get("reason")))}</div>'
    return ""


def first_fix_of(advisory):
    """The release that first fixes an advisory, or "" when Cisco supplies none.

    Never inferred. An advisory with no fixed release is rendered as having none.
    """
    for platform in advisory.get("platforms") or []:
        for fix in platform.get("firstFixes") or []:
            name = (fix or {}).get("name")
            if name:
                return str(name)
    return ""


_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}


def _advisory_sort_key(advisory):
    sir = str(advisory.get("sir") or "").strip().lower()
    return (_SEVERITY_ORDER.get(sir, 9), str(advisory.get("advisoryId") or ""))


def _advisories_html(advisories):
    """Collapsible advisory detail for an Impacted device.

    The full list is always present in the document — the spike saw one device with 82
    advisories, so the list is collapsed rather than truncated (FR-025). The fixed release
    is given at least the prominence of the severity, because it is the field an engineer
    acts on.
    """
    if not advisories:
        return ""
    ordered = sorted(advisories, key=_advisory_sort_key)
    items = []
    for adv in ordered:
        advisory_id = esc(adv.get("advisoryId"))
        url = esc(adv.get("publicationUrl") or "")
        # Opens in a new tab so the reader keeps their place in the report — they are
        # working through a list, and navigating away loses their filter and scroll
        # position. `rel` is required alongside `target` to deny the opened page a
        # reference back to this document.
        link = (f'<a href="{url}" target="_blank" rel="noreferrer noopener">'
                f'{advisory_id}</a>') if url else advisory_id
        sir = esc(adv.get("sir") or "Unrated")
        fix = first_fix_of(adv)
        fix_html = (f'<span class="fix">fixed in {esc(fix)}</span>' if fix
                    else '<span class="nofix">no fixed release published</span>')
        cves = [c for c in (adv.get("cves") or []) if c]
        cve_html = (f'<span class="cves">{esc(", ".join(str(c) for c in cves))}</span>'
                    if cves else "")
        title = esc(adv.get("advisoryTitle") or "")
        items.append(
            f'<li><span class="sev sev-{esc(sir.lower())}">{sir}</span> '
            f'{link} {fix_html}<div class="advtitle">{title}</div>{cve_html}</li>'
        )
    count = len(ordered)
    return (f'<details class="advisories"><summary>{count} '
            f'advisor{"y" if count == 1 else "ies"}</summary>\n'
            f'<ul class="advlist">{"".join(items)}</ul></details>')


def reason_text(reason):
    """One readable sentence explaining why a device could not be assessed.

    Written for the person who has to fix it, so each sentence names the field to look at
    and, where Cisco told us, what it does list instead. No HTTP status codes and no
    internal identifiers leak out here (SC-004).
    """
    if reason is None:
        return "Could not be assessed."

    detail = reason.detail
    kind = reason.kind

    if kind == m.RELEASE_UNKNOWN:
        raw = detail.get("raw_release") or detail.get("release") or ""
        normalized = detail.get("release") or ""
        shown = (f"{raw} (checked as {normalized})"
                 if normalized and raw and normalized != raw else raw or normalized)
        return (f"Cisco does not recognise release {shown}. Either the release is recorded "
                "differently in the inventory, or it is an end-of-support train Cisco has "
                "removed from its data.")

    if kind == m.RELEASE_NOT_ON_PLATFORM:
        release = detail.get("release") or ""
        platforms = detail.get("platforms") or []
        if platforms:
            listed = "; ".join(platforms)
            return (f"Cisco recognises release {release} but does not list it for this "
                    f"model. It lists that release for: {listed}. Check whether the model "
                    "or the release is wrong in the inventory.")
        return (f"Cisco recognises release {release} but lists no platforms for it, so it "
                "cannot be confirmed for this model.")

    if kind == m.MODEL_UNMAPPED:
        return (f"Model \"{detail.get('model', '')}\" could not be matched to a Cisco "
                "hardware platform. Either the model is recorded differently in the "
                "inventory, or Cisco does not yet publish a platform for it.")

    if kind == m.FIELD_MISSING:
        return (f"The {detail.get('field', 'required field')} is blank in the inventory, "
                "so there is nothing to check.")

    if kind == m.FAMILY_UNSUPPORTED:
        return (f"Product family \"{detail.get('family', '')}\" is outside what this check "
                "covers, so Cisco was not asked about this device.")

    if kind == m.CHECK_INCOMPLETE:
        return ("The check did not complete for this device, so nothing is known about it. "
                "This is not a statement that it is unaffected — re-run to try again.")

    return "Could not be assessed."


# --------------------------------------------------------------------------- #
# Document
# --------------------------------------------------------------------------- #
_CSS = """
/* This report is light-themed throughout (see the hardcoded body colours below), so it
   must not advertise dark-mode support. Declaring `light dark` made the browser style
   form controls for dark mode — giving the filter buttons white text on the white
   background set here, invisible until pressed. */
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; padding: 2rem 1.5rem; font: 15px/1.5 -apple-system, BlinkMacSystemFont,
       "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #1b1b1b;
       background: #f7f7f8; }
h1 { margin: 0 0 .25rem; font-size: 1.5rem; }
table { width: 100%; border-collapse: collapse; background: #fff;
        box-shadow: 0 1px 3px rgba(0,0,0,.08); }
th, td { padding: .5rem .65rem; text-align: left; vertical-align: top;
         border-bottom: 1px solid #e6e6e8; font-size: .9rem; }
th { background: #1f4e78; color: #fff; font-weight: 600; position: sticky; top: 0; }
tbody tr:nth-child(even) { background: #fbfbfc; }
.verdict { white-space: nowrap; font-weight: 600; }
.v-impacted { color: #a3231d; }
.v-clean    { color: #1e6b34; }
.v-review   { color: #8a5a00; }
.reason { color: #4a4a4a; }
.advisories { color: #2b2b2b; }
.advisories > summary { cursor: pointer; font-weight: 600; }
.advlist { margin: .4rem 0 0; padding-left: 1.1rem; }
.advlist li { margin-bottom: .45rem; }
.advtitle { color: #555; font-size: .85rem; }
.cves { color: #666; font-size: .8rem; font-family: ui-monospace, SFMono-Regular,
        Menlo, monospace; }
.sev { display: inline-block; min-width: 5.2em; padding: 0 .35rem; margin-right: .3rem;
       border-radius: 3px; font-size: .75rem; font-weight: 700; text-align: center;
       text-transform: uppercase; border: 1px solid currentColor; }
.sev-critical { color: #7a1512; }
.sev-high     { color: #a3231d; }
.sev-medium   { color: #8a5a00; }
.sev-low      { color: #4a5a6a; }
.fix   { font-weight: 600; color: #1e6b34; }
.nofix { font-style: italic; color: #8a5a00; }
.controls { margin: .75rem 0 1rem; display: flex; gap: .5rem; flex-wrap: wrap;
            align-items: center; }
/* `color` is set explicitly rather than left to the user agent: `font: inherit` does not
   carry colour, so an inherited default is whatever the browser decides and can end up
   matching the background. */
.controls button { font: inherit; font-size: .85rem; padding: .3rem .7rem; cursor: pointer;
                   border: 1px solid #c3c7cc; border-radius: 4px;
                   background: #fff; color: #1b1b1b; }
.controls button:hover { background: #eef1f4; border-color: #9aa1a9; }
.controls button:focus-visible { outline: 2px solid #1f4e78; outline-offset: 1px; }
.controls button[aria-pressed="true"] { background: #1f4e78; color: #fff;
                                        border-color: #1f4e78; }
.controls button[aria-pressed="true"]:hover { background: #1a4265; }
.controls .spacer { flex: 1 1 auto; }
.summary { background: #fff; border: 1px solid #e2e4e7; border-radius: 6px;
           padding: 1rem 1.1rem; margin: 1rem 0; }
.facts { display: flex; flex-wrap: wrap; gap: 1.5rem; margin: 0 0 .25rem; }
.facts .fact { margin: 0; }
.facts dt { font-size: .72rem; text-transform: uppercase; letter-spacing: .04em;
            color: #6b7076; }
.facts dd { margin: .1rem 0 0; font-size: 1.05rem; font-weight: 600; }
.partial { margin: .85rem 0 0; padding: .6rem .75rem; border-radius: 4px;
           background: #fff6e0; border: 1px solid #e8cf94; color: #6b4c00; }
.coverage { margin-top: 1rem; border-top: 1px solid #ebedef; padding-top: .75rem; }
.coverage h2 { font-size: .85rem; text-transform: uppercase; letter-spacing: .04em;
               color: #6b7076; margin: 0 0 .4rem; }
.coverage ul { margin: 0; padding-left: 1.1rem; color: #4a4a4a; font-size: .85rem; }
.coverage li { margin-bottom: .3rem; }
th.sortable { cursor: pointer; }
th.sortable::after { content: " \\2195"; opacity: .55; }
tr.hidden { display: none; }
"""


# Vanilla JS, inlined. No framework and no CDN: the report must filter and sort with no
# network access, after being emailed (FR-029, FR-030).
_JS = """
(function () {
  var table = document.getElementById('devices');
  if (!table) return;
  var tbody = table.tBodies[0];
  var rows = Array.prototype.slice.call(tbody.rows);

  function applyFilter(value, pressed) {
    rows.forEach(function (row) {
      var show = (value === 'all') || (row.getAttribute('data-verdict') === value);
      row.classList.toggle('hidden', !show);
    });
    Array.prototype.forEach.call(
      document.querySelectorAll('.controls button[data-filter]'),
      function (b) { b.setAttribute('aria-pressed', String(b === pressed)); });
  }

  Array.prototype.forEach.call(
    document.querySelectorAll('.controls button[data-filter]'),
    function (button) {
      button.addEventListener('click', function () {
        applyFilter(button.getAttribute('data-filter'), button);
      });
    });

  var expandAll = document.getElementById('expand-all');
  if (expandAll) {
    expandAll.addEventListener('click', function () {
      var open = expandAll.getAttribute('aria-pressed') !== 'true';
      Array.prototype.forEach.call(table.querySelectorAll('details'),
        function (d) { d.open = open; });
      expandAll.setAttribute('aria-pressed', String(open));
    });
  }

  var ascending = {};
  Array.prototype.forEach.call(table.querySelectorAll('th.sortable'),
    function (header, index) {
      header.addEventListener('click', function () {
        var col = Array.prototype.indexOf.call(header.parentNode.cells, header);
        var dir = ascending[col] = !ascending[col];
        var sorted = rows.slice().sort(function (a, b) {
          var x = (a.cells[col] || {}).textContent || '';
          var y = (b.cells[col] || {}).textContent || '';
          var nx = parseFloat(x), ny = parseFloat(y);
          var cmp = (!isNaN(nx) && !isNaN(ny)) ? (nx - ny)
                    : x.trim().localeCompare(y.trim());
          return dir ? cmp : -cmp;
        });
        sorted.forEach(function (row) { tbody.appendChild(row); });
      });
    });
})();
"""


def _document(title, body):
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{esc(title)}</title>\n"
        f"<style>{_CSS}</style>\n"
        "</head>\n<body>\n"
        f"{body}\n"
        f"<script>{_JS}</script>\n"
        "</body>\n</html>\n"
    )


def _controls(devices):
    counts = {}
    for device in devices:
        verdict = device.get("verdict") or m.NEEDS_REVIEW
        counts[verdict] = counts.get(verdict, 0) + 1
    buttons = [('all', f"All ({len(devices)})", "true")]
    for verdict in (m.IMPACTED, m.NEEDS_REVIEW, m.NOT_IMPACTED):
        buttons.append((verdict, f"{verdict} ({counts.get(verdict, 0)})", "false"))
    html_buttons = "".join(
        f'<button type="button" data-filter="{esc(value)}" aria-pressed="{pressed}">'
        f'{esc(label)}</button>'
        for value, label, pressed in buttons)
    return ('<div class="controls">' + html_buttons
            + '<span class="spacer"></span>'
            + '<button type="button" id="expand-all" aria-pressed="false">'
              'Expand all advisories</button>'
            + '</div>')


def _table(devices):
    columns = _columns(devices)
    # Every original column is sortable, so "sort by priority" needs no special case.
    head = "".join(f'<th class="sortable">{esc(c)}</th>' for c in columns)
    head += '<th class="sortable">Impact Status</th><th>Detail</th>'

    rows = []
    for device in devices:
        raw = device.get("raw") or {}
        verdict = device.get("verdict") or m.NEEDS_REVIEW
        cells = "".join(f"<td>{esc(raw.get(c, ''))}</td>" for c in columns)
        mark = _VERDICT_MARK.get(verdict, "")
        cells += (f'<td class="verdict {_VERDICT_CLASS.get(verdict, "")}">'
                  f'{esc(mark)} {esc(verdict)}</td>')
        cells += f"<td>{_detail_cell(device)}</td>"
        rows.append(f'<tr data-verdict="{esc(verdict)}">{cells}</tr>')

    return ('<table id="devices">\n<thead><tr>' + head + "</tr></thead>\n<tbody>\n"
            + "\n".join(rows) + "\n</tbody>\n</table>")


# Both statements are mandatory in every report (FR-032). They bound what any verdict here
# can mean, and a reader who receives the report second-hand must not have to hunt for them.
COVERAGE_NOTES = (
    "Cisco's data holds no advisories published before its per-family cut-off dates "
    "(January 2022 for ASA, FMC, FTD and FXOS). An Impacted list is therefore not "
    "exhaustive, and a Not impacted verdict is narrower than it appears.",
    "A verdict reflects whether a release is listed as affected. It does not account for "
    "whether the vulnerable feature is enabled on the device, so Impacted means "
    "\"listed as affected\", not \"exploitable\".",
    "Needs review is not a statement of safety. It means no trustworthy verdict could be "
    "reached, and each one says why.",
)


def _summary_html(summary, devices):
    """Run provenance and the coverage limits, at the top of the document."""
    counts = {}
    for device in devices:
        verdict = device.get("verdict") or m.NEEDS_REVIEW
        counts[verdict] = counts.get(verdict, 0) + 1

    summary = summary or {}
    generated = summary.get("generated_at")
    generated_text = (generated.strftime("%Y-%m-%d %H:%M:%S")
                      if hasattr(generated, "strftime") else str(generated or "unknown"))
    inventory_file = summary.get("inventory_file") or "unknown"
    device_count = summary.get("device_count", len(devices))

    facts = [
        ("Run", generated_text),
        ("Inventory", inventory_file),
        ("Firewalls assessed", str(device_count)),
        (m.IMPACTED, str(counts.get(m.IMPACTED, 0))),
        (m.NOT_IMPACTED, str(counts.get(m.NOT_IMPACTED, 0))),
        (m.NEEDS_REVIEW, str(counts.get(m.NEEDS_REVIEW, 0))),
    ]
    cells = "".join(
        f'<div class="fact"><dt>{esc(label)}</dt><dd>{esc(value)}</dd></div>'
        for label, value in facts)

    partial = ""
    if summary.get("partial_cause"):
        partial = ('<p class="partial"><strong>This run was partial.</strong> '
                   + esc(summary["partial_cause"])
                   + " Firewalls that were not reached are marked Needs review; they are "
                     "not known to be unaffected.</p>")

    notes = "".join(f"<li>{esc(note)}</li>" for note in COVERAGE_NOTES)
    return (f'<section class="summary"><dl class="facts">{cells}</dl>{partial}'
            f'<div class="coverage"><h2>What this report does and does not cover</h2>'
            f'<ul>{notes}</ul></div></section>')


def render(devices, summary=None):
    """Render the full report document as a string."""
    body = ("<h1>Cisco Advisory Impact Report</h1>\n"
            + _summary_html(summary, devices) + "\n"
            + _controls(devices) + "\n"
            + _table(devices))
    return _document("Cisco Advisory Impact Report", body)


def write_report(devices, summary=None, output_dir="output", now=None):
    """Write the report and return the path written."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = report_path(directory, now=now)
    path.write_text(render(devices, summary), encoding="utf-8")
    return path
