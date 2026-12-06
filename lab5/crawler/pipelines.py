import json, sqlite3
from datetime import datetime
from pathlib import Path
from scrapy.exceptions import DropItem

class StatsMixin:
    """Доступ к статистике прогона по современному API (без аргумента spider)."""

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler)

    def __init__(self, crawler):
        self.crawler = crawler

    def count(self, key, n=1):
        self.crawler.stats.inc_value(key, n)


class ValidationPipeline(StatsMixin):
    REQUIRED = ("text", "author", "tags", "entry_tag", "born_date", "born_location", "biography")

    def process_item(self, item):
        missing = [f for f in self.REQUIRED if not item.get(f)]
        if missing:
            self.count("dropped/missing_fields")
            raise DropItem("missing fields: %s" % missing)
        return item

class CleanPipeline(StatsMixin):
    def process_item(self, item):
        fields = ["text", "author", "entry_tag", "born_location", "biography"]
        for field in fields:
            value = item[field]
            words = value.split()
            item[field] = " ".join(words)
            
        tags = []
        for tag in item["tags"]:
            tag = tag.strip().lower()
            if tag and tag not in tags:
                tags.append(tag)
                
        item["tags"] = tags
        item["entry_tag"] = item["entry_tag"].lower()
        
        if any(not item.get(field) for field in ValidationPipeline.REQUIRED):
            self.count("dropped/empty_after_clean")
            raise DropItem("empty after cleaning")
        
        try:
            item["born_date"] = datetime.strptime(item["born_date"].strip(), "%B %d, %Y").date().isoformat()
        except (ValueError, TypeError):
            self.count("dropped/bad_date")
            raise DropItem("bad birth date")
        return item

class DedupPipeline(StatsMixin):
    """300 — дедупликация по паре автор + цитата, а не по URL."""

    def open_spider(self):
        self.seen = set()

    def process_item(self, item):
        key = (item["author"], item["text"])
        if key in self.seen:
            self.count("dropped/duplicate")
            raise DropItem("duplicate quote")
        self.seen.add(key)
        return item

class SQLitePipeline(StatsMixin):
    BATCH = 20

    def open_spider(self):
        Path("data").mkdir(exist_ok=True)
        self.conn = sqlite3.connect("data/crawl.db")
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS quotes (
                text TEXT NOT NULL, 
                author TEXT NOT NULL, 
                tags TEXT, 
                entry_tag TEXT, 
                born_date TEXT, 
                born_location TEXT,
                biography TEXT,
                PRIMARY KEY(author,text))
            """)
        self.conn.commit()
        self.buffer = []

    def process_item(self, item):
        self.buffer.append((item["text"], item["author"], json.dumps(item["tags"], ensure_ascii=False), item["entry_tag"], item["born_date"], item["born_location"], item["biography"]))
        if len(self.buffer) >= self.BATCH:
            self._flush()
        return item

    def _flush(self):
        if not self.buffer:
            return
        self.conn.executemany("INSERT OR REPLACE INTO quotes VALUES (?,?,?,?,?,?,?)", self.buffer)
        self.conn.commit()
        self.count("db/rows_written", len(self.buffer))
        self.buffer.clear()

    def close_spider(self):
        self._flush()
        self.conn.close()
