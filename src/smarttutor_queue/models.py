from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class TaskType(str, Enum):
    GENERATE_TEST = "generate_test"
    CHECK_ANSWERS = "check_answers"
    BUILD_REPORT = "build_report"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    RETRY_WAIT = "retry_wait"


class TaskCreate(BaseModel):
    task_type: TaskType
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = None


class Task(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    task_type: TaskType
    payload: dict[str, Any] = Field(default_factory=dict)
    status: TaskStatus = TaskStatus.QUEUED
    idempotency_key: str | None = None
    attempts: int = 0
    max_attempts: int = 3
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    next_run_at: datetime | None = None


class TaskResponse(BaseModel):
    task: Task
    duplicate: bool = False


class Metrics(BaseModel):
    queue_length: int
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    running_tasks: int
    errors: int
    average_latency_seconds: float
    accepting_tasks: bool
