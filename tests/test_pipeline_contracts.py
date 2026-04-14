from __future__ import annotations

import json
import http.cookiejar
import urllib.error
import urllib.request

import pytest

from community_workshop_pipeline import browser as browser_module
from community_workshop_pipeline.browser import BrowserUnavailableError
from community_workshop_pipeline.config import ROOT_DIR
from community_workshop_pipeline.config import WorkflowConfig
from community_workshop_pipeline.local_demo_server import DemoFixtureServer
from community_workshop_pipeline.normalize import normalize_records, validate_records
from community_workshop_pipeline.parsers import (
    parse_js_rendered_listings,
    parse_paginated_listings,
    parse_session_listings,
    parse_static_listings,
)
from community_workshop_pipeline.workflow import run_workflow


def test_deduplication_merges_rain_barrel_records():
    static_html = (ROOT_DIR / "fixtures" / "sites" / "static" / "index.html").read_text(encoding="utf-8")
    page_one_html = (ROOT_DIR / "fixtures" / "sites" / "paginated" / "page-1.html").read_text(encoding="utf-8")
    static_records = parse_static_listings(static_html, "http://demo.local/static/index.html")
    page_one_records, _ = parse_paginated_listings(page_one_html, "http://demo.local/paginated/page-1.html")

    raw_records = [static_records[0], page_one_records[0]]
    normalized_records, _ = normalize_records(raw_records)

    assert len(normalized_records) == 1
    normalized = normalized_records[0]
    assert normalized.title == "Rain Barrel Basics"
    assert normalized.source_slugs == ["garden_board", "town_calendar"]
    assert "build" in normalized.tags
    assert normalized.availability == "open"


def test_js_snapshot_contract_yields_expected_titles():
    snapshot_html = (ROOT_DIR / "fixtures" / "browser_snapshots" / "js_rendered_snapshot.html").read_text(encoding="utf-8")
    records = parse_js_rendered_listings(
        snapshot_html,
        "http://demo.local/js/index.html",
        extraction_mode="snapshot",
        runtime_gap="Synthetic fallback for test coverage.",
    )

    assert [record.title for record in records] == ["Intro to Zine Layouts", "Low-Waste Gift Wrap"]
    assert all(record.extraction_mode == "snapshot" for record in records)
    assert all(record.metadata["runtime_gap"] == "Synthetic fallback for test coverage." for record in records)


def test_browser_fallback_records_playwright_runtime_gap(monkeypatch):
    class BrokenPlaywrightContext:
        def __enter__(self):
            raise RuntimeError("Executable doesn't exist at <cache>/chromium")

        def __exit__(self, exc_type, exc, exc_tb):
            return False

    monkeypatch.setattr(browser_module, "sync_playwright", lambda: BrokenPlaywrightContext())
    snapshot_path = ROOT_DIR / "fixtures" / "browser_snapshots" / "js_rendered_snapshot.html"

    fallback = browser_module.extract_rendered_html(
        "http://demo.local/js/index.html",
        snapshot_path=snapshot_path,
        browser_mode="auto",
    )

    assert fallback.extraction_mode == "snapshot"
    assert "Playwright could not launch Chromium" in fallback.runtime_gap
    assert "playwright install chromium" in fallback.runtime_gap
    assert "Intro to Zine Layouts" in fallback.html


def test_required_browser_mode_raises_when_playwright_cannot_launch(monkeypatch):
    class BrokenPlaywrightContext:
        def __enter__(self):
            raise RuntimeError("Chromium install missing")

        def __exit__(self, exc_type, exc, exc_tb):
            return False

    monkeypatch.setattr(browser_module, "sync_playwright", lambda: BrokenPlaywrightContext())
    snapshot_path = ROOT_DIR / "fixtures" / "browser_snapshots" / "js_rendered_snapshot.html"

    with pytest.raises(BrowserUnavailableError, match="Playwright could not launch Chromium"):
        browser_module.extract_rendered_html(
            "http://demo.local/js/index.html",
            snapshot_path=snapshot_path,
            browser_mode="required",
        )


def test_session_source_requires_cookie_and_unlock_flow_works():
    with DemoFixtureServer() as server:
        schedule_url = f"{server.base_url}/session/schedule.html"
        with urllib.request.urlopen(f"{server.base_url}/session/index.html") as landing_response:
            assert landing_response.status == 200

        plain_opener = urllib.request.build_opener()
        try:
            plain_opener.open(schedule_url)
        except urllib.error.HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("Expected a 403 before the preview cookie is established.")

        cookie_jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookie_jar))
        with opener.open(f"{server.base_url}/session/open-house") as unlocked_response:
            html = unlocked_response.read().decode("utf-8")
            records = parse_session_listings(html, unlocked_response.geturl())

        assert len(records) == 2
        assert {record.title for record in records} == {"Knife Skills for Potluck Prep", "Jam Jar Label Design"}


def test_full_fixture_set_passes_lightweight_validations():
    static_html = (ROOT_DIR / "fixtures" / "sites" / "static" / "index.html").read_text(encoding="utf-8")
    page_one_html = (ROOT_DIR / "fixtures" / "sites" / "paginated" / "page-1.html").read_text(encoding="utf-8")
    page_two_html = (ROOT_DIR / "fixtures" / "sites" / "paginated" / "page-2.html").read_text(encoding="utf-8")
    js_snapshot = (ROOT_DIR / "fixtures" / "browser_snapshots" / "js_rendered_snapshot.html").read_text(encoding="utf-8")
    session_html = (ROOT_DIR / "fixtures" / "sites" / "session" / "schedule.html").read_text(encoding="utf-8")

    static_records = parse_static_listings(static_html, "http://demo.local/static/index.html")
    page_one_records, _ = parse_paginated_listings(page_one_html, "http://demo.local/paginated/page-1.html")
    page_two_records, _ = parse_paginated_listings(page_two_html, "http://demo.local/paginated/page-2.html")
    js_records = parse_js_rendered_listings(js_snapshot, "http://demo.local/js/index.html", extraction_mode="snapshot")
    session_records = parse_session_listings(session_html, "http://demo.local/session/schedule.html")

    raw_records = static_records + page_one_records + page_two_records + js_records + session_records
    normalized_records, _ = normalize_records(raw_records)
    validations = validate_records(raw_records, normalized_records)

    assert len(normalized_records) == 8
    assert all(result.status == "pass" for result in validations)


def test_static_parser_records_skipped_rows_for_incomplete_cards():
    static_html = (ROOT_DIR / "fixtures" / "sites" / "static" / "index.html").read_text(encoding="utf-8")
    records, notices = parse_static_listings(
        static_html,
        "http://demo.local/static/index.html",
        include_notices=True,
    )

    assert len(records) == 2
    assert len(notices) == 1
    assert notices[0].notice_type == "skipped_row"
    assert notices[0].location == "garden-board-missing-time"
    assert "time" in notices[0].message


def test_workflow_run_writes_review_artifacts(tmp_path):
    artifact_dir = tmp_path / "artifacts" / "latest"
    report_path = artifact_dir / "run_report.html"
    result = run_workflow(
        WorkflowConfig(
            browser_mode="snapshot",
            output_dir=artifact_dir,
            report_path=report_path,
            temp_dir=tmp_path / "tmp",
        )
    )

    csv_path = artifact_dir / "workshop_catalog.csv"
    json_path = artifact_dir / "workshop_catalog.json"

    assert result.report_path == str(report_path)
    assert result.csv_path == str(csv_path)
    assert result.json_path == str(json_path)
    assert len(result.parse_notices) == 1
    assert report_path.exists()
    assert csv_path.exists()
    assert json_path.exists()

    report_html = report_path.read_text(encoding="utf-8")
    assert "Source Summary" in report_html
    assert "Skipped Rows And Parse Notes" in report_html
    assert "Evidence To Decision To Output" in report_html
    assert "Makerspace Stream" in report_html

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["record_count"] == 8
    assert len(payload["records"]) == 8
