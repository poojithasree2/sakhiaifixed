"""
finance_agent.py
===================
The "Finance" pillar of SakhiAI's AI co-founder: estimates startup costs
and calculates profit margins/pricing, so entrepreneurs don't have to
learn spreadsheet finance before they can confidently sell their first
product.

Note the split in *how* each function works:
  * estimate_startup_cost() and get_pricing_advice() call Gemini, because
    they require market/domain knowledge (what does packaging typically
    cost? is this margin healthy?).
  * calculate_profit_margin() is plain arithmetic with NO Gemini call.
    Money math should always be exact and instant — never left to an LLM
    that could round or hallucinate a number.
"""

from utils.gemini_client import generate_json, generate_text

# --- JSON Schema for the cost estimator ------------------------------------

COST_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "minItems": 4,
            "maxItems": 8,
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string"},
                    "estimated_cost": {"type": "number", "description": "Cost in INR."},
                    "notes": {"type": "string", "description": "One short clarifying note."},
                },
                "required": ["item", "estimated_cost", "notes"],
            },
        },
        "total_estimated_cost": {"type": "number", "description": "Sum of all item costs, in INR."},
        "within_budget": {"type": "boolean"},
        "advice": {
            "type": "string",
            "description": "1-2 sentence advice if the idea is over or under budget.",
        },
    },
    "required": ["items", "total_estimated_cost", "within_budget", "advice"],
}

SYSTEM_INSTRUCTION = (
    "You are the Finance Agent inside SakhiAI, an AI co-founder for women "
    "entrepreneurs in India. Give realistic, India-specific cost estimates "
    "in INR (₹) for raw materials, packaging, basic equipment, marketing, "
    "and any licenses typically needed for a home-based or micro-business. "
    "Be conservative and practical rather than optimistic — first-time "
    "founders usually underestimate costs, not overestimate them."
)


def estimate_startup_cost(business_idea: str, budget: float) -> dict:
    """
    Ask Gemini for a structured cost breakdown for the given business idea,
    compared against the entrepreneur's stated budget.

    Returns a dict shaped like COST_SCHEMA.
    """
    prompt = (
        f'Break down the realistic startup costs (in INR) for this '
        f'micro-business idea: "{business_idea}". '
        f"The entrepreneur's available budget is ₹{budget:,.0f}. "
        f"List 4 to 8 individual cost items with an estimated cost and a "
        f"short note for each. Then state whether the total fits within "
        f"the budget, and give brief, practical advice either way."
    )
    return generate_json(prompt, COST_SCHEMA, system_instruction=SYSTEM_INSTRUCTION)


def calculate_profit_margin(cost_price: float, selling_price: float, quantity: int = 1) -> dict:
    """
    Pure arithmetic profit/margin calculator — deliberately NOT routed
    through Gemini, since money math must always be exact.

    Definitions used:
      * profit_margin_percent = profit / selling price   (the standard
        "margin" used in retail pricing — how much of each rupee earned is
        profit)
      * markup_percent        = profit / cost price       (how much the
        price was marked up over what it cost to make/source)
    """
    if selling_price <= 0:
        raise ValueError("Selling price must be greater than zero.")
    if cost_price < 0:
        raise ValueError("Cost price cannot be negative.")
    if quantity < 1:
        raise ValueError("Quantity must be at least 1.")

    profit_per_unit = selling_price - cost_price
    profit_margin_percent = (profit_per_unit / selling_price) * 100
    markup_percent = (profit_per_unit / cost_price) * 100 if cost_price > 0 else None
    total_profit = profit_per_unit * quantity
    total_revenue = selling_price * quantity

    return {
        "profit_per_unit": round(profit_per_unit, 2),
        "profit_margin_percent": round(profit_margin_percent, 2),
        "markup_percent": round(markup_percent, 2) if markup_percent is not None else None,
        "total_profit": round(total_profit, 2),
        "total_revenue": round(total_revenue, 2),
        "quantity": quantity,
    }


def get_pricing_advice(margin_result: dict, business_context: str = "") -> str:
    """
    Optional follow-up: ask Gemini for 2-3 plain-language sentences on
    whether the calculated margin is healthy, so a number turns into a
    next action instead of just sitting on the screen.
    """
    context_clause = f", for: {business_context}" if business_context else ""
    prompt = (
        f"A micro-entrepreneur in India calculated this profit margin: "
        f"{margin_result['profit_margin_percent']}% per unit, with a profit "
        f"of ₹{margin_result['profit_per_unit']} per unit{context_clause}. "
        f"In 2-3 short sentences and plain language, tell her whether this "
        f"margin is healthy for a small Indian business, and give one "
        f"concrete suggestion to improve it if it's on the low side. "
        f"Do not use bullet points or markdown."
    )
    return generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.6)
