"""Healthcheck del contenedor y uid con el que escribe.

Un `data/` o `logs/` de otro uid dejaba el escáner `healthy` mientras reportes y
SQLite fallaban con `PermissionError` (del 7 al 22-dic-2026). El healthcheck
ahora también prueba escritura y el Dockerfile usa el uid 10000 (hermes del host).
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from scripts import healthcheck

RAIZ = Path(__file__).resolve().parent.parent


class _Respuesta:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _url_ok(monkeypatch):
    monkeypatch.setattr(healthcheck.urllib.request, "urlopen", lambda *a, **k: _Respuesta())


def test_puede_escribir_en_directorio_temporal(tmp_path):
    assert healthcheck.puede_escribir(str(tmp_path)) is True


@pytest.mark.skipif(os.geteuid() == 0, reason="root escribe aunque el directorio sea 0555")
def test_no_puede_escribir_en_directorio_de_solo_lectura(tmp_path):
    carpeta = tmp_path / "solo_lectura"
    carpeta.mkdir()
    carpeta.chmod(0o555)
    try:
        assert healthcheck.puede_escribir(str(carpeta)) is False
    finally:
        carpeta.chmod(0o755)


def test_main_ok_si_responde_y_se_escribe(monkeypatch, tmp_path):
    _url_ok(monkeypatch)
    monkeypatch.setattr(healthcheck, "DIRECTORIOS", (str(tmp_path),))
    assert healthcheck.main() == 0


def test_main_falla_si_no_se_puede_escribir(monkeypatch, tmp_path):
    _url_ok(monkeypatch)
    monkeypatch.setattr(healthcheck, "DIRECTORIOS", (str(tmp_path),))
    monkeypatch.setattr(healthcheck, "puede_escribir", lambda carpeta: False)
    assert healthcheck.main() == 1


def test_main_falla_si_la_api_no_responde(monkeypatch):
    def falla(*args, **kwargs):
        raise OSError("conexión rechazada")

    monkeypatch.setattr(healthcheck.urllib.request, "urlopen", falla)
    assert healthcheck.main() == 1


def test_dockerfile_usa_el_uid_del_dueno_del_repo_y_el_healthcheck_nuevo():
    dockerfile = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    linea_usuario = next(l for l in dockerfile.splitlines() if "useradd" in l)
    assert "--uid 10000 " in linea_usuario, "el contenedor debe escribir con el uid del dueño (10000)"
    assert 'CMD ["python", "scripts/healthcheck.py"]' in dockerfile
    assert "scripts/healthcheck.py" in dockerfile
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "uid **10000**" in readme
