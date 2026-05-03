import asyncio

import pytest

from smarttutor_queue.exceptions import QueueClosedError, QueueOverflowError
from smarttutor_queue.models import TaskStatus, TaskType
from smarttutor_queue.queue import TaskQueue
from smarttutor_queue.worker import Worker, default_handlers


@pytest.mark.asyncio
async def test_submit_and_get_task():
    queue = TaskQueue()
    task, duplicate = await queue.submit(TaskType.GENERATE_TEST, {"questions": 3})

    saved = await queue.get(task.id)

    assert duplicate is False
    assert saved.status == TaskStatus.QUEUED
    assert saved.payload["questions"] == 3


@pytest.mark.asyncio
async def test_idempotency_key_returns_existing_task():
    queue = TaskQueue()

    first, first_duplicate = await queue.submit(TaskType.GENERATE_TEST, {"questions": 3}, "same-key")
    second, second_duplicate = await queue.submit(TaskType.GENERATE_TEST, {"questions": 10}, "same-key")

    assert first_duplicate is False
    assert second_duplicate is True
    assert first.id == second.id
    assert second.payload["questions"] == 3


@pytest.mark.asyncio
async def test_retry_with_backoff_then_success():
    queue = TaskQueue(backoff_base_seconds=0.01)
    task, _ = await queue.submit(TaskType.GENERATE_TEST, {"fail_once": True})
    worker = Worker("w1", queue, default_handlers(), poll_interval=0.01)

    await worker.start()
    await asyncio.sleep(0.15)
    await worker.stop()

    saved = await queue.get(task.id)
    assert saved.status == TaskStatus.DONE
    assert saved.attempts == 2


@pytest.mark.asyncio
async def test_fatal_error_does_not_retry():
    queue = TaskQueue(backoff_base_seconds=0.01)
    task, _ = await queue.submit(TaskType.BUILD_REPORT, {"bad_data": True})
    worker = Worker("w1", queue, default_handlers(), poll_interval=0.01)

    await worker.start()
    await asyncio.sleep(0.05)
    await worker.stop()

    saved = await queue.get(task.id)
    assert saved.status == TaskStatus.FAILED
    assert saved.attempts == 1


@pytest.mark.asyncio
async def test_concurrent_workers_process_tasks_once():
    queue = TaskQueue()
    tasks = []
    for i in range(20):
        task, _ = await queue.submit(TaskType.CHECK_ANSWERS, {"answers": [i]})
        tasks.append(task)

    workers = [Worker(f"w{i}", queue, default_handlers(), poll_interval=0.01) for i in range(4)]
    for worker in workers:
        await worker.start()

    await asyncio.sleep(0.3)

    for worker in workers:
        await worker.stop()

    statuses = [(await queue.get(task.id)).status for task in tasks]
    attempts = [(await queue.get(task.id)).attempts for task in tasks]

    assert statuses.count(TaskStatus.DONE) == 20
    assert all(attempt == 1 for attempt in attempts)


@pytest.mark.asyncio
async def test_graceful_shutdown_stops_new_tasks_but_finishes_current_task():
    queue = TaskQueue()
    task, _ = await queue.submit(TaskType.BUILD_REPORT, {"delay": 0.05})
    worker = Worker("w1", queue, default_handlers(), poll_interval=0.01)

    await worker.start()
    await queue.stop_accepting()

    with pytest.raises(QueueClosedError):
        await queue.submit(TaskType.GENERATE_TEST, {})

    await asyncio.sleep(0.1)
    await worker.stop()

    saved = await queue.get(task.id)
    assert saved.status == TaskStatus.DONE


@pytest.mark.asyncio
async def test_metrics_are_counted():
    queue = TaskQueue()
    task, _ = await queue.submit(TaskType.CHECK_ANSWERS, {"answers": [1, 2]})
    worker = Worker("w1", queue, default_handlers(), poll_interval=0.01)

    await worker.start()
    await asyncio.sleep(0.05)
    await worker.stop()

    metrics = await queue.metrics()
    saved = await queue.get(task.id)

    assert saved.status == TaskStatus.DONE
    assert metrics.completed_tasks == 1
    assert metrics.total_tasks == 1
    assert metrics.average_latency_seconds >= 0


@pytest.mark.asyncio
async def test_overload_rejects_new_tasks():
    queue = TaskQueue(max_size=1)
    await queue.submit(TaskType.GENERATE_TEST, {})

    with pytest.raises(QueueOverflowError):
        await queue.submit(TaskType.CHECK_ANSWERS, {})
