"""Geracao de link/subscription VLESS — mesmo formato usado pelo core do app.

Configure via variaveis de ambiente (ou .env):
  VLESS_SERVER_IP, VLESS_PORT, VLESS_UUID, VLESS_SNI,
  VLESS_HOST, VLESS_WS_PATH, VLESS_NAME
"""
import base64
import os
import urllib.parse


def settings():
    return {
        "server": os.environ.get("VLESS_SERVER_IP", ""),
        "port": int(os.environ.get("VLESS_PORT", "443") or 443),
        "uuid": os.environ.get("VLESS_UUID", ""),
        "sni": os.environ.get("VLESS_SNI", ""),
        "host": os.environ.get("VLESS_HOST", ""),
        "path": os.environ.get("VLESS_WS_PATH", "/"),
        "name": os.environ.get("VLESS_NAME", "JHX CHEATS"),
    }


def configured():
    s = settings()
    return bool(s["server"] and s["uuid"] and s["sni"] and s["host"] and s["path"])


def build_link(remark=None):
    s = settings()
    if not configured():
        return ""
    params = {
        "encryption": "none",
        "security": "tls",
        "sni": s["sni"],
        "host": s["host"],
        "type": "ws",
        "path": s["path"],
        "flow": "",
    }
    query = urllib.parse.urlencode([(k, v) for k, v in params.items() if v != ""])
    name = urllib.parse.quote(remark or s["name"])
    return "vless://%s@%s:%d?%s#%s" % (s["uuid"], s["server"], s["port"], query, name)


def build_subscription(remark=None):
    """Subscription em base64 — importavel em Hiddify/v2rayNG/Clash."""
    link = build_link(remark)
    if not link:
        return ""
    return base64.b64encode(link.encode("utf-8")).decode("ascii")


def public_config():
    """Config sem segredos para exibir no painel (UUID maskado)."""
    s = settings()
    uuid = s["uuid"]
    masked = (uuid[:8] + "••••" + uuid[-4:]) if len(uuid) > 14 else ("••••" if uuid else "")
    return {
        "server": s["server"],
        "port": s["port"],
        "uuid": masked,
        "sni": s["sni"],
        "host": s["host"],
        "path": s["path"],
        "remark": s["name"],
        "configured": configured(),
    }
