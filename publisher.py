# publisher.py (updated)
import asyncio
from datetime import datetime
from storage import upsert_claim, add_evidence
from emergence_detector import canonicalize, add_claim_observation, detect_emerging

# Fallback/local implementation to avoid dependency on an external audience_summarizer module.
# Keeps behavior simple and safe: returns short tailored summaries for three audience types.
def summarize_for_audience(claim, verification, audience="public"):
    """
    Generate a concise summary tailored to the requested audience.
    - social: short, attention-grabbing
    - public: neutral brief summary with provenance if available
    - expert: includes basic evidence counts for further inspection
    """
    score = verification.get("score", 0.0)
    severity = verification.get("severity", "Uncertain")
    provenance = format_provenance(verification)
    base = f"{claim} (score: {score:.2f}, severity: {severity})"

    if audience == "social":
        # Keep it very short for social media
        short = base
        return short if len(short) <= 200 else short[:197] + "..."
    if audience == "public":
        # Neutral summary with provenance if available
        src = f" Sources: {', '.join(provenance)}" if provenance else ""
        return base + src
    if audience == "expert":
        # Include evidence/factcheck count for experts
        factchecks = verification.get("factchecks", []) or []
        cross_hits = verification.get("cross_hits", []) or []
        return base + f" | factchecks: {len(factchecks)}, cross_hits: {len(cross_hits)}"
    # default fallback
    return base

from voice_of_doctor import text_to_speech_with_elevenlabs  # reuse. :contentReference[oaicite:4]{index=4}

UI_QUEUE = asyncio.Queue()
HUMAN_QUEUE = asyncio.Queue()  # for escalations

ESCALATION_SCORE = -0.5  # tune: if score <= this (likely false debunk) escalate
EMERGENCE_COUNT = 5      # occurrences in window -> consider emerging (tunable)

def format_provenance(verification):
    # extract top evidence urls
    urls=[]
    for f in verification.get("factchecks", [])[:3]:
        cr = (f.get("claimReview") or [])
        if cr and cr[0].get("url"):
            urls.append(cr[0]["url"])
        elif f.get("url"):
            urls.append(f["url"])
    for h in verification.get("cross_hits", [])[:3]:
        if h.get("link") or h.get("url"):
            urls.append(h.get("link") or h.get("url"))
    return urls

async def publish_with_audiences(verification, origin=None):
    claim = verification.get("claim")
    canonical = canonicalize(claim)
    score = verification.get("score", 0.0)
    severity = verification.get("severity", "Uncertain")
    provenance = format_provenance(verification)
    # persist
    cid = upsert_claim(canonical, claim, score, severity, ",".join(provenance))
    for p in provenance:
        add_evidence(cid, "auto", p, "")

    # update emergence detector
    add_claim_observation(canonical)
    emerging = detect_emerging()

    # audience summaries
    social = summarize_for_audience(claim, verification, audience="social")
    public = summarize_for_audience(claim, verification, audience="public")
    expert = summarize_for_audience(claim, verification, audience="expert")

    payload = {
        "timestamp": datetime.utcnow().isoformat(),
        "claim": claim,
        "canonical": canonical,
        "score": score,
        "severity": severity,
        "provenance": provenance,
        "summaries": {"social": social, "public": public, "expert": expert},
        "origin": origin,
        "emerging": any(e["canonical"]==canonical and e["count"]>=EMERGENCE_COUNT for e in emerging)
    }

    # optional TTS for public summary
    try:
        tts_path = text_to_speech_with_elevenlabs(public, filename=f"pub_{int(datetime.utcnow().timestamp())}.mp3")
        payload["tts"] = tts_path
    except Exception as e:
        payload["tts_error"] = str(e)

    # if high-risk: push to human queue for review before wide publish
    if score <= ESCALATION_SCORE or payload["emerging"]:
        await HUMAN_QUEUE.put(payload)
    else:
        await UI_QUEUE.put(payload)

    return payload
