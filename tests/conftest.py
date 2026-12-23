import shutil
import socket

import pytest

from radar import config, db, web


@pytest.fixture
def base(tmp_path, monkeypatch):
    """Base SQLite temporal: ningún test toca tu base real."""
    monkeypatch.setenv("RADAR_DB", str(tmp_path / "radar.db"))
    db.init_db()
    return tmp_path / "radar.db"


@pytest.fixture
def panel(tmp_path, monkeypatch):
    """Cliente de Flask que lee y escribe un config.json y un .env temporales."""
    cfg_tmp = tmp_path / "config.json"
    shutil.copy(config.CONFIG_PATH, cfg_tmp)
    monkeypatch.setattr(config, "CONFIG_PATH", cfg_tmp)
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setenv("RADAR_DB", str(tmp_path / "radar.db"))
    db.init_db()
    # setenv registra el valor original para que save_env_value no deje restos entre tests
    for var in ("RADAR_DESTINATARIO", "GMAIL_USER", "GMAIL_APP_PASSWORD"):
        monkeypatch.setenv(var, "")
    web.app.config["TESTING"] = True
    return web.app.test_client(), cfg_tmp, tmp_path / ".env"


@pytest.fixture(autouse=True)
def sin_internet(monkeypatch):
    """Ningún test puede salir a internet: un pedido real falla en vez de pegarle a un portal, a Gemini o a CallMeBot."""

    def bloqueado(*args, **kwargs):
        raise RuntimeError("Los tests no pueden hacer pedidos a internet: simulá la respuesta con un mock.")

    monkeypatch.setattr(socket.socket, "connect", bloqueado)
    monkeypatch.setattr(socket.socket, "connect_ex", bloqueado)
    monkeypatch.setattr(socket, "getaddrinfo", bloqueado)


@pytest.fixture(autouse=True)
def aislar_datos_reales(tmp_path, monkeypatch):
    """Por defecto ningún test toca tu base ni tu estado de la nube: usan archivos temporales.

    Los tests que necesitan su propia base (`base`) la pisan; esto cubre a los que se olvidan de pedirla.
    """
    monkeypatch.setenv("RADAR_DB", str(tmp_path / "aislada.db"))
    monkeypatch.setenv("RADAR_ESTADO", str(tmp_path / "aislado" / "notificados.json"))
    monkeypatch.delenv("CANDIDATO_NOMBRE", raising=False)  # el .env real puede traer el nombre
    for tipo in ("", "_DATOS", "_FUNCIONAL", "_SOPORTE"):  # ni dónde están tus CV
        monkeypatch.delenv(f"CANDIDATO_CV_PDF{tipo}", raising=False)
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / "sin_env" / ".env")  # se relee para buscarlos
    # Ni tu clave de Gemini: sin ella la IA queda apagada, como en CI. Los tests que la usan la simulan.
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    # Nunca tu perfil/cv.md (como en la nube, donde no existe): el contacto y el CV salen de cada test.
    monkeypatch.setattr(config, "CV_PATH", tmp_path / "sin_cv" / "cv.md")
    # Nunca tu perfil/candidato.json: los tests usan la candidata ficticia del ejemplo versionado.
    monkeypatch.setattr(config, "CANDIDATO_PATH", config.CANDIDATO_EJEMPLO)
    monkeypatch.delenv("RADAR_CANDIDATO_JSON", raising=False)
    # Ni tu perfil/respuestas.md: cada test escribe el suyo.
    monkeypatch.setattr(config, "RESPUESTAS_PATH", tmp_path / "sin_respuestas" / "respuestas.md")
