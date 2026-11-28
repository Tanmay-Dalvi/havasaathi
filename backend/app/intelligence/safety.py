import re

from app.schemas.features import DailyRoutineOut

UNSAFE_SUGGESTION_PATTERNS = [
    re.compile(r"\bozone\s+generator\b", re.IGNORECASE),
    re.compile(r"\bseal\s+(the\s+)?(gas\s+stove|geyser|heater|combustion)\b", re.IGNORECASE),
    re.compile(r"\bguarantee(d|s)?\s+(protection|safe|zero\s+risk)\b", re.IGNORECASE),
    re.compile(r"\bprescribe|dosage|diagnos(e|is)\b", re.IGNORECASE),
]

MEDICAL_DISCLAIMER = (
    "HawaSaathi provides environmental planning guidance, not medical diagnosis or treatment. "
    "Seek qualified medical care promptly for chest pain, severe breathlessness, or persistent wheezing."
)


def is_severe_smog(pm2_5: float | None, aqi: int | None) -> bool:
    return (pm2_5 is not None and pm2_5 >= 120.0) or (aqi is not None and aqi >= 200)


def apply_routine_safety_overrides(
    routine: DailyRoutineOut,
    pm2_5: float | None,
    aqi: int | None,
    vulnerability_note: str | None = None,
) -> DailyRoutineOut:
    """Enforce deterministic health safety overrides over AI-generated routines."""
    severe = is_severe_smog(pm2_5, aqi)
    override_triggered = False

    cleaned_activities = []
    for act in routine.activities:
        rec = act.recommendation
        if any(p.search(rec) for p in UNSAFE_SUGGESTION_PATTERNS):
            override_triggered = True
            rec = (
                "Focus on verified exposure reduction: keep indoor combustion minimal, run kitchen exhaust, "
                "and rely strictly on mechanical HEPA or MERV-13 filtration."
            )

        if severe and any(
            word in rec.lower()
            for word in ("outdoor run", "jog", "cycling", "vigorous outdoor", "open all windows")
        ):
            override_triggered = True
            rec = f"High-smog safety override: replace outdoor exertion or prolonged window opening with {act.indoor_alternative}"
            act.safety_priority = "high_alert"

        if vulnerability_note and severe and act.safety_priority == "normal":
            act.safety_priority = "caution"

        act.recommendation = rec
        cleaned_activities.append(act)

    routine.activities = cleaned_activities
    routine.safety_override_applied = routine.safety_override_applied or override_triggered or severe
    return routine


def sanitize_assistant_reply(
    reply: str,
    action_items: list[str],
    pm2_5: float | None,
    aqi: int | None,
) -> tuple[str, list[str], bool]:
    """Check AI output against safety guardrails and severe-smog constraints."""
    override = False
    safe_reply = reply.strip()

    for pat in UNSAFE_SUGGESTION_PATTERNS:
        if pat.search(safe_reply):
            override = True
            safe_reply = (
                "Note: HawaSaathi avoids medical prescriptions, guaranteed safety claims, ozone generators, "
                "and sealing combustion vents.\n\n" + pat.sub("[redacted unsafe phrase]", safe_reply)
            )

    if is_severe_smog(pm2_5, aqi) and any(
        w in safe_reply.lower() for w in ("great day for a jog", "go for an outdoor run", "perfect for cycling")
    ):
        override = True
        safe_reply = (
            "Safety Override: Current pollution levels are in a high-risk range. Outdoor jogging or cycling "
            "is not advised right now; choose indoor activity and enclosed transit instead."
        )

    safe_actions = [a for a in action_items if not any(p.search(a) for p in UNSAFE_SUGGESTION_PATTERNS)]
    if len(safe_actions) != len(action_items):
        override = True

    return safe_reply, safe_actions, override
