"""Consultas de tempo observado; não criam registros ou migrações."""

from fastapi import FastAPI

from ..storage.database import Database
from ..storage.media import MediaStore
from .timing import EpisodeTiming, TimingAverage, episode_timing, recent_average


def register_timing_routes(app: FastAPI, db: Database, store: MediaStore) -> None:
    @app.get(
        "/api/projects/{project_id}/episode/timing",
        tags=["esteira"],
        response_model=EpisodeTiming,
        operation_id="get_episode_timing",
    )
    def get_episode_timing(project_id: str) -> EpisodeTiming:
        return episode_timing(db, store, project_id)

    @app.get(
        "/api/episodes/timing/average",
        tags=["publicação"],
        response_model=TimingAverage,
        operation_id="get_episode_timing_average",
    )
    def get_episode_timing_average() -> TimingAverage:
        return recent_average(db, store)
