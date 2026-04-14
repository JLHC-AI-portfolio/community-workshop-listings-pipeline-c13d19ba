from __future__ import annotations

import scrapy

from ..parsers import parse_static_listings


class StaticWorkshopsSpider(scrapy.Spider):
    name = "static_workshops"

    def __init__(self, base_url: str, **kwargs):
        super().__init__(**kwargs)
        self.start_urls = [f"{base_url.rstrip('/')}/static/index.html"]

    def parse(self, response):
        records, notices = parse_static_listings(response.text, response.url, include_notices=True)
        self.crawler.stats.set_value("parse_notices", [notice.to_dict() for notice in notices])
        for record in records:
            yield record.to_item()
