"""Configuración de las APIs que el motor usa **de verdad**.

Declara solo las que el código consulta: Yahoo/yfinance (precios), Finnhub (insider,
consenso y noticias), StockTwits y ApeWisdom (fuentes sociales) y TradingView
(consenso técnico). Del catálogo que vivía aquí —Polygon, Alpha Vantage, FMP, Alpaca,
SEC EDGAR, Mboum, Quiver, Seeking Alpha— no queda nada: pertenecía a la capa de
llamadas con cadenas de fallback (`api_caller`) y al contador de cuotas
(`usage_tracker`), que se retiraron al no tener consumidores.

Uso:
    from scripts.api_config import load_config, get_api_key, is_api_available
"""
import json
import os
from datetime import datetime

_project_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DEFAULT_CONFIG_PATH = os.path.join(_project_root, "config", "api_keys.json")
LOGS_DIR = os.path.join(_project_root, "logs")

# ─── REGISTRO ────────────────────────────────────────────────
# `requires_key` e `key_env_var` son lo único que lee el código; el nombre es para
# los mensajes. Añadir una API aquí sin consumidor solo engorda el fichero.
API_REGISTRY = {
    "yfinance": {
        "name": "Yahoo Finance (yfinance)",
        "requires_key": False,
    },
    "finnhub": {
        "name": "Finnhub",
        "requires_key": True,
        "key_env_var": "FINNHUB_API_KEY",
        "key_url": "https://finnhub.io/register",
    },
    "stocktwits": {
        "name": "StockTwits",
        "requires_key": False,
    },
    "apewisdom": {
        "name": "ApeWisdom (Reddit)",
        "requires_key": False,
    },
    "tradingview": {
        "name": "TradingView (tradingview-ta)",
        "requires_key": False,
    },
}


# ─── FICHERO ─────────────────────────────────────────────────
def ensure_dirs():
    """Crea los directorios que la configuración necesita."""
    os.makedirs(os.path.dirname(DEFAULT_CONFIG_PATH), exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)


def _read_config_file():
    """Lee el JSON de configuración. Propaga JSONDecodeError si está corrupto."""
    with open(DEFAULT_CONFIG_PATH) as f:
        return json.load(f)


def init_config(force=False):
    """Crea el fichero de configuración con las claves a None si no existe.

    Si existe y no es JSON válido devuelve `{}` sin tocarlo: la recuperación la
    hace `load_config`. Antes esta función llamaba a `load_config`, que ante un
    JSON inválido volvía a llamar aquí: recursión infinita con la config corrupta.
    """
    ensure_dirs()
    if os.path.exists(DEFAULT_CONFIG_PATH) and not force:
        try:
            return _read_config_file()
        except (json.JSONDecodeError, ValueError):
            return {}
    config = {
        api_id: {"key": None, "enabled": not meta.get("requires_key", False)}
        for api_id, meta in API_REGISTRY.items()
    }
    with open(DEFAULT_CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)
    return config


def load_config():
    """Lee la configuración; si está corrupta la aparta y la regenera.

    El fichero roto no se sobrescribe a ciegas: se renombra a
    `.corrupt-<timestamp>` por si tenía claves dentro.
    """
    if not os.path.exists(DEFAULT_CONFIG_PATH):
        return init_config()
    try:
        return _read_config_file()
    except (json.JSONDecodeError, ValueError):
        backup = f"{DEFAULT_CONFIG_PATH}.corrupt-{datetime.now().strftime('%Y%m%dT%H%M%S')}"
        try:
            os.replace(DEFAULT_CONFIG_PATH, backup)
            print(
                f"AVISO: {DEFAULT_CONFIG_PATH} no era JSON válido. "
                f"Se ha movido a {backup} y se ha regenerado la configuración."
            )
        except OSError:
            print(f"AVISO: {DEFAULT_CONFIG_PATH} no era JSON válido y no se pudo respaldar.")
        return init_config(force=True)


# ─── CONSULTAS ───────────────────────────────────────────────
def get_api_key(api_id, config=None):
    """Clave de ESA api: primero el fichero, luego la variable de entorno.

    Devuelve None (no cadena vacía) cuando no hay clave. Regresión que cubre: el
    enriquecimiento cogía «la primera clave de más de 10 caracteres» del fichero y
    podía enviar la de otro proveedor a finnhub.io.
    """
    if config is None:
        config = load_config()
    entry = config.get(api_id, {})
    key = entry.get("key") if isinstance(entry, dict) else None
    if key and str(key).strip():
        return key
    env_var = API_REGISTRY.get(api_id, {}).get("key_env_var", "")
    if env_var:
        return os.environ.get(env_var) or None
    return None


def is_api_available(api_id, config=None):
    """Disponible = habilitada en el fichero y con clave si la exige.

    El campo `enabled` se ignoraba antes: una API deshabilitada con clave seguía
    contando como disponible.
    """
    if config is None:
        config = load_config()
    entry = config.get(api_id, {})
    if isinstance(entry, dict) and entry.get("enabled") is False:
        return False
    meta = API_REGISTRY.get(api_id, {})
    if not meta.get("requires_key", True):
        return True
    key = get_api_key(api_id, config)
    return bool(key and key.strip())
