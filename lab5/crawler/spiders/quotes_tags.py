import json
from datetime import datetime, timezone
from pathlib import Path
import scrapy
from crawler.items import QuoteItem

class QuotesTagsSpider(scrapy.Spider):
    name = "quotes_tags"
    allowed_domains = ["quotes.toscrape.com"]
    start_urls = ["https://quotes.toscrape.com/"]

    async def start(self):
        for url in self.start_urls:
            yield scrapy.Request(url, callback=self.parse, errback=self.on_error)

    def parse(self, response):
        for tag in response.css("a.tag"):
            href = tag.attrib.get("href")
            if href:
                yield response.follow(href, callback=self.parse_quotes,
                    cb_kwargs={"entry_tag": tag.css("::text").get()}, errback=self.on_error)

    def parse_quotes(self, response, entry_tag):
        self.crawler.stats.inc_value("source/list_pages")
        for quote in response.css(".quote"):
            href = quote.css("a[href*='/author/']::attr(href)").get()
            if not href:
                self.crawler.stats.inc_value("dropped/missing_author_link")
            else: 
                item = dict(
                    text=quote.css(".text::text").get(),
                    author=quote.css(".author::text").get(),
                    tags=quote.css(".tags a.tag::text").getall(),
                    entry_tag=entry_tag
                )
                
                yield response.follow(href, callback=self.parse_author, cb_kwargs={"item": item},
                                    dont_filter=True, errback=self.on_error)
                
        next_page = response.css("li.next a::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse_quotes,
                                  cb_kwargs={"entry_tag": entry_tag}, errback=self.on_error)

    def parse_author(self, response, item):
        item["born_date"] = response.css(".author-born-date::text").get()
        item["born_location"] = response.css(".author-born-location::text").get()
        item["biography"] = response.css(".author-description::text").get()
        yield QuoteItem(item)

    def on_error(self, failure):
        self.crawler.stats.inc_value("errors/request")
        self.logger.error("Failed %s: %s", failure.request.url, failure.value)

    def closed(self, reason):
        started = self.crawler.stats.get_value("start_time")
        if started:
            self.crawler.stats.set_value("elapsed_time_seconds", (datetime.now(timezone.utc) - started).total_seconds())
        stats = {k: v if isinstance(v, (int, float, str)) else str(v)
                 for k, v in self.crawler.stats.get_stats().items()}
        stats["close_reason"] = reason
        stats["item_limit"] = self.crawler.settings.getint("CLOSESPIDER_ITEMCOUNT")
        Path("data").mkdir(exist_ok=True)
        date = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        file = Path("data") / f"stats_{date}.json"
        file.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
