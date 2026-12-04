from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from evalgate_api.routes import calibrations, evaluations


def create_app() -> FastAPI:
    app = FastAPI(title="EvalGate CI", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(evaluations.router, prefix="/v1")
    app.include_router(calibrations.router, prefix="/v1")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "evalgate-api"}

    return app


app = create_app()
