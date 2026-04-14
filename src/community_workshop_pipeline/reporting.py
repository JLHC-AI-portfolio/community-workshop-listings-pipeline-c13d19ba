from __future__ import annotations

import json
from datetime import datetime
from html import escape

from .models import NormalizedWorkshop, ParseNotice, SourceRunSummary, ValidationResult


def _render_source_rows(source_summaries: list[SourceRunSummary]) -> str:
    rows = []
    for summary in source_summaries:
        rows.append(
            "<tr>"
            f"<td>{escape(summary.source_name)}</td>"
            f"<td>{escape(summary.source_pattern)}</td>"
            f"<td>{summary.raw_count}</td>"
            f"<td>{summary.final_count}</td>"
            f"<td>{summary.skipped_count}</td>"
            f"<td>{summary.retry_count}</td>"
            f"<td>{escape(summary.extraction_mode)}</td>"
            f"<td>{escape(summary.runtime_gap or 'None')}</td>"
            "</tr>"
        )
    return "".join(rows)


def _render_validation_rows(validations: list[ValidationResult]) -> str:
    rows = []
    for result in validations:
        badge_class = "pass" if result.status == "pass" else "fail"
        rows.append(
            "<tr>"
            f"<td>{escape(result.name)}</td>"
            f"<td><span class='badge {badge_class}'>{escape(result.status)}</span></td>"
            f"<td>{escape(result.detail)}</td>"
            "</tr>"
        )
    return "".join(rows)


def _render_parse_notice_rows(parse_notices: list[ParseNotice]) -> str:
    rows = []
    for notice in parse_notices:
        rows.append(
            "<tr>"
            f"<td>{escape(notice.source_name)}</td>"
            f"<td>{escape(notice.notice_type)}</td>"
            f"<td>{escape(notice.location)}</td>"
            f"<td>{escape(notice.message)}</td>"
            f"<td>{escape(notice.evidence_excerpt)}</td>"
            "</tr>"
        )
    return "".join(rows)


def _render_output_rows(records: list[NormalizedWorkshop]) -> str:
    rows = []
    for record in records:
        rows.append(
            "<tr>"
            f"<td>{escape(record.title)}</td>"
            f"<td>{escape(record.start_at)}</td>"
            f"<td>{escape(record.venue)}</td>"
            f"<td>{escape(record.delivery_mode)}</td>"
            f"<td>{escape(', '.join(record.source_slugs))}</td>"
            "</tr>"
        )
    return "".join(rows)


def _render_runtime_gaps(runtime_gaps: list[str]) -> str:
    if not runtime_gaps:
        return "<p class='empty-state'>No runtime gaps were recorded for this run.</p>"
    items = "".join(f"<li>{escape(gap)}</li>" for gap in runtime_gaps)
    return f"<ul>{items}</ul>"


def render_html_report(
    *,
    generated_at: str,
    base_url: str,
    records: list[NormalizedWorkshop],
    source_summaries: list[SourceRunSummary],
    validations: list[ValidationResult],
    runtime_gaps: list[str],
    example_trace: dict[str, object],
    parse_notices: list[ParseNotice],
) -> str:
    source_rows = _render_source_rows(source_summaries)
    validation_rows = _render_validation_rows(validations)
    parse_notice_rows = _render_parse_notice_rows(parse_notices)
    output_rows = _render_output_rows(records)
    runtime_gap_markup = _render_runtime_gaps(runtime_gaps)
    evidence_json = json.dumps(example_trace.get("evidence", []), indent=2)
    decision_json = json.dumps(example_trace.get("decision", {}), indent=2)
    output_json = json.dumps(example_trace.get("final_output", {}), indent=2)

    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Community Workshop Pipeline Run Summary</title>
    <style>
      :root {{
        color-scheme: light;
        --ink: #1f2a2d;
        --muted: #5b6769;
        --accent: #0d6c5b;
        --accent-soft: #e4f1ee;
        --paper: #f7f3ec;
        --card: #fffdf9;
        --line: #d6ddd7;
        --fail: #9d3d2e;
      }}
      body {{
        margin: 0;
        font-family: Georgia, serif;
        color: var(--ink);
        background: radial-gradient(circle at top left, #efe7da, var(--paper) 45%);
      }}
      main {{
        max-width: 72rem;
        margin: 0 auto;
        padding: 2.5rem 1.5rem 4rem;
      }}
      h1, h2, h3 {{
        margin: 0 0 0.75rem;
      }}
      p {{
        line-height: 1.6;
      }}
      .lede {{
        font-size: 1.1rem;
        max-width: 52rem;
      }}
      .meta-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
        gap: 1rem;
        margin: 1.5rem 0 2rem;
      }}
      .card {{
        background: var(--card);
        border: 1px solid var(--line);
        border-radius: 16px;
        padding: 1.1rem 1.25rem;
        box-shadow: 0 8px 24px rgba(31, 42, 45, 0.05);
      }}
      .metric {{
        font-size: 2rem;
        color: var(--accent);
      }}
      table {{
        width: 100%;
        border-collapse: collapse;
        margin-top: 1rem;
        background: var(--card);
        border: 1px solid var(--line);
        border-radius: 16px;
        overflow: hidden;
      }}
      th, td {{
        padding: 0.8rem;
        border-bottom: 1px solid var(--line);
        vertical-align: top;
        text-align: left;
      }}
      th {{
        background: #eef4ef;
      }}
      pre {{
        margin: 0;
        overflow-x: auto;
        background: #13211f;
        color: #f6fbfa;
        padding: 1rem;
        border-radius: 12px;
        font-size: 0.9rem;
      }}
      .trace-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr));
        gap: 1rem;
        margin-top: 1rem;
      }}
      .badge {{
        display: inline-block;
        padding: 0.2rem 0.55rem;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: bold;
      }}
      .badge.pass {{
        background: var(--accent-soft);
        color: var(--accent);
      }}
      .badge.fail {{
        background: #f5dfda;
        color: var(--fail);
      }}
      ul {{
        margin: 0.5rem 0 0 1.25rem;
      }}
      .empty-state {{
        color: var(--muted);
        font-style: italic;
      }}
      .section {{
        margin-top: 2rem;
      }}
      .muted {{
        color: var(--muted);
      }}
    </style>
  </head>
  <body>
    <main>
      <h1>Community Workshop Pipeline Run Summary</h1>
      <p class="lede">This report shows the full local workflow: four synthetic sources, one normalized export, visible retry behavior, and an inspectable path from raw evidence to the final row.</p>

      <div class="meta-grid">
        <div class="card">
          <h2>Run Timestamp</h2>
          <div class="metric">{escape(generated_at)}</div>
          <p class="muted">Local pipeline refresh completed against embedded demo sites.</p>
        </div>
        <div class="card">
          <h2>Base URL</h2>
          <div class="metric">{escape(base_url)}</div>
          <p class="muted">The workflow serves only local synthetic fixtures.</p>
        </div>
        <div class="card">
          <h2>Final Rows</h2>
          <div class="metric">{len(records)}</div>
          <p class="muted">Rows written to `artifacts/latest/workshop_catalog.csv` and `artifacts/latest/workshop_catalog.json`.</p>
        </div>
      </div>

      <section class="section">
        <h2>Source Summary</h2>
        <table>
          <thead>
            <tr>
              <th>Source</th>
              <th>Pattern</th>
              <th>Raw Rows</th>
              <th>Final Rows</th>
              <th>Skipped Rows</th>
              <th>Retries</th>
              <th>Extraction Mode</th>
              <th>Runtime Gap</th>
            </tr>
          </thead>
          <tbody>{source_rows}</tbody>
        </table>
      </section>

      <section class="section">
        <h2>Evidence To Decision To Output</h2>
        <p>The workflow keeps a concrete example visible instead of hiding normalization behind a final CSV dump.</p>
        <div class="trace-grid">
          <div class="card">
            <h3>Evidence</h3>
            <pre>{escape(evidence_json)}</pre>
          </div>
          <div class="card">
            <h3>Decision</h3>
            <pre>{escape(decision_json)}</pre>
          </div>
          <div class="card">
            <h3>Final Output Row</h3>
            <pre>{escape(output_json)}</pre>
          </div>
        </div>
      </section>

      <section class="section">
        <h2>Skipped Rows And Parse Notes</h2>
        <p>The pipeline keeps malformed fixture rows visible instead of silently dropping them.</p>
        <table>
          <thead>
            <tr>
              <th>Source</th>
              <th>Notice Type</th>
              <th>Location</th>
              <th>Message</th>
              <th>Evidence Excerpt</th>
            </tr>
          </thead>
          <tbody>{parse_notice_rows or "<tr><td colspan='5'>No skipped rows or parse notes were recorded.</td></tr>"}</tbody>
        </table>
      </section>

      <section class="section">
        <h2>Validation</h2>
        <table>
          <thead>
            <tr>
              <th>Check</th>
              <th>Status</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>{validation_rows}</tbody>
        </table>
      </section>

      <section class="section">
        <h2>Normalized Output Preview</h2>
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Start</th>
              <th>Venue</th>
              <th>Mode</th>
              <th>Source Slugs</th>
            </tr>
          </thead>
          <tbody>{output_rows}</tbody>
        </table>
      </section>

      <section class="section">
        <h2>Runtime Gaps</h2>
        {runtime_gap_markup}
      </section>
    </main>
  </body>
</html>
"""
