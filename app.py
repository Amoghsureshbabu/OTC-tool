"""
OTC Recommendation Tool - educational prototype.
Safety rules run first (plain Python). Claude only explains the result at the end.
"""
import json
import streamlit as st

MODEL = "claude-haiku-5-5"  # low-cost Claude model; change here if it is ever retired

COMPLAINTS = ["headache/pain", "allergies", "cold/cough", "heartburn", "diarrhea"]
ANSWERS = ["No", "Yes", "Not sure"]


# ---------- Load the data files (they sit next to this file in GitHub) ----------
@st.cache_data
def load_data():
    with open("knowledge_base.json", encoding="utf-8") as f:
        kb = json.load(f)
    with open("red_flags.json", encoding="utf-8") as f:
        flags = json.load(f)
    return kb["drugs"], flags["rules"]


def treats(drug, complaint):
    """True if this drug is listed for this complaint."""
    return any(c.startswith(complaint) for c in drug["complaints"])


def is_yes(answer):
    """'Yes' and 'Not sure' both count as yes (the safe choice)."""
    return answer in ("Yes", "Not sure")


def run_safety_check(drugs, rules, age, days, complaint, answers):
    """
    Plain-Python safety screen. No AI here.
    Returns ("refer", rule, None) to stop, or ("ok", removed, remaining_drugs).
    """
    by_id = {r["id"]: r for r in rules}

    # 1. Age and duration (number questions)
    if age < 18 or age > 64:
        return "refer", by_id["G01"], None
    if days > 7:
        return "refer", by_id["G03"], None

    # 2. Every yes/no "stop and refer" rule that applies to everyone or to this complaint
    for r in rules:
        if r["action"] != "refer" or r["answer_type"] != "yes_no":
            continue
        if r["applies_to"] in ("all", complaint) and is_yes(answers.get(r["id"])):
            return "refer", r, None

    # 3. Remove drugs that are not safe for this person
    candidates = [d for d in drugs if treats(d, complaint)]
    removed = []  # (drug name, message)
    for r in rules:
        if r["action"] not in ("exclude_drugs", "only_offer_if_yes"):
            continue
        if r["applies_to"] not in ("drug screening", complaint):
            continue
        if r["id"] == "X08":
            hit = age >= 60
        elif r["action"] == "only_offer_if_yes":
            hit = answers.get(r["id"]) == "No"
        else:
            hit = is_yes(answers.get(r["id"]))
        if not hit:
            continue
        for d in list(candidates):
            if d["generic_name"] in r["excludes_drugs"]:
                candidates.remove(d)
                removed.append((d["generic_name"],
                                r["message_if_triggered"].replace("{drug}", d["generic_name"].capitalize())))
    return "ok", removed, candidates


def explain_with_claude(complaint, days, candidates):
    """Ask Claude to explain ONLY the drugs we pass in. Returns text, or None if no key / error."""
    try:
        key = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:  # no secrets set up yet
        key = None
    if not key:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        facts = [{k: d[k] for k in ("generic_name", "strength_and_form", "label_uses", "adult_dose",
                                     "max_per_day", "stop_use", "when_using", "other_label_warnings")}
                 for d in candidates]
        system = (
            "You explain over-the-counter medicine options for an educational prototype. "
            "Use ONLY the FDA label facts given to you. Never mention any medicine that is not in the list. "
            "Never change a dose or add a dose. Do not diagnose. "
            "In plain, friendly English (a 12-year-old should understand), for each medicine give: "
            "what it does, how to take it, the daily limit, and when to stop and see a doctor. "
            "Keep it under 250 words. End by saying to check with a pharmacist before taking anything."
        )
        user = (f"Complaint: {complaint}. Days with symptoms: {days}.\n"
                f"Medicines that passed the safety check (FDA label facts):\n{json.dumps(facts, indent=1)}")
        msg = client.messages.create(model=MODEL, max_tokens=700, system=system,
                                     messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in msg.content if b.type == "text")
    except Exception as e:  # never let an AI error hide the safety-checked result
        st.info(f"The AI explanation isn't available right now ({type(e).__name__}). "
                "The label information below is complete without it.")
        return None


# ---------------------------- The page ----------------------------
st.set_page_config(page_title="OTC Recommendation Tool", page_icon="💊")
st.title("OTC Medicine Helper")
st.warning("**Educational prototype, not medical advice. Always check with a pharmacist or doctor.**")
st.caption("For adults 18–64. If you think you have an emergency, call 911.")

drugs, rules = load_data()

st.header("1. About you")
age = st.number_input("How old are you?", min_value=0, max_value=120, value=30, step=1)
complaint = st.selectbox("What is your main problem?", COMPLAINTS)
days = st.number_input("How many days have you had this problem?", min_value=0, max_value=365, value=1, step=1)
st.text_area("List any medicines you take now (optional, for your own notes — show this list to your pharmacist).")

def ask(rule):
    return st.radio(rule["question"], ANSWERS, index=None, horizontal=True, key=rule["id"])

answers = {}
st.header("2. Safety questions")
st.caption("'Not sure' is treated as 'Yes' to keep you safe.")
for r in rules:
    if r["answer_type"] == "yes_no" and r["applies_to"] == "all":
        answers[r["id"]] = ask(r)

st.header(f"3. About your {complaint}")
for r in rules:
    if r["answer_type"] == "yes_no" and r["applies_to"] == complaint:
        answers[r["id"]] = ask(r)

st.header("4. Health conditions, medicines and allergies")
for r in rules:
    if r["answer_type"] == "yes_no" and r["applies_to"] == "drug screening":
        answers[r["id"]] = ask(r)

if st.button("Check my options", type="primary"):
    if any(v is None for v in answers.values()):
        st.error("Please answer every question first (choose 'Not sure' if you don't know).")
        st.stop()

    status, info, candidates = run_safety_check(drugs, rules, age, days, complaint, answers)

    if status == "refer":
        if info.get("urgency") == "emergency":
            st.error("🚨 " + info["message_if_triggered"])
        else:
            st.error(info["message_if_triggered"])
        st.stop()  # no medicine, no AI

    for _, message in info:
        st.info(message)

    if not candidates:
        st.error("None of the medicines in this tool are a safe fit for you. Please ask a pharmacist.")
        st.stop()

    st.success(f"Options that passed the safety check for {complaint}:")

    with st.spinner("Writing a plain-English explanation..."):
        explanation = explain_with_claude(complaint, days, candidates)
    if explanation:
        st.subheader("In plain English")
        st.markdown(explanation)
        st.caption("Written by AI from the FDA label facts below.")

    st.subheader("FDA label facts")
    for d in candidates:
        strength = d["strength_and_form"].replace("Active ingredient", "").replace("Active Ingredient", "").strip()
        with st.expander(f"{d['generic_name'].capitalize()} — {strength}", expanded=not explanation):
            st.markdown(f"**How to take (adults):** {d['adult_dose']}")
            st.markdown(f"**Daily limit:** {d['max_per_day']}")
            st.markdown(f"**Stop and ask a doctor if:** {d['stop_use']}")
            if d["when_using"] != "not on label":
                st.markdown(f"**When using:** {d['when_using']}")
            for title, text in d["other_label_warnings"].items():
                st.markdown(f"**{title}:** {text}")

    st.caption("Source: FDA Drug Facts labels via openFDA. Educational prototype, not medical advice.")
