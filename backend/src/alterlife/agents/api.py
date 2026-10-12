from ..domain.errors import InvalidOperation
from ..request_agent import current_agent
from . import pool, router


def register_routes(app, settings, db):
    @app.get("/api/agents/routes", tags=["agentes"], operation_id="agent_routes")
    def routes() -> dict:
        return router.configuration(db)

    @app.put("/api/agents/routes/{task}", tags=["agentes"], operation_id="save_agent_route")
    def save(task: str, body: router.RouteSave) -> dict:
        if settings.reviewer_kind != "human" or current_agent():
            raise InvalidOperation("Só a pessoa escolhe os modelos.", code="agent_route_human_required")
        return router.save_route(db, task, body)

    @app.get("/api/agents/history", tags=["agentes"], operation_id="agent_history")
    def history() -> list[dict]:
        return router.recent(db)

    @app.get("/api/agents/pool", tags=["agentes"], operation_id="agent_pool")
    def accounts() -> dict:
        return pool.snapshot()
