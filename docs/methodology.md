# Methodology

## Problem Framing

The repository models a small public data pipeline that has to reconcile multiple web collection patterns into one dependable schedule export. The point is not scraping volume. The point is handling the places where scraping pipelines usually become brittle:

- selectors that drift across sources
- one source that only becomes useful after client-side rendering
- pagination that needs retries instead of optimism
- cookie setup before the real listing is visible
- output rows that should remain explainable after normalization and deduplication

Checked-in workshop listings keep the run reproducible and low-stakes while preserving the technical shape of a real crawl-and-normalize workflow.

## Source Map

| Source | Pattern | Why it exists |
| --- | --- | --- |
| `garden_board` | static HTML | Baseline Beautiful Soup parsing with stable selectors |
| `town_calendar` | paginated HTML | Follow links, handle multiple pages, and surface retry behavior |
| `makerspace_stream` | JS-rendered page | Show the boundary where a real browser session is justified |
| `member_preview` | cookie-gated schedule | Show session establishment before protected listings are readable |

## Adding A Fifth Source

The intended extension path is incremental rather than framework-wide:

1. Choose the collection boundary first. If the workshop records already exist in the response body, stay in Scrapy plus Beautiful Soup. Reuse Playwright only when the useful records appear after client-side rendering.
2. Add checked-in fixtures or rendered snapshots before tuning selectors. That keeps the review surface reproducible and makes parser regressions easy to isolate.
3. Keep source-specific extraction local to one adapter, then map into the shared schema immediately. Do not add source-only export columns unless the whole schema truly changes.
4. Re-run `make run` and inspect `artifacts/latest/run_report.html` for source counts, skipped rows, retries, and merge notes. Add a targeted test only if the new source introduces a genuinely new capture pattern.

## Deterministic Review Surface

The public contract of the repo is one deterministic run that refreshes three tracked artifacts:

- `artifacts/latest/run_report.html` for source counts, skipped rows, retries, validation status, runtime gaps, and one evidence-to-decision trace
- `artifacts/latest/workshop_catalog.csv` for spreadsheet-style inspection
- `artifacts/latest/workshop_catalog.json` for structured downstream review

That narrow output surface makes the pipeline easy to rerun and inspect while keeping deployment, downstream storage design, and production hardening out of scope.

## Parser Versus Browser Boundary

Scrapy is the orchestration layer for every source because it already solves the mechanics this class of workflow needs: retries, politeness, cookie handling, source isolation, and request scheduling.

Beautiful Soup is used for HTML extraction whenever the response body already contains the business signal. That keeps selectors readable in plain Python instead of pushing all extraction into denser XPath or CSS expressions that are harder to debug under time pressure.

Playwright is intentionally limited to the JS-heavy source. That page renders workshop cards into the DOM after load, so the visible record set does not exist in the initial response body. Using the browser everywhere would hide the useful distinction between "HTML is enough" and "the browser is necessary." Using no browser at all would miss the workflow boundary this repository is meant to show.

The live extractor launches Playwright Chromium, opens the local fixture over HTTP, waits for `.workshop-card`, and then captures the post-render DOM. The parser step after that stays identical to the snapshot path, which keeps the non-browser parsing logic deterministic and testable.

## Playwright Live Path And Snapshot Boundary

Playwright is the canonical implementation for the browser-rendered source, but its browser binary is installed separately from the Python package. The repo therefore keeps two explicit reviewer paths:

- `make install-browser && make run BROWSER_MODE=required` exercises the real Playwright Chromium path and fails loudly if Chromium is unavailable
- `make run` uses `BROWSER_MODE=auto`, which still tries Playwright first and only falls back to the checked-in rendered snapshot if Chromium is missing

That fallback is a reproducibility aid, not a claim of toolchain equivalence. The HTML report records whether the run used the live browser or the snapshot and surfaces any runtime gap plainly.

## Selector Stability

The fixture pages use selectors that mirror what a stable scraper should target:

- element classes that describe role, such as `.workshop-card` and `.listing`
- `data-*` attributes for source event identifiers
- short, local scopes inside each card instead of whole-page selectors

Normalization does not depend on page order. It depends on field extraction plus a deterministic merge key. That matters because pagination and session-gated sources can change navigation timing without changing the underlying workshop identity.

## Retry And Throttling Behavior

The paginated source intentionally returns a transient `503` response on the first request to page two. Scrapy's retry middleware then retries the request and continues the crawl. The HTML summary exposes that retry count so the run is visibly resilient rather than silently lucky.

The workflow also enables a short download delay and Scrapy AutoThrottle. On the fixture server that is not about server protection. It is about keeping the behavior representative of a real scraper that should not hammer its sources just because the environment is fast.

## Skipped Rows And Parse Notes

The static fixture set includes one malformed card with no usable time value. The parser does not try to guess. It records a `skipped_row` notice with the source event id and a short evidence excerpt, then continues. This is the more useful behavior for reviewable pipelines: keep ingestion deterministic, surface the bad row plainly, and avoid silently manufacturing timestamps that would look valid downstream.

## Session And Cookie Handling

The `member_preview` source starts with a landing page that points to a session-establishing URL. That URL sets a cookie and redirects to the protected schedule. The spider follows the same path a browser session would take instead of injecting a cookie manually. This is the important pattern for this class of work: model the access handshake explicitly, then parse the protected page once the session is valid.

## Shared Schema

Every source normalizes into the same row shape:

- stable record id
- normalized title and instructor
- ISO timestamps with one declared timezone
- venue and city
- delivery mode
- price label and availability state
- tags
- merged source slugs and source URLs
- brief notes plus merge reasoning

This schema is wide enough to preserve provenance and merge context without pretending the project is already a downstream warehouse model.

## Deduplication Rules

Deduplication uses a deliberately simple and inspectable key:

1. normalize the title by lowercasing, stripping punctuation noise, and collapsing whitespace
2. parse the local date
3. normalize the venue name

If those three components match, the records merge. The merge keeps:

- the richest record as the canonical source for title, availability, and delivery mode
- the union of tags
- all contributing source slugs, URLs, and source ids

For a workflow like this, transparent heuristics are more useful than a prematurely clever entity-resolution system.

## Validation Logic

The workflow checks:

- at least one row arrived from each source
- required normalized fields are present
- `end_at` is later than `start_at`
- final record ids are unique
- final dedupe keys are unique after merging

These checks are intentionally lightweight. They catch common pipeline regressions without turning the repo into a policy-heavy production gate.

## Scope Boundary

The workflow stops short of a production scraper service. The missing work for a production delivery would be source monitoring, alerting, contract renegotiation when HTML changes, operational hardening, proxy infrastructure, and downstream consumer agreements about schema changes. The repository shows the implementation approach and the observable outputs, not the full operational envelope.
