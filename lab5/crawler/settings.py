BOT_NAME = "crawler"
SPIDER_MODULES = ["crawler.spiders"]
NEWSPIDER_MODULE = "crawler.spiders"
ROBOTSTXT_OBEY = True
USER_AGENT = "lab5-student/1.0 (educational use)"
CONCURRENT_REQUESTS = 4 
CONCURRENT_REQUESTS_PER_DOMAIN = 2
DOWNLOAD_DELAY = 0.3
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_TARGET_CONCURRENCY = 1.0
DOWNLOAD_TIMEOUT = 20
RETRY_TIMES = 2
RETRY_HTTP_CODES = [429, 500, 502, 503, 504, 522, 524, 408]
DEPTH_LIMIT = 30
CLOSESPIDER_ITEMCOUNT = 300
HTTPCACHE_ENABLED = True 
HTTPCACHE_DIR = "httpcache"
LOG_LEVEL = "INFO"
ITEM_PIPELINES = {
    "crawler.pipelines.ValidationPipeline": 100,
    "crawler.pipelines.CleanPipeline": 200,
    "crawler.pipelines.DedupPipeline": 300,
    "crawler.pipelines.SQLitePipeline": 400,
}
FEEDS = {"data/items.jsonl": {"format": "jsonlines", "encoding": "utf-8", "overwrite": True}}
