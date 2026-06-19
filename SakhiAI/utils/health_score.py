"""
health_score.py
=================
Pure-Python scoring logic for SakhiAI's Business Health Score dashboard.

Deliberately has zero dependency on Gemini or SQLite directly — it takes
a plain metrics dict (see db_manager.get_health_metrics) and returns a
score breakdown. That makes it trivial to unit-test and easy to re-tune
the weights during a hackathon demo without touching the database layer.

Scoring model (100 points total):
  * Profile Setup            — 20 pts  (business type set, budget set)
  * Business Idea Research   — 20 pts  (used the Research Agent)
  * Financial Planning       — 25 pts  (used the Finance Agent) — weighted
                                          highest since under-pricing/under-
                                          budgeting is the #1 cause of
                                          micro-business failure
  * Marketing Content        — 20 pts  (used the Content Agent)
  * AI Co-founder Engagement — 15 pts  (chatted with the Voice Assistant)
"""

MAX_SCORE = 100

# How many "uses" of each agent are needed to earn full marks in that
# category. Diminishing returns past this point are intentional — the
# score rewards getting started in every category over over-using one.
_RESEARCH_USES_FOR_FULL_MARKS = 2
_FINANCE_USES_FOR_FULL_MARKS = 2
_CONTENT_USES_FOR_FULL_MARKS = 3
_CONVERSATION_TURNS_FOR_FULL_MARKS = 5

_CATEGORY_MAX = {
    "Profile Setup": 20,
    "Business Idea Research": 20,
    "Financial Planning": 25,
    "Marketing Content": 20,
    "AI Co-founder Engagement": 15,
}


def compute_health_score(metrics: dict) -> dict:
    """
    Parameters
    ----------
    metrics : dict with keys has_business_type, has_budget, research_count,
              finance_count, content_count, conversation_count
              (exactly what db_manager.get_health_metrics returns).

    Returns
    -------
    dict with: total (0-100), label, color (hex), and a breakdown dict of
    {category_name: {"score": int, "max": int}}.
    """
    breakdown = {}

    # --- Profile Setup: 10 pts for business type, 10 pts for a real budget ---
    profile_score = 0
    if metrics.get("has_business_type"):
        profile_score += 10
    if metrics.get("has_budget"):
        profile_score += 10
    breakdown["Profile Setup"] = {"score": profile_score, "max": _CATEGORY_MAX["Profile Setup"]}

    # --- Business Idea Research ---
    research_score = _scaled_score(
        metrics.get("research_count", 0), _RESEARCH_USES_FOR_FULL_MARKS, _CATEGORY_MAX["Business Idea Research"]
    )
    breakdown["Business Idea Research"] = {"score": research_score, "max": _CATEGORY_MAX["Business Idea Research"]}

    # --- Financial Planning ---
    finance_score = _scaled_score(
        metrics.get("finance_count", 0), _FINANCE_USES_FOR_FULL_MARKS, _CATEGORY_MAX["Financial Planning"]
    )
    breakdown["Financial Planning"] = {"score": finance_score, "max": _CATEGORY_MAX["Financial Planning"]}

    # --- Marketing Content ---
    content_score = _scaled_score(
        metrics.get("content_count", 0), _CONTENT_USES_FOR_FULL_MARKS, _CATEGORY_MAX["Marketing Content"]
    )
    breakdown["Marketing Content"] = {"score": content_score, "max": _CATEGORY_MAX["Marketing Content"]}

    # --- AI Co-founder Engagement ---
    engagement_score = _scaled_score(
        metrics.get("conversation_count", 0),
        _CONVERSATION_TURNS_FOR_FULL_MARKS,
        _CATEGORY_MAX["AI Co-founder Engagement"],
    )
    breakdown["AI Co-founder Engagement"] = {
        "score": engagement_score,
        "max": _CATEGORY_MAX["AI Co-founder Engagement"],
    }

    total = min(sum(category["score"] for category in breakdown.values()), MAX_SCORE)
    label, color = _label_and_color(total)

    return {"total": total, "label": label, "color": color, "breakdown": breakdown}


def weakest_category(score_result: dict) -> str:
    """
    Return the category name with the largest *gap* to its own max score —
    used to drive the "what should she do next" tip on the dashboard.
    """
    breakdown = score_result["breakdown"]
    return max(breakdown, key=lambda name: breakdown[name]["max"] - breakdown[name]["score"])


def _scaled_score(count: int, uses_for_full_marks: int, max_points: int) -> int:
    """Linearly scale `count` uses up to `max_points`, capped at the max."""
    if uses_for_full_marks <= 0:
        return 0
    points_per_use = max_points / uses_for_full_marks
    return min(round(count * points_per_use), max_points)


def _label_and_color(total: int) -> tuple:
    """Map a 0-100 score to a friendly label and a hex color for the gauge."""
    if total >= 80:
        return "Thriving", "#1B998B"       # jade green
    if total >= 55:
        return "Growing", "#F2A93B"        # marigold gold
    if total >= 30:
        return "Getting Started", "#E85D75"  # warm rose
    return "Just Beginning", "#5B2A6F"      # deep plum
