# Схема пайплайна

```mermaid
flowchart TD
  H[Scrape This Site: HTML] --> C[Client: Session, robots, лимиты, повторы, Circuit Breaker]
  A[World Bank: country и два indicator] --> C
  C --> R[raw: JSONL и происхождение]
  C --> S[state: страницы, партия, ETag и тела]
  R --> P[Очистка и pydantic]
  P --> E[rejects: запись и причина]
  P --> Q[9 проверок качества]
  Q -->|green| D[SQLite UPSERT]
  Q -->|red| X[Прежняя витрина сохраняется]
  D --> M[mart: country_year и year_summary]
  M --> N[analysis.ipynb: графики и выводы]
  C --> L[JSONL-логи и отчёт запуска]
  W[n8n: понедельник 06:00] --> B[Справочник World Bank]
  B --> F[Проверка статуса, нормализация, CSV]
  B --> O[Ошибка: журнал выполнения]
```

Связь источников: код страны ISO2 из CSS-класса флага и country.id World Bank. Для динамики используются только датированные значения API. Региональные агрегаты World Bank исключаются по справочнику country. Непокрытые HTML-страны остаются в справочнике, но не попадают в соединённую витрину.

Ключи: countries(code), observations(code, year, indicator). Страница сохраняется раньше чекпоинта. При повторе исходный ответ может быть дописан ещё раз; очистка сводит его по бизнес-ключу, UPSERT не создаёт дубли. При неполном или красном наборе mart не обновляется.
