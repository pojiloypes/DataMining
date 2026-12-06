import scrapy

class QuoteItem(scrapy.Item):
    text = scrapy.Field()
    author = scrapy.Field()
    tags = scrapy.Field()
    entry_tag = scrapy.Field()
    born_date = scrapy.Field()
    born_location = scrapy.Field()
    biography = scrapy.Field()
