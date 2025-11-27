# verifier.py
# Generic verifier that checks Google Fact Check Tools API and performs cross-source search via NewsData results.
# GOOGLE_API_KEY optional; lack of key degrades fact-check lookup.

import os
import httpx
from typing import List, Dict, Any
import asyncio

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
FACTCHECK_URL = "https://factchecktools.googleapis.com/v1alpha1/claims:search"

# lightweight web-check: re-run NewsData query for claim text (if key available)
async def _search_newsdata(query: str, max_results: int = 5) -> List[Dict]:
    key = os.getenv("NEWSDATA_API_KEY", "")
    if not key:
        return []
    params = {"apikey": key, "q": query, "language": "en", "page": 1}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get("https://newsdata.io/api/1/news", params=params)
        if r.status_code != 200:
            return []
        js = r.json()
        return js.get("results", [])[:max_results]

async def google_factcheck_search(query: str, max_results: int = 5) -> List[Dict]:
    if not GOOGLE_API_KEY:
        return []
    params = {"query": query, "key": GOOGLE_API_KEY, "pageSize": max_results}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(FACTCHECK_URL, params=params)
        if r.status_code != 200:
            return []
        return r.json().get("claims", [])

def _heuristic_score(factchecks: List[Dict], cross_hits: List[Dict]) -> float:
    score = 0.0
    if factchecks:
        # presence of reputable fact-checks lowers plausibility; look for "false"/"debunk"
        for f in factchecks:
            reviews = f.get("claimReview", [])
            text = " ".join([str(r.get("text","")) + " " + str(r.get("title","")) for r in reviews]).lower()
            if any(w in text for w in ["false", "debunked", "not true", "misleading"]):
                score -= 0.9
            else:
                score -= 0.4
    if cross_hits:
        # many independent sources reporting similar claim -> increases plausibility (but may indicate viral falsehood)
        score += 0.3 * min(1.0, len(cross_hits) / 3.0)
    return max(-1.0, min(1.0, score))

async def verify_claim(claim: str) -> Dict[str, Any]:
    factchecks = await google_factcheck_search(claim, max_results=5)
    cross_hits = await _search_newsdata(claim, max_results=5)
    score = _heuristic_score(factchecks, cross_hits)
    severity = "Likely False" if score < -0.3 else ("Likely True" if score > 0.3 else "Uncertain / Needs Review")
    return {"claim": claim, "score": score, "severity": severity, "factchecks": factchecks, "cross_hits": cross_hits}
