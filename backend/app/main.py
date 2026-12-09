from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import logging

from app.api.deps import require_login_for_all
from app.config import DEFAULT_SECRET_KEY, get_settings, validate_settings
from app.database import engine, Base
from app.api.routes import health, tracks, scan, stream, auth, duplicates, albums, suggestions, trash, organize, audit, catalog, now_playing, playlists, users, favorites, licenses, musicbrainz, lyrics, credits, queue, stats, podcasts
from app.services import audit as audit_service
from app.services import podcasts as podcasts_service

from app.services.errors import DomainError
from app.services.scan_manager import scan_state
import app.models  # noqa: F401  garante que os modelos estejam registrados


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Inicialização / Startup
    validate_settings(get_settings())
    if get_settings().SECRET_KEY == DEFAULT_SECRET_KEY:
        logging.getLogger(__name__).warning(
            "SECRET_KEY padrão em uso: defina uma própria no .env antes de expor o app fora do seu computador."
        )
    Base.metadata.create_all(bind=engine)
    scan_state.load_last()
    from app.database import SessionLocal
    from app.services.permissions import ensure_admin

    with SessionLocal() as db:
        promoted = ensure_admin(db)
    if promoted:
        logging.getLogger(__name__).warning(
            "Nenhum administrador ativo: o usuário mais antigo (%s) foi promovido a admin.", promoted
        )
    stop_retention = audit_service.start_retention_thread()
    stop_podcasts = podcasts_service.start_scheduler()
    yield
    # Finalização / Shutdown
    stop_retention.set()
    stop_podcasts.set()


# Tudo, exceto /api/health e o login/cadastro, passa por aqui (só exige algo com AUTH_REQUIRED; AUTH_REQUIRED_FOR_CHANGES é checado nas rotas que alteram)
_login = [Depends(require_login_for_all)]

app = FastAPI(
    title="Toca SonicAura",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS habilitado para comunicação com o frontend Next.js (e outros clientes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip() for o in get_settings().CORS_ORIGINS.split(",") if o.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "Content-Disposition"],
)

app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
@app.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# Saúde e autenticação são públicas; as demais exigem login quando AUTH_REQUIRED está ligado.
for _module in (tracks, scan, stream, duplicates, albums, suggestions, trash, organize, audit, catalog, now_playing, playlists, users, favorites, licenses, musicbrainz, lyrics, credits, queue, stats, podcasts):
    app.include_router(_module.router, prefix="/api", dependencies=_login)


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
