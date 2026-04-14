from __future__ import annotations

import csv
import json
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path

from scrapy import signals
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

from .config import WorkflowConfig
from .local_demo_server import DemoFixtureServer
from .models import ParseNotice, RawWorkshopRecord, SourceRunSummary, WorkflowResult
from .normalize import normalize_records, validate_records
from .reporting import render_html_report
from .spiders.javascript_spider import JavascriptWorkshopsSpider
from .spiders.paginated_spider import PaginatedWorkshopsSpider
from .spiders.session_spider import SessionWorkshopsSpider
from .spiders.static_spider import StaticWorkshopsSpider


SOURCE_SPECS = [
    {"slug": "garden_board", "name": "Garden Board", "pattern": "static_html", "spider": StaticWorkshopsSpider},
    {"slug": "town_calendar", "name": "Town Calendar", "pattern": "paginated_html", "spider": PaginatedWorkshopsSpider},
    {"slug": "makerspace_stream", "name": "Makerspace Stream", "pattern": "javascript_rendered", "spider": JavascriptWorkshopsSpider},
    {"slug": "member_preview", "name": "Member Preview", "pattern": "cookie_gated", "spider": SessionWorkshopsSpider},
]


def _scrapy_settings():
    settings = get_project_settings()
    settings.set("LOG_LEVEL", "ERROR")
    settings.set("ROBOTSTXT_OBEY", False)
    settings.set("COOKIES_ENABLED", True)
    settings.set("DOWNLOAD_DELAY", 0.2)
    settings.set("AUTOTHROTTLE_ENABLED", True)
    settings.set("AUTOTHROTTLE_START_DELAY", 0.2)
    settings.set("AUTOTHROTTLE_MAX_DELAY", 1.0)
    settings.set("RETRY_ENABLED", True)
    settings.set("RETRY_TIMES", 2)
    settings.set("HTTPERROR_ALLOWED_CODES", [403, 503])
    return settings


def _capture_item(item, response, spider, sink: list[dict]):  # noqa: ARG001
    sink.append(dict(item))


def _crawl_sources(base_url: str, browser_mode: str) -> tuple[list[RawWorkshopRecord], list[SourceRunSummary], list[ParseNotice]]:
    process = CrawlerProcess(settings=_scrapy_settings())
    scheduled: list[tuple[dict[str, str], object, list[dict], object]] = []

    for spec in SOURCE_SPECS:
        crawler = process.create_crawler(spec["spider"])
        items: list[dict] = []
        callback = lambda item, response, spider, sink=items: _capture_item(item, response, spider, sink)
        crawler.signals.connect(callback, signal=signals.item_scraped, weak=False)
        kwargs = {"base_url": base_url}
        if spec["slug"] == "makerspace_stream":
            kwargs["browser_mode"] = browser_mode
        process.crawl(crawler, **kwargs)
        scheduled.append((spec, crawler, items, callback))

    process.start(stop_after_crawl=True)

    raw_records: list[RawWorkshopRecord] = []
    source_summaries: list[SourceRunSummary] = []
    parse_notices: list[ParseNotice] = []
    for spec, crawler, items, _callback in scheduled:
        records = [RawWorkshopRecord.from_item(item) for item in items]
        raw_records.extend(records)
        retry_count = int(crawler.stats.get_value("retry/count", 0) or 0)
        extraction_modes = sorted({record.extraction_mode for record in records})
        runtime_gap = next((record.metadata.get("runtime_gap", "") for record in records if record.metadata.get("runtime_gap")), "")
        source_notices = [ParseNotice.from_dict(item) for item in (crawler.stats.get_value("parse_notices", []) or [])]
        parse_notices.extend(source_notices)
        source_summaries.append(
            SourceRunSummary(
                source_slug=spec["slug"],
                source_name=spec["name"],
                source_pattern=spec["pattern"],
                raw_count=len(records),
                final_count=0,
                retry_count=retry_count,
                extraction_mode=", ".join(extraction_modes) if extraction_modes else "http",
                skipped_count=sum(1 for notice in source_notices if notice.notice_type == "skipped_row"),
                runtime_gap=runtime_gap,
            )
        )
    return raw_records, source_summaries, parse_notices


def _write_outputs(records, output_dir: Path, generated_at: str) -> tuple[str, str]:
    """Write the normalized catalog into the tracked latest artifact directory."""

    csv_path = output_dir / "workshop_catalog.csv"
    json_path = output_dir / "workshop_catalog.json"
    with csv_path.open("w", encoding="utf-8", newline="") as csv_handle:
        fieldnames = list(records[0].to_csv_row().keys()) if records else [
            "record_id",
            "dedupe_key",
            "title",
            "instructor",
            "start_at",
            "end_at",
            "timezone",
            "venue",
            "city",
            "delivery_mode",
            "price_text",
            "availability",
            "tags",
            "source_slugs",
            "source_patterns",
            "source_urls",
            "source_event_ids",
            "notes",
            "merge_reason",
        ]
        writer = csv.DictWriter(csv_handle, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(record.to_csv_row())

    payload = {
        "generated_at": generated_at,
        "record_count": len(records),
        "records": [record.to_json_dict() for record in records],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return str(csv_path), str(json_path)


def _build_example_trace(merge_groups):
    target_group = next((group for group in merge_groups if len(group["raw_records"]) > 1), merge_groups[0])
    normalized_record = target_group["normalized_record"]
    evidence = [
        {
            "source_slug": record.source_slug,
            "title": record.title,
            "date_text": record.date_text,
            "time_text": record.time_text,
            "location": record.location,
            "evidence_excerpt": record.evidence_excerpt,
        }
        for record in target_group["raw_records"]
    ]
    decision = {
        "dedupe_key": normalized_record.dedupe_key,
        "merge_reason": normalized_record.merge_reason,
        "kept_delivery_mode": normalized_record.delivery_mode,
        "merged_tags": normalized_record.tags,
        "merged_sources": normalized_record.source_slugs,
    }
    return {
        "evidence": evidence,
        "decision": decision,
        "final_output": normalized_record.to_json_dict(),
    }


def run_workflow(config: WorkflowConfig) -> WorkflowResult:
    """Execute the full deterministic workflow and materialize the review artifacts."""

    config.ensure_directories()
    generated_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    server_context = DemoFixtureServer() if config.run_embedded_server and config.base_url is None else nullcontext()
    with server_context as maybe_server:
        base_url = config.base_url or maybe_server.base_url
        raw_records, source_summaries, parse_notices = _crawl_sources(base_url=base_url, browser_mode=config.browser_mode)

    if not raw_records:
        raise RuntimeError("The workflow completed without capturing any source rows. Check spider signal wiring or source routes.")

    normalized_records, merge_groups = normalize_records(raw_records)
    validations = validate_records(raw_records, normalized_records)

    contribution_counts = {summary.source_slug: 0 for summary in source_summaries}
    for record in normalized_records:
        for source_slug in record.source_slugs:
            contribution_counts[source_slug] = contribution_counts.get(source_slug, 0) + 1
    for summary in source_summaries:
        summary.final_count = contribution_counts.get(summary.source_slug, 0)

    csv_path, json_path = _write_outputs(normalized_records, config.output_dir, generated_at)
    runtime_gaps = [summary.runtime_gap for summary in source_summaries if summary.runtime_gap]
    example_trace = _build_example_trace(merge_groups)
    report_html = render_html_report(
        generated_at=generated_at,
        base_url=base_url,
        records=normalized_records,
        source_summaries=source_summaries,
        validations=validations,
        runtime_gaps=runtime_gaps,
        example_trace=example_trace,
        parse_notices=parse_notices,
    )
    config.report_path.write_text(report_html, encoding="utf-8")

    return WorkflowResult(
        generated_at=generated_at,
        records=normalized_records,
        source_summaries=source_summaries,
        validations=validations,
        parse_notices=parse_notices,
        report_path=str(config.report_path),
        csv_path=csv_path,
        json_path=json_path,
        runtime_gaps=runtime_gaps,
        example_trace=example_trace,
    )
