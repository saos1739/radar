"""El registro de una búsqueda no muestra links ni títulos de avisos: en la nube queda guardado en GitHub."""

import pytest

from radar import db, runner
from radar.util import sin_links
from tests.fuentes_falsas import fuente_con_avisos, sin_texto


class TestLogSinLinks:
    @pytest.mark.parametrize("texto, esperado", [
        ("404 Client Error: Not Found for url: https://ar.talent.com/view?id=abc", "404 Client Error: Not Found for url: (link)"),
        ("Talent.com detalle (https://ar.talent.com/view?id=abc): sin respuesta", "Talent.com detalle ((link)): sin respuesta"),
        ("HTTPSConnectionPool(host='ar.talent.com', port=443): Max retries exceeded with url: /view?id=abc (Caused by X)",
         "HTTPSConnectionPool(host='ar.talent.com', port=443): Max retries exceeded with url: (link) (Caused by X)"),
        ("Bumeran: 33 vistas, 30 nuevas.", "Bumeran: 33 vistas, 30 nuevas."),
    ])
    def test_saca_los_links_y_deja_el_motivo(self, texto, esperado):
        assert sin_links(texto) == esperado

    @pytest.fixture
    def buscar(self, base, monkeypatch):
        monkeypatch.setattr(runner, "pause", lambda cfg: None)
        monkeypatch.setattr(runner.ai, "available", lambda: False)

        def _buscar(clase):
            monkeypatch.setattr(runner, "ALL_SOURCES", {"a": clase})
            runner.run_search("prueba", fuentes=["a"])

        return _buscar

    def test_un_aviso_que_falla_no_deja_su_link_en_el_log(self, buscar, capsys):
        clase = fuente_con_avisos([sin_texto("1")], {})

        def falla(self, job):
            raise RuntimeError(f"404 Not Found for url: {job['url']}")

        clase.fetch_detail = falla
        buscar(clase)
        salida = "".join(capsys.readouterr())
        assert "detalle no disponible: 404 Not Found" in salida and "example.com" not in salida

    def test_un_aviso_que_no_se_puede_guardar_no_deja_su_titulo_en_el_log(self, buscar, capsys, monkeypatch):
        monkeypatch.setattr(db, "guardar_detalle", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("base ocupada")))
        buscar(fuente_con_avisos([sin_texto("1", "Desarrollador Ficticio Jr")], {"1": "React y Node.js."}))
        salida = "".join(capsys.readouterr())
        assert "base ocupada" in salida and "Ficticio" not in salida

    def test_un_portal_que_se_cae_no_deja_links_en_el_traceback(self, buscar, capsys):
        clase = fuente_con_avisos([], {})

        def falla(self):
            raise RuntimeError("500 Server Error for url: https://example.com/buscar")
            yield

        clase.search = falla
        buscar(clase)
        salida = "".join(capsys.readouterr())
        assert "Traceback" in salida and "500 Server Error" in salida and "example.com" not in salida
