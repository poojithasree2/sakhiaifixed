"""
test_smoke.py
===============
A quick, dependency-light smoke test that checks the most important
non-AI paths in SakhiAI: database initialisation, CRUD round-trips, the
Business Health Score calculator, and the cost-margin arithmetic in the
Finance Agent.  None of these require a Gemini API key or a running
Streamlit server.

Run with:  python test_smoke.py
All output is printed to stdout; the script exits with code 0 on success
and 1 on any failure.
"""

import sys
import os
import json
import tempfile

# Make sure imports resolve from the project root regardless of where this
# script is invoked from.
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)


PASS = "  ✅ PASS"
FAIL = "  ❌ FAIL"
failures = []


def check(label: str, condition: bool) -> None:
    status = PASS if condition else FAIL
    print(f"{status}  {label}")
    if not condition:
        failures.append(label)


# ---------------------------------------------------------------------------
# 1. Database layer (no API key needed, uses a temp DB file)
# ---------------------------------------------------------------------------
print("\n─── Database layer ──────────────────────────────────")

import tempfile, pathlib

# Point the config at a throw-away DB so this test never touches real data.
_tmp_dir = tempfile.mkdtemp()
os.environ["_SAKHI_TEST_DB"] = str(pathlib.Path(_tmp_dir) / "test.db")

# Monkey-patch config before importing db_manager
import config as cfg_module
cfg_module.DB_PATH = os.environ["_SAKHI_TEST_DB"]
cfg_module.DATA_DIR = _tmp_dir

from database import db_manager

try:
    db_manager.init_db()
    check("init_db() runs without error", True)
except Exception as exc:
    check(f"init_db() runs without error — {exc}", False)

# create_user
try:
    uid = db_manager.create_user(
        name="Priya Test", phone="9999900000", location="Pune",
        business_type="Home bakery", budget=8000, experience_level="First-time"
    )
    check("create_user returns a positive integer id", uid > 0)
except Exception as exc:
    check(f"create_user — {exc}", False)
    uid = None

if uid:
    # get_user
    user = db_manager.get_user(uid)
    check("get_user returns the saved profile", user is not None and user["name"] == "Priya Test")

    # update_business_profile
    db_manager.update_business_profile(uid, business_type="Tiffin service", budget=12000)
    updated = db_manager.get_user(uid)
    check("update_business_profile persists changes", updated["business_type"] == "Tiffin service" and updated["budget"] == 12000)

    # get_all_users
    all_users = db_manager.get_all_users()
    check("get_all_users returns at least one row", len(all_users) >= 1)

    # Research history
    ideas = [{"business_name": "Test Bakery", "category": "Food"}]
    rid = db_manager.save_research(uid, "business_ideas", 8000, "baking", ideas)
    check("save_research returns row id", rid > 0)
    history = db_manager.get_research_history(uid)
    check("get_research_history decodes JSON suggestions", isinstance(history[0]["suggestions"], list))

    # Finance history — cost estimate
    cost_items = [{"item": "Equipment", "estimated_cost": 3000, "notes": "Basic oven"}]
    fid = db_manager.save_cost_estimate(uid, "Home bakery", cost_items, 3000, True)
    check("save_cost_estimate returns row id", fid > 0)

    # Finance history — margin calc
    mid = db_manager.save_margin_calc(uid, 50, 120, 100, 58.3, 7000)
    check("save_margin_calc returns row id", mid > 0)
    fhistory = db_manager.get_finance_history(uid)
    check("get_finance_history returns both record types", len(fhistory) == 2)

    # Content history
    cid = db_manager.save_content(uid, "titles", "Rose Sharbat", ["Sweet Rose", "Ghar Ki Gulab"])
    check("save_content returns row id", cid > 0)
    chistory = db_manager.get_content_history(uid)
    check("get_content_history decodes JSON content", isinstance(chistory[0]["generated_content"], list))

    # Conversation log
    lid = db_manager.log_conversation(uid, "user", "Hello SakhiAI!")
    db_manager.log_conversation(uid, "assistant", "Namaste! How can I help?")
    conv = db_manager.get_conversation_history(uid)
    check("get_conversation_history returns turns in order", conv[0]["role"] == "user")

    # Health metrics
    metrics = db_manager.get_health_metrics(uid)
    check("get_health_metrics returns all expected keys", all(
        k in metrics for k in ["has_business_type", "has_budget", "research_count", "finance_count", "content_count", "conversation_count"]
    ))

# ---------------------------------------------------------------------------
# 2. Health Score calculator (pure arithmetic, no I/O)
# ---------------------------------------------------------------------------
print("\n─── Health Score calculator ──────────────────────────")

from utils.health_score import compute_health_score, weakest_category

zero_metrics = {"has_business_type": False, "has_budget": False, "research_count": 0, "finance_count": 0, "content_count": 0, "conversation_count": 0}
zero_score = compute_health_score(zero_metrics)
check("Score is 0 for a brand-new empty profile", zero_score["total"] == 0)

full_metrics = {"has_business_type": True, "has_budget": True, "research_count": 5, "finance_count": 5, "content_count": 5, "conversation_count": 10}
full_score = compute_health_score(full_metrics)
check("Score is 100 for a fully-active profile", full_score["total"] == 100)
check("Full profile label is 'Thriving'", full_score["label"] == "Thriving")

partial_metrics = {"has_business_type": True, "has_budget": True, "research_count": 1, "finance_count": 0, "content_count": 0, "conversation_count": 0}
partial_score = compute_health_score(partial_metrics)
check("Partial score is between 1 and 99", 0 < partial_score["total"] < 100)

weakest = weakest_category(partial_score)
check("weakest_category returns a string", isinstance(weakest, str) and len(weakest) > 0)

# ---------------------------------------------------------------------------
# 3. Finance Agent — pure arithmetic path (no Gemini call)
# ---------------------------------------------------------------------------
print("\n─── Finance Agent (arithmetic only) ─────────────────")

from agents.finance_agent import calculate_profit_margin

m = calculate_profit_margin(cost_price=50, selling_price=120, quantity=10)
check("profit_per_unit = 70", m["profit_per_unit"] == 70.0)
check("profit_margin_percent ≈ 58.33", abs(m["profit_margin_percent"] - 58.33) < 0.01)
check("total_profit = 700", m["total_profit"] == 700.0)

try:
    calculate_profit_margin(cost_price=50, selling_price=0, quantity=1)
    check("ValueError raised for zero selling price", False)
except ValueError:
    check("ValueError raised for zero selling price", True)

try:
    calculate_profit_margin(cost_price=50, selling_price=100, quantity=0)
    check("ValueError raised for zero quantity", False)
except ValueError:
    check("ValueError raised for zero quantity", True)

# ---------------------------------------------------------------------------
# 4. Config & paths
# ---------------------------------------------------------------------------
print("\n─── Config & paths ───────────────────────────────────")

import config
check("SCHEMA_PATH points at an existing file", os.path.isfile(config.SCHEMA_PATH))
check("STYLE_PATH points at an existing file", os.path.isfile(config.STYLE_PATH))
check("APP_NAME is 'SakhiAI'", config.APP_NAME == "SakhiAI")

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
print("\n══════════════════════════════════════════════════════")
if failures:
    print(f"  {len(failures)} test(s) FAILED:")
    for f in failures:
        print(f"    • {f}")
    sys.exit(1)
else:
    print("  All checks passed! SakhiAI is ready to run. 🪔")
    print("  Next step: streamlit run app.py")
    sys.exit(0)
