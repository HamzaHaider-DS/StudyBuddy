"""
StudyBuddy — Streamlit frontend.
A simple ChatGPT-style UI talking to the StudyBuddy FastAPI backend over REST.

Run with:
    streamlit run streamlit_app/app.py
"""

import requests
import streamlit as st

import os

API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="StudyBuddy", page_icon="🎓", layout="wide")


# ---------------------------------------------------------------------------
# API client helpers — thin wrappers around requests, all return (ok, data)
# ---------------------------------------------------------------------------

def api_post(path: str, json: dict | None = None, data: dict | None = None, auth: bool = False):
    headers = {}
    if auth and st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state['token']}"
    try:
        resp = requests.post(f"{API_BASE_URL}{path}", json=json, data=data, headers=headers, timeout=30)
    except requests.RequestException as e:
        return False, f"Could not reach the API — is the backend running? ({e})"
    if resp.status_code >= 400:
        try:
            return False, resp.json().get("detail", resp.text)
        except ValueError:
            return False, resp.text
    return True, resp.json() if resp.content else None


def api_get(path: str, auth: bool = True):
    headers = {}
    if auth and st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state['token']}"
    try:
        resp = requests.get(f"{API_BASE_URL}{path}", headers=headers, timeout=30)
    except requests.RequestException as e:
        return False, f"Could not reach the API — is the backend running? ({e})"
    if resp.status_code >= 400:
        try:
            return False, resp.json().get("detail", resp.text)
        except ValueError:
            return False, resp.text
    return True, resp.json()


def api_delete(path: str, auth: bool = True):
    headers = {}
    if auth and st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state['token']}"
    try:
        resp = requests.delete(f"{API_BASE_URL}{path}", headers=headers, timeout=30)
    except requests.RequestException as e:
        return False, f"Could not reach the API — is the backend running? ({e})"
    if resp.status_code >= 400:
        try:
            return False, resp.json().get("detail", resp.text)
        except ValueError:
            return False, resp.text
    return True, None


# ---------------------------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------------------------

if "token" not in st.session_state:
    st.session_state.token = None
if "user_email" not in st.session_state:
    st.session_state.user_email = None
if "current_session_id" not in st.session_state:
    st.session_state.current_session_id = None
if "sessions" not in st.session_state:
    st.session_state.sessions = []


def refresh_sessions():
    ok, data = api_get("/sessions")
    if ok:
        st.session_state.sessions = data
    return ok


def logout():
    st.session_state.token = None
    st.session_state.user_email = None
    st.session_state.current_session_id = None
    st.session_state.sessions = []


# ---------------------------------------------------------------------------
# Auth screen (shown when not logged in)
# ---------------------------------------------------------------------------

def render_auth_screen():
    st.title("🎓 StudyBuddy")
    st.caption("AI-powered study assistant with session memory.")

    tab_login, tab_register = st.tabs(["Log in", "Register"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")
            submitted = st.form_submit_button("Log in", use_container_width=True)
        if submitted:
            ok, data = api_post("/auth/login", data={"username": email, "password": password})
            if ok:
                st.session_state.token = data["access_token"]
                st.session_state.user_email = email
                refresh_sessions()
                st.rerun()
            else:
                st.error(data)

    with tab_register:
        with st.form("register_form"):
            full_name = st.text_input("Full name (optional)")
            email = st.text_input("Email", key="register_email")
            password = st.text_input(
                "Password (min 8 characters)", type="password", key="register_password"
            )
            submitted = st.form_submit_button("Create account", use_container_width=True)
        if submitted:
            ok, data = api_post(
                "/auth/register",
                json={"email": email, "password": password, "full_name": full_name or None},
            )
            if ok:
                st.success("Account created! Switch to the Log in tab to continue.")
            else:
                st.error(data)


# ---------------------------------------------------------------------------
# Main chat screen (shown when logged in)
# ---------------------------------------------------------------------------

def render_sidebar():
    with st.sidebar:
        st.markdown(f"**{st.session_state.user_email}**")
        if st.button("Log out", use_container_width=True):
            logout()
            st.rerun()

        st.divider()

        if st.button("➕ New Chat", use_container_width=True, type="primary"):
            ok, data = api_post("/sessions", json={"title": "New Chat"}, auth=True)
            if ok:
                refresh_sessions()
                st.session_state.current_session_id = data["id"]
                st.rerun()
            else:
                st.error(data)

        st.divider()
        st.caption("Your sessions")

        for session in st.session_state.sessions:
            col1, col2 = st.columns([5, 1])
            is_active = session["id"] == st.session_state.current_session_id
            with col1:
                label = ("🟢 " if is_active else "") + session["title"]
                if st.button(label, key=f"select_{session['id']}", use_container_width=True):
                    st.session_state.current_session_id = session["id"]
                    st.rerun()
            with col2:
                if st.button("🗑️", key=f"delete_{session['id']}"):
                    ok, _ = api_delete(f"/sessions/{session['id']}")
                    if ok:
                        if st.session_state.current_session_id == session["id"]:
                            st.session_state.current_session_id = None
                        refresh_sessions()
                        st.rerun()


def render_chat():
    if st.session_state.current_session_id is None:
        st.title("🎓 StudyBuddy")
        st.info("Select a session from the sidebar, or start a New Chat.")
        return

    ok, session_data = api_get(f"/sessions/{st.session_state.current_session_id}")
    if not ok:
        st.error(session_data)
        return

    st.title(session_data["title"])

    for msg in session_data["messages"]:
        role = "user" if msg["role"] == "user" else "assistant"
        with st.chat_message(role):
            st.write(msg["content"])
            if msg.get("tokens_used"):
                st.caption(f"{msg['tokens_used']} tokens · {msg['response_time_ms']}ms")

    prompt = st.chat_input("Ask StudyBuddy anything...")
    if prompt:
        with st.chat_message("user"):
            st.write(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                ok, data = api_post(
                    f"/chat/{st.session_state.current_session_id}",
                    json={"content": prompt},
                    auth=True,
                )
            if ok:
                st.write(data["assistant_message"]["content"])
                refresh_sessions()  # picks up auto-generated title after first message
                st.rerun()
            else:
                st.error(data)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if st.session_state.token is None:
    render_auth_screen()
else:
    render_sidebar()
    render_chat()