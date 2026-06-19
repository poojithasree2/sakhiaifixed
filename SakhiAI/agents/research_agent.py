"""
research_agent.py
====================
The "Research" pillar of SakhiAI's AI co-founder: helps a woman
entrepreneur figure out WHAT to build, by suggesting business ideas that
fit her budget and surfacing products that are currently in demand.
"""

from utils.gemini_client import generate_json

# --- JSON Schemas (define the exact shape we want Gemini to return) -------

IDEAS_SCHEMA = {
    "type": "object",
    "properties": {
        "ideas": {
            "type": "array",
            "minItems": 3,
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {
                    "business_name": {
                        "type": "string",
                        "description": "A short, catchy name for the micro-business.",
                    },
                    "category": {
                        "type": "string",
                        "description": "e.g. Food, Handicrafts, Services, Retail, Digital, Beauty.",
                    },
                    "description": {
                        "type": "string",
                        "description": "2-3 sentence overview of what the business does and who it serves.",
                    },
                    "estimated_startup_cost": {
                        "type": "number",
                        "description": "Rough total startup cost in INR.",
                    },
                    "why_it_fits": {
                        "type": "string",
                        "description": "Why this idea fits her stated budget, interests, and location.",
                    },
                    "skills_needed": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "2-4 practical skills she'd use or need to learn.",
                    },
                },
                "required": [
                    "business_name",
                    "category",
                    "description",
                    "estimated_startup_cost",
                    "why_it_fits",
                    "skills_needed",
                ],
            },
        }
    },
    "required": ["ideas"],
}

TRENDING_SCHEMA = {
    "type": "object",
    "properties": {
        "trending_products": {
            "type": "array",
            "minItems": 3,
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "product_name": {"type": "string"},
                    "demand_reason": {
                        "type": "string",
                        "description": "Why this product is in demand right now in India.",
                    },
                    "target_audience": {"type": "string"},
                    "estimated_price_range": {
                        "type": "string",
                        "description": "e.g. '₹200 - ₹500'",
                    },
                },
                "required": ["product_name", "demand_reason", "target_audience", "estimated_price_range"],
            },
        }
    },
    "required": ["trending_products"],
}

SYSTEM_INSTRUCTION = (
    "You are the Research Agent inside SakhiAI, an AI co-founder for women "
    "entrepreneurs across Bharat (India), many of whom are starting their "
    "first micro-business from home with a limited budget. Be practical, "
    "encouraging, and grounded in the Indian market context — local "
    "ingredients, festivals and seasons, regional demand, and WhatsApp- or "
    "Instagram-first selling. Avoid ideas that need large capital, hard-to-"
    "obtain licenses, or imported equipment, unless the stated budget "
    "clearly allows for it."
)


def suggest_business_ideas(budget: float, interests: str = "", location: str = "") -> list:
    """
    Ask Gemini for 3-5 micro-business ideas that fit the entrepreneur's
    budget, interests, and location.

    Returns a list of idea dicts (see IDEAS_SCHEMA for the exact shape).
    """
    prompt = (
        f"Suggest 3 to 5 realistic micro-business ideas for a woman "
        f"entrepreneur in {location or 'India'} with a total startup "
        f"budget of approximately ₹{budget:,.0f}. "
        f"Her interests/skills: {interests or 'not specified — suggest a varied mix'}. "
        f"For each idea, give an honest estimated startup cost that "
        f"respects the stated budget rather than assuming unlimited funds."
    )
    data = generate_json(prompt, IDEAS_SCHEMA, system_instruction=SYSTEM_INSTRUCTION)
    return data.get("ideas", [])


def suggest_trending_products(category: str = "", budget: float = 0) -> list:
    """
    Ask Gemini which products are currently trending/in-demand that this
    entrepreneur could realistically sell, optionally filtered by category
    and budget.

    Returns a list of trending-product dicts (see TRENDING_SCHEMA).
    """
    budget_clause = f" within a budget of about ₹{budget:,.0f}" if budget else ""
    category_clause = f" in the {category} category" if category else ""
    prompt = (
        f"List products that are currently trending and in demand for a "
        f"small home-based or micro-business to sell in India"
        f"{category_clause}{budget_clause}. "
        f"Focus on products that are realistic for a first-time seller to "
        f"source, make, or resell — not products that need a large factory "
        f"or import licenses."
    )
    data = generate_json(prompt, TRENDING_SCHEMA, system_instruction=SYSTEM_INSTRUCTION)
    return data.get("trending_products", [])
