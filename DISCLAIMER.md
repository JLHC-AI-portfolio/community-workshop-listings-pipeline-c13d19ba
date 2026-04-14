# Disclaimer

This repository is built around checked-in workshop fixtures.

- The sites under `fixtures/sites/` are controlled workshop listings used for repeatable runs.
- The workshop names, presenters, venues, and schedules are invented for this repository.
- The scraping workflow shows collection architecture, parser choices, normalization, and reporting technique.
- The project is not packaged as a production crawler service and should not be treated as guidance for scraping real targets without source-specific review.

Browser automation support depends on what is installed on the local machine. When a compatible local browser is unavailable, the workflow falls back to a checked-in rendered snapshot for the JS-heavy source and records that gap in the HTML summary.
