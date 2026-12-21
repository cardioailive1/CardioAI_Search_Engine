"""24/7 loop. Runs as its own Render worker so agents keep working when nobody has the app open."""
import time, logging
from .db import SessionLocal, Base, engine
from .seed import seed
from .agents.runner import run_all
from . import config

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("worker")

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    while True:
        with SessionLocal() as db:
            log.info("tick %s", run_all(db))
        time.sleep(config.WORKER_INTERVAL_SECONDS)
