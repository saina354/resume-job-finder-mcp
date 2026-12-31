import json
import threading
import time

from ..config import Settings
from ..models.schemas import Job


class JobStorage:
    def __init__(self, settings: Settings):
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_file = settings.data_dir / "jobs.json"
        self.cache_dir = settings.data_dir / "cache"
        self.cache_dir.mkdir(exist_ok=True)
        self._lock = threading.Lock()

    def _read(self) -> dict:
        try:
            return json.loads(self.jobs_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"jobs": {}, "summary": None}

    def save_search(self, jobs: list[Job], summary: dict) -> None:
        with self._lock:
            data = self._read()
            for job in jobs:
                data["jobs"][job.id] = job.model_dump()
            data["jobs"] = dict(list(data["jobs"].items())[-1000:])
            summary["job_ids"] = [j.id for j in jobs]
            data["summary"] = summary
            self.jobs_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def update(self, job: Job) -> None:
        with self._lock:
            data = self._read()
            data["jobs"][job.id] = job.model_dump()
            self.jobs_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def get(self, job_id: str) -> Job | None:
        raw = self._read()["jobs"].get(job_id)
        return Job(**raw) if raw else None

    def summary(self) -> dict | None:
        return self._read()["summary"]

    def cache_get(self, key: str, ttl: int):
        path = self.cache_dir / f"{key}.json"
        if path.exists() and time.time() - path.stat().st_mtime < ttl:
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                return None
        return None

    def cache_set(self, key: str, value) -> None:
        (self.cache_dir / f"{key}.json").write_text(json.dumps(value), encoding="utf-8")
