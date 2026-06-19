"""
app.py
========
SakhiAI — a voice-powered AI co-founder for women entrepreneurs in Bharat.

This is the single entry point for the Streamlit app: it wires together
the database layer (database/db_manager.py), the three specialist agents
(agents/*.py), and the shared utilities (utils/*.py) into one multi-page
experience — without needing Streamlit's separate /pages folder
convention, which keeps the whole flow readable in one file for a
hackathon review.

Run with:  streamlit run app.py
"""

import html as html_lib
from datetime import datetime

import pandas as pd
import streamlit as st

from agents import content_agent, finance_agent, research_agent
from config import APP_NAME, APP_TAGLINE, STYLE_PATH
from database import db_manager
from utils.gemini_client import GeminiClientError, generate_text
from utils.health_score import compute_health_score, weakest_category
from utils.voice_input import voice_input_widget

NAV_ITEMS = [
    "🏠 Home",
    "🎙️ Voice Assistant",
    "🔍 Research Agent",
    "💰 Finance Agent",
    "✍️ Content Agent",
    "📊 Health Dashboard",
    "⚙️ Profile Settings",
]

EXPERIENCE_LEVELS = ["First-time", "Some experience", "Experienced"]
PRODUCT_CATEGORIES = [
    "Any", "Food", "Fashion & Apparel", "Handicrafts",
    "Beauty & Wellness", "Home Decor", "Digital & Services",
]
CONTENT_TONES = ["Warm & friendly", "Premium & elegant", "Fun & playful", "Festive & celebratory"]

_NEXT_STEP_TIPS = {
    "Profile Setup": "Add your business type and starting budget in Profile Settings so every agent can tailor its advice to you.",
    "Business Idea Research": "Visit the Research Agent to get business ideas or see what products are trending right now.",
    "Financial Planning": "Visit the Finance Agent to estimate your startup costs or check your profit margin.",
    "Marketing Content": "Visit the Content Agent to generate a product title, description, or WhatsApp message.",
    "AI Co-founder Engagement": "Chat with the Voice Assistant — ask it anything about running your business.",
}


# =============================================================================
# Small helpers
# =============================================================================

def _e(text) -> str:
    """HTML-escape a value before dropping it into a raw HTML string."""
    return html_lib.escape(str(text)) if text is not None else ""


def _format_timestamp(raw_ts: str) -> str:
    """Turn SQLite's 'YYYY-MM-DD HH:MM:SS' into something more readable."""
    try:
        return datetime.strptime(raw_ts, "%Y-%m-%d %H:%M:%S").strftime("%d %b, %I:%M %p")
    except (TypeError, ValueError):
        return raw_ts or ""


def badge(escaped_text: str, kind: str = "") -> str:
    """Return a small HTML pill badge. Caller is responsible for escaping `escaped_text`."""
    kind_class = f" sakhi-badge--{kind}" if kind else ""
    return f'<span class="sakhi-badge{kind_class}">{escaped_text}</span>'


def goto(page_label: str) -> None:
    """Programmatically switch the sidebar nav to another page and rerun."""
    st.session_state["nav"] = page_label
    st.rerun()


def load_css() -> None:
    with open(STYLE_PATH, "r", encoding="utf-8") as css_file:
        st.markdown(f"<style>{css_file.read()}</style>", unsafe_allow_html=True)


# =============================================================================
# Reusable UI building blocks
# =============================================================================

def render_hero(title: str, tagline: str, eyebrow: str = None) -> None:
    eyebrow_html = f'<div class="sakhi-hero-eyebrow">{_e(eyebrow)}</div>' if eyebrow else ""
    st.markdown(
        f"""
        <div class="sakhi-hero">
            {eyebrow_html}
            <div class="sakhi-hero-title">{_e(title)}</div>
            <p class="sakhi-hero-tagline">{_e(tagline)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_card(title: str, body_html: str, meta: str = "", variant: str = "plum") -> None:
    """
    Render a static info card.
    `title` is escaped automatically here. `body_html` and `meta` are
    expected to already be safe HTML — build them with `_e()` / `badge()`
    around any dynamic text *before* calling this function.
    """
    meta_html = f'<div class="sakhi-card-meta">{meta}</div>' if meta else ""
    st.markdown(
        f"""
        <div class="sakhi-card sakhi-card--{variant}">
            <h4>{_e(title)}</h4>
            {meta_html}
            <div class="sakhi-card-body">{body_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_gauge(score_result: dict) -> None:
    """Render the circular 'diya' health-score gauge as a single self-contained card."""
    st.markdown(
        f"""
        <div class="sakhi-gauge-wrap">
            <div class="sakhi-gauge" style="--pct:{score_result['total']}; --gauge-color:{score_result['color']};">
                <div class="sakhi-gauge-inner">
                    <div class="sakhi-gauge-value">{score_result['total']}</div>
                    <div class="sakhi-gauge-suffix">/ 100</div>
                </div>
            </div>
            <div>
                <div class="sakhi-section-eyebrow">Business Health Score</div>
                <div style="font-size:1.3rem; font-weight:700; color:{score_result['color']};">
                    {_e(score_result['label'])}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_recent_activity(user_id: int, limit: int = 5) -> None:
    """Merge the three history tables into one chronological activity feed."""
    research = db_manager.get_research_history(user_id, limit=3)
    finance = db_manager.get_finance_history(user_id, limit=3)
    content = db_manager.get_content_history(user_id, limit=3)

    entries = []  # tuples of (created_at, icon, title, body, card_variant)

    for r in research:
        kind = "business ideas" if r["request_type"] == "business_ideas" else "trending products"
        entries.append((
            r["created_at"], "🔍", f"Researched {kind}",
            f"₹{(r['budget'] or 0):,.0f} budget context · {len(r['suggestions'])} suggestions generated",
            "rose",
        ))

    for f in finance:
        if f["record_type"] == "cost_estimate":
            entries.append((
                f["created_at"], "💰",
                f"Estimated startup cost: ₹{(f['total_startup_cost'] or 0):,.0f}",
                f["business_idea"] or "", "gold",
            ))
        else:
            entries.append((
                f["created_at"], "📊",
                f"Calculated a {f['profit_margin_percent']}% profit margin",
                f"₹{(f['cost_price'] or 0):,.0f} cost → ₹{(f['selling_price'] or 0):,.0f} selling price",
                "gold",
            ))

    for c in content:
        entries.append((
            c["created_at"], "✍️", f"Generated {c['content_type'].replace('_', ' ')}",
            c["product_name"] or "", "plum",
        ))

    if not entries:
        st.markdown(
            '<div class="sakhi-empty-state">Nothing yet — try the Research Agent to get your first business idea. 💡</div>',
            unsafe_allow_html=True,
        )
        return

    entries.sort(key=lambda entry: entry[0], reverse=True)
    for created_at, icon, title, body, variant in entries[:limit]:
        render_card(
            title=f"{icon} {title}",
            body_html=_e(body),
            meta=_e(_format_timestamp(created_at)),
            variant=variant,
        )


# =============================================================================
# Onboarding / profile selection (the "Business Memory" entry point)
# =============================================================================

def render_onboarding() -> None:
    render_hero(
        eyebrow="Welcome to",
        title=APP_NAME,
        tagline=APP_TAGLINE,
    )

    tab_continue, tab_new = st.tabs(["Continue as existing profile", "Start a new profile"])

    with tab_continue:
        existing_users = db_manager.get_all_users()
        if not existing_users:
            st.markdown(
                '<div class="sakhi-empty-state">No saved profiles yet — start a new one on the other tab. 👉</div>',
                unsafe_allow_html=True,
            )
        else:
            options = {
                f"{u['name']} · {u['business_type'] or 'No business type yet'}": u["user_id"]
                for u in existing_users
            }
            choice = st.selectbox("Choose your profile", list(options.keys()))
            if st.button("Continue →", type="primary"):
                st.session_state["user_id"] = options[choice]
                st.rerun()

    with tab_new:
        with st.form("onboarding_form"):
            name = st.text_input("Your name *")
            col1, col2 = st.columns(2)
            with col1:
                location = st.text_input("City / Town", placeholder="e.g. Lucknow")
                budget = st.number_input("Starting budget (₹)", min_value=0, step=500, value=5000)
            with col2:
                business_type = st.text_input(
                    "Business type (if you already have one)", placeholder="e.g. Home bakery"
                )
                experience_level = st.selectbox("Experience level", EXPERIENCE_LEVELS)
            phone = st.text_input("Phone (optional, kept only in your local database)")
            submitted = st.form_submit_button("Create my profile →", type="primary")

        if submitted:
            if not name.strip():
                st.error("Please enter your name to continue.")
            else:
                user_id = db_manager.create_user(
                    name=name, phone=phone, location=location,
                    business_type=business_type, budget=budget,
                    experience_level=experience_level,
                )
                st.session_state["user_id"] = user_id
                st.rerun()


def ensure_user_session() -> dict:
    """Block the rest of the app behind a valid, existing user profile."""
    if "user_id" not in st.session_state:
        render_onboarding()
        st.stop()

    user = db_manager.get_user(st.session_state["user_id"])
    if user is None:
        # Session pointed at a profile that no longer exists — reset and retry.
        del st.session_state["user_id"]
        st.rerun()
    return user


def render_sidebar(user: dict) -> None:
    with st.sidebar:
        st.markdown(f"### 🪔 {APP_NAME}")
        st.caption(APP_TAGLINE)
        st.markdown("---")
        st.markdown(f"**{_e(user['name'])}**", unsafe_allow_html=True)
        st.markdown(
            f'<span class="sakhi-stat-pill">💼 {_e(user["business_type"] or "No business type yet")}</span>'
            f'<span class="sakhi-stat-pill">💰 ₹{(user["budget"] or 0):,.0f}</span>',
            unsafe_allow_html=True,
        )
        st.markdown("---")
        st.radio("Navigate", NAV_ITEMS, key="nav", label_visibility="collapsed")
        st.markdown("---")
        if st.button("🔄 Switch profile", use_container_width=True):
            del st.session_state["user_id"]
            st.rerun()


# =============================================================================
# Page: Home
# =============================================================================

def render_home(user: dict) -> None:
    render_hero(
        eyebrow=f"Namaste, {user['name']}! 👋",
        title="What would you like to work on today?",
        tagline=(
            "Your AI co-founder remembers your business profile and every idea, "
            "cost estimate, and ad you've created so far."
        ),
    )

    metrics = db_manager.get_health_metrics(user["user_id"])
    score_result = compute_health_score(metrics)

    col_gauge, col_actions = st.columns([1, 1.4])
    with col_gauge:
        render_gauge(score_result)
        if st.button("View full Health Dashboard →", use_container_width=True):
            goto("📊 Health Dashboard")

    with col_actions:
        st.markdown('<div class="sakhi-section-eyebrow">Quick actions</div>', unsafe_allow_html=True)
        action_col_1, action_col_2 = st.columns(2)
        with action_col_1:
            if st.button("💡 Get business ideas", use_container_width=True):
                goto("🔍 Research Agent")
            if st.button("✍️ Write an ad", use_container_width=True):
                goto("✍️ Content Agent")
        with action_col_2:
            if st.button("💵 Estimate costs", use_container_width=True):
                goto("💰 Finance Agent")
            if st.button("🎙️ Talk to SakhiAI", use_container_width=True):
                goto("🎙️ Voice Assistant")

    st.markdown('<hr class="sakhi-divider" />', unsafe_allow_html=True)
    st.markdown('<div class="sakhi-section-eyebrow">Recent activity</div>', unsafe_allow_html=True)
    render_recent_activity(user["user_id"])


# =============================================================================
# Page: Voice Assistant
# =============================================================================

def _build_cofounder_system_prompt(user: dict) -> str:
    business = user["business_type"] or "a business she has not named yet"
    experience = user["experience_level"] or "a new entrepreneur"
    budget = user["budget"] or 0
    return (
        "You are SakhiAI, a warm, practical AI co-founder for women "
        f"entrepreneurs in India. You are talking to {user['name']}, who is "
        f"building {business} "
        f"with a budget of around ₹{budget:,.0f} and describes "
        f"herself as '{experience}'. "
        "Answer her question directly and encouragingly in 3-6 sentences, in "
        "simple English with the occasional natural Hindi/Hinglish word where "
        "it fits. If she asks for detailed business ideas, cost estimates, or "
        "marketing copy, give a short useful answer and mention she can get a "
        "more detailed result from the Research, Finance, or Content Agent "
        "tabs in the sidebar. Do not use bullet points or markdown formatting "
        "— write in plain conversational sentences only."
    )


def render_voice_assistant(user: dict) -> None:
    render_hero(
        eyebrow="🎙️ Voice Assistant",
        title="Talk to your AI co-founder",
        tagline=(
            "Speak or type a question — SakhiAI remembers your business profile "
            "and answers like a knowledgeable, encouraging co-founder."
        ),
    )

    for turn in db_manager.get_conversation_history(user["user_id"], limit=20):
        with st.chat_message("user" if turn["role"] == "user" else "assistant"):
            st.write(turn["message"])

    st.markdown('<div class="sakhi-section-eyebrow">Speak your question</div>', unsafe_allow_html=True)
    spoken_text = voice_input_widget("Record a voice note", key="va_mic")
    typed_text = st.chat_input("Or type your question here...")

    query = spoken_text or typed_text
    if query:
        db_manager.log_conversation(user["user_id"], "user", query)
        with st.chat_message("user"):
            st.write(query)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    reply = generate_text(
                        query,
                        system_instruction=_build_cofounder_system_prompt(user),
                        temperature=0.7,
                    )
                except GeminiClientError as exc:
                    reply = f"⚠️ {exc}"
            st.write(reply)
        db_manager.log_conversation(user["user_id"], "assistant", reply)


# =============================================================================
# Page: Research Agent
# =============================================================================

def render_research_agent(user: dict) -> None:
    render_hero(
        eyebrow="🔍 Research Agent",
        title="Find your next business idea",
        tagline="Get business ideas suited to your budget, or see what's trending right now.",
    )

    tab_ideas, tab_trending = st.tabs(["💡 Business Ideas", "📈 Trending Products"])

    with tab_ideas:
        spoken = voice_input_widget("🎙️ Speak your interests or skills", key="ri_mic")
        if spoken:
            st.session_state["ri_interests"] = spoken

        col1, col2 = st.columns(2)
        with col1:
            budget = st.number_input(
                "Your budget (₹)", min_value=0, step=500,
                value=int(user["budget"] or 5000), key="ri_budget",
            )
        with col2:
            location = st.text_input("Location", value=user["location"] or "", key="ri_location")

        interests = st.text_area(
            "Your interests, skills, or things you enjoy making/doing",
            key="ri_interests",
            placeholder="e.g. cooking, tailoring, handicrafts, social media",
        )

        if st.button("💡 Suggest business ideas", type="primary"):
            with st.spinner("Researching ideas that fit your budget..."):
                try:
                    ideas = research_agent.suggest_business_ideas(budget, interests, location)
                except GeminiClientError as exc:
                    st.error(str(exc))
                    ideas = []
            if ideas:
                db_manager.save_research(user["user_id"], "business_ideas", budget, interests, ideas)
                db_manager.update_business_profile(user["user_id"], budget=budget, location=location)
                st.session_state["ri_results"] = ideas

        if st.session_state.get("ri_results"):
            for idea in st.session_state["ri_results"]:
                skills = ", ".join(idea.get("skills_needed", []))
                meta = (
                    f"{badge(_e(idea['category']))} "
                    f"{badge('₹' + format(idea['estimated_startup_cost'], ',.0f'), 'success')}"
                )
                body = (
                    f"{_e(idea['description'])}<br><br>"
                    f"<b>Why it fits:</b> {_e(idea['why_it_fits'])}<br>"
                    f"<b>Skills needed:</b> {_e(skills)}"
                )
                render_card(title=idea["business_name"], body_html=body, meta=meta, variant="rose")

    with tab_trending:
        col1, col2 = st.columns(2)
        with col1:
            category = st.selectbox("Category (optional)", PRODUCT_CATEGORIES, key="tr_category")
        with col2:
            tr_budget = st.number_input(
                "Budget (₹, optional)", min_value=0, step=500,
                value=int(user["budget"] or 0), key="tr_budget",
            )

        if st.button("📈 Show trending products", type="primary"):
            category_filter = "" if category == "Any" else category
            with st.spinner("Checking what's trending..."):
                try:
                    products = research_agent.suggest_trending_products(category_filter, tr_budget)
                except GeminiClientError as exc:
                    st.error(str(exc))
                    products = []
            if products:
                db_manager.save_research(user["user_id"], "trending_products", tr_budget, category_filter, products)
                st.session_state["tr_results"] = products

        if st.session_state.get("tr_results"):
            for product in st.session_state["tr_results"]:
                body = (
                    f"{_e(product['demand_reason'])}<br><br>"
                    f"<b>Target audience:</b> {_e(product['target_audience'])}"
                )
                meta = badge(_e(product["estimated_price_range"]), "success")
                render_card(title=product["product_name"], body_html=body, meta=meta, variant="gold")


# =============================================================================
# Page: Finance Agent
# =============================================================================

def render_finance_agent(user: dict) -> None:
    render_hero(
        eyebrow="💰 Finance Agent",
        title="Plan the money side with confidence",
        tagline="Estimate what you'll need to start, and make sure your prices actually make you money.",
    )

    tab_cost, tab_margin = st.tabs(["💵 Startup Cost Estimator", "📊 Profit Margin Calculator"])

    with tab_cost:
        spoken = voice_input_widget("🎙️ Speak your business idea", key="fc_mic")
        if spoken:
            st.session_state["fc_idea"] = spoken

        business_idea = st.text_area(
            "Describe your business idea",
            key="fc_idea",
            placeholder="e.g. Home-based bakery selling cakes and cookies for birthdays and festivals",
        )
        budget = st.number_input(
            "Your available budget (₹)", min_value=0, step=500,
            value=int(user["budget"] or 5000), key="fc_budget",
        )

        if st.button("💵 Estimate startup cost", type="primary"):
            if not business_idea.strip():
                st.warning("Please describe your business idea first.")
            else:
                with st.spinner("Working out a realistic cost breakdown..."):
                    try:
                        result = finance_agent.estimate_startup_cost(business_idea, budget)
                    except GeminiClientError as exc:
                        st.error(str(exc))
                        result = None
                if result:
                    db_manager.save_cost_estimate(
                        user["user_id"], business_idea, result["items"],
                        result["total_estimated_cost"], result["within_budget"],
                    )
                    st.session_state["fc_result"] = result

        result = st.session_state.get("fc_result")
        if result:
            items_df = pd.DataFrame(result["items"]).rename(
                columns={"item": "Item", "estimated_cost": "Estimated Cost (₹)", "notes": "Notes"}
            )
            st.dataframe(items_df, use_container_width=True, hide_index=True)

            status_badge = (
                badge("✅ Within budget", "success")
                if result["within_budget"]
                else badge("⚠️ Over budget", "warning")
            )
            st.markdown(
                f"**Total estimated cost: ₹{result['total_estimated_cost']:,.0f}** &nbsp; {status_badge}",
                unsafe_allow_html=True,
            )
            st.info(result["advice"])

    with tab_margin:
        margin_col1, margin_col2, margin_col3 = st.columns(3)
        with margin_col1:
            cost_price = st.number_input("Cost price per unit (₹)", min_value=0.0, step=10.0, key="fm_cost")
        with margin_col2:
            selling_price = st.number_input("Selling price per unit (₹)", min_value=0.0, step=10.0, key="fm_price")
        with margin_col3:
            quantity = st.number_input("Units sold / month", min_value=1, step=1, value=1, key="fm_qty")

        if st.button("📊 Calculate margin", type="primary"):
            try:
                margin_result = finance_agent.calculate_profit_margin(cost_price, selling_price, int(quantity))
                db_manager.save_margin_calc(
                    user["user_id"], cost_price, selling_price, int(quantity),
                    margin_result["profit_margin_percent"], margin_result["total_profit"],
                )
                st.session_state["fm_result"] = margin_result
            except ValueError as exc:
                st.error(str(exc))

        margin_result = st.session_state.get("fm_result")
        if margin_result:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Profit per unit", f"₹{margin_result['profit_per_unit']:,.2f}")
            m2.metric("Profit margin", f"{margin_result['profit_margin_percent']:.1f}%")
            markup_display = (
                f"{margin_result['markup_percent']:.1f}%" if margin_result["markup_percent"] is not None else "—"
            )
            m3.metric("Markup", markup_display)
            m4.metric("Total monthly profit", f"₹{margin_result['total_profit']:,.0f}")

            if st.button("🧠 Get pricing advice"):
                with st.spinner("Thinking through your pricing..."):
                    try:
                        st.success(finance_agent.get_pricing_advice(margin_result))
                    except GeminiClientError as exc:
                        st.error(str(exc))


# =============================================================================
# Page: Content Agent
# =============================================================================

def render_content_agent(user: dict) -> None:
    render_hero(
        eyebrow="✍️ Content Agent",
        title="Turn your product into ready-to-post copy",
        tagline="Generate titles, descriptions, and WhatsApp messages in seconds.",
    )

    spoken_name = voice_input_widget("🎙️ Speak your product name", key="ca_name_mic")
    if spoken_name:
        st.session_state["ca_product_name"] = spoken_name

    col1, col2 = st.columns(2)
    with col1:
        product_name = st.text_input(
            "Product name", key="ca_product_name", placeholder="e.g. Homemade Rose Sharbat"
        )
    with col2:
        tone = st.selectbox("Tone", CONTENT_TONES, key="ca_tone")

    features = st.text_area(
        "Key features / details",
        key="ca_features",
        placeholder="e.g. Made with fresh rose petals, no preservatives, 500ml bottle",
    )

    col3, col4 = st.columns(2)
    with col3:
        price = st.text_input("Price (optional)", key="ca_price", placeholder="e.g. ₹150 for 500ml")
    with col4:
        offer = st.text_input("Offer / occasion (optional)", key="ca_offer", placeholder="e.g. 10% off this week")

    st.markdown('<hr class="sakhi-divider" />', unsafe_allow_html=True)

    btn_col1, btn_col2, btn_col3 = st.columns(3)
    with btn_col1:
        gen_titles = st.button("✨ Generate titles", use_container_width=True)
    with btn_col2:
        gen_description = st.button("📝 Generate description", use_container_width=True)
    with btn_col3:
        gen_whatsapp = st.button("💬 Generate WhatsApp message", use_container_width=True)

    any_button_clicked = gen_titles or gen_description or gen_whatsapp
    if any_button_clicked and not product_name.strip():
        st.warning("Please enter a product name first.")
    else:
        if gen_titles:
            with st.spinner("Brainstorming titles..."):
                try:
                    titles = content_agent.generate_product_titles(product_name, features)
                    db_manager.save_content(user["user_id"], "titles", product_name, titles)
                    st.session_state["ca_titles"] = titles
                except GeminiClientError as exc:
                    st.error(str(exc))

        if gen_description:
            with st.spinner("Writing your description..."):
                try:
                    description = content_agent.generate_product_description(product_name, features, tone)
                    db_manager.save_content(user["user_id"], "description", product_name, description)
                    st.session_state["ca_description"] = description
                except GeminiClientError as exc:
                    st.error(str(exc))

        if gen_whatsapp:
            with st.spinner("Drafting your WhatsApp message..."):
                try:
                    whatsapp_message = content_agent.generate_whatsapp_message(product_name, price, offer)
                    db_manager.save_content(user["user_id"], "whatsapp_message", product_name, whatsapp_message)
                    st.session_state["ca_whatsapp"] = whatsapp_message
                except GeminiClientError as exc:
                    st.error(str(exc))

    if st.session_state.get("ca_titles"):
        st.markdown('<div class="sakhi-section-eyebrow">Title options</div>', unsafe_allow_html=True)
        for index, title in enumerate(st.session_state["ca_titles"], start=1):
            st.markdown(f"**{index}.** {_e(title)}", unsafe_allow_html=True)

    if st.session_state.get("ca_description"):
        st.markdown('<div class="sakhi-section-eyebrow">Product description</div>', unsafe_allow_html=True)
        st.code(st.session_state["ca_description"], language=None)

    if st.session_state.get("ca_whatsapp"):
        st.markdown('<div class="sakhi-section-eyebrow">WhatsApp message</div>', unsafe_allow_html=True)
        st.code(st.session_state["ca_whatsapp"], language=None)


# =============================================================================
# Page: Health Dashboard
# =============================================================================

def render_health_dashboard(user: dict) -> None:
    render_hero(
        eyebrow="📊 Health Dashboard",
        title="Your Business Health Score",
        tagline="A quick snapshot of how complete your business plan is so far.",
    )

    metrics = db_manager.get_health_metrics(user["user_id"])
    score_result = compute_health_score(metrics)

    render_gauge(score_result)

    st.markdown(
        '<div class="sakhi-section-eyebrow" style="margin-top:1.4rem;">Score breakdown</div>',
        unsafe_allow_html=True,
    )
    for category, values in score_result["breakdown"].items():
        progress_fraction = values["score"] / values["max"] if values["max"] else 0
        st.markdown(f"**{category}** — {values['score']} / {values['max']}")
        st.progress(progress_fraction)

    tip = _NEXT_STEP_TIPS.get(weakest_category(score_result), "Keep exploring SakhiAI's agents to grow your score!")
    st.markdown('<hr class="sakhi-divider" />', unsafe_allow_html=True)
    render_card(title="💡 Suggested next step", body_html=_e(tip), variant="gold")

    st.markdown('<div class="sakhi-section-eyebrow">Recent activity</div>', unsafe_allow_html=True)
    render_recent_activity(user["user_id"])


# =============================================================================
# Page: Profile Settings (editing "Business Memory" directly)
# =============================================================================

def render_profile_settings(user: dict) -> None:
    render_hero(
        eyebrow="⚙️ Profile Settings",
        title="Your Business Memory",
        tagline="SakhiAI remembers this so you don't have to repeat yourself to every agent.",
    )

    with st.form("profile_form"):
        st.text_input("Name", value=user["name"], disabled=True)
        col1, col2 = st.columns(2)
        with col1:
            business_type = st.text_input("Business type", value=user["business_type"] or "")
            location = st.text_input("Location", value=user["location"] or "")
        with col2:
            budget = st.number_input("Budget (₹)", min_value=0, step=500, value=int(user["budget"] or 0))
            current_level_index = (
                EXPERIENCE_LEVELS.index(user["experience_level"])
                if user["experience_level"] in EXPERIENCE_LEVELS else 0
            )
            experience_level = st.selectbox("Experience level", EXPERIENCE_LEVELS, index=current_level_index)
        submitted = st.form_submit_button("💾 Save changes", type="primary")

    if submitted:
        db_manager.update_business_profile(
            user["user_id"], business_type=business_type, budget=budget,
            experience_level=experience_level, location=location,
        )
        st.success("Saved! SakhiAI will remember this everywhere.")
        st.rerun()

    st.markdown('<hr class="sakhi-divider" />', unsafe_allow_html=True)
    if st.button("🔄 Switch to a different profile"):
        del st.session_state["user_id"]
        st.rerun()


# =============================================================================
# Entry point
# =============================================================================

PAGE_RENDERERS = {
    "🏠 Home": render_home,
    "🎙️ Voice Assistant": render_voice_assistant,
    "🔍 Research Agent": render_research_agent,
    "💰 Finance Agent": render_finance_agent,
    "✍️ Content Agent": render_content_agent,
    "📊 Health Dashboard": render_health_dashboard,
    "⚙️ Profile Settings": render_profile_settings,
}


def main() -> None:
    st.set_page_config(page_title=f"{APP_NAME} — AI Co-founder", page_icon="🪔", layout="wide")
    load_css()
    db_manager.init_db()

    if "nav" not in st.session_state:
        st.session_state["nav"] = NAV_ITEMS[0]

    user = ensure_user_session()
    render_sidebar(user)

    PAGE_RENDERERS[st.session_state["nav"]](user)


if __name__ == "__main__":
    main()
