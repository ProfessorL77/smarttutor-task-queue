from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from .models import Task, TaskType
from .queue import TaskQueue

logger = logging.getLogger("smarttutor.worker")

TaskHandler = Callable[[Task], Awaitable[dict]]


class Worker:
    def __init__(self, name: str, queue: TaskQueue, handlers: dict[TaskType, TaskHandler], poll_interval: float = 0.05):
        self.name = name
        self.queue = queue
        self.handlers = handlers
        self.poll_interval = poll_interval
        self._stopping = False
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self.run())

    async def stop(self) -> None:
        self._stopping = True
        if self._task:
            await self._task

    async def run(self) -> None:
        logger.info("worker_started", extra={"worker": self.name})
        while not self._stopping:
            task = await self.queue.reserve()
            if task is None:
                await asyncio.sleep(self.poll_interval)
                continue

            handler = self.handlers.get(task.task_type)
            if not handler:
                await self.queue.fail(task.id, f"No handler for task type {task.task_type}", retryable=False)
                continue

            try:
                result = await handler(task)
                await self.queue.complete(task.id, result)
                logger.info("task_completed", extra={"worker": self.name, "task_id": task.id})
            except ValueError as exc:
                await self.queue.fail(task.id, str(exc), retryable=False)
                logger.warning("task_failed_fatal", extra={"worker": self.name, "task_id": task.id})
            except Exception as exc:
                await self.queue.fail(task.id, str(exc), retryable=True)
                logger.warning("task_failed_retryable", extra={"worker": self.name, "task_id": task.id})
        logger.info("worker_stopped", extra={"worker": self.name})


async def generate_test(task: Task) -> dict:
    await asyncio.sleep(task.payload.get("delay", 0.01))
    if task.payload.get("fail_once") and task.attempts == 1:
        raise RuntimeError("Temporary generation error")
    return {"message": "Test generated", "questions": task.payload.get("questions", 5)}


async def check_answers(task: Task) -> dict:
    await asyncio.sleep(task.payload.get("delay", 0.01))
    answers = task.payload.get("answers", [])
    return {"message": "Answers checked", "count": len(answers)}


async def build_report(task: Task) -> dict:
    await asyncio.sleep(task.payload.get("delay", 0.01))
    if task.payload.get("bad_data"):
        raise ValueError("Report data is invalid")
    return {"message": "Report built"}


def default_handlers() -> dict[TaskType, TaskHandler]:
    return {
        TaskType.GENERATE_TEST: generate_test,
        TaskType.CHECK_ANSWERS: check_answers,
        TaskType.BUILD_REPORT: build_report,
    }
