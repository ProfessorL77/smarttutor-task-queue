from __future__ import annotations

from fastapi import FastAPI, HTTPException, status

from .exceptions import QueueClosedError, QueueOverflowError, TaskNotFoundError
from .models import TaskCreate, TaskResponse
from .queue import TaskQueue

app = FastAPI(title="SmartTutor Task Queue")
queue = TaskQueue(max_size=10)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(data: TaskCreate) -> TaskResponse:
    try:
        task, duplicate = await queue.submit(data.task_type, data.payload, data.idempotency_key)
        return TaskResponse(task=task, duplicate=duplicate)
    except QueueClosedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except QueueOverflowError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc


@app.get("/tasks/{task_id}")
async def get_task(task_id: str):
    try:
        return await queue.get(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@app.get("/metrics")
async def metrics():
    return await queue.metrics()


@app.post("/shutdown")
async def shutdown():
    await queue.stop_accepting()
    return {"status": "stopping"}
