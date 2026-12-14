import os
from datetime import datetime

LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "query_log.txt")

os.makedirs(LOG_DIR,exist_ok = True)

def log_query(question: str, retrieval_time: float, generation_time: float, sources: list):
    """Append one query's timing info to the log file."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total_time = retrieval_time + generation_time

    line = (
        f"[{timestamp}] "
        f"retrieval={retrieval_time:.2f}s "
        f"generation={generation_time:.2f}s "
        f"total={total_time:.2f}s "
        f"sources={sources} "
        f"question=\"{question}\"\n"
    )

    with open(LOG_FILE, "a") as f:
        f.write(line)

