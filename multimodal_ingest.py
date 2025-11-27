# multimodal_ingest.py
# Generic ingestion of public text sources (NewsData/GNews/Mediastack if keys present) + RSS.
# Returns normalized items (text/image_url/source/url/published).

import os
import httpx
from datetime import datetime
from typing import List, Dict

NEWSDATA_KEY = os.getenv("NEWSDATA_API_KEY", "")
GNEWS_KEY = os.getenv("GNEWS_API_KEY", "")
MEDIASTACK_KEY = os.getenv("MEDIASTACK_API_KEY", "")

RSS_FEEDS = [
    {"name": "BBC", "url": "http://feeds.bbci.co.uk/news/rss.xml"},
    {"name": "Reuters", "url": "http://feeds.reuters.com/reuters/topNews"}
]

async def _get_json(url: str, params: dict = None, timeout: int = 20):
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json()

async def _get_text(url: str, timeout: int = 20):
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.get(url)
        r.raise_for_status()
        return r.text

async def ingest_text_sources(query: str = "breaking OR rumor OR viral OR claim", limit: int = 10) -> List[Dict]:
    items = []
    # NewsData.io
    if NEWSDATA_KEY:
        try:
            js = await _get_json("https://newsdata.io/api/1/news", {"apikey": NEWSDATA_KEY, "q": query, "language": "en", "page": 1})
            for a in js.get("results", [])[:limit]:
                items.append({
                    "type": "text",
                    "source": a.get("source_id") or "newsdata",
                    "title": a.get("title"),
                    "text": (a.get("content") or a.get("description") or "")[:4000],
                    "image_url": a.get("image_url"),
                    "url": a.get("link"),
                    "published": a.get("pubDate") or datetime.utcnow().isoformat()
                })
        except Exception as e:
            print("NewsData ingest error:", e)

    # GNews
    if GNEWS_KEY:
        try:
            js = await _get_json("https://gnews.io/api/v4/search", {"q": query, "token": GNEWS_KEY, "max": limit})
            for a in js.get("articles", [])[:limit]:
                items.append({
                    "type": "text",
                    "source": a.get("source", {}).get("name", "gnews"),
                    "title": a.get("title"),
                    "text": (a.get("content") or a.get("description") or "")[:4000],
                    "image_url": a.get("image"),
                    "url": a.get("url"),
                    "published": a.get("publishedAt") or datetime.utcnow().isoformat()
                })
        except Exception as e:
            print("GNews ingest error:", e)

    # Mediastack
    if MEDIASTACK_KEY:
        try:
            js = await _get_json("http://api.mediastack.com/v1/news", {"access_key": MEDIASTACK_KEY, "keywords": query, "limit": limit})
            for a in js.get("data", [])[:limit]:
                items.append({
                    "type": "text",
                    "source": a.get("source", "mediastack"),
                    "title": a.get("title"),
                    "text": (a.get("description") or "")[:4000],
                    "image_url": a.get("image"),
                    "url": a.get("url"),
                    "published": a.get("published_at") or datetime.utcnow().isoformat()
                })
        except Exception as e:
            print("Mediastack ingest error:", e)

    # RSS fallback
    for feed in RSS_FEEDS:
        try:
            txt = await _get_text(feed["url"])
            items.append({
                "type": "text",
                "source": feed["name"],
                "title": f"{feed['name']} feed",
                "text": txt[:4000],
                "image_url": None,
                "url": feed["url"],
                "published": datetime.utcnow().isoformat()
            })
        except Exception as e:
            print(f"RSS fetch error for {feed['name']}: {e}")

    return items
