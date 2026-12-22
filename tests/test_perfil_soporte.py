"""Perfil «soporte»: soporte técnico, mesa de ayuda y técnico de PC como plan B al desarrollo.

Se evalúa con reglas propias, suma sólo por lo que el candidato sabe de hardware y Windows, se presenta siempre como
experiencia informal y se puede apagar desde config.json.
"""

import copy
import json
import re
from datetime import date

import pytest

from radar import ai, db, notifiers, scoring
from radar.config import load_config
from radar.notifiers import email as canal_email
from radar.sources.base import Source
from tests.helpers import guardar, oferta

SOPORTE = "Técnico de Soporte IT Jr"
DESC = "Instalación y formateo de Windows, cambio de componentes y mantenimiento preventivo de PCs y notebooks."


def evaluar(titulo, descripcion="", lugar="CABA", modalidad="Presencial", cfg=None):
    job = {"title": titulo, "description": descripcion, "location": lugar, "modality": modalidad, "extra": {}}
    return scoring.evaluate(job, cfg or load_config())


def sin_soporte(**cambios):
    """La configuración real con el perfil «soporte» apagado (habilitado: false) o sin la sección."""
    cfg = copy.deepcopy(load_config())
    if cambios.get("quitar"):
        cfg["perfil"].pop("soporte")
    else:
        cfg["perfil"]["soporte"]["habilitado"] = False
    return cfg


class TestAvisosQueEntran:
    def test_un_tecnico_de_soporte_junior_con_lo_que_sabes_encaja(self):
        r = evaluar(SOPORTE, DESC)
        assert not r["excluded"]
        assert r["perfil"] == "soporte" and r["etiqueta"] == "encaja"
        assert r["score"] >= 70
        motivo = next(m for m in r["reasons"] if m["t"].startswith("Coincide con lo que sabés de soporte"))
        assert motivo["p"] == 30  # las tres habilidades, con el tope
        assert r["matched_stack"] == ["Instalación y formateo de Windows", "Armado y cambio de componentes",
                                      "Limpieza y mantenimiento de equipos"]

    @pytest.mark.parametrize("titulo", [
        "Soporte Técnico Jr", "Mesa de ayuda Jr", "Help Desk Trainee", "Service Desk Analyst Jr", "IT Support Jr",
        "Técnico en Informática Jr", "Técnico de PC", "Técnico de Hardware Jr",
    ])
    def test_los_titulos_de_soporte_se_reconocen(self, titulo):
        r = evaluar(titulo, "Atención de usuarios con Windows.")
        assert r["perfil"] == "soporte" and not r["excluded"], r["exclude_reason"]

    def test_soporte_n1_es_nivel_de_entrada(self):
        r = evaluar("Soporte Técnico Nivel 1", "Atención de tickets de usuarios finales con Windows 10.")
        assert not r["excluded"] and r["etiqueta"] == "encaja"
        assert any("junior" in m["t"] for m in r["reasons"])

    def test_n1_n2_no_se_toma_por_nivel_2(self):
        assert not evaluar("Soporte Técnico N1/N2", "Usuarios con Windows.")["excluded"]

    def test_sin_nivel_declarado_se_conserva_y_se_marca(self):
        r = evaluar("Analista de Soporte", "Resolución de incidentes sobre Windows y hardware de usuarios.")
        assert not r["excluded"] and r["etiqueta"] == "revisá el nivel"

    def test_soporte_a_secas_cuenta_si_el_aviso_es_de_informatica(self):
        assert evaluar("Soporte Jr", "Atención de usuarios: notebooks, impresoras y Windows.")["perfil"] == "soporte"

    def test_el_stack_de_desarrollo_no_suma_en_soporte(self):
        r = evaluar(SOPORTE, "Windows. Se valora conocer React y Node.js.")
        assert all("stack principal" not in m["t"] for m in r["reasons"])
        assert r["matched_stack"] == ["Instalación y formateo de Windows"]

    def test_la_ubicacion_puntua_igual_que_en_desarrollo(self):
        poca = "Atención de usuarios con Windows."  # con pocas coincidencias el puntaje no llega al tope de 100
        sur = evaluar(SOPORTE, poca, lugar="Lanús, Buenos Aires")
        caba = evaluar(SOPORTE, poca, lugar="CABA")
        assert sur["score"] > caba["score"]
        assert any(m["t"] == "En Zona Sur, cerca tuyo" for m in sur["reasons"])


class TestAvisosQueSeDescartan:
    @pytest.mark.parametrize("titulo, descripcion, fragmento", [
        ("Soporte Técnico SAP Jr", "Soporte de módulos SAP.", "«sap»"),
        ("Soporte Técnico Nivel 2", "Escalamientos de la mesa de ayuda.", "nivel 2"),
        ("Técnico de Soporte Senior", "Windows Server y redes.", "Seniority"),
        ("Técnico de Soporte Jr (call center)", "Usuarios de Windows.", "call center"),
        ("Soporte Técnico Jr", "Atención de usuarios de Windows desde un call center de ventas.", "call center"),
        ("Mesa de ayuda Jr", "Atención de usuarios. 3 años de experiencia.", "3+ años"),
        ("Soporte IT", "Windows. Buscamos un perfil senior.", "senior"),
    ])
    def test_se_descartan(self, titulo, descripcion, fragmento):
        r = evaluar(titulo, descripcion)
        assert r["excluded"] and fragmento in r["exclude_reason"], r

    def test_el_soporte_que_no_es_de_it_no_entra(self):
        for titulo, desc in (("Soporte Comercial Jr", "Atención a clientes y ventas."),
                             ("Soporte Administrativo Jr", "Tareas administrativas y de oficina.")):
            r = evaluar(titulo, desc)
            assert r["excluded"] and r["perfil"] == "desarrollo"

    def test_la_ubicacion_sigue_descartando(self):
        assert "fuera de Argentina" in evaluar(SOPORTE, DESC, lugar="Madrid, España")["exclude_reason"]
        assert "fuera de Buenos Aires" in evaluar(SOPORTE, DESC, lugar="Córdoba")["exclude_reason"]


class TestDesarrolloNoCambia:
    def test_un_desarrollador_que_menciona_soporte_sigue_siendo_de_desarrollo(self):
        r = evaluar("Desarrollador Full Stack Jr", "React y Node.js. Brindar soporte técnico a usuarios.")
        assert r["perfil"] == "desarrollo" and not r["excluded"]

    def test_un_titulo_mixto_sigue_su_camino_de_siempre(self):
        r = evaluar("Desarrollador / Soporte técnico de aplicaciones", "Node.js y SQL.")
        assert r["perfil"] == "desarrollo" and r["excluded"]


class TestApagado:
    @pytest.mark.parametrize("cfg", [sin_soporte(), sin_soporte(quitar=True)], ids=["habilitado false", "sin sección"])
    def test_apagado_se_descarta_como_antes(self, cfg):
        r = evaluar(SOPORTE, DESC, cfg=cfg)
        assert r["excluded"] and r["perfil"] == "desarrollo"
        assert "No es un puesto de desarrollo" in r["exclude_reason"]

    def test_apagado_no_suma_busquedas(self):
        cfg = sin_soporte()
        assert scoring.palabras_clave_soporte(cfg) == []
        assert Source(cfg, print).keywords == cfg["busqueda"]["palabras_clave"] + scoring.palabras_clave_funcional(cfg)

    def test_la_configuracion_del_repo_lo_trae_encendido(self):
        assert scoring.soporte_habilitado(load_config())


class TestBusquedas:
    def test_las_busquedas_de_soporte_se_suman_sin_repetir(self):
        cfg = load_config()
        cfg["perfil"]["soporte"]["palabras_clave"].append(cfg["busqueda"]["palabras_clave"][0])  # repetida a propósito
        claves = Source(cfg, print).keywords
        assert "soporte tecnico junior" in claves and "desarrollador junior" in claves
        assert len(claves) == len(set(claves))
        assert claves[:len(cfg["busqueda"]["palabras_clave"])] == cfg["busqueda"]["palabras_clave"]  # primero las de siempre


class TestPerfilGuardado:
    def test_se_guarda_y_se_migra_con_el_perfil_soporte(self, base):
        job_id = guardar(DESC, uid="s", titulo=SOPORTE)
        assert db.get_job(job_id)["perfil"] == "soporte"
        assert "soporte" in db.PERFILES

    def test_el_perfil_se_corrige_al_recalcular(self, base):
        job = oferta("x", DESC, SOPORTE)
        job_id = db.insert_job(job, evaluar(SOPORTE, DESC, cfg=sin_soporte()))  # cuando estaba apagado
        assert db.get_job(job_id)["perfil"] == "desarrollo" and db.get_job(job_id)["excluded"]
        db.update_rule_score(job_id, evaluar(SOPORTE, DESC))
        assert db.get_job(job_id)["perfil"] == "soporte" and not db.get_job(job_id)["excluded"]


class TestPanel:
    def test_la_pestana_aparece_cuenta_y_filtra(self, panel):
        client, _, _ = panel
        guardar(DESC, uid="s", titulo=SOPORTE)
        guardar("React y Node.js.", uid="d")
        pagina = client.get("/").get_data(as_text=True)
        assert re.search(r"Soporte\s*<span class=\"count\">1</span>", pagina)
        assert '<span class="chip">Soporte</span>' in pagina
        solo = client.get("/?perfil=soporte").get_data(as_text=True)
        assert SOPORTE in solo and "Desarrollador Full Stack Jr" not in solo
        assert '<span class="chip">Soporte</span>' not in solo  # con el perfil elegido no hace falta la etiqueta

    def test_la_pestana_se_oculta_si_esta_apagado(self, panel):
        client, cfg_tmp, _ = panel
        cfg = json.loads(cfg_tmp.read_text(encoding="utf-8"))
        cfg["perfil"]["soporte"]["habilitado"] = False
        cfg_tmp.write_text(json.dumps(cfg), encoding="utf-8")
        for ruta in ("/", "/hoy"):
            pagina = client.get(ruta).get_data(as_text=True)
            assert not re.search(r"Soporte\s*<span", pagina)
            assert re.search(r"Datos\s*<span", pagina)

    def test_hoy_tambien_separa_soporte(self, panel):
        client, _, _ = panel
        job = {**oferta("s", DESC, SOPORTE), "published_at": date.today().isoformat()}
        db.insert_job(job, scoring.evaluate(job, load_config()))
        pagina = client.get("/hoy?perfil=soporte").get_data(as_text=True)
        assert SOPORTE in pagina
        assert SOPORTE not in client.get("/hoy?perfil=datos").get_data(as_text=True)


class TestIA:
    @pytest.fixture
    def prompts(self, monkeypatch):
        enviados = []
        monkeypatch.setattr(ai, "_generate", lambda prompt, temperature=0.4: enviados.append(prompt) or {"puntaje": 70})
        return enviados

    AVISO = {"title": SOPORTE, "company": "ACME", "location": "CABA", "modality": "Presencial", "source": "Prueba",
             "description": DESC}

    def test_el_analisis_pide_el_enfoque_de_soporte_y_experiencia_informal(self, prompts):
        ai.analyze(self.AVISO)
        assert ai.enfoque("soporte") in prompts[0]
        assert "de manera informal" in prompts[0] and "no fue un empleo" in prompts[0]
        assert "sólo si figura en el CV" in prompts[0]
        assert '"soporte"' in prompts[0]  # opción del campo puesto_objetivo

    def test_la_carta_con_ia_tambien(self, prompts):
        ai.write_letter(self.AVISO)
        assert ai.enfoque("soporte") in prompts[0]

    def test_las_ofertas_de_desarrollo_y_datos_no_llevan_el_enfoque_de_soporte(self, prompts):
        for titulo in ("Desarrollador Full Stack Jr", "Analista de Datos Jr"):
            ai.analyze({**self.AVISO, "title": titulo})
        assert all("soporte técnico / mesa de ayuda" not in p for p in prompts)

    def test_la_carta_de_plantilla_cuenta_la_experiencia_como_informal_y_sin_inventar(self):
        carta = ai.template_letter(self.AVISO, [])["carta"]
        assert "de soporte" in carta and "de manera informal" in carta
        assert "equipos propios y de mi familia" in carta
        for inventado in ("React", "Node", "años de experiencia", "clientes", "redes", "servidores"):
            assert inventado not in carta

    def test_el_mensaje_al_recruiter_de_plantilla_entra_en_300_caracteres(self):
        mensaje = ai.mensaje_recruiter_plantilla(self.AVISO, [])
        assert len(mensaje) <= 300 and "informal" in mensaje and "React" not in mensaje


class TestAvisos:
    def test_el_resumen_pone_soporte_despues_de_desarrollo_y_datos(self, base):
        puntaje = {"reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja"}
        orden = [("a", "Soporte Técnico Jr", "soporte", 95), ("b", "Desarrollador Jr", "desarrollo", 70),
                 ("c", "Analista de Datos Jr", "datos", 80), ("d", "Técnico de PC", "soporte", 90)]
        for uid, titulo, perfil, score in orden:
            db.insert_job(oferta(uid, titulo=titulo), {**puntaje, "score": score, "perfil": perfil})
        assert [f["title"] for f in notifiers.pending_jobs(0)] == [
            "Analista de Datos Jr", "Desarrollador Jr", "Soporte Técnico Jr", "Técnico de PC"]

    def test_el_mail_marca_las_ofertas_de_soporte(self, base):
        job_id = guardar(DESC, uid="s", titulo=SOPORTE)
        fila = db.get_job(job_id)
        assert ">Soporte</span>" in canal_email._job_html(fila, con_panel=False)
        assert "[Soporte]" in canal_email._job_text(fila).split("\n")[0]
        otra = db.get_job(guardar("React y Node.js.", uid="d"))
        assert ">Soporte</span>" not in canal_email._job_html(otra, con_panel=False)
        assert "[Soporte]" not in canal_email._job_text(otra)
