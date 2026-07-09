import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routes import characters, health, submissions

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s"
)

APP_NAME = os.getenv("APP_NAME", "Greenlight")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=APP_NAME,
    description="AI-assisted creative intake and review platform for evaluating submissions before they move further in the production pipeline.",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(submissions.router)
app.include_router(characters.router)