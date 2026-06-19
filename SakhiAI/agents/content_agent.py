"""
content_agent.py
===================
The "Content" pillar of SakhiAI's AI co-founder: turns a product idea into
ready-to-use marketing copy — titles, descriptions, and WhatsApp messages
— since most micro-entrepreneurs sell through WhatsApp and Instagram, not
a storefront with an in-house copywriter.
"""

from utils.gemini_client import generate_json, generate_text

# --- JSON Schema for product titles -----------------------------------------

TITLES_SCHEMA = {
    "type": "object",
    "properties": {
        "titles": {
            "type": "array",
            "minItems": 5,
            "maxItems": 5,
            "items": {"type": "string"},
        }
    },
    "required": ["titles"],
}

SYSTEM_INSTRUCTION = (
    "You are the Content Agent inside SakhiAI, an AI co-founder helping "
    "women entrepreneurs in India market their products on WhatsApp, "
    "Instagram, and local marketplaces. Write warm, persuasive, culturally "
    "relevant copy in simple English, with the occasional natural Hindi/"
    "Hinglish word where it fits (like 'ghar ka', 'taaza', 'shaadi season'). "
    "Avoid sounding like a generic global ad — keep it grounded in how "
    "small Indian businesses actually sell."
)


def generate_product_titles(product_name: str, features: str = "") -> list:
    """
    Generate 5 catchy product title/name options, ready to use on a
    listing or social media post.
    """
    prompt = (
        f'Suggest 5 short, catchy product title options for: "{product_name}". '
        f"Key features/details: {features or 'not specified'}. "
        f"Each title should be under 8 words and ready to use as-is."
    )
    data = generate_json(prompt, TITLES_SCHEMA, system_instruction=SYSTEM_INSTRUCTION)
    return data.get("titles", [])


def generate_product_description(product_name: str, features: str = "", tone: str = "Warm & friendly") -> str:
    """
    Generate a ready-to-use product description (2-3 short paragraphs),
    suitable for an Instagram caption or marketplace listing.
    """
    prompt = (
        f'Write a product description for: "{product_name}". '
        f"Key features/details: {features or 'not specified'}. "
        f"Tone: {tone}. Keep it to 2-3 short paragraphs, under 120 words "
        f"total, ready to copy-paste into a listing or social caption."
    )
    return generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.8)


def generate_whatsapp_message(product_name: str, price: str = "", offer_details: str = "") -> str:
    """
    Generate a short, ready-to-forward WhatsApp promotional/broadcast
    message for a product.
    """
    prompt = (
        f'Write a short WhatsApp broadcast message promoting: "{product_name}". '
        f"Price: {price or 'not specified'}. "
        f"Special offer or occasion: {offer_details or 'none'}. "
        f"Use 2-4 relevant emojis, keep it under 60 words, and end with a "
        f"clear call to action (e.g. 'Order now on this number', 'DM to "
        f"book'). Format it so it's ready to copy-paste and forward as-is."
    )
    return generate_text(prompt, system_instruction=SYSTEM_INSTRUCTION, temperature=0.85)
