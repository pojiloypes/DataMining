# Итоговый проект: страны и World Bank

Вопрос: как менялись население и ВВП на душу населения стран разной площади в 2015–2024 годах?

## Запуск

Python 3.12. Из папки `final`:

```powershell
pip install -r requirements.txt
python src/run_pipeline.py
```

Ключи API и переменные окружения не требуются. Настройки — `config.yaml`. Первый сбор обычно занимает 15–60 секунд, повторный — 10–30 секунд; сеть может увеличить время. В среде выполнения должен работать настроенный сетевой прокси, если он задан системой.

Результат: 248 стран, 4259 наблюдений, 2070 объединённых строк. Открыть и выполнить `analysis.ipynb`. Числа могут измениться после пересмотра World Bank.

## Проверки

```powershell
python src/run_pipeline.py
python src/run_pipeline.py
python src/run_pipeline.py
python src/run_pipeline.py --stop-after 2
python src/run_pipeline.py
python src/run_pipeline.py --fail-api
python src/run_pipeline.py
```

Три успешных запуска не увеличивают число строк БД. `--stop-after 2` сохраняет прогресс после двух API-страниц и возвращает код 2; следующий запуск продолжает партию. `--fail-api` вызывает 503, возвращает ненулевой код и оставляет прежнюю витрину. В `reports/failure_demo.json` сохранено сравнение SHA-256 витрины.

Повторные запросы используют ETag/Last-Modified и сохранённое тело при 304. Если сервер не выдаёт валидатор, он возвращает 200 — поддельные 304 не создаются. Дополнительно используется gzip. Зелёное качество разрешает UPSERT и обновление mart; красное запрещает.

## Диагностика HTML

Сохранённый протокол — `reports/diagnosis.json`: requests, браузер с JS и без JS находят 250 стран. Название Andorra есть в исходном HTML. XHR относятся к аналитике страницы, данные стран не подгружаются. Основному сборщику браузер не нужен.

Для повторения диагностики:

```powershell
pip install playwright
python -m playwright install chromium
python src/diagnose.py
```

## Расписание и n8n

Еженедельно в понедельник в 06:00, Asia/Yekaterinburg: годовые показатели обновляются редко, ежедневный полный обход не нужен. Пример cron для основного контура (часовой пояс планировщика должен совпадать):

```cron
0 6 * * 1 /path/to/python /path/to/final/src/run_pipeline.py
```

Workflow n8n собирает один API-источник: справочник стран World Bank, нормализует его и сохраняет CSV. Импортировать `nocode/workflow.json`, опубликовать и нажать Execute workflow. Ошибки идут в Error notification и журнал выполнения. Для контейнера:

```powershell
docker exec -u node n8n-lab mkdir -p /home/node/.n8n-files/final_countries
docker cp n8n-lab:/home/node/.n8n-files/final_countries/countries.csv nocode/countries.csv
```

Реальное выполнение и результат — `nocode/execution.json`, `metrics.json`, `countries.csv`. Это сбор API-источника, а не запуск Python из n8n.

## Материалы

- `raw/` — ответы JSONL с происхождением; только дозапись.
- `clean/` — Parquet и rejects с причинами.
- `db/schema.sql`, `warehouse.db` — SQLite, бизнес-ключи и UPSERT.
- `mart/` — представления, агрегаты и графики.
- `logs/`, `reports/` — журнал запросов, качество, прогоны и проверки.
- `docs/` — схема, паспорт данных и правовой чек-лист.
- `analysis.ipynb`, `slides.pdf`, `slides.pptx` — анализ и защита.

HTML-население не датировано и не используется как актуальная статистика. ВВП выражен в текущих USD: это не реальный рост и не ППС. Территории и охват источников различаются. Пропуски не заменяются нулями.
