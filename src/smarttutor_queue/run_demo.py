from __future__ import annotations

import asyncio
import logging
import signal

from .models import TaskType
from .queue import TaskQueue
from .worker import Worker, default_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


async def main() -> None:
    queue = TaskQueue(max_size=20, max_attempts=3)
    stop_event = asyncio.Event()

    def ask_shutdown() -> None:
        logging.info("shutdown_signal_received")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, ask_shutdown)

    workers = [Worker(f"worker-{i}", queue, default_handlers()) for i in range(3)]
    for worker in workers:
        await worker.start()

    await queue.submit(TaskType.GENERATE_TEST, {"questions": 10}, idempotency_key="demo-1")
    await queue.submit(TaskType.CHECK_ANSWERS, {"answers": ["A", "B", "C"]})
    await queue.submit(TaskType.BUILD_REPORT, {"delay": 0.2})

    await asyncio.sleep(0.5)
    print(await queue.metrics())

    await stop_event.wait()
    await queue.stop_accepting()
    for worker in workers:
        await worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
