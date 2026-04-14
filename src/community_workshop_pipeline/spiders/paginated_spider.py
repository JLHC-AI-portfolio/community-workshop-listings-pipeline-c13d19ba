from __future__ import annotations

import scrapy

from ..parsers import parse_paginated_listings


class PaginatedWorkshopsSpider(scrapy.Spider):
    name = "paginated_workshops"

    def __init__(self, base_url: str, **kwargs):
        super().__init__(**kwargs)
        self.start_urls = [f"{base_url.rstrip('/')}/paginated/page-1.html"]

    def parse(self, response):
        records, next_url, notices = parse_paginated_listings(response.text, response.url, include_notices=True)
        existing = list(self.crawler.stats.get_value("parse_notices", []) or [])
        existing.extend(notice.to_dict() for notice in notices)
        self.crawler.stats.set_value("parse_notices", existing)
        for record in records:
            yield record.to_item()
        if next_url:
            yield response.follow(next_url, callback=self.parse)
