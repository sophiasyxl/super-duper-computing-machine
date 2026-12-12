import streamlit as st
import json
import hashlib
from datetime import date, datetime, timedelta
from pathlib import Path
import pandas as pd

# Page config
st.set_page_config(
    page_title="DailyWrite",
    page_icon="✍️",
    layout="centered",
    initial_sidebar_state="expanded"
)

# Paths
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
USERS_FILE = DATA_DIR / "users.json"
RESPONSES_FILE = DATA_DIR / "responses.json"
PROMPTS_FILE = Path("prompts.json")

# Load prompts
@st.cache_data
def load_prompts():
    with open(PROMPTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

prompts = load_prompts()

# Helper functions
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def load_json(path: Path, default):
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def save_json(path: Path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def get_users():
    return load_json(USERS_FILE, {})

def save_users(users):
    save_json(USERS_FILE, users)

def get_responses():
    return load_json(RESPONSES_FILE, [])

def save_responses(responses):
    save_json(RESPONSES_FILE, responses)

def get_today_prompt(category_filter=None):
    today = date.today()
    day_of_year = today.timetuple().tm_yday
    filtered = prompts
    if category_filter and category_filter != "All":
        filtered = [p for p in prompts if p["category"] == category_filter]
    if not filtered:
        filtered = prompts
    idx = day_of_year % len(filtered)
    return filtered[idx]

def calculate_streak(username: str, responses: list) -> int:
    user_dates = sorted(
        set(
            r["date"]
            for r in responses
            if r["username"] == username
        ),
        reverse=True
    )
    if not user_dates:
        return 0
    streak = 0
    current = date.today()
    for d_str in user_dates:
        d = datetime.strptime(d_str, "%Y-%m-%d").date()
        if d == current:
            streak += 1
            current -= timedelta(days=1)
        elif d == current - timedelta(days=1):
            # already handled by previous
            continue
        else:
            break
    # Recalculate properly
    streak = 0
    expected = date.today()
    for d_str in user_dates:
        d = datetime.strptime(d_str, "%Y-%m-%d").date()
        if d == expected:
            streak += 1
            expected -= timedelta(days=1)
        elif d < expected:
            break
    return streak

# Session state
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "username" not in st.session_state:
    st.session_state.username = None

# Sidebar - Auth
with st.sidebar:
    st.title("✍️ DailyWrite")
    st.caption("Daily prompts · Streaks · Share")

    if not st.session_state.logged_in:
        tab_login, tab_signup = st.tabs(["Log in", "Sign up"])

        with tab_login:
            login_user = st.text_input("Username", key="login_user")
            login_pass = st.text_input("Password", type="password", key="login_pass")
            if st.button("Log in", use_container_width=True):
                users = get_users()
                if login_user in users and users[login_user]["password"] == hash_password(login_pass):
                    st.session_state.logged_in = True
                    st.session_state.username = login_user
                    st.rerun()
                else:
                    st.error("Wrong username or password")

        with tab_signup:
            new_user = st.text_input("Choose username", key="new_user")
            new_pass = st.text_input("Choose password", type="password", key="new_pass")
            if st.button("Create account", use_container_width=True):
                users = get_users()
                if not new_user or not new_pass:
                    st.error("Fill in both fields")
                elif new_user in users:
                    st.error("Username already taken")
                else:
                    users[new_user] = {"password": hash_password(new_pass), "created": str(date.today())}
                    save_users(users)
                    st.success("Account created! Log in now.")
    else:
        st.success(f"Logged in as **{st.session_state.username}**")
        if st.button("Log out", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.username = None
            st.rerun()

        # Streak
        responses = get_responses()
        streak = calculate_streak(st.session_state.username, responses)
        st.metric("🔥 Current Streak", f"{streak} day{'s' if streak != 1 else ''}")

# Main content
st.title("DailyWrite")
st.write("A fresh writing prompt every day. Build your streak. Share if you want.")

# Category filter
categories = ["All"] + sorted(list(set(p["category"] for p in prompts)))
selected_category = st.selectbox("Prompt category", categories)

# Today's prompt
today_prompt = get_today_prompt(selected_category if selected_category != "All" else None)

st.subheader("Today's Prompt")
st.info(f"**{today_prompt['category']}**\n\n{today_prompt['prompt']}")

# Writing area (only if logged in)
if st.session_state.logged_in:
    st.subheader("Your Response")
    response_text = st.text_area(
        "Write here...",
        height=200,
        placeholder="Start writing your response to today's prompt...",
        key="response_box"
    )
    word_count = len(response_text.split()) if response_text.strip() else 0
    st.caption(f"Word count: {word_count}")

    share_public = st.checkbox("Share this response publicly (anonymous username only)")

    if st.button("Submit response", type="primary", use_container_width=True):
        if not response_text.strip():
            st.warning("Write something first!")
        else:
            responses = get_responses()
            # Check if already submitted today
            today_str = str(date.today())
            already = any(
                r["username"] == st.session_state.username and r["date"] == today_str
                for r in responses
            )
            if already:
                # Update existing
                for r in responses:
                    if r["username"] == st.session_state.username and r["date"] == today_str:
                        r["text"] = response_text.strip()
                        r["word_count"] = word_count
                        r["public"] = share_public
                        r["prompt"] = today_prompt["prompt"]
                        r["category"] = today_prompt["category"]
                        break
                st.success("Updated today's response!")
            else:
                responses.append({
                    "username": st.session_state.username,
                    "date": today_str,
                    "text": response_text.strip(),
                    "word_count": word_count,
                    "public": share_public,
                    "prompt": today_prompt["prompt"],
                    "category": today_prompt["category"],
                    "timestamp": datetime.now().isoformat()
                })
                st.success("Response saved! Streak updated.")
            save_responses(responses)
            st.rerun()

    # Personal history
    st.subheader("Your Writing History")
    user_responses = [
        r for r in get_responses()
        if r["username"] == st.session_state.username
    ]
    user_responses = sorted(user_responses, key=lambda x: x["date"], reverse=True)

    if not user_responses:
        st.write("No responses yet. Write your first one above!")
    else:
        for r in user_responses[:20]:
            with st.expander(f"{r['date']} · {r['category']} · {r['word_count']} words"):
                st.markdown(f"**Prompt:** {r['prompt']}")
                st.write(r["text"])
                if r.get("public"):
                    st.caption("🌍 Shared publicly")
else:
    st.warning("Log in or create an account (sidebar) to write, track streaks, and save your work.")

# Public feed
st.divider()
st.subheader("Public Feed")
public_responses = [
    r for r in get_responses()
    if r.get("public")
]
public_responses = sorted(public_responses, key=lambda x: x.get("timestamp", x["date"]), reverse=True)

if not public_responses:
    st.write("No public responses yet. Be the first to share!")
else:
    for r in public_responses[:15]:
        with st.expander(f"{r['date']} · {r['username']} · {r['category']}"):
            st.markdown(f"**Prompt:** {r['prompt']}")
            st.write(r["text"])
            st.caption(f"{r['word_count']} words")

st.divider()
st.caption("DailyWrite · Built for high school writers")
