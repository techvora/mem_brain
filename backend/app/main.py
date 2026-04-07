from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import init_db, AsyncSessionLocal
from app.seed import seed_database
from app.auth.router import router as auth_router
from app.memory.router import router as memory_router
from app.projects.router import router as projects_router
from app.chat.router import router as chat_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_database(db)
    yield


app = FastAPI(title="Executive AI Assistant", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(memory_router)
app.include_router(projects_router)
app.include_router(chat_router)

@app.get("/health")
async def health():
    return {"status": "ok", "phase": 6}
