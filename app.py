import json
import os
import sqlite3
from contextlib import closing
from secrets import compare_digest, token_urlsafe
from time import time
from urllib.parse import urlsplit

from authlib.common.errors import AuthlibBaseError
from authlib.integrations.flask_client import OAuth
from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from joserfc.errors import JoseError
from requests import RequestException

app = Flask(__name__)
app_url = os.environ["APP_URL"].rstrip("/")
keycloak_url = os.environ["KEYCLOAK_PUBLIC_URL"].rstrip("/")
issuer = keycloak_url + "/realms/academico"
internal_oidc = (
    os.environ["KEYCLOAK_INTERNAL_URL"].rstrip("/")
    + "/realms/academico/protocol/openid-connect"
)
session_db = os.environ["SESSION_DB"]
session_duration = 30 * 60
app.config.update(
    SECRET_KEY=os.environ["SESSION_SECRET"],
    SESSION_COOKIE_NAME="portal_sesion",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=urlsplit(app_url).scheme == "https",
    TRUSTED_HOSTS=[urlsplit(app_url).hostname, "127.0.0.1"],
)

oauth = OAuth(app)
keycloak = oauth.register(
    "keycloak",
    client_id="portal-academico",
    client_secret=os.environ["OIDC_CLIENT_SECRET"],
    authorize_url=f"{issuer}/protocol/openid-connect/auth",
    access_token_url=f"{internal_oidc}/token",
    issuer=issuer,
    jwks_uri=f"{internal_oidc}/certs",
    end_session_endpoint=f"{issuer}/protocol/openid-connect/logout",
    id_token_signing_alg_values_supported=["RS256"],
    client_kwargs={
        "scope": "openid profile email",
        "code_challenge_method": "S256",
        "timeout": 5,
    },
)

with closing(sqlite3.connect(session_db)) as db, db:
    db.execute(
        """CREATE TABLE IF NOT EXISTS login_sessions (
               sid TEXT PRIMARY KEY, expires_at INTEGER NOT NULL,
               user_data TEXT NOT NULL, id_token TEXT NOT NULL
           )"""
    )


@app.before_request
def load_user():
    g.user = None
    sid = session.get("sid")
    if not sid:
        return

    with closing(sqlite3.connect(session_db)) as db:
        row = db.execute(
            "SELECT user_data FROM login_sessions WHERE sid = ? AND expires_at > ?",
            (sid, int(time())),
        ).fetchone()
    if row:
        g.user = json.loads(row[0])
    else:
        session.clear()


@app.after_request
def protect_responses(response):
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'self'; base-uri 'none'; "
        f"form-action 'self' {keycloak_url}; frame-ancestors 'none'"
    )
    return response


@app.get("/")
def home():
    return render_template("home.html", closed=request.args.get("sesion") == "cerrada")


@app.get("/entrar")
def sign_in():
    if g.user:
        return redirect(url_for("panel"))
    return keycloak.authorize_redirect(f"{app_url}/oidc/callback", ui_locales="es")


@app.get("/oidc/callback")
def callback():
    try:
        token = keycloak.authorize_access_token()
    except (AuthlibBaseError, JoseError, RequestException) as error:
        app.logger.warning("Inicio de sesión de Keycloak: %s", type(error).__name__)
        return render_template("message.html", kind="login_error"), 400

    claims = token.get("userinfo")
    id_token = token.get("id_token")
    if not claims or not claims.get("sub") or not id_token:
        return render_template("message.html", kind="login_error"), 400

    roles = claims.get("portal_roles", [])
    user = {
        "name": claims.get("name") or claims.get("preferred_username") or "Usuario",
        "email": claims.get("email", ""),
        "roles": [role for role in ("estudiante", "coordinador") if role in roles]
        if isinstance(roles, list)
        else [],
    }
    sid = token_urlsafe(32)
    now = int(time())
    with closing(sqlite3.connect(session_db)) as db:
        with db:
            db.execute("DELETE FROM login_sessions WHERE expires_at <= ?", (now,))
        with db:
            db.execute(
                "INSERT INTO login_sessions VALUES (?, ?, ?, ?)",
                (sid, now + session_duration, json.dumps(user), id_token),
            )
    session.clear()
    session["sid"] = sid
    session["csrf"] = token_urlsafe(32)
    return redirect(url_for("panel"), code=303)


@app.get("/panel")
def panel():
    if not g.user:
        return redirect(url_for("sign_in"))
    return render_template("panel.html")


@app.get("/coordinacion")
def coordination():
    if not g.user:
        return redirect(url_for("sign_in"))
    if "coordinador" not in g.user["roles"]:
        return render_template("message.html", kind="forbidden"), 403
    return render_template("coordination.html")


@app.post("/salir")
def sign_out():
    if not g.user:
        return redirect(url_for("home"), code=303)
    if not compare_digest(
        request.form.get("csrf", "").encode(), session["csrf"].encode()
    ):
        abort(400)

    sid = session["sid"]
    with closing(sqlite3.connect(session_db)) as db, db:
        row = db.execute(
            "DELETE FROM login_sessions WHERE sid = ? RETURNING id_token", (sid,)
        ).fetchone()
    session.clear()
    if not row:
        return redirect(url_for("home"), code=303)
    response = keycloak.logout_redirect(
        post_logout_redirect_uri=f"{app_url}/sesion-cerrada",
        id_token_hint=row[0],
        client_id="portal-academico",
        ui_locales="es",
    )
    response.status_code = 303
    return response


@app.get("/sesion-cerrada")
def signed_out():
    try:
        keycloak.validate_logout_response()
    except AuthlibBaseError:
        return redirect(url_for("home"))
    session.clear()
    return redirect(url_for("home", sesion="cerrada"))


@app.get("/salud")
def health():
    return {"estado": "ok"}
