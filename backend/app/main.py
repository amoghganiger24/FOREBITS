from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import settings
from app.database import Base, SessionLocal, engine, models
from app.database.seed import seed_database
from app.schemas.schemas import GenerateTimetableRequest
from app.solver.scheduler import generate_schedule


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        res = seed_database(db, force=False)
        if db.query(models.Schedule).filter(models.Schedule.is_active.is_(True)).count() == 0:
            generate_schedule(db, GenerateTimetableRequest())
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Deterministic CP-SAT Academic Timetable & Minimal-Disruption Room/Faculty Conflict Resolution Engine.",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

