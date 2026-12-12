from collections import deque
from contextlib import closing
import logging
from pathlib import Path
from threading import Lock


class ActivityLogger:
    _write_lock = Lock()

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def record(self, action: str, subject: str, outcome: str = "success"):
        # Log operation metadata only. / 只记录操作元数据。
        self.path.parent.mkdir(parents=True, exist_ok=True)
        level = logging.INFO if outcome == "success" else logging.WARNING
        logger = logging.Logger("supermarket.activity", level=logging.INFO)
        with self._write_lock, closing(logging.FileHandler(self.path, encoding="utf-8")) as handler:
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(handler)
            logger.log(level, "%s %s %s", action, subject, outcome)

    def recent(self, limit: int = 100) -> list[str]:
        try:
            with self.path.open(encoding="utf-8") as file:
                return [line.rstrip("\n") for line in deque(file, maxlen=limit)]
        except FileNotFoundError:
            return []
