"""Validador de licenca — porta Python do FirebaseLicenseManager do app VPN.

Usa a MESMA RTDB: vmteamnew-default-rtdb.firebaseio.com / usuariosT
Nao altera arquivos do projeto Android.
"""
import datetime as _dt
import re
import time

import requests

DATABASE_URL = "https://vmteamnew-default-rtdb.firebaseio.com/"
MILLIS_PER_DAY = 86400000
DEFAULT_LICENSE_DAYS = 9
MAINTENANCE_PATHS = (
    "Manutencaolag.json",
    "config/manutencaoM/status.json",
    "manutencaoM/0/status.json",
    "config/manutencaoM/0/status.json",
    "config/ManutencaoM/0/status.json",
)
ACTIVE_STATUS = {
    "ativo", "ativa", "ativado", "ativada", "active", "true", "1",
    "valid", "valido", "válido", "valida", "válida", "liberado",
    "liberada", "enabled",
}
TRUE_WORDS = {
    "true", "1", "sim", "yes", "on", "ativo", "ativa", "enabled",
    "manutencao", "manutenção", "maintenance",
}


def _text(v):
    return "" if v is None else str(v)


def _blank(v):
    return not _text(v).strip()


def _get(path, params=None):
    r = requests.get(DATABASE_URL + path, params=params or {}, timeout=(10, 15))
    r.raise_for_status()
    try:
        data = r.json()
    except ValueError:
        data = None
    return data, r.headers.get("ETag", "")


def _patch(path, payload, etag):
    headers = {"Content-Type": "application/json"}
    if etag:
        headers["If-Match"] = etag
    r = requests.patch(DATABASE_URL + path, json=payload, headers=headers,
                       timeout=(10, 15))
    if r.status_code == 412:
        return False
    r.raise_for_status()
    return True


def _flatten(node, path, out, depth=0):
    """Encontra registros que tenham campo 'key' em qualquer profundidade."""
    if depth > 8:
        return
    if isinstance(node, dict):
        if "key" in node:
            out.append((path, node))
            return
        for k, v in node.items():
            _flatten(v, (path + "/" + str(k)).strip("/"), out, depth + 1)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _flatten(v, (path + "/" + str(i)).strip("/"), out, depth + 1)


def _truthy_maintenance(value, depth=0):
    if value is None or depth > 6:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, dict):
        for key in ("status", "Manutencao", "manutencao", "maintenance", "enabled"):
            if key in value and _truthy_maintenance(value[key], depth + 1):
                return True
        return False
    if isinstance(value, list):
        return any(_truthy_maintenance(v, depth + 1) for v in value)
    return _text(value).strip().lower() in TRUE_WORDS


def maintenance_active():
    try:
        for path in MAINTENANCE_PATHS:
            data, _ = _get(path)
            if _truthy_maintenance(data):
                return True
    except Exception:
        pass
    return False


def _parse_number(v, fallback=0):
    try:
        return int(float(_text(v).strip()))
    except (TypeError, ValueError):
        return fallback


def _parse_expiry(value):
    """Converte o campo de validade para epoch em MILISEGUNDOS."""
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        n = int(value)
        return n * 1000 if 0 < n < 100000000000 else n
    text = _text(value).strip()
    if not text or text == "0":
        return 0
    if re.fullmatch(r"-?\d+", text):
        n = int(text)
        return n * 1000 if 0 < n < 100000000000 else n
    # ISO 8601
    iso = text.replace("Z", "+00:00")
    try:
        d = _dt.datetime.fromisoformat(iso)
        if d.tzinfo is None:
            d = d.replace(tzinfo=_dt.timezone.utc)
        return int(d.timestamp() * 1000)
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            d = _dt.datetime.strptime(text, fmt).replace(tzinfo=_dt.timezone.utc)
            return int(d.timestamp() * 1000) + MILLIS_PER_DAY - 1
        except ValueError:
            continue
    return 0


def _is_any_device(record):
    return (_text(record.get("dispositivos")).strip().lower() == "livre"
            or _text(record.get("device")).strip().lower() == "livre")


def _bound_device(record):
    d = _text(record.get("device")).strip()
    if d:
        return d
    legacy = _text(record.get("dispositivos")).strip()
    return "" if legacy.isdigit() else legacy


def _calculate_expiry(record, now_ms):
    validity = record.get("validade")
    days = _parse_number(validity)
    legacy_expiry = _parse_expiry(record.get("expiresAt"))
    legacy_days = _parse_number(record.get("days"))
    no_expiry = _blank(validity) or _text(validity).strip() == "0"
    assign_default = days <= 0 and no_expiry and legacy_expiry <= 0 and legacy_days <= 0
    if days <= 0 and no_expiry and not assign_default:
        days = legacy_days
    elif assign_default:
        days = DEFAULT_LICENSE_DAYS
    if 0 < days <= 36500:
        start = _parse_expiry(record.get("inicio"))
        if start <= 0:
            start = now_ms
        return start + days * MILLIS_PER_DAY, start, days
    expiry = _parse_expiry(validity)
    if expiry <= 0:
        expiry = legacy_expiry
    return expiry, 0, 0


def denied(code, message):
    return {"valid": False, "code": code, "message": message,
            "record_id": "", "expiry": 0, "remaining": 0}


def validate_license(key, device):
    """Retorna dict com valid/message/expiry/remaining/record_id."""
    key = (key or "").strip()
    device = (device or "").strip()
    if not key:
        return denied("EMPTY_KEY", "Informe sua key de acesso.")
    if not device:
        return denied("DEVICE_ID", "Nao foi possivel identificar este navegador.")

    try:
        if maintenance_active():
            return denied("MAINTENANCE", "O sistema esta em manutencao. Tente mais tarde.")

        collection, _ = _get("usuariosT.json")
        if not isinstance(collection, dict):
            return denied("INVALID_KEY", "Essa key nao esta cadastrada.")

        matches = []
        _flatten(collection, "usuariosT", matches)
        matches = [m for m in matches if _text(m[1].get("key")).strip() == key]
        if not matches:
            return denied("INVALID_KEY", "Essa key nao esta cadastrada.")
        if len(matches) > 1:
            return denied("DUPLICATE_KEY", "Key duplicada no cadastro. Fale com o administrador.")

        path, record = matches[0]
        record_id = path.rsplit("/", 1)[-1]

        status = _text(record.get("status")).strip().lower()
        first_activation = not status
        if not first_activation and status not in ACTIVE_STATUS:
            return denied("KEY_DISABLED", "Esta licenca esta desativada.")

        any_device = _is_any_device(record)
        bound = "" if any_device else _bound_device(record)
        if not any_device and bound and bound != device:
            return denied("DEVICE_MISMATCH", "Esta key ja esta vinculada a outro dispositivo.")

        # Tenta reler com ETag para evitar condicoes de corrida
        try:
            fresh, etag = _get(path + ".json")
        except Exception:
            fresh, etag = record, ""
        if isinstance(fresh, dict):
            record = fresh
            if _text(record.get("key")).strip() != key:
                return denied("INVALID_KEY", "Key nao encontrada.")

        now_ms = int(time.time() * 1000)
        expiry, start, days = _calculate_expiry(record, now_ms)
        if expiry <= 0:
            return denied("INVALID_EXPIRY", "A validade cadastrada nao foi reconhecida.")
        if expiry <= now_ms:
            return denied("KEY_EXPIRED", "A validade desta key expirou.")

        # Ativacao: replica o comportamento do app (grava inicio/status/device)
        patch = {}
        if first_activation:
            patch["status"] = "ativado"
        if start and _blank(record.get("inicio")):
            patch["inicio"] = start
        if not any_device:
            if _blank(record.get("device")):
                patch["device"] = device
            if _blank(record.get("dispositivos")):
                patch["dispositivos"] = device
        if _blank(record.get("uid")):
            patch["uid"] = record_id
        if days and no_expiry_flag(record):
            patch["validade"] = str(days)
        if patch and etag:
            try:
                _patch(path + ".json", patch, etag)
            except Exception:
                pass  # nao bloqueia o login por falha de escrita

        remaining = max(0, (expiry - now_ms) // 1000)
        return {
            "valid": True,
            "code": "AUTHORIZED",
            "message": "Acesso autorizado.",
            "record_id": record_id,
            "expiry": expiry,
            "remaining": remaining,
            "device": device,
        }
    except requests.RequestException as e:
        return denied("NETWORK_ERROR", "Falha ao consultar as licencas: %s" % e)
    except Exception as e:  # pratica: nunca derruba o site por causa da RTDB
        return denied("DATA_ERROR", "Falha ao validar a key: %s" % e)


def no_expiry_flag(record):
    v = record.get("validade")
    return _blank(v) or _text(v).strip() == "0"
