import os
os.environ.setdefault("WORKER_MODE", "contents_publisher")
from worker import run_worker
if __name__ == "__main__":
    run_worker()
