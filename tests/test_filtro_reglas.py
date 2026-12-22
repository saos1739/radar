"""Reglas del filtro de la Fase 20 (decididas el 22/12/2026) con avisos ficticios.

Cada caso reproduce un patrón de la muestra real que se marcó a mano (las 30 ofertas con el aviso completo y los 40
títulos sin descripción), sin copiar ningún aviso: empresas, textos y lugares son inventados.
"""

import pytest

from radar import scoring
from radar.config import load_config


@pytest.fixture(scope="module")
def cfg():
    return load_config()


def evaluar(cfg, titulo, descripcion="", lugar="CABA", modalidad="", extra=None):
    job = {"title": titulo, "description": descripcion, "location": lugar, "modality": modalidad,
           "company": "Empresa Ficticia", "extra": dict(extra or {})}
    return scoring.evaluate(job, cfg)


def visible(cfg, r):
    return not r["excluded"] and r["score"] >= cfg["filtros"].get("puntaje_minimo_visible", 35)


def motivos(r):
    return " | ".join(m["t"] for m in r["reasons"])


# ---------- con solo el título y la zona ----------
class TestSoloTitulo:
    @pytest.mark.parametrize("titulo", [
        "DESARROLLADOR BackEnd", "Analista de Calidad Junior", "Backend Engineer – AI",
        "Software Engineer - Risk Analytics Quality Assurance", "DevOps Engineer",
        "Cloud Platform Engineer (AWS / DevOps)", "Soporte de aplicaciones - conocimientos SQL Server",
        "AI Engineer Jr",
    ])
    def test_sin_una_exclusion_explicita_no_se_descarta_y_se_pide_el_aviso(self, cfg, titulo):
        r = evaluar(cfg, titulo)
        assert not r["excluded"], r["exclude_reason"]
        assert "Sin descripción: solo se evaluaron el título y la zona" in motivos(r)

    @pytest.mark.parametrize("titulo", [
        "Full Stack Engineer (Java)", "Developer Node JS Ssr.", "Analista Funcional ERP", "ServiceNow Developer",
        "Analista de Ciberseguridad Sr", "Pañolero administrativo", "Customer Agent / Call Center",
        "Analista de Soporte Comercial (Junior)", "Software Engineer (WordPress)",
        "Técnico de Soporte y Atención al cliente", "Responsable de Producción", "Operario de Depósito y Logística",
        "Supervisor de técnicos", "Asistente de auditoría", "Técnico electricista Jr", "GEO & AI Visibility Analyst",
        "Líder DevOps con foco en IA", "Técnico electrónico Jr", "D365 Customer Insights Developer",
        "Analista Contable", "Técnico junior post venta de equipos led", "Analista de Facturación Jr.",
        # Pregunta pendiente para el usuario: por ahora un técnico de reparación de notebooks se sigue descartando.
        "Técnico en reparación de notebooks y PC",
    ])
    def test_las_exclusiones_explicitas_del_titulo_siguen_descartando(self, cfg, titulo):
        assert evaluar(cfg, titulo)["excluded"]

    def test_la_zona_sigue_descartando(self, cfg):
        r = evaluar(cfg, "Técnico de soporte", lugar="Rosario, Santa Fe", modalidad="Presencial")
        assert "fuera de Buenos Aires" in r["exclude_reason"]

    def test_sin_el_aviso_no_se_muestra_a_ciegas(self, cfg):
        r = evaluar(cfg, "DevOps Engineer")
        assert not r["excluded"] and not visible(cfg, r)
        assert "Sin el aviso completo no se sabe el nivel" in motivos(r)

    def test_con_junior_en_el_titulo_se_muestra(self, cfg):
        assert visible(cfg, evaluar(cfg, "Jr Business Intelligence Analyst"))

    def test_el_fragmento_del_listado_cuenta_como_solo_titulo(self, cfg):
        r = evaluar(cfg, "Backend Developer", "Buscamos perfil senior. Mostrar más", extra={scoring.DESC_PARCIAL: True})
        assert not r["excluded"], r["exclude_reason"]


# ---------- con el aviso completo: patrones de la muestra marcada ----------
class TestMuestraMarcada:
    def test_junior_en_ingles_desde_argentina_se_muestra_con_resta(self, cfg):
        texto = ("We are seeking a curious person to join our team as a Junior Software Developer. No previous "
                 "software development experience is required: we will provide training on the tools and systems "
                 "you need for the role. You will work with the team on testing and maintaining our applications "
                 "and you will learn with our support.")
        r = evaluar(cfg, "Junior Software Developer", texto, lugar="Buenos Aires, Argentina")
        assert visible(cfg, r), r["exclude_reason"]
        assert "Aviso escrito en inglés" in motivos(r)

    def test_pasantia_que_pide_ingles_excelente_se_muestra_con_resta_fuerte(self, cfg):
        texto = ("At our company interns are part of the team and work with a mentor on real projects with our "
                 "data and our stakeholders.\nRequired Skills:\nExcellent written and verbal communication skills in "
                 "English\nAbility to analyze data and work with the team.")
        r = evaluar(cfg, "Business Analyst Intern", texto, lugar="Buenos Aires")
        assert not r["excluded"], r["exclude_reason"]
        assert "por ser pasantía o trainee se muestra igual" in motivos(r)

    def test_must_have_de_tres_anios_descarta(self, cfg):
        texto = ("You will design test cases with the team and the developers.\nMust-have\n3+ years of hands-on "
                 "manual QA experience.\nAPI testing with Postman.")
        r = evaluar(cfg, "QA Analyst", texto, lugar="Argentina, Remote")
        assert r["excluded"]
        assert scoring.years_required(scoring.norm(texto)) == 3

    def test_minimo_cuatro_anios_descarta(self, cfg):
        texto = "Qué buscamos\nMínimo 4 años en roles de análisis de datos con experiencia comprobable en SQL."
        r = evaluar(cfg, "Data Analyst – SQL / Python", texto)
        assert r["excluded"] and "4+" in r["exclude_reason"]

    def test_titulo_con_mas_tecnologias_ajenas_que_propias_descarta(self, cfg):
        texto = ("Programación en PL/SQL y JavaScript. Desarrollo sobre Oracle Forms. Requisitos: estudiantes de "
                 "sistemas con 2 años de experiencia.")
        r = evaluar(cfg, "Programador/a PL/SQL – Oracle Forms – JavaScript", texto)
        assert r["excluded"] and "centrado en" in r["exclude_reason"]

    def test_una_ajena_y_una_propia_en_el_titulo_se_conserva_con_resta(self, cfg):
        r = evaluar(cfg, "Desarrollador Frontend Jr (React y/o Angular)", "Perfil junior con React y TypeScript.")
        assert not r["excluded"], r["exclude_reason"]
        assert r["etiqueta"] == "aplicá igual"

    def test_experiencia_comprobable_sin_senal_de_entrada_descarta(self, cfg):
        texto = "Diagnóstico y reparación de notebooks.\nREQUISITOS\n• Experiencia comprobable en reparación de equipos."
        r = evaluar(cfg, "Técnico en Reparación de PC", texto)
        assert r["excluded"] and "Pide experiencia previa" in r["exclude_reason"]

    def test_experiencia_comprobable_con_senal_junior_no_descarta(self, cfg):
        texto = "Buscamos perfil junior. Experiencia comprobable de 6 meses en soporte. Windows y PCs."
        assert not evaluar(cfg, "Soporte Técnico Jr", texto)["excluded"]

    def test_ingles_avanzado_excluyente_descarta(self, cfg):
        texto = "Soporte a usuarios con Windows y PCs. Requisitos: Inglés avanzado (excluyente)."
        r = evaluar(cfg, "Soporte Técnico IT Presencial", texto)
        assert r["excluded"] and "inglés" in r["exclude_reason"]

    def test_bi_analyst_sin_nivel_se_muestra_para_revisar(self, cfg):
        texto = "Desarrollar dashboards en Power BI, automatizar procesos con SQL y Python y analizar indicadores."
        r = evaluar(cfg, "Business Intelligence Analyst", texto)
        assert not r["excluded"], r["exclude_reason"]
        assert r["etiqueta"] == "revisá el nivel"

    def test_analista_de_datos_remoto_latam_se_muestra(self, cfg):
        texto = "Buscamos analista de datos junior. SQL, Python y Power BI. Trabajo 100% remoto desde LATAM."
        assert visible(cfg, evaluar(cfg, "Analista de Datos | 100% Remoto | LATAM", texto, lugar="LATAM"))

    def test_base_de_talentos_de_it_que_enumera_areas_se_muestra(self, cfg):
        texto = ("Sumate a nuestra base de talentos. Las áreas son:\nTechnology Risk\nCiberseguridad\nSAP\nRPA\n"
                 "Data & IA\nDesarrollo")
        r = evaluar(cfg, "Base de Talentos: Junior de IT", texto)
        assert visible(cfg, r), r["exclude_reason"]


# ---------- los tres casos de la revisión del proyecto ----------
class TestCasosDeLaRevision:
    def test_ingles_avanzado_deseable_no_descarta(self, cfg):
        r = evaluar(cfg, "Desarrollador Python Jr", "Buscamos dev junior. Requisitos: Python, SQL. Deseable: inglés avanzado.")
        assert visible(cfg, r), r["exclude_reason"]
        assert "Valoran inglés avanzado" in motivos(r)

    def test_cien_por_ciento_remoto_vale_mas_que_la_ciudad(self, cfg):
        r = evaluar(cfg, "Desarrollador Jr", "Trabajo 100% remoto desde casa. Requisitos: React, Node.", lugar="Córdoba")
        assert visible(cfg, r), r["exclude_reason"]

    def test_aviso_en_ingles_desde_buenos_aires_no_descarta(self, cfg):
        texto = ("We are looking for a junior data analyst to join our team. You will work with SQL and Python and "
                 "our team will support you with the experience you need for the role and more.")
        r = evaluar(cfg, "Junior Data Analyst", texto, lugar="Buenos Aires", modalidad="Remoto")
        assert visible(cfg, r), r["exclude_reason"]

    def test_aviso_en_ingles_sin_argentina_sigue_descartando(self, cfg):
        texto = ("We are looking for a junior data analyst to join our team. You will work with SQL and Python and "
                 "our team will support you with the experience you need for the role and more.")
        r = evaluar(cfg, "Junior Data Analyst", texto, lugar="", modalidad="")
        assert r["excluded"] and "inglés" in r["exclude_reason"]


# ---------- excluyente o deseable: la oración y el título de la sección ----------
class TestExcluyenteODeseable:
    @pytest.mark.parametrize("texto", [
        "deseable: ingles avanzado.",
        "ingles avanzado (deseable).",
        "requisitos excluyentes: python. ingles avanzado es un plus.",
        "nice to have:\n- fluent english\n- docker",
        "se valorara ingles avanzado.",
    ])
    def test_deseable(self, texto):
        assert scoring.exigencia_ingles(texto)[1] is True

    @pytest.mark.parametrize("texto", [
        "requisitos:\n- python\n- ingles avanzado",
        "ingles avanzado excluyente, python deseable.",
        "ingles: avanzado.",  # sin marca: es requisito
        "python deseable, ingles avanzado.",  # la marca habla de python
    ])
    def test_requisito(self, texto):
        termino, deseable = scoring.exigencia_ingles(texto)
        assert termino and deseable is False

    def test_intermedio_avanzado_no_es_exigencia(self):
        assert scoring.exigencia_ingles("ingles intermedio-avanzado excluyente.") == (None, False)


class TestAnios:
    @pytest.mark.parametrize("texto, anios", [
        ("0 a 4 anos de experiencia en desarrollo.", 0),
        ("mas de 5 anos de experiencia en desarrollo, preferentemente en banca.", 5),
        ("5+ years in analytics engineering.", 5),
        ("at least 2 years building web apps.", 2),
        ("empresa con 10 anos en el mercado.", None),
        ("deseable: 3 anos de experiencia.", None),
    ])
    def test_anios_requeridos(self, texto, anios):
        assert scoring.years_required(texto) == anios

    @pytest.mark.parametrize("texto, anios", [
        ("Al menos tres (3) años de experiencia en ingeniería de datos.", 3),
        ("3 (tres) años de experiencia en el puesto.", 3),
        ("Tres años de experiencia en soporte técnico.", 3),
        ("Al menos cinco años de experiencia en posiciones similares.", 5),
        ("At least five years of hands-on experience.", 5),
        ("Al menos 2 dos años de experiencia en data science.", 2),
        ("3 o más años de experiencia comprobable.", 3),
        ("Al menos 3 o más años en el rol.", 3),
        ("1 or more years of selling experience.", 1),
        ("De dos a cuatro años de experiencia.", 2),
        ("Experiencia de dos (2) a cuatro (4) años.", 2),
        ("Mínimo un (1) año de experiencia.", 1),
        ("Hasta tres (3) años de experiencia.", None),
        ("Una empresa con diez años en el mercado.", None),
        ("Se sumaron tres personas al equipo este año.", None),
    ])
    def test_los_anios_escritos_en_letras_se_leen_como_cifras(self, texto, anios):
        assert scoring.years_required(scoring.norm(texto)) == anios

    @pytest.mark.parametrize("texto, anios", [
        ("tres anos de experiencia en soporte, con al menos un ano en un puesto de nivel 3.", 3),
        ("3+ years in software engineering, with at least 1 year building agents.", 3),
        ("5+ years of experience in backend (or 3+ years with a master's degree).", 3),  # alternativa: alcanza la menor
        ("2 anos de experiencia o al menos 1 ano con titulo.", 1),
        ("3 anos de experiencia en java.\n1 ano de experiencia en react.", 1),  # renglones distintos: como siempre
    ])
    def test_en_la_misma_oracion_vale_el_total_y_no_la_parte(self, texto, anios):
        assert scoring.years_required(texto) == anios

    def test_tres_entre_parentesis_descarta_igual_que_la_cifra(self, cfg):
        r = evaluar(cfg, "Ingeniero de Datos Junior", "Trabajamos con Python y SQL. Al menos tres (3) años de experiencia en "
                                               "ingeniería de datos.")
        assert r["excluded"] and "3+ años" in r["exclude_reason"]

    def test_anios_deseables_en_letras(self):
        assert scoring.years_deseables("deseable: tres (3) anos de experiencia.") == 3
        assert scoring.years_required("deseable: tres (3) anos de experiencia.") is None

    def test_anios_deseables(self):
        assert scoring.years_deseables("deseable: 3 anos de experiencia.") == 3

    def test_dos_anios_es_aplica_igual(self, cfg):
        r = evaluar(cfg, "Desarrollador React Jr", "Requisitos: React y Node. 2 años de experiencia.")
        assert not r["excluded"] and r["etiqueta"] == "aplicá igual"

    def test_tres_anios_deseables_restan_sin_descartar(self, cfg):
        r = evaluar(cfg, "Desarrollador React Jr", "Requisitos: React y Node. Deseable: 3 años de experiencia.")
        assert not r["excluded"], r["exclude_reason"]
        assert "Valoran 3 años de experiencia" in motivos(r)


class TestIngles:
    def test_en_trainee_el_ingles_exigido_resta_fuerte(self, cfg):
        r = evaluar(cfg, "Trainee de Desarrollo", "Programa trainee. React y Node. Requisito: inglés avanzado.")
        assert not r["excluded"], r["exclude_reason"]
        assert any(m["p"] == -20 for m in r["reasons"])

    def test_fuera_de_una_pasantia_el_ingles_exigido_descarta(self, cfg):
        r = evaluar(cfg, "Desarrollador React Jr", "React y Node. Requisito: inglés fluido.")
        assert r["excluded"] and "inglés" in r["exclude_reason"]


class TestModalidad:
    @pytest.mark.parametrize("titulo, texto, lugar, modalidad_portal, esperado", [
        ("dev jr", "trabajo 100% remoto desde casa", "cordoba", "", (True, True)),
        ("dev jr", "modalidad hibrida. no es remoto.", "cordoba", "remoto", (False, False)),
        ("dev jr", "un dia remoto por semana, el resto en oficina", "", "remoto", (False, False)),
        ("tecnico de soporte remoto", "", "", "", (False, False)),
        ("dev jr", "", "caba", "remoto", (True, True)),
        ("dev jr", "", "caba", "hibrido", (False, False)),
    ])
    def test_modalidad_del_aviso(self, titulo, texto, lugar, modalidad_portal, esperado):
        assert scoring.modalidad(titulo, texto, lugar, modalidad_portal) == esperado

    def test_no_es_remoto_pesa_mas_que_la_modalidad_del_portal(self, cfg):
        r = evaluar(cfg, "Desarrollador React Jr", "Perfil junior con React. No es remoto: trabajo en oficina.",
                    lugar="Córdoba", modalidad="Remoto")
        assert "fuera de Buenos Aires" in r["exclude_reason"]


# ---------- hallazgos de la revisión del bloque 1 (casos ficticios) ----------
class TestRevisionDelBloque:
    def test_calidad_en_el_titulo_con_un_aviso_que_no_es_de_it_se_descarta(self, cfg):
        r = evaluar(cfg, "Inspector de Calidad Jr",
                    "Planta de alimentos busca inspector junior. Control de materias primas, muestreo y registro de "
                    "lotes en línea de producción. Turno rotativo.")
        assert r["excluded"]

    def test_calidad_en_el_titulo_con_un_aviso_de_testing_se_conserva(self, cfg):
        r = evaluar(cfg, "Analista de Calidad Jr",
                    "Sin experiencia previa. Diseño y ejecución de casos de prueba (testing manual) de una app web; "
                    "reporte de bugs en Jira. Valoramos conocimientos de SQL.")
        assert not r["excluded"]

    @pytest.mark.parametrize("texto", [
        "Desarrollador Python Jr. Modalidad híbrida, 2 veces por semana trabajo remoto.",
        "Desarrollador Python Jr. 3 días presenciales y 2 de work from home.",
        "Desarrollador Python Jr. No se ofrece trabajo remoto.",
    ])
    def test_frases_de_remoto_parcial_o_negado_no_son_remoto_total(self, texto):
        assert scoring.modalidad("", scoring.norm(texto), "cordoba", "") == (False, False)

    def test_trabajo_remoto_sin_otra_modalidad_sigue_siendo_remoto(self):
        texto = scoring.norm("Desarrollador Python Jr. Trabajo remoto desde cualquier lugar de Argentina.")
        assert scoring.modalidad("", texto, "cordoba", "") == (True, True)

    @pytest.mark.parametrize("texto", [
        "Requisitos: Python. Deseable: Node.js, inglés avanzado.",
        "Se valorará React.js e inglés avanzado.",
    ])
    def test_un_punto_dentro_de_una_tecnologia_no_corta_la_oracion(self, texto):
        termino, deseable = scoring.exigencia_ingles(scoring.norm(texto))
        assert termino and deseable

    def test_anios_de_la_empresa_no_son_un_requisito(self):
        texto = scoring.norm("Somos una empresa con 5+ años en el mercado. Buscamos desarrollador junior.")
        assert scoring.years_required(texto) is None


# ---------- títulos buenos que se descartaban (revisión del 22/12/2026 con la base real; ejemplos ficticios) ----------
class TestTitulosMalDescartados:
    @pytest.mark.parametrize("titulo", [
        "Técnico soporte", "técnico soporte - zona sur", "Técnico/a soporte", "Técnico/a de soporte",
    ])
    def test_tecnico_soporte_es_soporte_tecnico(self, cfg, titulo):
        r = evaluar(cfg, titulo)
        assert not r["excluded"], r["exclude_reason"]
        assert r["perfil"] == "soporte"

    @pytest.mark.parametrize("titulo", [
        "Backend Developer (Junior / Semi Senior)", "Desarrollador React Jr/SSR", "Desarrollador Python Jr. / Ssr.",
        "Mesa de ayuda IT JR SSR", "Desarrollador Node.js Junior o Semi-Senior", "Desarrollador React Ssr/Jr",
    ])
    def test_un_titulo_que_acepta_junior_y_semi_senior_se_conserva(self, cfg, titulo):
        r = evaluar(cfg, titulo)
        assert not r["excluded"], r["exclude_reason"]
        assert "Junior / Trainee / Pasante en el título" in motivos(r)

    def test_si_el_titulo_acepta_junior_el_texto_puede_repetir_semi_senior(self, cfg):
        aviso = "Buscamos Backend Developer Junior / Semi Senior con Python y Django para sumarse al equipo."
        r = evaluar(cfg, "Backend Developer (Junior / Semi Senior)", aviso)
        assert not r["excluded"], r["exclude_reason"]

    @pytest.mark.parametrize("titulo", [
        "Desarrollador React Semi Senior", "Desarrollador React Ssr", "Desarrollador React Ssr / Sr",
        "Desarrollador React Jr / Ssr / Sr", "Desarrollador React Junior - Líder Semi Senior",
    ])
    def test_sin_junior_o_con_niveles_mas_altos_se_sigue_descartando(self, cfg, titulo):
        assert "Seniority excluido en el título" in evaluar(cfg, titulo)["exclude_reason"]

    def test_el_texto_semi_senior_sigue_descartando_si_el_titulo_no_lo_dice(self, cfg):
        r = evaluar(cfg, "Desarrollador React Jr", "Buscamos un perfil semi senior con React y Node.js.")
        assert "Semi Senior" in r["exclude_reason"]

    @pytest.mark.parametrize("titulo", [
        "Quebracho Systems selecciona Desarrollador Python Jr", "Seleccionamos Desarrollador React Jr",
    ])
    def test_que_la_empresa_seleccione_no_es_un_puesto_de_seleccion(self, cfg, titulo):
        r = evaluar(cfg, titulo)
        assert not r["excluded"], r["exclude_reason"]

    @pytest.mark.parametrize("titulo", ["Analista de Selección IT Jr", "Seleccionador/a IT Jr"])
    def test_un_puesto_de_seleccion_de_personal_se_sigue_descartando(self, cfg, titulo):
        assert "No es un puesto de desarrollo" in evaluar(cfg, titulo)["exclude_reason"]
