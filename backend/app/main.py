from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from app.api.deps import require_login_for_all
from app.config import DEFAULT_SECRET_KEY, get_settings, validate_settings
from app.database import engine, Base
from app.api.routes import health, tracks, scan, stream, auth, duplicates, albums, suggestions, trash, organize, audit, catalog, now_playing, playlists, users, favorites, licenses
from app.services import audit as audit_service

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
    yield
    # Finalização / Shutdown
    stop_retention.set()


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
app.include_router(tracks.router, prefix="/api", dependencies=_login)
app.include_router(scan.router, prefix="/api", dependencies=_login)
app.include_router(stream.router, prefix="/api", dependencies=_login)
app.include_router(duplicates.router, prefix="/api", dependencies=_login)
app.include_router(albums.router, prefix="/api", dependencies=_login)
app.include_router(suggestions.router, prefix="/api", dependencies=_login)
app.include_router(trash.router, prefix="/api", dependencies=_login)
app.include_router(organize.router, prefix="/api", dependencies=_login)
app.include_router(audit.router, prefix="/api", dependencies=_login)
app.include_router(catalog.router, prefix="/api", dependencies=_login)
app.include_router(now_playing.router, prefix="/api", dependencies=_login)
app.include_router(playlists.router, prefix="/api", dependencies=_login)
app.include_router(users.router, prefix="/api", dependencies=_login)
app.include_router(favorites.router, prefix="/api", dependencies=_login)
app.include_router(licenses.router, prefix="/api", dependencies=_login)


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
