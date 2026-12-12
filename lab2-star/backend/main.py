import hashlib
import os
from datetime import date
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB = dict(
    host=os.getenv("DB_HOST", "localhost"),
    port=os.getenv("DB_PORT", "5432"),
    dbname=os.getenv("DB_NAME", "cats"),
    user=os.getenv("DB_USER", "cats"),
    password=os.getenv("DB_PASSWORD", "cats"),
    connect_timeout=3,
)

CAT_TYPES = [
    ("lollipops", "http://localhost:8080/img/cat1.png"),
    ("meowl", "http://localhost:8080/img/cat2.png"),
    ("zip zap", "http://localhost:8080/img/cat3.png"),
    ("nerd", "http://localhost:8080/img/cat4.png"),
    ("hype", "http://localhost:8080/img/cat5.png")
]

class CatRequest(BaseModel):
    name: str
    birth_date: date

def init_db():
    with psycopg2.connect(**DB) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS cats (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    birth_date DATE NOT NULL,
                    cat_type TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)

@app.on_event("startup")
def on_startup():
    # ��� ���� (�� ������, ���� postgres ��� ��������)
    import time
    for _ in range(30):
        try:
            init_db()
            return
        except Exception:
            time.sleep(1)

@app.post("/api/cats")
def add_cat(req: CatRequest):
    h = int(hashlib.md5(f"{req.name}{req.birth_date}".encode()).hexdigest(), 16)
    cat_type, image_url = CAT_TYPES[h % len(CAT_TYPES)]
    with psycopg2.connect(**DB) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "INSERT INTO cats (name, birth_date, cat_type, image_url) "
                "VALUES (%s, %s, %s, %s) RETURNING *",
                (req.name, req.birth_date, cat_type, image_url),
            )
            return cur.fetchone()

@app.get("/api/cats")
def list_cats():
    with psycopg2.connect(**DB) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM cats ORDER BY id DESC")
            return cur.fetchall()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/health/db")
def health_db():
    conn = psycopg2.connect(**DB)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
    finally:
        conn.close()
    return {"status": "ok", "db": "up"}