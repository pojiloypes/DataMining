# ЛР7, вариант 4

```powershell
pip install -r requirements.txt
playwright install chromium
python src/collect.py
python src/collect.py --experiments
```

Первая команда сбора получает 12 товаров. Вторая запускает локальные A/B/C и проверки отказов.
Стенд читает ранее собранные товары из `../lab4/no_code/no_code_res.com.csv`.
Затем открыть и выполнить `analysis.ipynb`: читает сохранённые результаты, сеть не использует.

Отчёт — `report.md`.

n8n: импортировать `nocode/workflow.json`
