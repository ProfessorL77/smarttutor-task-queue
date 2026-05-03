# SmartTutor Task Queue

SmartTutor Task Queue — учебный сквозной проект по дисциплине «Технологии системного программирования».
Проект реализует очередь задач для асинхронной обработки заданий преподавателя: генерация тестов, проверка ответов и формирование отчётов.

## Что реализовано

Проект закрывает лабораторные работы 2–8:

- ЛР2: приём и хранение задач, модель задачи, health check, базовые автотесты;
- ЛР3: idempotency-key и защита от повторной отправки одной задачи;
- ЛР4: retry и backoff при временных ошибках обработки;
- ЛР5: конкурентная обработка несколькими воркерами с защитой через `asyncio.Lock`;
- ЛР6: graceful shutdown: остановка приёма новых задач и завершение активных операций;
- ЛР7: метрики и логирование;
- ЛР8: деградация при перегрузке через ограничение размера очереди.

## Установка

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

## Запуск тестов

```bash
pytest
```

## Запуск HTTP-сервиса

```bash
uvicorn smarttutor_queue.app:app --reload --app-dir src
```

После запуска доступны endpoints:

- `GET /health` — проверка работоспособности сервиса;
- `POST /tasks` — добавление задачи;
- `GET /tasks/{task_id}` — получение статуса задачи;
- `GET /metrics` — просмотр метрик;
- `POST /shutdown` — остановка приёма новых задач.

Пример добавления задачи:

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"task_type":"generate_test","payload":{"questions":5},"idempotency_key":"lesson-1-test"}'
```

## Запуск демонстрации воркеров

```bash
python -m smarttutor_queue.run_demo
```

## Структура проекта

```text
smarttutor_task_queue/
├── src/smarttutor_queue/
│   ├── app.py          # FastAPI-интерфейс
│   ├── exceptions.py   # исключения очереди
│   ├── models.py       # модели задач и метрик
│   ├── queue.py        # in-memory очередь задач
│   ├── run_demo.py     # демонстрационный запуск воркеров
│   └── worker.py       # воркеры и обработчики задач
├── tests/
│   ├── test_api.py
│   └── test_queue.py
├── docs/
│   ├── LR2.md ... LR8.md
├── requirements.txt
├── pytest.ini
└── README.md
```
