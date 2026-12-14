"""Worker entrypoint (placeholder).

The SQS consumer loop and job handlers arrive with the upload pipeline (Phase 1).
For now the process starts, logs and idles so the Compose stack and image are complete.
"""

import logging
import signal
import threading

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("docvault.worker")


def main() -> None:
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    log.info("worker started (no job handlers yet)")
    stop.wait()
    log.info("worker stopped")


if __name__ == "__main__":
    main()
