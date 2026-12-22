"""El acceso directo «Postularme»: abre el panel real en «Hoy», lo prende si está apagado y reinicia sólo el suyo."""

import _socket
import json
import runpy
import socket
import subprocess
from pathlib import Path

import pytest

from radar import acceso, ai, db, version, web
from tests.helpers import guardar

RAIZ = Path(__file__).resolve().parent.parent
PANEL = {"pid": 111, "nombre": "python.exe", "comando": r'"X:\venv\Scripts\python.exe" -m radar panel --no-browser'}


class Escena:
    """El mundo que ve el acceso: qué responde el panel, quién usa el puerto y qué se hizo."""

    def __init__(self, monkeypatch, respuestas, proceso=None):
        self.respuestas, self.proceso, self.hechos = list(respuestas), proceso, []
        monkeypatch.setattr(acceso, "consultar", self._consultar)
        monkeypatch.setattr(acceso, "quien_escucha", lambda: self.proceso)
        monkeypatch.setattr(acceso, "cerrar", self._cerrar)
        monkeypatch.setattr(acceso, "encender", lambda: self.hechos.append("encender") or Lanzador())
        monkeypatch.setattr(acceso, "avisar", lambda texto, **_: self.hechos.append(("aviso", texto)))
        monkeypatch.setattr(acceso.webbrowser, "open", lambda url: self.hechos.append(url))
        monkeypatch.setattr(acceso.version, "huella_codigo", lambda: "nueva")
        monkeypatch.setattr(acceso.time, "sleep", lambda s: None)

    def _consultar(self):
        return self.respuestas.pop(0) if len(self.respuestas) > 1 else self.respuestas[0]

    def _cerrar(self, pid):
        self.hechos.append(("cerrar", pid))
        self.proceso = None


class Lanzador:
    """El proceso que prende el panel; `codigo` es con qué terminó (None: sigue)."""

    def __init__(self, codigo=None):
        self.codigo = codigo

    def poll(self):
        return self.codigo


HOY = "http://127.0.0.1:5050/hoy"
AL_DIA = {"app": acceso.APP, "huella": "nueva", "preparando": False}
VIEJO = {"app": acceso.APP, "huella": "vieja", "preparando": False}


class TestAbrir:
    def test_apagado_lo_prende_espera_y_abre_hoy(self, monkeypatch):
        e = Escena(monkeypatch, [None, None, None, AL_DIA])
        acceso.abrir()
        assert e.hechos == ["encender", HOY]

    def test_abierto_y_al_dia_usa_ese(self, monkeypatch):
        e = Escena(monkeypatch, [AL_DIA], PANEL)
        acceso.abrir()
        assert e.hechos == [HOY]

    @pytest.mark.parametrize("respuesta", [VIEJO, {}], ids=["otra huella", "sin /api/version"])
    def test_con_codigo_viejo_reinicia_solo_ese_proceso(self, monkeypatch, respuesta):
        e = Escena(monkeypatch, [respuesta, AL_DIA], PANEL)
        acceso.abrir()
        assert e.hechos == [("cerrar", 111), "encender", HOY]

    def test_un_panel_colgado_tambien_se_reinicia(self, monkeypatch):
        e = Escena(monkeypatch, [None, AL_DIA], PANEL)
        acceso.abrir()
        assert e.hechos == [("cerrar", 111), "encender", HOY]

    def test_no_corta_una_preparacion_en_curso(self, monkeypatch):
        """n8n la dispara a las 10:30: con código viejo se abre como está y se reinicia la próxima vez."""
        e = Escena(monkeypatch, [{**VIEJO, "preparando": True}], PANEL)
        acceso.abrir()
        assert e.hechos[0][0] == "aviso" and e.hechos[1:] == [HOY]

    def test_puerto_ocupado_por_otro_programa(self, monkeypatch):
        e = Escena(monkeypatch, [{}], {"pid": 222, "nombre": "otro.exe", "comando": "otro.exe --puerto 5050"})
        with pytest.raises(acceso.Falla, match=r"5050.*otro\.exe"):
            acceso.abrir()
        assert e.hechos == []

    def test_si_el_lanzador_falla_lo_dice(self, monkeypatch, tmp_path):
        Escena(monkeypatch, [None])
        registro = tmp_path / "postularme.log"
        registro.write_text("ERROR: No encontre Python 3.12", encoding="utf-8")
        monkeypatch.setattr(acceso, "registro", lambda: registro)
        monkeypatch.setattr(acceso, "encender", lambda: Lanzador(1))
        with pytest.raises(acceso.Falla, match="No encontre Python"):
            acceso.abrir()

    def test_si_otro_lo_prendio_antes_usa_ese(self, monkeypatch):
        """El arranque automático y el doble clic a la vez: el lanzador sale con error, pero el panel ya responde."""
        e = Escena(monkeypatch, [None, None, AL_DIA])
        monkeypatch.setattr(acceso, "encender", lambda: Lanzador(1))
        acceso.abrir()
        assert e.hechos == [HOY]

    def test_si_nunca_responde_corta_y_avisa(self, monkeypatch):
        Escena(monkeypatch, [None])
        monkeypatch.setattr(acceso, "ESPERA_SEG", 0)
        with pytest.raises(acceso.Falla, match="no respondió"):
            acceso.abrir()


class TestPiezas:
    @pytest.mark.parametrize("comando, es", [
        (PANEL["comando"], True),
        ("python -m radar", True),
        ("python -m radar panel --demo", False),  # nunca toca la demo
        ("python -m radar buscar", False),
        ("python -m radarx panel", False),
        ("node servidor.js", False),
        (None, False),
    ])
    def test_es_el_panel_real(self, comando, es):
        assert acceso.es_panel(comando) is es

    @pytest.mark.parametrize("salida, esperado", [
        (json.dumps({"pid": 5, "nombre": "x.exe", "comando": None}), {"pid": 5, "nombre": "x.exe", "comando": None}),
        ("", None),
        ("no es json", None),
    ])
    def test_quien_escucha_lee_a_powershell(self, monkeypatch, salida, esperado):
        monkeypatch.setattr(acceso.subprocess, "run",
                            lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=salida, stderr=""))
        monkeypatch.setattr(acceso, "escucha_alguien", lambda puerto: False)
        assert acceso.quien_escucha() == esperado

    def test_puerto_en_uso_sin_saber_por_quien(self, monkeypatch):
        """Un proceso de otro usuario puede no verse: igual cuenta como ocupado."""
        monkeypatch.setattr(acceso.subprocess, "run",
                            lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout="", stderr=""))
        monkeypatch.setattr(acceso, "escucha_alguien", lambda puerto: True)
        assert acceso.quien_escucha()["nombre"] == "otro programa"

    def test_escucha_alguien(self, monkeypatch):
        monkeypatch.setattr(socket.socket, "connect_ex", _socket.socket.connect_ex)  # sólo contra 127.0.0.1
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            puerto = s.getsockname()[1]
            assert acceso.escucha_alguien(puerto) is True
        assert acceso.escucha_alguien(puerto) is False

    def test_main_muestra_la_falla(self, monkeypatch):
        avisos = []
        monkeypatch.setattr(acceso, "abrir", lambda: (_ for _ in ()).throw(acceso.Falla("puerto ocupado")))
        monkeypatch.setattr(acceso, "avisar", lambda texto, **k: avisos.append(texto))
        monkeypatch.setattr(acceso, "ya_hay_otro", lambda: False)
        assert acceso.main() == 1 and avisos == ["puerto ocupado"]

    def test_dos_doble_clic_seguidos_abren_uno_solo(self, monkeypatch):
        monkeypatch.setattr(acceso, "ya_hay_otro", lambda: True)
        monkeypatch.setattr(acceso, "abrir", lambda: pytest.fail("el segundo no tiene que hacer nada"))
        assert acceso.main() == 0


class TestVersionDelPanel:
    def test_la_huella_cambia_con_el_codigo_y_las_plantillas(self, tmp_path):
        (tmp_path / "radar" / "templates").mkdir(parents=True)
        codigo, plantilla = tmp_path / "radar" / "web.py", tmp_path / "radar" / "templates" / "hoy.html"
        codigo.write_text("a = 1")
        plantilla.write_text("<p>")
        huellas = {version.huella_codigo(tmp_path)}
        codigo.write_text("a = 2")
        huellas.add(version.huella_codigo(tmp_path))
        plantilla.write_text("<b>")
        huellas.add(version.huella_codigo(tmp_path))
        assert len(huellas) == 3
        (tmp_path / "config.json").write_text("{}")  # se relee en cada búsqueda: no hace falta reiniciar
        assert version.huella_codigo(tmp_path) in huellas

    def test_el_panel_dice_con_que_codigo_arranco(self, panel, monkeypatch):
        monkeypatch.setitem(web.app.config, "HUELLA", "abc")
        assert panel[0].get("/api/version").get_json() == {"app": acceso.APP, "huella": "abc", "preparando": False}

    def test_serve_no_abre_un_segundo_panel(self, base, monkeypatch, capsys):
        """En Windows, Flask deja que dos procesos usen el mismo puerto: el segundo tiene que salir solo."""
        monkeypatch.setattr(web.acceso, "escucha_alguien", lambda puerto: True)
        monkeypatch.setattr(web.app, "run", lambda **k: pytest.fail("abrió un segundo panel"))
        monkeypatch.setattr(web.runner, "scheduler_loop", lambda: pytest.fail("arrancó un segundo programador"))
        with pytest.raises(SystemExit) as salida:
            web.serve(open_browser=False)
        assert salida.value.code == 1 and "5050" in capsys.readouterr().out


class TestAccesoLocal:
    """El archivo que se copia a la PC: funciona aunque la carpeta del proyecto (Google Drive) no esté."""

    def correr(self, monkeypatch, carpeta, reintentar):
        avisos = []
        monkeypatch.setattr("sys.argv", ["postularme.pyw", str(carpeta)])
        modulo = runpy.run_path(str(RAIZ / "scripts" / "postularme.pyw"))
        codigo = modulo["main"](preguntar=lambda texto: avisos.append(texto) or reintentar(len(avisos)))
        return codigo, avisos

    def test_sin_google_drive_avisa_y_deja_reintentar(self, monkeypatch, tmp_path):
        codigo, avisos = self.correr(monkeypatch, tmp_path / "no_montada", lambda n: n < 2)
        assert codigo == 1 and len(avisos) == 2
        assert "Google Drive" in avisos[0] and "no_montada" in avisos[0]

    def test_con_la_carpeta_usa_el_codigo_del_proyecto(self, monkeypatch):
        monkeypatch.setattr(acceso, "main", lambda: 0)
        assert self.correr(monkeypatch, RAIZ, lambda n: False) == (0, [])


class TestBotonesDeHoy:
    """Cada oferta de «Para postular hoy» trae a mano el aviso, el CV, la carta y «Postulé»."""

    @pytest.fixture
    def hoy(self, panel, monkeypatch):
        monkeypatch.setattr(ai, "available", lambda: True)
        guardar("Python, SQL y APIs REST. Sin experiencia previa, para estudiantes.")
        assert len(db.para_postular()) == 1
        return lambda: panel[0].get("/hoy").get_data(as_text=True).split('id="para-postular"')[1]

    def test_trae_las_cuatro_acciones(self, hoy):
        html = hoy()
        assert 'href="https://example.com/a"' in html and "Ver aviso" in html
        assert "/oferta/1?back=/hoy#carta" in html
        assert 'action="/oferta/1/cv"' in html and "CV para este aviso" in html
        assert 'action="/oferta/1/estado"' in html and "Postulé" in html

    def test_con_el_cv_ya_generado_lo_abre_en_vez_de_gastar_otro_pedido(self, hoy):
        db.set_cv_adaptado(1, {"titulo": "x"})
        html = hoy()
        assert 'href="/oferta/1/cv"' in html and 'action="/oferta/1/cv"' not in html

    def test_sin_ia_lleva_a_la_seccion_del_cv(self, hoy, monkeypatch):
        monkeypatch.setattr(ai, "available", lambda: False)
        html = hoy()
        assert "/oferta/1?back=/hoy#cv" in html and 'action="/oferta/1/cv"' not in html

    def test_postule_la_marca_y_vuelve_a_hoy(self, hoy, panel):
        r = panel[0].post("/oferta/1/estado", data={"estado": "postulada", "next": "/hoy"})
        assert r.headers["Location"].endswith("/hoy") and db.get_job(1)["status"] == "postulada"
        assert not db.para_postular()
