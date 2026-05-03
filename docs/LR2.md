# Лабораторная работа №2

## Тема
Реализация механизма приёма задач и их хранения в очереди.

## Что сделано

В проект добавлена базовая модель задачи и in-memory очередь.

Реализовано:

- модель `Task` с полями `id`, `task_type`, `payload`, `status`, `attempts`, `created_at`;
- перечисления типов задач: `generate_test`, `check_answers`, `build_report`;
- перечисления статусов задач: `queued`, `running`, `done`, `failed`, `retry_wait`;
- метод добавления задачи в очередь;
- метод получения задачи по идентификатору;
- HTTP-endpoint `GET /health`;
- HTTP-endpoint `POST /tasks`;
- HTTP-endpoint `GET /tasks/{task_id}`;
- базовые автотесты.

## Как проверить

```bash
pytest tests/test_queue.py::test_submit_and_get_task
pytest tests/test_api.py::test_health_check
pytest tests/test_api.py::test_create_task_api
```

## Результат

Сервис умеет принимать задачи, сохранять их во внутренней очереди и возвращать статус задачи по идентификатору.
