import json
import logging
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID



class AuthUnavailable(Exception):
    pass


class InvalidSession(Exception):
    pass


class Auth:
    def __init__(self, base_url, public_key):
        if urlsplit(base_url).scheme != "https":
            raise ValueError("SUPABASE_URL requires HTTPS")
        self.url = base_url.rstrip("/") + "/auth/v1"
        self.key = public_key

    def request(self, path, data=None, token=None):
        headers = {"apikey": self.key, "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(self.url + path, None if data is None else json.dumps(data).encode(), headers)
        try:
            with urlopen(request, timeout=15) as response:
                body = response.read()
                return json.loads(body) if body else {}
        except HTTPError as error:
            code = error.code
            error.close()
            logging.warning("auth failure HTTP %s", code)
            if code in (400, 401, 403):
                raise InvalidSession() from None
            raise AuthUnavailable() from None
        except (URLError, TimeoutError, ValueError):
            logging.warning("auth service unavailable")
            raise AuthUnavailable() from None

    def user(self, token):
        data = self.request("/user", token=token)
        try:
            UUID(data["id"])
        except (KeyError, ValueError, TypeError):
            raise InvalidSession() from None
        return data

    def login(self, email, password):
        session = self.request("/token?grant_type=password", {"email": email.strip(), "password": password})
        user = self.user(session["access_token"])
        session["user"] = {"id": user["id"], "email": user.get("email", "")}
        session["expires_at"] = time.time() + session.get("expires_in", 3600)
        session["verified_at"] = time.time()
        return session

    def current(self, session):
        refreshed_now = False
        if session["expires_at"] < time.time() + 90:
            refreshed = self.request("/token?grant_type=refresh_token",
                                     {"refresh_token": session["refresh_token"]})
            refreshed["expires_at"] = time.time() + refreshed.get("expires_in", 3600)
            session.update(refreshed)
            refreshed_now = True
        # Only reuse identity previously verified by Auth within this server session.
        if (not refreshed_now and session.get("user") and
                0 <= time.time() - session.get("verified_at", 0) < 60):
            return session["user"]
        user = self.user(session["access_token"])
        session["user"] = {"id": user["id"], "email": user.get("email", "")}
        session["verified_at"] = time.time()
        return session["user"]


def clear_session():
    import streamlit as st

    for key in list(st.session_state):
        del st.session_state[key]


def logout(auth):
    import streamlit as st

    session = st.session_state.get("auth_session")
    if session:
        try:
            auth.request("/logout?scope=local", {}, session["access_token"])
        except (InvalidSession, AuthUnavailable):
            pass
    clear_session()


def require_login(auth):
    import streamlit as st

    session = st.session_state.get("auth_session")
    if session:
        try:
            return auth.current(session)
        except InvalidSession:
            clear_session()
            st.warning("登录已过期，请重新登录。")
        except AuthUnavailable:
            st.error("暂时无法验证登录，请稍后重试。")
            st.button("重试验证")
            st.stop()
    st.html("""<style>
    [data-baseweb="input"]:focus-within {border-color:#bac7d6!important;box-shadow:none!important;}
    input:focus,button:focus {box-shadow:none!important;}
    button:focus-visible {outline:1px solid #59626e!important;}
    </style>""")
    _, center, _ = st.columns([1, 2, 1])
    with center, st.container(border=True):
        st.title("登录面试工作台")
        st.caption("回看练习，整理需要解决的问题。")
        with st.form("login"):
            email = st.text_input("邮箱", autocomplete="username")
            password = st.text_input("密码", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("登录", type="primary", width="stretch")
        if submitted:
            if not email.strip() or not password:
                st.warning("请填写邮箱和密码。")
            else:
                try:
                    st.session_state.auth_session = auth.login(email, password)
                    st.rerun()
                except InvalidSession:
                    st.error("登录未成功，请检查邮箱和密码。")
                except AuthUnavailable:
                    st.error("登录服务暂时不可用，请重试。")
    st.stop()
