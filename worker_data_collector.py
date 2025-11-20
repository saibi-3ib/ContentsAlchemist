import os
os.environ.setdefault("WORKER_MODE", "data_collector")
from worker import run_worker
if __name__ == "__main__":
    run_worker()
