# storage.py
import sqlite3
import threading
from datetime import datetime

DB_PATH = "claims.db"
_LOCK = threading.Lock()

def init_db():
    with _LOCK:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            claim TEXT,
            canonical TEXT,
            first_seen TEXT,
            last_seen TEXT,
            count INTEGER,
            severity TEXT,
            score REAL,
            provenance TEXT
        )""")
        c.execute("""
        CREATE TABLE IF NOT EXISTS evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            claim_id INTEGER,
            source TEXT,
            url TEXT,
            snippet TEXT,
            timestamp TEXT
        )""")
        conn.commit()
        conn.close()

def upsert_claim(canonical_text, claim_text, score, severity, provenance):
    now = datetime.utcnow().isoformat()
    with _LOCK:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT id, count FROM claims WHERE canonical = ?", (canonical_text,))
        row = c.fetchone()
        if row:
            cid, cnt = row
            c.execute("UPDATE claims SET last_seen = ?, count = ?, score = ?, severity = ?, provenance = ? WHERE id = ?",
                      (now, cnt + 1, score, severity, provenance, cid))
        else:
            c.execute("INSERT INTO claims (claim, canonical, first_seen, last_seen, count, severity, score, provenance) VALUES (?,?,?,?,?,?,?,?)",
                      (claim_text, canonical_text, now, now, 1, severity, score, provenance))
            cid = c.lastrowid
        conn.commit()
        conn.close()
    return cid

def add_evidence(claim_id, source, url, snippet):
    now = datetime.utcnow().isoformat()
    with _LOCK:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("INSERT INTO evidence (claim_id, source, url, snippet, timestamp) VALUES (?,?,?,?,?)",
                  (claim_id, source, url, snippet, now))
        conn.commit()
        conn.close()

def get_claim_stats(canonical_text):
    with _LOCK:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT count, first_seen, last_seen FROM claims WHERE canonical = ?", (canonical_text,))
        row = c.fetchone()
        conn.close()
    return row or (0, None, None)