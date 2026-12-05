import asyncio
import logging
from anyio import to_thread
from app.config import settings
from app.database import SessionLocal
from app.processor import EventProcessor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("streamforge.worker")


async def worker_loop(worker_id: int, processor: EventProcessor):
    logger.info("worker %s started", worker_id)
    while True:
        try:
            processed = await to_thread.run_sync(processor.process_one)
            if not processed:
                await asyncio.sleep(settings.poll_interval_seconds)
        except Exception:
            logger.exception("worker %s encountered a transient processing error", worker_id)
            await asyncio.sleep(max(settings.poll_interval_seconds, 1.0))


async def main():
    # The API service initializes the schema before the worker starts (compose health dependency).
    processor = EventProcessor(SessionLocal)
    tasks = [asyncio.create_task(worker_loop(i + 1, processor)) for i in range(max(1, settings.worker_count))]
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("worker shutdown requested")
