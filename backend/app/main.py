from fastapi import FastAPI
from app.database import engine, Base
from app.api.routes import health, tracks

import app.models  # noqa: F401  garante que os modelos estejam registrados

app = FastAPI(
    title="Toca SonicAura",
    version="0.1.0"
)

app.include_router(health.router, prefix="/api")
app.include_router(tracks.router, prefix="/api")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


def main():
    import uvicorn
    from app.config import get_settings

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=settings.DEBUG,
    )


if __name__ == "__main__":
    main()
