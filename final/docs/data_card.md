# Паспорт данных

| Источник | Вход и формат | Пагинация | Ключ | Лимиты и обновление |
|---|---|---|---|---|
| Scrape This Site | https://www.scrapethissite.com/pages/simple/ , HTML | Одна страница, 250 карточек | ISO2 в классе flag-icon-* | Не более 1 запроса/с, User-Agent с контактом, robots |
| World Bank | https://api.worldbank.org/v2/country/all и /country/all/indicator/{id}, JSON | page, per_page, pages из метаданных | ISO2; ISO2 + год + показатель | Самоограничение 1 запрос/с, Retry-After, недельный запуск |

Период: 2015–2024.

## Поля

- countries: code, name, capital, area_km2, html_population.
- observations: code, year, indicator, value.
- Служебные поля: source, collected_at (UTC), parser_version; БД дополнительно updated_at.
- Raw: batch_id, source, url, collected_at, parser_version, status, data; API дополнительно dataset.
- Mart country_year: code, name, area_km2, year, population, gdp_per_capita, density.

Очистка: Unicode NFKC, нормализация пробелов, преобразование чисел, проверка типов и диапазонов. Нулевые площади, отсутствующие и неположительные наблюдения идут в rejects. Дубликаты сводятся по бизнес-ключу; их число участвует в качестве. Значения не выдумываются.

Контракт содержит собственные валидаторы кода страны, названия и показателя. SQLite использует PRIMARY KEY, NOT NULL, CHECK и индексы. Обновление идемпотентное, через UPSERT.

9 метрик: 
- объём стран >=200, 
- наблюдений >=500, 
- дубли <=0, 
- пропуски принятого слоя <=0, 
- доля rejects <=10%, 
- покрытие стран >=85%, 
- доли положительных значений и допустимых лет =100%, 
- изменение объёма <=20%. 
Все пороги включены в config и quality.py. 
Оповещения: 
- доля ошибок >5%
- p95 >5000 мс, 
- rejects >10%, 
- открытия предохранителя >0, 
- изменение объёма >20%, 
- красное качество. 
Сигнал остаётся в отчёте/журнале, внешней отправки нет.

## Ограничения и условия

В HTML 250 исходных карточек, 248 проходят контракт. Население HTML недатированное, в динамике не используется. Площадь справочная, исторические изменения границ не учитываются. World Bank включает территории, несовпадения охвата видны в метрике соединения. Годовые показатели могут пересматриваться. Текущие USD зависят от инфляции и валютного курса. Простая медиана стран не является мировым средним на человека. Корреляция не доказывает причинность.

Scrape This Site прямо разрешает учебный сбор при соблюдении правил, но не следует приписывать всем данным отдельную открытую лицензию без её указания. World Bank: применять условия конкретного набора и атрибуцию World Bank / World Development Indicators, не подразумевать поддержку проекта организацией.

Источники: [HTML](https://www.scrapethissite.com/pages/simple/), [FAQ и правила](https://www.scrapethissite.com/faq/), [документация API](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api-documentation), [условия World Bank](https://www.worldbank.org/ext/en/legal/terms-conditions).
