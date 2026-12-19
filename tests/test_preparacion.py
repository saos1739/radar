"""Preparación automática (la dispara n8n): mejores ofertas nuevas, tope diario, API local y flujo de n8n."""

import json
import sys
from datetime import date, datetime, timedelta

import pytest

from radar import __main__ as cli
from radar import ai, db, preparacion, runner, web
from radar.config import BASE_DIR
from tests.helpers import guardar

FLUJO = BASE_DIR / "n8n" / "radar-preparar.json"


@pytest.fixture
def entorno(base, monkeypatch):
    """Config con la preparación encendida, Gemini simulado y sin pausas. Registra qué ofertas se prepararon."""
    estado = {"conf": {"habilitada": True, "max_por_dia": 2, "puntaje_minimo": 0, "dias": 7}, "cvs": [], "cartas": []}
    monkeypatch.setattr(preparacion, "load_config", lambda: {"ia": {"preparacion_automatica": estado["conf"]}})
    monkeypatch.setattr(preparacion.time, "sleep", lambda s: None)
    monkeypatch.setattr(ai, "available", lambda: True)
    monkeypatch.setattr(ai, "detectar_programa", lambda job: {"clave": "workday", "nombre": "Workday"})

    def falso_cv(job, programa=None, historial=None):
        estado["cvs"].append(job["title"])
        return {"titulo": "Dev Jr", "programa": programa}

    def falsa_carta(job, historial=None):
        estado["cartas"].append(job["title"])
        return {"carta": "Carta", "mensaje_recruiter": "Hola", "preguntas_probables": [],
                "entrevista": {"speech": "Soy dev.", "investigar": [], "preguntas_para_hacer": []}}

    monkeypatch.setattr(ai, "tailor_cv", falso_cv)
    monkeypatch.setattr(ai, "write_letter", falsa_carta)
    return estado


def _oferta(uid: str, puntaje: int, **cambios) -> int:
    job_id = guardar(uid=uid, titulo=f"Desarrollador Jr {uid}")
    sets = {"rule_score": puntaje, **cambios}
    with db.connect() as conn:
        conn.execute(f"UPDATE jobs SET {', '.join(f'{k} = ?' for k in sets)} WHERE id = ?", (*sets.values(), job_id))
    return job_id


class TestElegirOfertas:
    def test_las_mejores_primero_y_las_que_te_interesan_antes(self, base):
        _oferta("a", 60)
        _oferta("b", 90)
        _oferta("c", 70, status="interesa")
        assert [j["title"][-1] for j in db.para_preparar(0, 10)] == ["c", "b", "a"]

    def test_salta_lo_que_no_hay_que_preparar(self, base):
        _oferta("vieja", 90, published_at=(date.today() - timedelta(days=20)).isoformat())
        _oferta("filtrada", 90, excluded=1)
        _oferta("postulada", 90, status="postulada")
        _oferta("con-cv", 90, cv_adaptado="{}")
        _oferta("baja", 40)
        _oferta("buena", 80)
        assert [j["title"] for j in db.para_preparar(50, 10)] == ["Desarrollador Jr buena"]


class TestPreparar:
    def test_apagada_por_defecto_no_gasta_ia(self, entorno):
        entorno["conf"] = {}
        _oferta("a", 90)
        r = preparacion.preparar()
        assert r["hechas"] == 0 and "apagada" in r["motivo"] and entorno["cvs"] == []

    def test_el_comando_a_mano_no_mira_el_interruptor(self, entorno):
        entorno["conf"] = {"max_por_dia": 1}
        _oferta("a", 90)
        assert preparacion.preparar(forzar=True)["hechas"] == 1

    def test_sin_clave_de_gemini(self, entorno, monkeypatch):
        monkeypatch.setattr(ai, "available", lambda: False)
        _oferta("a", 90)
        assert "clave de Gemini" in preparacion.preparar()["motivo"]

    def test_prepara_cv_y_speech_hasta_el_tope_diario(self, entorno):
        for uid, puntaje in (("a", 90), ("b", 80), ("c", 70)):
            _oferta(uid, puntaje)
        r = preparacion.preparar()
        assert r["hechas"] == 2 and r["hoy"] == 2 and r["tope"] == 2
        assert entorno["cvs"] == ["Desarrollador Jr a", "Desarrollador Jr b"]
        job = next(j for j in db.all_jobs() if j["title"].endswith(" a"))
        assert json.loads(job["cv_adaptado"])["programa"]["nombre"] == "Workday"
        assert json.loads(job["entrevista"])["speech"] == "Soy dev." and job["letter_by_ai"] == 1
        segunda = preparacion.preparar()
        assert segunda["hechas"] == 0 and "tope diario" in segunda["motivo"]
        assert preparacion.hechas_hoy() == 2

    def test_el_tope_vuelve_a_cero_al_dia_siguiente(self, entorno):
        ayer = (date.today() - timedelta(days=1)).isoformat()
        db.set_meta(preparacion.CLAVE_META, json.dumps({"fecha": ayer, "n": 2}))
        _oferta("a", 90)
        assert preparacion.hechas_hoy() == 0 and preparacion.preparar()["hechas"] == 1

    def test_max_achica_el_cupo(self, entorno):
        _oferta("a", 90)
        _oferta("b", 80)
        assert preparacion.preparar(maximo=1)["hechas"] == 1

    def test_no_pisa_una_carta_que_ya_tenias(self, entorno):
        job_id = _oferta("a", 90)
        db.set_letter(job_id, "Mi carta editada", "Hola", True, [])
        preparacion.preparar()
        assert entorno["cartas"] == [] and db.get_job(job_id)["cover_letter"] == "Mi carta editada"

    def test_el_limite_de_gemini_corta_y_otros_errores_siguen(self, entorno, monkeypatch):
        entorno["conf"]["max_por_dia"] = 3
        for uid, puntaje in (("a", 90), ("b", 80), ("c", 70)):
            _oferta(uid, puntaje)
        llamadas = []

        def falla(job, programa=None, historial=None):
            llamadas.append(job["title"])
            if job["title"].endswith(" a"):
                raise ai.AIError("Gemini devolvió un CV vacío.")
            raise ai.AIRateLimit("Se alcanzó el límite gratuito de Gemini por ahora.")

        monkeypatch.setattr(ai, "tailor_cv", falla)
        r = preparacion.preparar()
        assert r["hechas"] == 0 and len(r["errores"]) == 2
        assert llamadas == ["Desarrollador Jr a", "Desarrollador Jr b"]  # la c no se intentó

    def test_no_hay_dos_preparaciones_a_la_vez(self, entorno):
        preparacion._lock.acquire()
        try:
            assert "en curso" in preparacion.preparar()["motivo"]
        finally:
            preparacion._lock.release()


class TestPonerseAlDia:
    """Si la PC se prende después de la hora de n8n, el panel hace la preparación del día al arrancar."""

    HOY = date.today()

    def _cfg(self, entorno) -> dict:
        return {"ia": {"preparacion_automatica": entorno["conf"]}}

    def _a_las(self, hora: int, minuto: int = 0, dia: date | None = None) -> datetime:
        return datetime.combine(dia or self.HOY, datetime.min.time()).replace(hour=hora, minute=minuto)

    def test_despues_de_la_hora_y_sin_correr_hoy_toca(self, entorno):
        cfg = self._cfg(entorno)
        assert preparacion.toca_hoy(cfg, self._a_las(10, 45))
        assert not preparacion.toca_hoy(cfg, self._a_las(10, 29))

    def test_apagada_no_toca(self, entorno):
        entorno["conf"]["habilitada"] = False
        assert not preparacion.toca_hoy(self._cfg(entorno), self._a_las(12))

    def test_una_sola_vez_por_dia_aunque_la_haya_disparado_n8n(self, entorno):
        _oferta("a", 90)
        preparacion.preparar()  # como la dispara n8n por la API, sin forzar
        cfg = self._cfg(entorno)
        assert not preparacion.toca_hoy(cfg, self._a_las(18))
        assert preparacion.toca_hoy(cfg, self._a_las(11, dia=self.HOY + timedelta(days=1)))

    def test_cuenta_aunque_no_haya_ofertas_para_preparar(self, entorno):
        assert "No hay ofertas" in preparacion.preparar()["motivo"]
        assert not preparacion.toca_hoy(self._cfg(entorno), self._a_las(18))

    def test_el_comando_a_mano_no_cuenta_como_la_del_dia(self, entorno):
        _oferta("a", 90)
        preparacion.preparar(forzar=True)
        assert preparacion.toca_hoy(self._cfg(entorno), self._a_las(18))

    def test_la_hora_se_puede_cambiar_y_una_invalida_usa_la_de_n8n(self, entorno):
        entorno["conf"]["hora"] = "14:00"
        assert not preparacion.toca_hoy(self._cfg(entorno), self._a_las(13, 59))
        assert preparacion.toca_hoy(self._cfg(entorno), self._a_las(14))
        entorno["conf"]["hora"] = "más tarde"
        assert not preparacion.toca_hoy(self._cfg(entorno), self._a_las(10, 29))
        assert preparacion.toca_hoy(self._cfg(entorno), self._a_las(10, 30))

    def test_con_una_en_curso_no_toca(self, entorno):
        preparacion._lock.acquire()
        try:
            assert not preparacion.toca_hoy(self._cfg(entorno), self._a_las(12))
        finally:
            preparacion._lock.release()

    def test_la_hora_por_defecto_es_la_del_flujo_de_n8n(self):
        flujo = json.loads(FLUJO.read_text(encoding="utf-8"))
        disparador = next(n for n in flujo["nodes"] if n["type"] == "n8n-nodes-base.scheduleTrigger")
        minuto, hora = disparador["parameters"]["rule"]["interval"][0]["expression"].split()[:2]
        assert preparacion.DEFAULTS["hora"] == f"{int(hora):02d}:{int(minuto):02d}"


class TestProgramadorDelPanel:
    @pytest.fixture
    def lanzadas(self, monkeypatch):
        lanzadas = []

        class HiloFalso:
            def __init__(self, target, kwargs=None, daemon=None):
                self.target = target

            def start(self):
                lanzadas.append(self.target)

        monkeypatch.setattr(runner.threading, "Thread", HiloFalso)
        monkeypatch.setattr(preparacion, "toca_hoy", lambda cfg, ahora=None: True)
        return lanzadas

    def test_lanza_la_preparacion_pendiente_en_segundo_plano(self, lanzadas, monkeypatch):
        monkeypatch.setitem(runner.STATE, "running", False)
        assert runner.preparacion_pendiente({}) is True
        assert lanzadas == [preparacion.preparar]

    def test_espera_a_que_termine_la_busqueda(self, lanzadas, monkeypatch):
        monkeypatch.setitem(runner.STATE, "running", True)
        assert runner.preparacion_pendiente({}) is False and lanzadas == []

    def test_si_no_toca_no_hace_nada(self, lanzadas, monkeypatch):
        monkeypatch.setitem(runner.STATE, "running", False)
        monkeypatch.setattr(preparacion, "toca_hoy", lambda cfg, ahora=None: False)
        assert runner.preparacion_pendiente({}) is False and lanzadas == []


class TestApi:
    @pytest.fixture
    def cliente(self, panel, monkeypatch):
        cliente, cfg_tmp, _ = panel
        lanzadas = []

        class HiloFalso:
            def __init__(self, target, kwargs=None, daemon=None):
                self.target, self.kwargs = target, kwargs

            def start(self):
                lanzadas.append(self.target)

        monkeypatch.setattr(web.threading, "Thread", HiloFalso)
        return cliente, cfg_tmp, lanzadas

    def _encender(self, cfg_tmp, habilitada=True):
        # Se escribe siempre: la copia sale del config.json del usuario, que puede tenerla encendida o apagada.
        cfg = json.loads(cfg_tmp.read_text(encoding="utf-8"))
        cfg["ia"]["preparacion_automatica"] = {"habilitada": habilitada, "max_por_dia": 3}
        cfg_tmp.write_text(json.dumps(cfg), encoding="utf-8")

    def test_sin_la_cabecera_de_n8n_no_hace_nada(self, cliente):
        cliente, cfg_tmp, lanzadas = cliente
        self._encender(cfg_tmp)
        r = cliente.post("/api/preparar")
        assert r.status_code == 403 and web.CABECERA_API in r.get_json()["motivo"] and lanzadas == []

    def test_apagada_responde_el_motivo(self, cliente):
        cliente, cfg_tmp, lanzadas = cliente
        self._encender(cfg_tmp, habilitada=False)
        r = cliente.post("/api/preparar", headers={web.CABECERA_API: "n8n"})
        assert r.status_code == 200 and r.get_json()["iniciada"] is False and lanzadas == []

    def test_encendida_prepara_en_segundo_plano(self, cliente):
        cliente, cfg_tmp, lanzadas = cliente
        self._encender(cfg_tmp)
        r = cliente.post("/api/preparar", headers={web.CABECERA_API: "n8n"})
        assert r.status_code == 202 and r.get_json() == {"iniciada": True, "tope": 3, "hechas_hoy": 0}
        assert lanzadas == [preparacion.preparar]

    def test_si_ya_hay_una_en_curso(self, cliente):
        cliente, cfg_tmp, lanzadas = cliente
        self._encender(cfg_tmp)
        preparacion._lock.acquire()
        try:
            r = cliente.post("/api/preparar", headers={web.CABECERA_API: "n8n"})
        finally:
            preparacion._lock.release()
        assert r.status_code == 409 and lanzadas == []

    def test_en_la_demo_esta_bloqueada(self, panel, monkeypatch):
        cliente, _, _ = panel
        monkeypatch.setitem(web.app.config, "DEMO", True)
        assert cliente.post("/api/preparar", headers={web.CABECERA_API: "n8n"}).status_code == 302


class TestComando:
    def test_preparar_con_max_ignora_el_interruptor(self, monkeypatch, capsys):
        recibido = {}

        def falso(maximo=None, forzar=False, log=print):
            recibido.update(maximo=maximo, forzar=forzar)
            return {"hechas": 1, "hoy": 1, "tope": 3, "errores": ["algo"]}

        monkeypatch.setattr(preparacion, "preparar", falso)
        monkeypatch.setattr(sys, "argv", ["radar", "preparar", "--max", "1"])
        cli.main()
        assert recibido == {"maximo": 1, "forzar": True}
        salida = capsys.readouterr().out
        assert "Preparadas 1 ofertas (hoy van 1 de 3)" in salida and "algo" in salida

    def test_max_invalido(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["radar", "preparar", "--max", "muchas"])
        with pytest.raises(SystemExit):
            cli.main()


class TestFlujoN8n:
    @pytest.fixture
    def flujo(self) -> dict:
        return json.loads(FLUJO.read_text(encoding="utf-8"))

    def _nodo(self, flujo, tipo) -> dict:
        return next(n for n in flujo["nodes"] if n["type"] == tipo)

    def test_todos_los_dias_en_hora_argentina(self, flujo):
        disparador = self._nodo(flujo, "n8n-nodes-base.scheduleTrigger")
        assert disparador["parameters"]["rule"]["interval"][0]["field"] == "cronExpression"
        assert flujo["settings"]["timezone"] == "America/Argentina/Buenos_Aires"

    def test_llama_a_la_api_local_con_la_cabecera(self, flujo):
        pedido = self._nodo(flujo, "n8n-nodes-base.httpRequest")["parameters"]
        assert pedido["method"] == "POST" and pedido["url"] == f"http://127.0.0.1:{web.PORT}/api/preparar"
        assert pedido["headerParameters"]["parameters"] == [{"name": web.CABECERA_API, "value": "n8n"}]

    def test_conecta_el_disparador_con_el_pedido(self, flujo):
        disparador = self._nodo(flujo, "n8n-nodes-base.scheduleTrigger")["name"]
        pedido = self._nodo(flujo, "n8n-nodes-base.httpRequest")["name"]
        assert flujo["connections"][disparador]["main"][0][0]["node"] == pedido

    def test_no_ejecuta_comandos_ni_tiene_rutas_ni_claves(self, flujo):
        texto = FLUJO.read_text(encoding="utf-8")
        assert "executeCommand" not in texto  # n8n 2.x lo trae bloqueado: no hace falta habilitarlo
        assert "C:\\\\" not in texto and "Users" not in texto and "@" not in texto
        assert flujo["active"] is False  # se activa a mano después de importarlo

    def test_sin_configurar_queda_apagada(self):
        # No se lee el config.json real: es el del usuario, y el README le pide encenderla ahí.
        assert preparacion.opciones({})["habilitada"] is False
        assert preparacion.opciones({"ia": {}})["habilitada"] is False
        assert preparacion.opciones({"ia": {"preparacion_automatica": None}})["habilitada"] is False
