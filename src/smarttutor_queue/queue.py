from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime, timedelta
from typing import Any

from .exceptions import QueueClosedError, QueueOverflowError, TaskNotFoundError
from .models import Metrics, Task, TaskStatus, TaskType


class TaskQueue:
    def __init__(self, max_size: int = 100, max_attempts: int = 3, backoff_base_seconds: float = 0.1):
        self.max_size = max_size
        self.max_attempts = max_attempts
        self.backoff_base_seconds = backoff_base_seconds
        self._tasks: dict[str, Task] = {}
        self._waiting: deque[str] = deque()
        self._idempotency: dict[str, str] = {}
        self._lock = asyncio.Lock()
        self._accepting_tasks = True
        self._errors = 0
        self._latencies: list[float] = []

    @property
    def accepting_tasks(self) -> bool:
        return self._accepting_tasks

    async def submit(
        self,
        task_type: TaskType,
        payload: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> tuple[Task, bool]:
        async with self._lock:
            if not self._accepting_tasks:
                raise QueueClosedError("Queue is not accepting new tasks")

            if idempotency_key and idempotency_key in self._idempotency:
                task_id = self._idempotency[idempotency_key]
                return self._tasks[task_id], True

            if len(self._waiting) >= self.max_size:
                raise QueueOverflowError("Queue is overloaded")

            task = Task(
                task_type=task_type,
                payload=payload or {},
                idempotency_key=idempotency_key,
                max_attempts=self.max_attempts,
            )
            self._tasks[task.id] = task
            self._waiting.append(task.id)
            if idempotency_key:
                self._idempotency[idempotency_key] = task.id
            return task, False

    async def get(self, task_id: str) -> Task:
        async with self._lock:
            if task_id not in self._tasks:
                raise TaskNotFoundError(task_id)
            return self._tasks[task_id]

    async def reserve(self) -> Task | None:
        async with self._lock:
            now = datetime.utcnow()
            for _ in range(len(self._waiting)):
                task_id = self._waiting.popleft()
                task = self._tasks[task_id]

                if task.status == TaskStatus.RETRY_WAIT and task.next_run_at and task.next_run_at > now:
                    self._waiting.append(task_id)
                    continue

                if task.status in (TaskStatus.QUEUED, TaskStatus.RETRY_WAIT):
                    task.status = TaskStatus.RUNNING
                    task.attempts += 1
                    task.started_at = now
                    task.next_run_at = None
                    return task
            return None

    async def complete(self, task_id: str, result: dict[str, Any] | None = None) -> Task:
        async with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                raise TaskNotFoundError(task_id)
            task.status = TaskStatus.DONE
            task.result = result or {}
            task.finished_at = datetime.utcnow()
            if task.started_at:
                self._latencies.append((task.finished_at - task.started_at).total_seconds())
            return task

    async def fail(self, task_id: str, error: str, retryable: bool = True) -> Task:
        async with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                raise TaskNotFoundError(task_id)

            self._errors += 1
            task.error = error

            if retryable and task.attempts < task.max_attempts:
                delay = self.backoff_base_seconds * (2 ** (task.attempts - 1))
                task.status = TaskStatus.RETRY_WAIT
                task.next_run_at = datetime.utcnow() + timedelta(seconds=delay)
                self._waiting.append(task.id)
            else:
                task.status = TaskStatus.FAILED
                task.finished_at = datetime.utcnow()
            return task

    async def stop_accepting(self) -> None:
        async with self._lock:
            self._accepting_tasks = False

    async def metrics(self) -> Metrics:
        async with self._lock:
            completed = sum(1 for task in self._tasks.values() if task.status == TaskStatus.DONE)
            failed = sum(1 for task in self._tasks.values() if task.status == TaskStatus.FAILED)
            running = sum(1 for task in self._tasks.values() if task.status == TaskStatus.RUNNING)
            avg_latency = sum(self._latencies) / len(self._latencies) if self._latencies else 0.0
            return Metrics(
                queue_length=len(self._waiting),
                total_tasks=len(self._tasks),
                completed_tasks=completed,
                failed_tasks=failed,
                running_tasks=running,
                errors=self._errors,
                average_latency_seconds=round(avg_latency, 4),
                accepting_tasks=self._accepting_tasks,
            )
