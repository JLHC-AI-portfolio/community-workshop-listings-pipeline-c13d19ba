# Web Listings Extraction & Normalization Pipeline

This Python workflow collects heterogeneous website listings into one normalized catalog, with traceable merges, skipped-row handling, retries, CSV/JSON exports, and an inspectable HTML QA report.

It collects four community workshop sites into one normalized catalog at `artifacts/latest/workshop_catalog.csv` and one HTML report that makes crawl results, skipped rows, retries, and merge decisions easy to inspect.

The same run covers static HTML, pagination, browser-rendered listings, and cookie-gated pages through checked-in workshop fixtures, so the pipeline stays repeatable while still exposing the brittle points that matter in a real crawl.

Open the main review artifacts early: [artifacts/latest/workshop_catalog.csv](artifacts/latest/workshop_catalog.csv) and [artifacts/latest/run_report.html](artifacts/latest/run_report.html)

Current export sample:

```json
{
  "title": "Rain Barrel Basics",
  "start_at": "2026-05-14T18:00:00-05:00",
  "venue": "Greenhouse Annex",
  "source_slugs": ["garden_board", "town_calendar"],
  "merge_reason": "Merged on normalized title, local day, and venue after punctuation cleanup."
}
```

## 60-Second Check

```bash
make install PYTHON=python3.11
make run
```

Then open `artifacts/latest/run_report.html` in any browser or file viewer.

If your Python 3.11 interpreter is not named `python3.11`, pass an explicit override such as `make install PYTHON=/path/to/python3.11`.

`make run` starts the checked-in fixture sites inside the workflow, crawls all four sources, writes `artifacts/latest/workshop_catalog.csv`, writes `artifacts/latest/workshop_catalog.json`, and refreshes `artifacts/latest/run_report.html`.

## Live Playwright Reviewer Path

The JS-rendered source uses Playwright as the canonical browser path.

```bash
make install PYTHON=python3.11
make install-browser
make run BROWSER_MODE=required
```

That second command installs the Chromium binary that Playwright drives for the browser-rendered fixture. The default `BROWSER_MODE=auto` still tries Playwright first, but it falls back to a checked-in rendered snapshot for that one source if Chromium is not installed and records the runtime gap in the HTML report.

## One Evidence To Decision To Output Example

The repo carries the same workshop twice on purpose:

- Source evidence: `garden_board` publishes `Rain Barrel Basics`, while `town_calendar` publishes `Rain-Barrel Basics`.
- Decision: normalization strips punctuation noise, aligns the shared day and venue, and merges the two raw rows under one deterministic dedupe key.
- Final output: the exported record keeps one canonical title, merged tags, richer availability detail, and both contributing source slugs so the merge stays inspectable.

## What The Pipeline Covers

- `garden_board`: one static HTML page parsed with Beautiful Soup, plus one intentionally malformed card that is skipped and recorded in the report
- `town_calendar`: paginated listings with a built-in transient failure to exercise Scrapy retries
- `makerspace_stream`: JavaScript-rendered cards captured through a real Playwright Chromium session
- `member_preview`: a cookie-gated schedule that requires a session-establishing request before the listings are visible

All four feeds normalize into one schema and then pass through:

- deterministic deduplication on normalized title, day, and venue
- lightweight logic checks on required fields and time ranges
- traceability from source evidence to final exported row

## Install And Run

The `Makefile` is the primary entry point:

- `make install`: create `.venv`, install pinned Python dependencies, and install the package in editable mode
- `make install-browser`: install the Playwright Chromium binary used by the JS-rendered source
- `make run`: run the deterministic pipeline with `--browser-mode auto`
- `make test`: run the lightweight test suite
- `make serve-fixtures`: start the fixture sites for manual inspection

Direct Python usage is available if you prefer not to use `make`, and it maps to the same deterministic CLI flow:

```bash
.venv/bin/python -m community_workshop_pipeline.cli run --browser-mode auto
```

## Repo Layout

- `src/community_workshop_pipeline/`: spiders, parser logic, browser extraction, normalization, reporting, and the local fixture server
- `fixtures/sites/`: checked-in workshop HTML sources
- `fixtures/browser_snapshots/`: checked-in rendered DOM used only when the Playwright browser binary is unavailable
- `artifacts/latest/`: latest tracked run report plus `workshop_catalog.csv` and `workshop_catalog.json`
- `docs/methodology.md`: parser strategy, browser boundary, normalization rules, validation logic, and scope limits

## Adding A Fifth Source

Extend the workflow the same way the current four sources are shaped:

1. Add the new fixture page and keep its selectors isolated to one spider or parser pair.
2. Decide early whether the response body is enough or whether the source truly needs the existing Playwright capture boundary.
3. Map extracted fields into the shared schema instead of adding one-off export columns.
4. Run `make run` and confirm the HTML report shows source counts, retries or skips, and merge notes for the new source.

`docs/methodology.md` explains the parser-versus-browser decision and the merge rules that should stay unchanged when another source is added.

## Validation

Run:

```bash
make test
make run
```

The test suite covers normalization, deduplication, skipped-row recording, the JS snapshot parser contract, Playwright fallback behavior, the cookie-gated session flow, and a workflow smoke test that verifies `workshop_catalog.csv`, `workshop_catalog.json`, and `run_report.html` are regenerated together.

For the strongest browser-path check, run:

```bash
make install-browser
make run BROWSER_MODE=required
```

## Scope Boundary

The workflow is intentionally bounded. It shows how to collect mixed source patterns, standardize them, validate the output, and publish a clear review surface. It stops short of live internet targets, production deployment, monitoring, proxy management, aggressive anti-bot work, and long-term site maintenance.

## Methodology And Limits

Detailed notes live in [docs/methodology.md](docs/methodology.md). The short version:

- Scrapy handles orchestration, retries, throttling, cookies, and source boundaries.
- Beautiful Soup keeps the HTML selectors readable for the static, paginated, and session-gated pages.
- Playwright is intentionally limited to the JS-heavy source where the useful records do not exist in the initial response body.
- One malformed static card is deliberately skipped and reported so the review surface shows parse-failure handling instead of only happy-path extraction.
- The checked-in browser snapshot keeps the repo reviewable when Chromium is not installed, but the canonical live path remains the Playwright browser run.
