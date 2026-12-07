"""Team sign-in for the Streamlit workspace."""

import hashlib
import hmac
import os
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

    _, center, _ = st.columns([1, 2, 1])
    with center:
        st.image(str(Path(__file__).with_name("LOGO.png")), width=165)
        st.title("Sign in to Brand Scorecard")
        try:
            algorithm, rounds, salt_hex, digest_hex = verifier.split("$")
            salt, expected = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
            if (not username or algorithm != "pbkdf2_sha256" or rounds != str(ITERATIONS)
                    or len(salt) != 16 or len(expected) != 32):
                raise ValueError
        except ValueError:
            st.error("Sign-in is unavailable. Contact the workspace administrator.")
            st.stop()

        with st.form("scorecard_login", clear_on_submit=True):
            entered_name = st.text_input("Username", autocomplete="username", max_chars=128)
            password = st.text_input("Password", type="password", autocomplete="current-password", max_chars=512)
            submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
        if submitted:
            matches = hmac.compare_digest(hash_password(password, salt), expected)
            if matches and entered_name.strip() == username:
                st.session_state["_signed_in"] = marker
                st.rerun()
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
