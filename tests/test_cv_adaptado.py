"""CV adaptado al aviso: prompt, formato fijo, control contra el cv.md, encabezado sin IA y panel."""

import sqlite3

import pytest

from radar import ai, cv_adaptado, db, web
from radar.config import load_config
from tests.helpers import guardar

# CV de base ficticio: lo que la IA puede usar y contra lo que se controla el resultado.
CV_BASE = """# CV — Persona de Prueba

**Ubicación:** Lanús, Buenos Aires
**Contacto:** +54 9 11 5555-0000 | prueba@example.com
**LinkedIn:** linkedin.com/in/persona-prueba | **GitHub:** github.com/persona-prueba

## Stack
JavaScript, React, React Native, Node.js, Express, Python, Pandas, SQL (PostgreSQL), Git, Postman.

## Experiencia en proyectos reales
### Frontend Developer — Programa de práctica de ejemplo (no es un empleo) — 2026
- App mobile con React Native.
"""

RESPUESTA = {
    "idioma": "es",
    "titulo": "Desarrollador Frontend Jr | React · React Native",
    "resumen": "Desarrollador frontend junior con proyectos en React y React Native que consumen APIs con Node.js.",
    "habilidades": [{"grupo": "Frontend", "items": ["React", "React Native", "JavaScript"]},
                    {"grupo": "Backend", "items": ["Node.js", "Express"]}],
    "experiencia": [{"puesto": "Frontend Developer", "organizacion": "Programa de práctica de ejemplo",
                     "periodo": "2026", "detalle": "Programa de práctica, no fue un empleo.",
                     "vinetas": ["Desarrollé el frontend de una app mobile con React Native."]}],
    "proyectos": [{"nombre": "App de prueba", "contexto": "React, Node.js", "vinetas": ["Front en React."]}],
    "formacion": [{"titulo": "Tecnicatura de ejemplo", "institucion": "Instituto de prueba", "periodo": "2026"}],
    "certificaciones": ["Curso de ejemplo"],
    "idiomas": ["Inglés B2"],
    "requisitos_faltantes": ["Next.js"],
    "cambios": ["Puse primero React y React Native."],
}

PROGRAMA = {"clave": "hiringroom", "nombre": "HiringRoom", "tipo": "ats", "metodo": "url",
            "evidencia": "la dirección del aviso es de hiringroom.com", "pagina": "descargada"}

OFERTA = {"title": "Frontend Developer Jr", "company": "ACME", "location": "CABA", "modality": "Híbrido",
          "source": "Prueba", "description": "Buscamos frontend junior con React y Next.js. Consumo de APIs."}


@pytest.fixture
def gemini(monkeypatch):
    """Gemini simulado: guarda los prompts y devuelve la respuesta que pida cada test (por defecto, RESPUESTA)."""
    estado = {"prompts": [], "respuesta": RESPUESTA}

    def falso_generate(texto, temperature=0.4):
        estado["prompts"].append(texto)
        return estado["respuesta"]

    monkeypatch.setattr(ai, "_generate", falso_generate)
    monkeypatch.setattr(ai, "load_cv", lambda: CV_BASE)
    return estado


@pytest.fixture
def contacto_ficticio(monkeypatch):
    monkeypatch.setenv("CANDIDATO_NOMBRE", "Persona de Prueba")
    monkeypatch.setenv("CANDIDATO_TELEFONO", "+54 9 11 5555-0000")
    monkeypatch.setenv("CANDIDATO_EMAIL", "prueba@example.com")


class TestPrompt:
    def test_manda_el_cv_y_el_aviso(self, gemini):
        ai.tailor_cv(OFERTA)
        prompt = gemini["prompts"][0]
        assert "App mobile con React Native." in prompt
        assert "Frontend Developer Jr" in prompt and "Next.js" in prompt

    def test_orienta_sin_inventar(self, gemini):
        ai.tailor_cv(OFERTA)
        prompt = gemini["prompts"][0]
        assert "vocabulario del aviso" in prompt
        assert "Qué NO podés hacer" in prompt
        assert 'va SOLO en "requisitos_faltantes", nunca en el CV' in prompt
        assert "el encabezado con esos datos lo agrega el sistema" in prompt

    def test_pide_ingles_si_el_aviso_esta_en_ingles(self, gemini):
        ai.tailor_cv(OFERTA)
        assert 'si el aviso está escrito en inglés, todo el CV va en inglés' in gemini["prompts"][0]

    def test_usa_el_enfoque_del_perfil_del_aviso(self, gemini):
        ai.tailor_cv({**OFERTA, "title": "Analista de Datos Jr", "description": "Python, Pandas y SQL."})
        assert "Presentá al candidato como Analista de Datos Jr" in gemini["prompts"][0]


class TestTailorCv:
    def test_devuelve_el_cv_normalizado_con_alertas_y_modelo(self, gemini):
        cv = ai.tailor_cv(OFERTA)
        assert cv["titulo"] == RESPUESTA["titulo"]
        assert cv["alertas"] == []
        assert "modelo" in cv

    def test_alerta_si_la_ia_agrega_algo_que_no_esta_en_el_cv(self, gemini):
        gemini["respuesta"] = {**RESPUESTA, "habilidades": [{"grupo": "Frontend", "items": ["React", "Next.js"]}]}
        alertas = ai.tailor_cv(OFERTA)["alertas"]
        assert any("Next.js" in a for a in alertas)

    @pytest.mark.parametrize("respuesta", [{}, [], {"titulo": "Algo", "habilidades": []}])
    def test_un_cv_vacio_es_un_error(self, gemini, respuesta):
        gemini["respuesta"] = respuesta
        with pytest.raises(ai.AIError):
            ai.tailor_cv(OFERTA)


class TestNormalizar:
    def test_limpia_textos_y_descarta_lo_que_no_es_texto(self):
        cv = cv_adaptado.normalizar({"titulo": "  Dev   Jr \n", "certificaciones": ["A", 3, None, " ", "B"],
                                     "proyectos": [{"nombre": "P", "vinetas": "una sola"}, "basura", {}]})
        assert cv["titulo"] == "Dev Jr"
        assert cv["certificaciones"] == ["A", "B"]
        assert cv["proyectos"] == [{"nombre": "P", "contexto": "", "vinetas": ["una sola"]}]

    def test_el_idioma_es_espanol_salvo_que_diga_en(self):
        assert cv_adaptado.normalizar({"idioma": "EN"})["idioma"] == "en"
        assert cv_adaptado.normalizar({"idioma": "fr"})["idioma"] == "es"
        assert cv_adaptado.normalizar({})["idioma"] == "es"

    def test_acepta_habilidades_sin_grupos(self):
        cv = cv_adaptado.normalizar({"habilidades": ["React", "SQL"]})
        assert cv["habilidades"] == [{"grupo": "", "items": ["React", "SQL"]}]

    def test_respeta_los_topes_para_que_entre_en_una_pagina(self):
        cv = cv_adaptado.normalizar({"proyectos": [{"nombre": str(i), "vinetas": list("abcdefg")} for i in range(9)]})
        assert len(cv["proyectos"]) == cv_adaptado.MAX_PROYECTOS
        assert all(len(p["vinetas"]) == cv_adaptado.MAX_VINETAS for p in cv["proyectos"])

    def test_cualquier_respuesta_rara_queda_vacia(self):
        for rara in (None, "texto", [1, 2]):
            assert cv_adaptado.esta_vacio(cv_adaptado.normalizar(rara))


class TestFoto:
    def test_la_decision_de_la_foto_queda_con_su_motivo(self):
        cv = cv_adaptado.normalizar({**RESPUESTA, "foto": {"conviene": True, "motivo": "  El aviso pide foto. "}})
        assert cv["foto"] == {"conviene": True, "motivo": "El aviso pide foto."}

    @pytest.mark.parametrize("foto, conviene", [
        (True, True), (False, False), ({"conviene": "sí"}, True), ({"conviene": "false"}, False),
        ({"conviene": 1}, False), (None, False), ("sí", False),
    ])
    def test_sin_respuesta_clara_no_conviene(self, foto, conviene):
        assert cv_adaptado.normalizar({**RESPUESTA, "foto": foto})["foto"]["conviene"] is conviene


class TestCobertura:
    AVISO = "Frontend Developer Jr. Buscamos React, TypeScript, Next.js y PostgreSQL. Se valora Docker y Postman."

    def _cobertura(self, cv_base=CV_BASE, aviso=AVISO) -> dict:
        return cv_adaptado.cobertura(cv_adaptado.normalizar(RESPUESTA), cv_base, aviso, load_config())

    def test_separa_lo_que_esta_lo_que_quedo_afuera_y_lo_que_no_tenes(self):
        grupos = self._cobertura()
        assert grupos["en_el_cv"] == ["React"]
        assert set(grupos["afuera"]) == {"PostgreSQL", "Postman"}  # están en el cv.md pero no en el CV generado
        assert {"TypeScript", "Next.js", "Docker"} <= set(grupos["no_tenes"])  # no se ponen
        assert grupos["total"] == len(grupos["en_el_cv"]) + len(grupos["afuera"]) + len(grupos["no_tenes"])

    def test_cada_palabra_cuenta_una_sola_vez(self):
        grupos = self._cobertura(aviso="React, ReactJS y react.js; PostgreSQL o Postgres.")
        assert grupos["en_el_cv"] == ["React"] and grupos["afuera"] == ["PostgreSQL"]

    def test_java_del_aviso_no_es_javascript_del_cv(self):
        grupos = self._cobertura(aviso="Buscamos Java.")
        assert "Java" in grupos["no_tenes"] and "JavaScript" not in grupos["en_el_cv"]

    def test_sin_palabras_clave_reconocibles(self):
        assert self._cobertura(aviso="Buscamos una persona proactiva.")["total"] == 0


class TestVerificar:
    def _alertas(self, **cambios) -> list:
        cv = cv_adaptado.normalizar({**RESPUESTA, **cambios})
        return cv_adaptado.verificar(cv, CV_BASE, load_config())

    def test_sin_alertas_si_todo_esta_en_el_cv(self):
        assert self._alertas() == []

    def test_los_sinonimos_del_stack_cuentan_como_el_mismo_dato(self):
        assert self._alertas(resumen="Proyectos con NodeJS y ReactJS.") == []

    def test_pandas_no_respalda_power_bi(self):
        alertas = self._alertas(resumen="Reportes con Pandas y Power BI.")
        assert len(alertas) == 1 and "power bi" in alertas[0]

    @pytest.mark.parametrize("tecnologia", ["Docker", "Java", "Active Directory", "CI/CD"])
    def test_tecnologias_ajenas_que_no_estan_en_el_cv(self, tecnologia):
        assert any(tecnologia in a for a in self._alertas(resumen=f"Experiencia con {tecnologia}."))

    @pytest.mark.parametrize("en_tu_cv", ["Integración continua con GitHub Actions.",
                                          "Despliegue continuo desde GitHub."])
    def test_ci_cd_lo_respalda_la_integracion_o_el_despliegue_continuo(self, en_tu_cv):
        cv = cv_adaptado.normalizar({**RESPUESTA, "resumen": "Pipelines de CI/CD con GitHub Actions."})
        assert cv_adaptado.verificar(cv, CV_BASE + f"\n- {en_tu_cv}\n", load_config()) == []

    def test_un_periodo_inventado(self):
        experiencia = [{**RESPUESTA["experiencia"][0], "puesto": "Soporte informal", "periodo": "2020 - Actualidad"}]
        alertas = self._alertas(experiencia=experiencia)
        assert len(alertas) == 1
        assert "«2020 - Actualidad»" in alertas[0] and "Soporte informal" in alertas[0]

    def test_hasta_hoy_sin_respaldo_aunque_el_anio_exista(self):
        experiencia = [{**RESPUESTA["experiencia"][0], "periodo": "2026 – Presente"}]
        assert any("«2026 – Presente»" in a for a in self._alertas(experiencia=experiencia))

    def test_hasta_hoy_respaldado_por_tu_cv(self):
        cv = cv_adaptado.normalizar({**RESPUESTA, "experiencia": [
            {**RESPUESTA["experiencia"][0], "periodo": "2024 – Actualidad"}]})
        base = CV_BASE + "\n### Voluntariado de ejemplo — 2024 - actualidad\n"
        assert cv_adaptado.verificar(cv, base, load_config()) == []

    def test_un_anio_inventado_fuera_del_periodo(self):
        alertas = self._alertas(certificaciones=["Curso de ejemplo (2021)"])
        assert len(alertas) == 1 and "2021" in alertas[0]

    def test_java_no_se_confunde_con_javascript(self):
        assert self._alertas(resumen="Proyectos en JavaScript.") == []

    @pytest.mark.parametrize("frase", ["2 años de experiencia en React", "3+ years of experience with React"])
    def test_anos_de_experiencia_inventados(self, frase):
        assert any("experienc" in a for a in self._alertas(resumen=frase))

    def test_lo_que_va_aparte_no_se_controla(self):
        assert self._alertas(requisitos_faltantes=["Docker", "Next.js"], cambios=["Saqué Docker"]) == []

    def test_sin_cv_base_avisa_que_no_pudo_controlar(self):
        alertas = cv_adaptado.verificar(cv_adaptado.normalizar(RESPUESTA), "", load_config())
        assert alertas and "cv.md" in alertas[0]


class TestEncabezado:
    def test_sale_de_env_y_del_cv_nunca_de_la_ia(self, contacto_ficticio):
        cabecera = cv_adaptado.encabezado(CV_BASE)
        assert cabecera["nombre"] == "Persona de Prueba"
        assert cabecera["datos"] == ["Lanús, Buenos Aires", "+54 9 11 5555-0000", "prueba@example.com",
                                     "linkedin.com/in/persona-prueba", "github.com/persona-prueba"]

    def test_los_repositorios_de_tus_proyectos_no_van_al_encabezado(self, contacto_ficticio):
        base = CV_BASE + ("\n## Proyectos\n### App grupal de ejemplo\nRepositorio: github.com/otra-persona/app-ejemplo\n"
                          "Mentora: linkedin.com/in/mentora-ejemplo\n")
        enlaces = [d for d in cv_adaptado.encabezado(base)["datos"] if ".com/" in d]
        assert enlaces == ["linkedin.com/in/persona-prueba", "github.com/persona-prueba"]

    def test_sin_datos_queda_vacio(self, monkeypatch):
        for var in ("CANDIDATO_TELEFONO", "CANDIDATO_EMAIL"):
            monkeypatch.setenv(var, "")
        monkeypatch.setattr("radar.config.load_cv", lambda: "")
        assert cv_adaptado.encabezado("")["datos"] == []


class TestBase:
    def test_guarda_el_cv_con_la_fecha(self, base):
        job_id = guardar()
        db.set_cv_adaptado(job_id, {"titulo": "Dev Jr"})
        guardado = web.fromjson(db.get_job(job_id)["cv_adaptado"])
        assert guardado["titulo"] == "Dev Jr" and guardado["generado"]

    def test_migra_una_base_anterior_sin_la_columna(self, tmp_path, monkeypatch):
        ruta = tmp_path / "vieja.db"
        monkeypatch.setenv("RADAR_DB", str(ruta))
        esquema_anterior = "\n".join(linea for linea in db.SCHEMA.splitlines()
                                     if not linea.strip().startswith("cv_adaptado "))
        with sqlite3.connect(ruta) as conn:
            conn.executescript(esquema_anterior)
        db.init_db()
        with sqlite3.connect(ruta) as conn:
            assert "cv_adaptado" in {fila[1] for fila in conn.execute("PRAGMA table_info(jobs)")}


class TestPanel:
    @pytest.fixture
    def cliente(self, panel, monkeypatch, contacto_ficticio):
        cliente, _, _ = panel
        monkeypatch.setattr(ai, "available", lambda: True)
        monkeypatch.setattr(web, "load_cv", lambda: CV_BASE)
        monkeypatch.setattr(ai, "detectar_programa", lambda job: dict(PROGRAMA))
        monkeypatch.setattr(web, "foto_path", lambda: None)
        return cliente

    def _generar(self, cliente, monkeypatch, respuesta=None) -> int:
        job_id = guardar()
        cv = {**cv_adaptado.normalizar(respuesta or RESPUESTA), "alertas": [], "modelo": "gemini-de-prueba"}
        monkeypatch.setattr(ai, "tailor_cv", lambda job, **_: cv)
        r = cliente.post(f"/oferta/{job_id}/cv")
        assert r.status_code == 302 and r.headers["Location"].endswith(f"/oferta/{job_id}/cv")
        return job_id

    def test_genera_y_muestra_el_cv_imprimible(self, cliente, monkeypatch):
        job_id = self._generar(cliente, monkeypatch)
        html = cliente.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert "Desarrollador Frontend Jr | React · React Native" in html
        assert "Imprimir / Guardar como PDF" in html and 'contenteditable="true"' in html
        assert "<title>CV Persona de Prueba - ACME</title>" in html
        assert "Programa de práctica, no fue un empleo." in html
        assert "Next.js" in html  # en «lo que pide el aviso y no figura», que no se imprime

    def test_el_encabezado_usa_tus_datos_y_no_los_de_la_ia(self, cliente, monkeypatch):
        respuesta = {**RESPUESTA, "nombre": "Nombre Inventado", "email": "inventado@example.com"}
        job_id = self._generar(cliente, monkeypatch, respuesta)
        html = cliente.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert "Persona de Prueba" in html and "prueba@example.com" in html
        assert "github.com/persona-prueba" in html
        assert "Nombre Inventado" not in html and "inventado@example.com" not in html

    def test_en_ingles_los_titulos_van_en_ingles(self, cliente, monkeypatch):
        job_id = self._generar(cliente, monkeypatch, {**RESPUESTA, "idioma": "en"})
        html = cliente.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert '<html lang="en">' in html and "Skills" in html and "Habilidades" not in html

    def test_la_oferta_muestra_el_link_y_las_alertas(self, cliente, monkeypatch):
        job_id = guardar()
        cv = {**cv_adaptado.normalizar(RESPUESTA), "alertas": ["Menciona «Docker», que no aparece en tu cv.md."]}
        db.set_cv_adaptado(job_id, cv)
        html = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        assert "CV para este aviso" in html and "Ver e imprimir el CV" in html
        assert "Docker" in html and "Regenerar CV" in html

    def test_sin_cv_vuelve_a_la_oferta(self, cliente):
        job_id = guardar()
        r = cliente.get(f"/oferta/{job_id}/cv")
        assert r.status_code == 302 and r.headers["Location"].endswith(f"/oferta/{job_id}#cv")
        assert "Generar CV con IA" in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)

    def test_sin_clave_de_gemini_no_llama_a_la_ia(self, cliente, monkeypatch):
        job_id = guardar()
        monkeypatch.setattr(ai, "available", lambda: False)
        monkeypatch.setattr(ai, "tailor_cv", lambda *a, **k: pytest.fail("no debe llamar a la IA sin clave"))
        r = cliente.post(f"/oferta/{job_id}/cv")
        assert r.status_code == 302 and r.headers["Location"].endswith(f"/oferta/{job_id}#cv")
        assert db.get_job(job_id)["cv_adaptado"] is None

    def test_un_error_de_gemini_no_guarda_nada(self, cliente, monkeypatch):
        job_id = guardar()

        def falla(job, **_):
            raise ai.AIRateLimit("Se alcanzó el límite gratuito de Gemini por ahora.")

        monkeypatch.setattr(ai, "tailor_cv", falla)
        r = cliente.post(f"/oferta/{job_id}/cv")
        assert r.headers["Location"].endswith(f"/oferta/{job_id}#cv")
        assert db.get_job(job_id)["cv_adaptado"] is None

    def test_una_oferta_que_no_existe(self, cliente):
        assert cliente.post("/oferta/999/cv").headers["Location"].endswith("/")
        assert cliente.get("/oferta/999/cv").headers["Location"].endswith("/")


class TestPanelFase12:
    """Programa de selección, historial, cobertura y foto en el panel."""

    @pytest.fixture
    def cliente(self, panel, monkeypatch, contacto_ficticio):
        cliente, _, tmp = panel
        monkeypatch.setattr(ai, "available", lambda: True)
        monkeypatch.setattr(web, "load_cv", lambda: CV_BASE)
        monkeypatch.setattr(web, "foto_path", lambda: None)
        return cliente

    def _cv(self, **cambios) -> dict:
        return {**cv_adaptado.normalizar({**RESPUESTA, **cambios}), "alertas": [], "programa": dict(PROGRAMA)}

    def test_genera_con_el_programa_detectado_y_tu_historial(self, cliente, monkeypatch):
        anterior = guardar(uid="vieja", titulo="Frontend Jr")
        db.set_status(anterior, "entrevista")
        job_id = guardar(uid="nueva", descripcion="Buscamos React y Next.js.")
        recibido = {}

        def falso_tailor(job, programa=None, historial=None):
            recibido.update(programa=programa, historial=historial)
            return self._cv()

        monkeypatch.setattr(ai, "detectar_programa", lambda job: dict(PROGRAMA))
        monkeypatch.setattr(ai, "tailor_cv", falso_tailor)
        cliente.post(f"/oferta/{job_id}/cv")
        assert recibido["programa"]["nombre"] == "HiringRoom"
        titulos = [p["titulo"] for p in recibido["historial"]["postulaciones"]]
        assert titulos == ["Frontend Jr"]  # la oferta actual no cuenta como antecedente

    def test_la_pagina_del_cv_muestra_programa_pautas_y_cobertura(self, cliente):
        job_id = guardar(descripcion="Buscamos React, Next.js y Postman.")
        db.set_cv_adaptado(job_id, self._cv())
        html = cliente.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert "Programa de selección:</b> HiringRoom" in html
        assert "sólo lee PDF con texto seleccionable" in html  # pauta de HiringRoom
        assert "intercom.help/hiringroom" in html  # su fuente
        assert "Ya están: React" in html and "quedaron afuera" in html and "Postman" in html
        assert "No las tenés" in html and "Next.js" in html

    def test_sin_pautas_propias_lo_dice(self, cliente):
        job_id = guardar()
        programa = {"clave": "linkedin", "nombre": "LinkedIn", "tipo": "portal", "evidencia": "x", "pagina": "el portal respondió 429"}
        db.set_cv_adaptado(job_id, {**self._cv(), "programa": programa})
        html = cliente.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert "No encontré pautas públicas específicas de LinkedIn" in html
        assert "no pude leer la página del aviso: el portal respondió 429" in html

    def test_la_oferta_muestra_programa_y_cobertura(self, cliente):
        job_id = guardar(descripcion="Buscamos React y Next.js.")
        db.set_cv_adaptado(job_id, self._cv())
        html = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        assert "Programa de selección: <b>HiringRoom</b>" in html
        assert "Palabras clave del aviso: 1 de 2 en el CV" in html

    def test_un_cv_viejo_sin_programa_ni_foto_se_sigue_viendo(self, cliente):
        job_id = guardar()
        viejo = {k: v for k, v in cv_adaptado.normalizar(RESPUESTA).items() if k != "foto"}
        db.set_cv_adaptado(job_id, viejo)
        assert cliente.get(f"/oferta/{job_id}/cv").status_code == 200
        assert cliente.get(f"/oferta/{job_id}").status_code == 200

    def test_sin_foto_local_no_hay_interruptor_y_dice_donde_guardarla(self, cliente):
        job_id = guardar()
        db.set_cv_adaptado(job_id, self._cv(foto={"conviene": True, "motivo": "El aviso pide foto."}))
        html = cliente.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert 'id="con-foto"' not in html and 'class="foto"' not in html
        assert "El aviso pide foto." in html and "perfil/foto.jpg" in html
        assert cliente.get("/cv/foto").status_code == 404

    def test_con_foto_local_se_muestra_con_interruptor(self, cliente, monkeypatch, tmp_path):
        foto = tmp_path / "foto.jpg"
        foto.write_bytes(b"\xff\xd8\xff foto de prueba")
        monkeypatch.setattr(web, "foto_path", lambda: foto)
        job_id = guardar()
        db.set_cv_adaptado(job_id, self._cv(foto={"conviene": False, "motivo": "El aviso está en inglés."}))
        html = cliente.get(f"/oferta/{job_id}/cv").get_data(as_text=True)
        assert 'id="con-foto"' in html and 'class="foto"' in html
        assert '<body class="sin-foto">' in html  # la IA no la recomienda: arranca apagada
        r = cliente.get("/cv/foto")
        assert r.status_code == 200 and r.data.startswith(b"\xff\xd8")

    def test_la_foto_nunca_se_versiona(self):
        from radar.config import BASE_DIR
        assert "perfil/foto.*" in (BASE_DIR / ".gitignore").read_text(encoding="utf-8").splitlines()


class TestFotoLocal:
    def test_busca_la_foto_junto_al_cv(self, tmp_path, monkeypatch):
        from radar import config
        monkeypatch.setattr(config, "CV_PATH", tmp_path / "cv.md")
        assert config.foto_path() is None
        (tmp_path / "foto.png").write_bytes(b"png")
        assert config.foto_path() == tmp_path / "foto.png"


def test_al_imprimir_no_salen_el_encabezado_ni_el_pie_del_navegador():
    """Sin margen en @page, el navegador no imprime la fecha, el título ni la dirección 127.0.0.1 en el PDF."""
    from pathlib import Path

    css = (Path(__file__).resolve().parent.parent / "radar" / "static" / "cv.css").read_text(encoding="utf-8")
    assert "@page { size: A4; margin: 0; }" in css
    assert "box-decoration-break: clone" in css
