"""
auth.py — simple username/password gate for Bigul Growth Studio.

Users live in .streamlit/secrets.toml (never committed), as PBKDF2 hashes:

    auth_salt = "pick-a-long-random-string"

    [auth]
    vikrant = "the-pbkdf2-hash-of-your-password"
    kapil   = "another-hash"

Generate a hash for each user by running:   python auth.py
(paste the SAME auth_salt when prompted, type the password, copy the printed hash).

Usage in app.py (right after st.set_page_config):
    import auth
    user = auth.require_login()
"""

import hmac
import hashlib
import streamlit as st

_ITERATIONS = 200_000


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                               salt.encode("utf-8"), _ITERATIONS).hex()


def require_login():
    """Block the app until a valid user signs in. Returns the username."""
    if st.session_state.get("auth_ok"):
        return st.session_state.get("auth_user")

    users = dict(st.secrets.get("auth", {}))
    salt = str(st.secrets.get("auth_salt", ""))

    if not users or not salt:
        st.error("Login is not configured. Add an [auth] table and auth_salt to "
                 ".streamlit/secrets.toml (see auth.py for the format).")
        st.stop()

    st.markdown("## 🔒 Bigul Growth Studio")
    st.caption("Please sign in to continue.")
    u = st.text_input("Username", key="login_user")
    p = st.text_input("Password", type="password", key="login_pass")
    if st.button("Sign in", type="primary"):
        stored = users.get(u, "")
        if stored and hmac.compare_digest(str(stored), hash_password(p, salt)):
            st.session_state.auth_ok = True
            st.session_state.auth_user = u
            st.rerun()
        else:
            st.error("Invalid username or password.")
    st.stop()


def logout_button(location=None):
    """Render a logout control. `location` can be st.sidebar (or None for main)."""
    target = location or st
    if st.session_state.get("auth_ok"):
        target.caption(f"Signed in as **{st.session_state.get('auth_user','')}**")
        if target.button("Log out"):
            for k in ("auth_ok", "auth_user"):
                st.session_state.pop(k, None)
            st.rerun()


# --- run `python auth.py` to mint a password hash ---------------------------- #
if __name__ == "__main__":
    import getpass
    s = input("Paste your auth_salt: ").strip()
    pw = getpass.getpass("Password to hash: ")
    print("\nHash (copy into [auth] under your username):\n" + hash_password(pw, s))
