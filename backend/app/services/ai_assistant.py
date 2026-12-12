import httpx
from app.config import settings
from app.schemas.schemas import RescheduleOption


def explain_reschedule_option(resource_label: str, option: RescheduleOption) -> str:
    """
    Generate a concise administrative explanation for a CP-SAT rescheduling option.
    Uses Gemini API ONLY for natural-language explanation when GEMINI_API_KEY is configured,
    never for scheduling decisions. Falls back cleanly to deterministic summary.
    """
    deterministic = (
        f"CP-SAT selected '{option.strategy_label}' (Disruption Score {option.disruption_score}) because it resolves "
        f"the outage of {resource_label} by adjusting {option.classes_moved} slot(s) across {option.batches_affected} batch(es) "
        f"with {option.ripple_count} cascading ripple move(s) while preserving 100% hard-constraint compliance."
    )
    if not settings.GEMINI_API_KEY:
        return deterministic

    prompt = (
        f"You are an academic scheduling assistant for NEXUS. In 2 crisp sentences, explain why this "
        f"deterministic CP-SAT swap recommendation is optimal for handling an outage of {resource_label}:\n"
        f"Strategy: {option.strategy_label}\n"
        f"Disruption score: {option.disruption_score}\n"
        f"Classes moved: {option.classes_moved}, Ripple adjustments: {option.ripple_count}, "
        f"Batches affected: {option.batches_affected}."
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    try:
        resp = httpx.post(
            url,
            params={"key": settings.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=5.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            if text:
                return text
    except Exception:
        pass
    return deterministic

