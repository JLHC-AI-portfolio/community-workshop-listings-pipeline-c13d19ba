from __future__ import annotations

import scrapy

from ..parsers import parse_session_listings


class SessionWorkshopsSpider(scrapy.Spider):
    name = "session_workshops"

    def __init__(self, base_url: str, **kwargs):
        super().__init__(**kwargs)
        self.base_url = base_url.rstrip("/")

    def start_requests(self):
        yield scrapy.Request(f"{self.base_url}/session/index.html", callback=self.parse_landing, dont_filter=True)

    def parse_landing(self, response):
        yield response.follow("/session/open-house", callback=self.parse_schedule, dont_filter=True)

    def parse_schedule(self, response):
        if response.status >= 400:
            self.logger.error("Protected session schedule failed with status %s", response.status)
            return
        records, notices = parse_session_listings(response.text, response.url, include_notices=True)
        self.crawler.stats.set_value("parse_notices", [notice.to_dict() for notice in notices])
        for record in records:
            yield record.to_item()
