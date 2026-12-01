"""JHX CHEATS — painel web (Python/Flask).

Porta do sistema de login do app VPN: valida key no MESMO Firebase RTDB e
entrega a configuracao VLESS para importar no cliente (Hiddify/v2rayNG).

IMPORTANTE: um site NAO abre tunel VPN no navegador. Este painel faz o papel
do "user page" do Hiddify Manager: login, sessao, config/subscription e QR.
"""
import base64
import datetime as dt
import hashlib
import hmac
import io
import os
import secrets

from flask import (Flask, abort, jsonify, make_response, redirect,
                   render_template, request, session, url_for)

import license as lic
import vless

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "jhx-dev-secret-change-me")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def device_id():
    dev = request.cookies.get("jhx_device")
    if not dev:
        dev = secrets.token_hex(16)
    return dev


def sign_token(key):
    payload = base64.urlsafe_b64encode(key.encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(app.secret_key.encode("utf-8"), payload.encode("ascii"),
                   hashlib.sha256).hexdigest()[:20]
    return payload + "." + sig


def unsign_token(token):
    try:
        payload, sig = token.split(".", 1)
        expected = hmac.new(app.secret_key.encode("utf-8"), payload.encode("ascii"),
                            hashlib.sha256).hexdigest()[:20]
        if not hmac.compare_digest(sig, expected):
            return None
        pad = "=" * (-len(payload) % 4)
        return base64.urlsafe_b64decode(payload + pad).decode("utf-8")
    except Exception:
        return None


def fmt_remaining(seconds):
    if seconds <= 0:
        return "expirado"
    d, rem = divmod(int(seconds), 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return "%dd %dh %dm" % (d, h, m)
    return "%dh %dm" % (h, m)


def fmt_date(ms):
    try:
        return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    except Exception:
        return "-"


def qr_data_uri(text):
    try:
        import qrcode
        img = qrcode.make(text)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""


@app.route("/")
def index():
    if session.get("lic"):
        return redirect(url_for("dashboard"))
    return render_template("login.html",
                           app_name=os.environ.get("APP_NAME", "JHX CHEATS"),
                           error=request.args.get("error", ""))


@app.route("/login", methods=["POST"])
def login():
    key = (request.form.get("key") or "").strip()
    result = lic.validate_license(key, device_id())
    if not result["valid"]:
        return render_template("login.html",
                               app_name=os.environ.get("APP_NAME", "JHX CHEATS"),
                               error=result["message"], key=key), 401
    session["lic"] = result
    session["token"] = sign_token(key)
    resp = make_response(redirect(url_for("dashboard")))
    resp.set_cookie("jhx_device", device_id(), max_age=365 * 86400,
                    httponly=True, samesite="Lax")
    return resp


@app.route("/web-login")
def web_login():
    """Login automatico chamado pelo app VPN: /web-login?key=XXXX"""
    key = (request.args.get("key") or "").strip()
    if not key:
        return redirect(url_for("index", error="Informe a key no app."))
    result = lic.validate_license(key, device_id())
    if not result["valid"]:
        return redirect(url_for("index", error=result["message"]))
    session["lic"] = result
    session["token"] = sign_token(key)
    resp = make_response(redirect(url_for("dashboard")))
    resp.set_cookie("jhx_device", device_id(), max_age=365 * 86400,
                    httponly=True, samesite="Lax")
    return resp


@app.route("/dashboard")
def dashboard():
    lic_data = session.get("lic")
    if not lic_data:
        return redirect(url_for("index"))
    token = session.get("token", "")
    link = vless.build_link(lic_data.get("record_id") or "JHX")
    sub = vless.build_subscription(lic_data.get("record_id") or "JHX")
    return render_template(
        "dashboard.html",
        app_name=os.environ.get("APP_NAME", "JHX CHEATS"),
        lic=lic_data,
        remaining=fmt_remaining(lic_data.get("remaining", 0)),
        expiry_date=fmt_date(lic_data.get("expiry", 0)),
        config=vless.public_config(),
        link=link,
        sub_url=url_for("subscription", token=token, _external=True) if token else "",
        qr=qr_data_uri(link) if link else "",
    )


@app.route("/api/status")
def api_status():
    lic_data = session.get("lic")
    if not lic_data:
        return jsonify({"authorized": False}), 401
    return jsonify({
        "authorized": True,
        "record_id": lic_data.get("record_id"),
        "expiry": lic_data.get("expiry"),
        "remaining": lic_data.get("remaining"),
        "vless_configured": vless.configured(),
    })


@app.route("/sub/<token>")
def subscription(token):
    key = unsign_token(token)
    if not key:
        abort(404)
    result = lic.validate_license(key, "web-sub")
    if not result["valid"]:
        abort(403)
    sub = vless.build_subscription(result.get("record_id") or "JHX")
    if not sub:
        abort(503)
    return sub + "\n", 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG", "0") == "1")
