import sqlite3
import random
import string
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from a2wsgi import ASGIMiddleware

app = FastAPI()

# --- 1. Database Setup ---
# check_same_thread=False is required because FastAPI handles requests 
# across multiple threads, and SQLite restricts sharing by default.
conn = sqlite3.connect("links.db", check_same_thread=False)
cursor = conn.cursor()

# Create the table if it doesn't exist yet
cursor.execute("""
    CREATE TABLE IF NOT EXISTS urls (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        original_url TEXT NOT NULL,
        short_code TEXT UNIQUE NOT NULL
    )
""")
conn.commit()

# --- 2. Request Model ---
# This tells FastAPI to expect a JSON body like: {"url": "https://example.com"}
class URLRequest(BaseModel):
    url: str

# --- 3. Helper Function ---
def generate_short_code(length=6):
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

# --- 4. Endpoints ---

@app.post("/shorten")
def shorten_url(request: URLRequest):
    code = generate_short_code()
    
    try:
        # Save the pair to the database
        cursor.execute(
            "INSERT INTO urls (original_url, short_code) VALUES (?, ?)", 
            (request.url, code)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=500, detail="Code collision, try again.")
        
    return {"short_url": f"http://127.0.0.1:8000/{code}"}

@app.get("/{short_code}")
def redirect_to_url(short_code: str):
    # Search the database for the short code
    cursor.execute("SELECT original_url FROM urls WHERE short_code = ?", (short_code,))
    result = cursor.fetchone()
    
    # If the code isn't in the database, throw a 404
    if result is None:
        raise HTTPException(status_code=404, detail="URL not found")
        
    # If found, issue the redirect to the original URL (result[0] is the first column)
    return RedirectResponse(url=result[0])

wsgi_app = ASGIMiddleware(app)