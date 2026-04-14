from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from playwright.sync_api import sync_playwright


class BrowserUnavailableError(RuntimeError):
    """Raised when browser execution is required but unavailable."""


@dataclass(slots=True)
class BrowserExtractionResult:
    html: str
    extraction_mode: str
    runtime_gap: str = ""


def _format_runtime_gap(exc: Exception) -> str:
    message = str(exc).replace(str(Path.home()), "<home>").strip()
    if len(message) > 180:
        message = f"{message[:177]}..."
    return (
        "Playwright could not launch Chromium for the JS-heavy source "
        f"({type(exc).__name__}: {message}). "
        "Install the browser binary with `playwright install chromium` inside the project virtualenv "
        "to exercise the live browser path."
    )


def extract_rendered_html(
    url: str,
    snapshot_path: Path,
    browser_mode: Literal["auto", "required", "snapshot"],
) -> BrowserExtractionResult:
    if browser_mode == "snapshot":
        return BrowserExtractionResult(
            html=snapshot_path.read_text(encoding="utf-8"),
            extraction_mode="snapshot",
            runtime_gap="Browser execution was skipped because snapshot mode was requested explicitly.",
        )

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 1200})
                page.goto(url, wait_until="domcontentloaded", timeout=15_000)
                page.wait_for_selector(".workshop-card", timeout=10_000)
                return BrowserExtractionResult(
                    html=page.content(),
                    extraction_mode="live_browser",
                )
            finally:
                browser.close()
    except Exception as exc:
        if browser_mode == "required":
            raise BrowserUnavailableError(_format_runtime_gap(exc)) from exc
        runtime_gap = _format_runtime_gap(exc)
        return BrowserExtractionResult(
            html=snapshot_path.read_text(encoding="utf-8"),
            extraction_mode="snapshot",
            runtime_gap=runtime_gap,
        )
