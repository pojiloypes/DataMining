# Лабораторная № 5, вариант 4

Команды выполняются из папки `lab5`.

```powershell
pip install -r requirements.txt

# Обычный запуск
scrapy crawl quotes_tags

# Запуск с сохранением состояния
scrapy crawl quotes_tags -s JOBDIR=jobstate/demo

# Запуск с HTTP-кэшем
scrapy crawl quotes_tags -s HTTPCACHE_ENABLED=True
```

Результаты — в `data/`, статистика — в `stats_<дата>_<время>.json`.

## Качество

Выполни `quality/quality_report.ipynb`, затем:

```powershell
python quality/smoke_check.py
```

## n8n

Для запущенного контейнера `n8n-lab`:

```powershell
docker exec -u node n8n-lab mkdir -p /home/node/.n8n-files/lab5
```

```powershell
docker cp n8n-lab:/home/node/.n8n-files/lab5/nocode_result.csv nocode/nocode_result.csv
```

Собрано 67 записей
