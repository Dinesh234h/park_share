"""Standalone maintenance process: python -m scripts.worker [--once]."""
import argparse
from dataclasses import asdict
import logging
import signal

from app.core.settings import Settings
from app.database import make_database
from app.services.configuration import initialize_database
from app.services.delivery import dispatch
from app.services.maintenance import MaintenanceWorker, run_once

# Preserve previous imports of scripts.worker.run_once.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Process one cycle and exit.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings.load()
    engine, factory = make_database(settings.database_url)
    factory.configure(info={"email_enabled": settings.smtp_enabled})
    try:
        initialize_database(engine, factory)
        if args.once:
            print(asdict(run_once(factory, batch_size=settings.worker_batch_size)))
            dispatch(factory, settings)
            return
        worker = MaintenanceWorker(factory, settings.worker_interval_seconds, settings.worker_batch_size, settings=settings)

        def request_stop(signum, frame):
            worker.stop_event.set()

        signal.signal(signal.SIGINT, request_stop)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, request_stop)
        worker.run_forever()
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
