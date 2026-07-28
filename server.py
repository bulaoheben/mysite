#!/usr/bin/env python3
"""Personal site + WeRead dashboard — single FastAPI server."""

import os, sys, time
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "lib"))
os.environ.setdefault("WEREAD_DATA_DIR", str(ROOT / "data"))
Path(ROOT / "data").mkdir(exist_ok=True)

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from knowledge_base import _conn, init_db

PORT = int(os.environ.get("PORT", "8765"))
FRONTEND_DIST = ROOT / "web" / "frontend" / "dist"

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ──────────── API ────────────
@app.get("/api/stats")
def stats():
    with _conn() as c:
        return {
            "books_total": c.execute("SELECT COUNT(*) FROM books").fetchone()[0],
            "books_finished": c.execute("SELECT COUNT(*) FROM books WHERE finish_time IS NOT NULL").fetchone()[0],
            "highlights": c.execute("SELECT COUNT(*) FROM highlights").fetchone()[0],
            "reviews": c.execute("SELECT COUNT(*) FROM reviews").fetchone()[0],
        }

@app.get("/api/books")
def list_books():
    with _conn() as c:
        rows = c.execute("""
            SELECT book_id, title, author, category, cover, progress,
                   finish_time, last_read_time, highlight_count, review_count
            FROM books ORDER BY last_read_time DESC
        """).fetchall()
    return [dict(zip(["book_id","title","author","category","cover","progress",
        "finish_time","last_read_time","highlight_count","review_count"], r)) for r in rows]

@app.get("/api/books/{book_id}")
def book_detail(book_id: str):
    with _conn() as c:
        b = c.execute("SELECT * FROM books WHERE book_id=?", (book_id,)).fetchone()
        if not b: return JSONResponse({"error":"not found"}, 404)
        cols = [d[0] for d in c.execute("PRAGMA table_info(books)")]
        book = dict(zip(cols, b))
        h = c.execute("SELECT * FROM highlights WHERE book_id=? ORDER BY create_time", (book_id,)).fetchall()
        r = c.execute("SELECT * FROM reviews WHERE book_id=? ORDER BY create_time", (book_id,)).fetchall()
        hcols = [d[0] for d in c.execute("PRAGMA table_info(highlights)")]
        rcols = [d[0] for d in c.execute("PRAGMA table_info(reviews)")]
        return {**book, "highlights":[dict(zip(hcols, x)) for x in h],
                "reviews":[dict(zip(rcols, x)) for x in r]}

@app.get("/api/search")
def search(q: str = Query("")):
    if not q: return []
    with _conn() as c:
        rows = c.execute("""
            SELECT h.content, b.title, b.author, h.create_time
            FROM highlights h JOIN books b ON h.book_id=b.book_id
            WHERE h.content LIKE ? ORDER BY h.create_time DESC LIMIT 30
        """, (f"%{q}%",)).fetchall()
    return [{"content":r[0],"book_title":r[1],"book_author":r[2],"time":r[3]} for r in rows]

@app.get("/api/categories")
def categories():
    with _conn() as c:
        rows = c.execute("""
            SELECT COALESCE(category, 'Other'), COUNT(*) n
            FROM books GROUP BY category ORDER BY n DESC
        """).fetchall()
    return [{"name": r[0], "count": r[1]} for r in rows]

@app.get("/api/health")
def health():
    with _conn() as c:
        n = c.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    return {"status": "ok", "books": n}

# ──────────── Static Homepage ────────────
@app.get("/")
def homepage():
    return FileResponse(str(ROOT / "index.html"))

# ──────────── SPA + assets (unified fallback) ────────────
# Both SPA dist/ and homepage assets/ are served from the catch-all.
# SPA dist is checked first so its /assets/index-*.js|css take priority
# over homepage images that happen to share the /assets/ prefix.
@app.get("/{full_path:path}")
def spa(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse({"error":"not found"}, 404)
    # 1) SPA built assets (JS/CSS with hashed names)
    fp = FRONTEND_DIST / full_path
    if fp.is_file():
        return FileResponse(str(fp))
    # 2) Homepage static assets (images, etc.)
    hp = ROOT / full_path
    if hp.is_file():
        return FileResponse(str(hp))
    # 3) SPA client-side routing (e.g. /books, /books/:id)
    return FileResponse(str(FRONTEND_DIST / "index.html"))

# ──────────── Entry ────────────
if __name__ == "__main__":
    init_db()
    print(f"http://0.0.0.0:{PORT}")
    uvicorn.run(app, host="0.0.0.0", port=PORT, reload=False)
