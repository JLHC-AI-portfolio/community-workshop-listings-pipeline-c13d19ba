from __future__ import annotations

import scrapy

from ..browser import extract_rendered_html
from ..config import SNAPSHOTS_DIR
from ..parsers import parse_js_rendered_listings


class JavascriptWorkshopsSpider(scrapy.Spider):
    name = "javascript_workshops"

    def __init__(self, base_url: str, browser_mode: str, **kwargs):
        super().__init__(**kwargs)
        self.browser_mode = browser_mode
        self.start_urls = [f"{base_url.rstrip('/')}/js/index.html"]

    def parse(self, response):
        rendered = extract_rendered_html(
            url=response.url,
            snapshot_path=SNAPSHOTS_DIR / "js_rendered_snapshot.html",
            browser_mode=self.browser_mode,
        )
        records, notices = parse_js_rendered_listings(
            rendered.html,
            response.url,
            extraction_mode=rendered.extraction_mode,
            runtime_gap=rendered.runtime_gap,
            include_notices=True,
        )
        self.crawler.stats.set_value("parse_notices", [notice.to_dict() for notice in notices])
        for record in records:
            yield record.to_item()
