"""Perfil «funcional»: Analista Funcional Jr / Trainee, Analista de Sistemas Jr y Business Analyst Jr.

Se evalúa con reglas propias, suma sólo por lo que el CV aporta al puesto (sin inventar experiencia como funcional),
descarta los funcionales de ERP y los analistas de otros rubros, y se puede apagar desde config.json.
"""

import copy
import json
import re

import pytest

from radar import ai, cv_adaptado, db, notifiers, scoring
from radar.config import load_config
from radar.notifiers import email as canal_email
from radar.sources.base import Source
from tests.helpers import guardar, oferta

FUNCIONAL = "Analista Funcional Jr"
DESC = "Relevamiento con usuarios, prototipos en Figma y consultas SQL. Trabajamos con Scrum."


def evaluar(titulo, descripcion="", lugar="CABA", modalidad="Híbrido", cfg=None):
    job = {"title": titulo, "description": descripcion, "location": lugar, "modality": modalidad, "extra": {}}
    return scoring.evaluate(job, cfg or load_config())


def sin_funcional(quitar=False):
    """La configuración real con el perfil «funcional» apagado (habilitado: false) o sin la sección."""
    cfg = copy.deepcopy(load_config())
    if quitar:
        cfg["perfil"].pop("funcional")
    else:
        cfg["perfil"]["funcional"]["habilitado"] = False
    return cfg


class TestAvisosQueEntran:
    def test_un_analista_funcional_junior_con_lo_que_sabes_encaja(self):
        r = evaluar(FUNCIONAL, DESC)
        assert not r["excluded"], r["exclude_reason"]
        assert r["perfil"] == "funcional" and r["etiqueta"] == "encaja"
        motivo = next(m for m in r["reasons"] if m["t"].startswith("Coincide con lo que tu CV aporta"))
        assert motivo["p"] == 30  # SQL, Figma y Scrum, con el tope
        assert r["matched_stack"] == ["SQL y modelado de datos", "Prototipos en Figma", "Scrum / Kanban"]

    @pytest.mark.parametrize("titulo", [
        "Analista Funcional Trainee", "Analista Funcional Jr.", "Analista de Sistemas Junior", "Business Analyst Jr",
        "Junior Business Analyst", "Functional Analyst - Junior", "Analista Funcional Salesforce Jr",
        "Consultor Funcional Trainee", "Consultor/a Funcional Jr", "Consultora Funcional Trainee",
    ])
    def test_los_titulos_funcionales_se_reconocen(self, titulo):
        r = evaluar(titulo, "Documentación de procesos con el equipo.")
        assert r["perfil"] == "funcional" and not r["excluded"], r["exclude_reason"]

    def test_sin_nivel_declarado_se_conserva_y_se_marca(self):
        r = evaluar("Analista de Sistemas", "Seguimiento del equipo en Scrum y pruebas con Postman.")
        assert not r["excluded"] and r["etiqueta"] == "revisá el nivel"

    def test_el_stack_de_desarrollo_no_suma_ni_resta(self):
        r = evaluar(FUNCIONAL, "Trabajarás con el equipo de desarrollo en Java y React. Usamos Figma.")
        assert all("stack principal" not in m["t"] and "También mencionan" not in m["t"] for m in r["reasons"])
        assert r["matched_stack"] == ["Prototipos en Figma"]

    def test_dos_anos_es_aplica_igual(self):
        r = evaluar(FUNCIONAL, "Figma. Se requieren 2 años de experiencia.")
        assert not r["excluded"] and r["etiqueta"] == "aplicá igual"

    def test_la_ubicacion_puntua_igual_que_en_desarrollo(self):
        sur = evaluar(FUNCIONAL, "Documentación.", lugar="Quilmes, Buenos Aires")
        caba = evaluar(FUNCIONAL, "Documentación.", lugar="CABA")
        assert sur["score"] > caba["score"]

    def test_el_erp_en_la_descripcion_resta(self):
        con = evaluar(FUNCIONAL, "Documentación. Deseable conocer SAP.")
        sin = evaluar(FUNCIONAL, "Documentación.")
        assert not con["excluded"] and con["score"] < sin["score"]


class TestAvisosQueSeDescartan:
    @pytest.mark.parametrize("titulo, descripcion, fragmento", [
        ("Analista Funcional SAP Jr", "Módulos financieros.", "ERP"),
        ("Analista Funcional Jr - Dynamics 365", "Implementaciones.", "ERP"),
        ("Analista Funcional ERP Trainee", "Implementaciones.", "ERP"),
        ("Analista Funcional Jr", "Soporte a usuarios de los módulos de SAP.", "modulos de sap"),
        ("Consultor Funcional Senior", "Relevamiento.", "Seniority"),
        ("Consultor Funcional Sr", "Relevamiento.", "Seniority"),
        ("Business Analyst Jr - Pricing", "Análisis de precios.", "otro rubro"),
        ("Analista de Sistemas Comercial", "Ventas.", "otro rubro"),
        ("Analista Funcional Jr", "Se requieren 3 años de experiencia como funcional.", "3+ años"),
        ("Analista Funcional Jr", "Documentación. Inglés avanzado excluyente.", "inglés"),
        ("Analista Funcional Ssr", "Relevamiento.", "Seniority"),
        ("Analista Funcional Jr (Java)", "Relevamiento.", "ajeno"),
        ("Analista Funcional S4HANA Jr", "Documentación.", "ERP"),
        ("Analista Funcional JDE Jr", "Documentación.", "ERP"),
        ("Analista Funcional D365 Jr", "Documentación.", "ERP"),
        ("Analista Funcional Callcenter Jr", "Documentación.", "otro rubro"),
        ("Analista Funcional RR.HH. Jr", "Documentación.", "otro rubro"),
        ("Analista Funcional Administrativo Jr", "Carga de facturas.", "otro rubro"),
        ("Analista de Sistemas Jr - Atención al Cliente", "Atención telefónica.", "otro rubro"),
        ("Business Analyst Jr - Customer Service", "Atención de reclamos.", "otro rubro"),
        ("Business Analyst Jr - Finanzas", "Python, SQL y Power BI.", "otro rubro"),
        ("Business Analyst Jr - Créditos", "Python, SQL y Power BI.", "otro rubro"),
        ("Analista de Sistemas de Gestión Jr", "Auditorías ISO 9001.", "otro rubro"),
        ("Analista de Sistemas Jr", "Mesa de ayuda: soporte a usuarios, PCs y Windows.", "mesa de ayuda"),
    ])
    def test_se_descartan(self, titulo, descripcion, fragmento):
        r = evaluar(titulo, descripcion)
        assert r["excluded"] and fragmento in r["exclude_reason"], r

    @pytest.mark.parametrize("titulo, descripcion", [
        ("Analista de Sistemas Jr", "Relevamiento de requerimientos y SQL. Requisito: dirección CABA en el DNI."),
        ("Analista Funcional Jr", "Relevamiento con usuarios y SQL. Estudiante de Ingeniería Electrónica o afines."),
        ("Desarrollador RPA Jr", "Automatización con Python. Estudiantes de Ingeniería Electrónica, Sistemas o afines."),
    ])
    def test_frases_que_ya_no_descartan(self, titulo, descripcion):
        """«dirección CABA en el DNI» e «ingeniería electrónica» se sacaron de las excluyentes (22/12/2026)."""
        r = evaluar(titulo, descripcion)
        assert not r["excluded"], r["exclude_reason"]

    def test_el_analista_comercial_no_entra_por_ningun_perfil(self):
        r = evaluar("Analista Comercial Jr", "Seguimiento de ventas y clientes.")
        assert r["excluded"] and r["perfil"] == "desarrollo"

    def test_la_ubicacion_sigue_descartando(self):
        assert "fuera de Argentina" in evaluar(FUNCIONAL, DESC, lugar="Madrid, España")["exclude_reason"]
        assert "fuera de Buenos Aires" in evaluar(FUNCIONAL, DESC, lugar="Córdoba")["exclude_reason"]


class TestRubroDelNegocio:
    @pytest.mark.parametrize("titulo", [
        "Analista Funcional Jr - Sistemas Contables", "Analista Funcional Trainee - Compras",
        "Analista Funcional Jr - Seguros",
    ])
    def test_el_rubro_no_descarta_si_el_titulo_dice_que_es_de_sistemas(self, titulo):
        r = evaluar(titulo, "Relevamiento con usuarios, SQL y Scrum.")
        assert r["perfil"] == "funcional" and not r["excluded"], r["exclude_reason"]


class TestAnalistaDeSistemas:
    """«Analista de Sistemas» se usa para funcionales, desarrolladores y técnicos: decide la descripción."""

    def test_con_tareas_funcionales_es_funcional(self):
        r = evaluar("Analista de Sistemas Jr", "Relevamiento de requerimientos, SQL y Scrum.")
        assert r["perfil"] == "funcional" and not r["excluded"]

    def test_con_tu_stack_es_de_desarrollo_y_suma_como_siempre(self):
        r = evaluar("Analista de Sistemas Jr", "Desarrollo de aplicaciones web con React, Node.js y TypeScript.")
        assert r["perfil"] == "desarrollo" and not r["excluded"]
        assert evaluar("Analista de Sistemas Jr", "React, Node.js y TypeScript.", cfg=sin_funcional())["score"] == r["score"]
        assert ai.enfoque("funcional") not in ai._enfoque({"title": "Analista de Sistemas Jr",
                                                        "description": "React, Node.js y TypeScript."})

    @pytest.mark.parametrize("descripcion", [
        "Desarrollo con .NET Core, C# y SQL Server.", "Java y Spring Boot.", "Desarrollo en GeneXus.",
    ])
    def test_con_stack_ajeno_se_descarta_como_en_desarrollo(self, descripcion):
        r = evaluar("Analista de Sistemas Jr", descripcion)
        assert r["perfil"] == "desarrollo" and r["excluded"] and "Pide stack" in r["exclude_reason"]

    def test_de_infraestructura_se_descarta(self):
        r = evaluar("Analista de Sistemas Jr - Infraestructura", "Administración de servidores Linux y redes.")
        assert r["perfil"] == "desarrollo" and r["excluded"]

    def test_en_un_rubro_con_tu_stack_entra_por_desarrollo(self):
        r = evaluar("Analista de Sistemas Jr - Compañía de Seguros", "React, Node.js y SQL.")
        assert r["perfil"] == "desarrollo" and not r["excluded"]


class TestFuncionalYSoporte:
    TICKETS = "Soporte a usuarios con Windows, PCs y tickets."

    @pytest.mark.parametrize("titulo", ["Analista de Sistemas Jr - Soporte Técnico", "Analista de Sistemas - Soporte IT",
                                        "Analista Funcional Jr - Help Desk"])
    def test_un_titulo_que_nombra_soporte_va_a_soporte(self, titulo):
        r = evaluar(titulo, self.TICKETS)
        assert r["perfil"] == "soporte" and not r["excluded"], r["exclude_reason"]

    def test_con_soporte_apagado_sigue_descartado_como_antes(self):
        cfg = copy.deepcopy(load_config())
        cfg["perfil"]["soporte"]["habilitado"] = False
        assert evaluar("Analista de Sistemas Jr - Soporte Técnico", self.TICKETS, cfg=cfg)["excluded"]


class TestOtrosPerfilesNoCambian:
    def test_un_titulo_mixto_con_desarrollo_sigue_siendo_de_desarrollo(self):
        r = evaluar("Analista de Sistemas / Desarrollador Python Jr", "Python y Django.")
        assert r["perfil"] == "desarrollo" and not r["excluded"]

    def test_un_analista_de_datos_sigue_siendo_de_datos(self):
        assert evaluar("Analista de Datos Jr", "SQL, Pandas y Power BI.")["perfil"] == "datos"

    def test_soporte_sigue_siendo_soporte(self):
        assert evaluar("Técnico de Soporte IT Jr", "Windows y notebooks.")["perfil"] == "soporte"


class TestSalesforce:
    @pytest.mark.parametrize("titulo", ["Desarrollador Salesforce Jr", "Salesforce Admin Jr", "Salesforce Developer Trainee"])
    def test_los_puestos_de_salesforce_junior_entran_por_desarrollo(self, titulo):
        r = evaluar(titulo, "Configuración de objetos y flujos en Salesforce.")
        assert not r["excluded"] and r["perfil"] == "desarrollo", r["exclude_reason"]

    @pytest.mark.parametrize("titulo", ["Customer Success Jr", "SDR Jr", "Account Executive Jr",
                                        "Asistente de Operaciones Jr", "Analista de Facturación Jr"])
    def test_un_puesto_comercial_que_usa_salesforce_como_crm_no_entra(self, titulo):
        r = evaluar(titulo, "Gestión de cuentas y seguimiento de clientes en Salesforce.")
        assert r["excluded"] and "No parece un puesto de desarrollo" in r["exclude_reason"]

    def test_las_busquedas_de_salesforce_estan_en_la_configuracion(self):
        claves = load_config()["busqueda"]["palabras_clave"]
        assert "salesforce junior" in claves and "salesforce admin junior" in claves


class TestApagado:
    @pytest.mark.parametrize("quitar", [False, True], ids=["habilitado false", "sin sección"])
    def test_apagado_todo_funciona_como_antes(self, quitar):
        cfg = sin_funcional(quitar)
        r = evaluar(FUNCIONAL, "Documentación de procesos con usuarios.", cfg=cfg)
        assert r["perfil"] == "desarrollo"
        assert r["excluded"] and "No parece un puesto de desarrollo" in r["exclude_reason"]
        # Con algo de tu stack en el aviso sigue el camino de desarrollo, igual que antes de este perfil.
        assert evaluar(FUNCIONAL, DESC, cfg=cfg)["perfil"] == "desarrollo"
        assert scoring.palabras_clave_funcional(cfg) == []
        assert not any(k.startswith("analista funcional") for k in Source(cfg, print).keywords)

    def test_la_configuracion_del_repo_lo_trae_encendido(self):
        assert scoring.funcional_habilitado(load_config())


class TestBusquedas:
    def test_las_busquedas_funcionales_van_antes_que_las_de_soporte_y_sin_repetir(self):
        claves = Source(load_config(), print).keywords
        assert len(claves) == len(set(claves))
        assert claves.index("analista funcional junior") < claves.index("soporte tecnico junior")
        for clave in ("analista funcional trainee", "analista de sistemas junior", "business analyst junior"):
            assert clave in claves


class TestPerfilGuardadoYPanel:
    def test_se_guarda_con_el_perfil_funcional(self, base):
        job_id = guardar(DESC, uid="f", titulo=FUNCIONAL)
        assert db.get_job(job_id)["perfil"] == "funcional"
        assert db.PERFILES.index("funcional") < db.PERFILES.index("soporte")

    def test_la_pestana_aparece_cuenta_y_filtra(self, panel):
        client, _, _ = panel
        guardar(DESC, uid="f", titulo=FUNCIONAL)
        guardar("React y Node.js.", uid="d")
        pagina = client.get("/").get_data(as_text=True)
        assert re.search(r"Funcional\s*<span class=\"count\">1</span>", pagina)
        assert '<span class="chip">Funcional</span>' in pagina
        solo = client.get("/?perfil=funcional").get_data(as_text=True)
        assert FUNCIONAL in solo and "Desarrollador Full Stack Jr" not in solo

    def test_la_pestana_se_oculta_si_esta_apagado(self, panel):
        client, cfg_tmp, _ = panel
        cfg = json.loads(cfg_tmp.read_text(encoding="utf-8"))
        cfg["perfil"]["funcional"]["habilitado"] = False
        cfg_tmp.write_text(json.dumps(cfg), encoding="utf-8")
        for ruta in ("/", "/hoy"):
            pagina = client.get(ruta).get_data(as_text=True)
            assert not re.search(r"Funcional\s*<span", pagina)
            assert re.search(r"Soporte\s*<span", pagina)


class TestIA:
    @pytest.fixture
    def prompts(self, monkeypatch):
        enviados = []
        monkeypatch.setattr(ai, "_generate", lambda prompt, temperature=0.4: enviados.append(prompt) or {"puntaje": 70})
        return enviados

    AVISO = {"title": FUNCIONAL, "company": "ACME", "location": "CABA", "modality": "Híbrido", "source": "Prueba",
             "description": DESC}

    def test_el_analisis_pide_el_enfoque_funcional_sin_inventar_experiencia(self, prompts):
        ai.analyze(self.AVISO)
        assert ai.enfoque("funcional") in prompts[0]
        assert "NO tiene experiencia formal como analista funcional" in prompts[0]
        assert "sólo si figura en el CV" in prompts[0]
        assert '"funcional"' in prompts[0]  # opción del campo puesto_objetivo

    def test_la_carta_con_ia_tambien(self, prompts):
        ai.write_letter(self.AVISO)
        assert ai.enfoque("funcional") in prompts[0]

    def test_las_ofertas_de_otros_perfiles_no_llevan_el_enfoque_funcional(self, prompts):
        for titulo in ("Desarrollador Full Stack Jr", "Analista de Datos Jr", "Técnico de Soporte IT Jr"):
            ai.analyze({**self.AVISO, "title": titulo})
        assert all(ai.enfoque("funcional") not in p for p in prompts)

    def test_la_carta_de_plantilla_no_inventa_experiencia_como_funcional(self):
        carta = ai.template_letter(self.AVISO, [])["carta"]
        assert "analista funcional" in carta and "Laboratorio de Proyectos de Ejemplo" in carta
        for inventado in ("experiencia como analista", "relevé", "releve", "casos de uso", "historias de usuario",
                          "UML", "BPMN", "Jira", "años de experiencia"):
            assert inventado not in carta

    def test_el_mensaje_al_recruiter_de_plantilla_entra_en_300_caracteres(self):
        mensaje = ai.mensaje_recruiter_plantilla(self.AVISO, [])
        assert len(mensaje) <= 300 and "QA" in mensaje and "React" not in mensaje


class TestCVAdaptado:
    def test_la_cobertura_conoce_las_habilidades_del_perfil(self):
        nombres = [n for n, _ in cv_adaptado.vocabulario_del_aviso(load_config())]
        assert "Prototipos en Figma" in nombres
        assert "Prototipos en Figma" not in [n for n, _ in cv_adaptado.vocabulario_del_aviso(sin_funcional())]

    CV = {"habilidades": [{"grupo": "Técnicas", "items": ["SQL", "PostgreSQL", "Scrum", "Kanban"]}]}
    CV_BASE = "## Habilidades\nSQL, PostgreSQL, Scrum, Kanban"

    def test_lo_que_ya_tenes_con_otras_palabras_no_queda_como_que_falta(self):
        grupos = cv_adaptado.cobertura(self.CV, self.CV_BASE,
                                       "Manejo de bases de datos relacionales y metodologías ágiles.", load_config())
        assert grupos["no_tenes"] == [] and grupos["en_el_cv"] == ["SQL", "Scrum/Ágil"]

    def test_sql_no_se_cuenta_dos_veces(self):
        grupos = cv_adaptado.cobertura(self.CV, self.CV_BASE, "Desarrollador Python. Consultas SQL.", load_config())
        assert grupos["en_el_cv"] == ["SQL"] and grupos["no_tenes"] == ["Python"] and grupos["total"] == 2


class TestAvisos:
    def test_el_resumen_pone_funcional_despues_de_desarrollo_y_datos_y_antes_de_soporte(self, base):
        puntaje = {"reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja"}
        orden = [("a", "Soporte Técnico Jr", "soporte", 99), ("b", "Desarrollador Jr", "desarrollo", 70),
                 ("c", FUNCIONAL, "funcional", 95), ("d", "Analista de Datos Jr", "datos", 80)]
        for uid, titulo, perfil, score in orden:
            db.insert_job(oferta(uid, titulo=titulo), {**puntaje, "score": score, "perfil": perfil})
        assert [f["title"] for f in notifiers.pending_jobs(0)] == [
            "Analista de Datos Jr", "Desarrollador Jr", FUNCIONAL, "Soporte Técnico Jr"]

    def test_el_mail_marca_las_ofertas_funcionales(self, base):
        fila = db.get_job(guardar(DESC, uid="f", titulo=FUNCIONAL))
        assert ">Funcional</span>" in canal_email._job_html(fila, con_panel=False)
        assert "[Funcional]" in canal_email._job_text(fila).split("\n")[0]
        otra = db.get_job(guardar("React y Node.js.", uid="d"))
        assert "[Funcional]" not in canal_email._job_text(otra)
