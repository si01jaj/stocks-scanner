"""Healthcheck del contenedor: la API responde y se puede escribir en data/ y logs/.

El HEALTHCHECK anterior sólo miraba `/api/status`: con `data/` o `logs/` de otro
uid (el dueño del repo en el host tras un `chown`) el contenedor seguía `healthy`
mientras los reportes y la SQLite fallaban con `PermissionError` — pasó del 7 al
22 de diciembre de 2026 sin que el healthcheck ni Uptime Kuma lo vieran. Ahora
un directorio sin permiso de escritura pone el contenedor `unhealthy`.
"""
from __future__ import annotations

import os
import sys
import tempfile
import urllib.request

URL = os.environ.get("SCANNER_HEALTH_URL", "http://127.0.0.1:8080/api/status")
DIRECTORIOS = ("/app/data", "/app/logs")


def puede_escribir(carpeta: str) -> bool:
    """Crea y borra un temporal en `carpeta`; False si el sistema no deja."""
    try:
        with tempfile.NamedTemporaryFile(dir=carpeta, prefix=".health-"):
            return True
    except OSError:
        return False


def main() -> int:
    try:
        with urllib.request.urlopen(URL, timeout=3) as respuesta:
            if respuesta.status != 200:
                print(f"/api/status devolvió {respuesta.status}")
                return 1
    except Exception as e:  # el healthcheck informa de cualquier fallo de red
        print(f"/api/status no responde: {e}")
        return 1

    sin_escritura = [d for d in DIRECTORIOS if not puede_escribir(d)]
    if sin_escritura:
        print("sin permiso de escritura en: " + ", ".join(sin_escritura))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
