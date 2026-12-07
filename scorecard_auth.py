"""Team sign-in for the Streamlit workspace."""

import hashlib
import hmac
import os
from base64 import b64encode
from pathlib import Path

import streamlit as st


ITERATIONS = 600_000


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)


def _sign_out() -> None:
    for key in list(st.session_state):
        del st.session_state[key]


def require_login() -> None:
    username = os.environ.get("SCORECARD_USERNAME", "").strip()
    verifier = os.environ.get("SCORECARD_PASSWORD_HASH", "")
    marker = hashlib.sha256(f"{username}\0{verifier}".encode()).hexdigest()
    if st.session_state.get("_signed_in") == marker and username and verifier:
        st.sidebar.button("Sign out", on_click=_sign_out)
        return
    if "_signed_in" in st.session_state:
        _sign_out()

    assets = Path(__file__).with_name("assets")
    st.html(assets / "login.css.html")
    with st.container(key="login_shell"):
        brand, credentials = st.columns([1, 1], gap="small")
        with brand:
            atlas = b64encode((assets / "login-atlas.png").read_bytes()).decode("ascii")
            st.html(
                '<div class="login-cover">'
                '<div class="login-cover-copy"><h1>Brand<br>Scorecard</h1>'
                '<p>Evaluate brands and compare their strategic fit.</p></div>'
                f'<img class="login-atlas" alt="" src="data:image/png;base64,{atlas}">'
                '</div>'
            )
    with credentials:
        st.image(str(Path(__file__).with_name("LOGO.png")), width=184)
        st.html('<div class="login-intro"><h2>Sign in</h2><p>Use your team credentials to continue.</p></div>')
        try:
            algorithm, rounds, salt_hex, digest_hex = verifier.split("$")
            salt, expected = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
            if (not username or algorithm != "pbkdf2_sha256" or rounds != str(ITERATIONS)
                    or len(salt) != 16 or len(expected) != 32):
                raise ValueError
        except ValueError:
            st.error("Sign-in is unavailable. Contact the workspace administrator.")
            st.stop()

        def submit_login() -> None:
            matches = hmac.compare_digest(hash_password(st.session_state.login_password, salt), expected)
            if matches and st.session_state.login_username.strip() == username:
                st.session_state["_signed_in"] = marker
            else:
                st.session_state["_login_error"] = True
            del st.session_state["login_password"]

        with st.form("scorecard_login", clear_on_submit=True, border=False):
            st.text_input("Username", key="login_username", placeholder="Enter your username",
                          autocomplete="username", max_chars=128)
            st.text_input("Password", key="login_password", type="password", placeholder="Enter your password",
                          autocomplete="current-password", max_chars=512)
            st.form_submit_button("Sign in", type="primary", use_container_width=True, on_click=submit_login)
        if st.session_state.pop("_login_error", False):
            st.error("Incorrect username or password.")
    st.stop()


if __name__ == "__main__":
    from getpass import getpass
    from secrets import token_bytes

    password = getpass("New scorecard password (hidden): ")
    if len(password) < 12 or len(password) > 512 or password != getpass("Confirm password: "):
        raise SystemExit("Enter matching passwords between 12 and 512 characters.")
    salt = token_bytes(16)
    print(f'SCORECARD_PASSWORD_HASH = "pbkdf2_sha256${ITERATIONS}${salt.hex()}${hash_password(password, salt).hex()}"')
