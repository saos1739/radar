"""El mismo aviso guardado dos veces se ve una sola vez, sin borrar nada. Empresas y avisos ficticios."""

import pytest

from radar import db, notifiers, repetidas, runner
from radar.config import load_config
from radar.util import fingerprint
from tests.fuentes_falsas import fuente
from tests.fuentes_falsas import oferta as oferta_falsa
from tests.helpers import oferta

PUNTAJE = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja",
           "perfil": "desarrollo"}
TEXTO = ("Buscamos una persona para el equipo de tecnología de una industria de primera línea. Va a instalar equipos, "
         "atender consultas de usuarios internos, administrar cuentas de correo, configurar impresoras, relevar inventario, "
         "documentar procedimientos, coordinar proveedores externos y acompañar mudanzas entre oficinas. Ofrecemos comedor, "
         "prepaga para la familia, capacitación permanente, descuentos en gimnasios y un ambiente de trabajo ameno.")
OTRO_TEXTO = " ".join(f"tarea{i} distinta{i}" for i in range(40))


def guardar(uid, titulo="Soporte IT Jr", empresa="Quebracho Systems", lugar="Morón, Buenos Aires", portal="Portal A",
            texto=TEXTO, puntaje=None, estado=None, fecha="2026-12-10"):
    job = {**oferta(uid, texto, titulo), "company": empresa, "location": lugar, "source": portal, "published_at": fecha,
           "fingerprint": fingerprint(titulo, empresa)}
    job_id = db.insert_job(job, {**PUNTAJE, **(puntaje or {})})
    if estado:
        db.set_status(job_id, estado)
    return job_id


def visibles():
    repetidas.marcar()
    return {j["id"] for j in db.list_jobs(status="nueva")}


class TestCualesSonLaMisma:
    @pytest.mark.parametrize("otra", [
        {},  # guardada dos veces igual
        {"texto": OTRO_TEXTO},  # mismo puesto, empresa y ciudad, con otro texto
        {"titulo": "Soporte IT Jr. Importante industria", "fecha": "2026-12-16"},  # le cambiaron el título
        {"empresa": "Quebracho Systems Consultores en RRHH", "portal": "Portal B", "lugar": "Ezeiza"},
        {"empresa": "Quebrachos Systems", "portal": "Portal B"},  # un error de tipeo en la empresa
        {"empresa": "Confidencial", "portal": "Portal B"},  # el otro portal no nombra la empresa, pero es el mismo texto
    ], ids=["igual", "otro texto", "otro título", "otra empresa parecida", "error de tipeo", "sin empresa"])
    def test_se_ve_una_sola(self, base, otra):
        ids = {guardar("a"), guardar("b", **otra)}
        assert len(visibles() & ids) == 1
        assert db.get_by_uid("a") and db.get_by_uid("b")  # no se borra ninguna

    @pytest.mark.parametrize("otra", [
        {"lugar": "Bahía Blanca, Buenos Aires"},  # el mismo aviso en otra ciudad es otro puesto
        {"titulo": "Analista de Datos Jr", "texto": OTRO_TEXTO},
        {"empresa": "Lapacho Digital", "portal": "Portal B"},
        {"empresa": "Confidencial", "portal": "Portal B", "texto": OTRO_TEXTO},  # sin empresa no alcanza el título
        {"empresa": "Confidencial", "portal": "Portal B", "texto": "Soporte a usuarios."},
    ], ids=["otra ciudad", "otro puesto", "otra empresa", "sin empresa y otro texto", "sin empresa y texto corto"])
    def test_se_ven_las_dos(self, base, otra):
        ids = {guardar("a"), guardar("b", **otra)}
        assert visibles() == ids

    def test_remotas_sin_ciudad_en_dos_regiones_son_la_misma(self, base):
        guardar("a", lugar="Argentina, Remote")
        guardar("b", lugar="Latin America")
        assert len(visibles()) == 1

    def test_tres_publicaciones_encadenadas_quedan_en_una(self, base):
        guardar("a")
        guardar("b", titulo="Soporte IT Jr para industria")
        guardar("c", titulo="Soporte IT Jr para industria", texto=OTRO_TEXTO)
        assert len(visibles()) == 1


class TestCualQueda:
    def test_la_mas_nueva(self, base):
        guardar("vieja", fecha="2026-11-20")
        nueva = guardar("nueva", fecha="2026-12-15")
        assert visibles() == {nueva}

    def test_la_abierta_antes_que_la_cerrada(self, base):
        abierta = guardar("a", fecha="2026-11-20")
        db.anotar_cierre(guardar("b", fecha="2026-12-15"), True)
        assert visibles() == {abierta}

    @pytest.mark.parametrize("estado", ["postulada", "descartada", "rechazada", "interesa"])
    def test_si_ya_hiciste_algo_con_una_la_otra_no_aparece_como_nueva(self, base, estado):
        guardar("a", fecha="2026-11-20", estado=estado)
        guardar("b", fecha="2026-12-15")
        assert visibles() == set()
        assert len(db.list_jobs(status=estado)) == 1

    def test_dos_postuladas_se_ven_las_dos(self, base):
        guardar("a", estado="postulada")
        guardar("b", estado="postulada")
        repetidas.marcar()
        assert len(db.list_jobs(status="postulada")) == 2

    def test_si_el_filtro_descarta_la_que_se_veia_vuelve_la_otra(self, base):
        vieja, nueva = guardar("a", fecha="2026-11-20"), guardar("b", fecha="2026-12-15")
        assert visibles() == {nueva}
        db.update_rule_score(nueva, {**PUNTAJE, "excluded": True, "exclude_reason": "x"})
        assert visibles() == {vieja}


class TestDondeSeNota:
    @pytest.fixture
    def par(self, base):
        hoy = db.now()[:10]
        ids = guardar("a", fecha=hoy), guardar("b", fecha=hoy)
        repetidas.marcar()
        return ids

    def test_en_hoy_los_contadores_la_preparacion_la_ia_y_el_mail(self, par):
        assert len(db.para_postular()) == 1
        assert db.counts(35)["nueva"] == 1 and db.por_perfil("nueva", 35)["desarrollo"] == 1
        assert len(db.para_preparar(0, 10)) == len(db.pending_ai(0, 10)) == len(notifiers.pending_jobs(0)) == 1

    def test_si_una_ya_se_aviso_la_otra_no_se_avisa(self, base):
        db.marcar_avisadas_viejas([guardar("a", fecha="2026-11-20")], dias=-1)
        guardar("b", fecha="2026-12-15")
        repetidas.marcar()
        assert notifiers.pending_jobs(0) == []

    def test_la_pagina_de_la_oferta_enlaza_las_otras_publicaciones(self, panel):
        cliente, *_ = panel
        guardar("a", fecha="2026-11-20")
        queda = guardar("b", fecha="2026-12-15", portal="Portal B")
        repetidas.marcar()
        pagina = cliente.get(f"/oferta/{queda}").get_data(as_text=True)
        assert "https://example.com/a" in pagina and "También en Portal A" in pagina

    @pytest.mark.parametrize("en_ci", [False, True])
    def test_la_busqueda_las_marca(self, base, monkeypatch, en_ci):
        monkeypatch.setattr(runner.ai, "available", lambda: False)
        listado = [oferta_falsa("1", "Desarrollador React Jr"), oferta_falsa("2", "Desarrollador React Jr (remoto)")]
        monkeypatch.setattr(runner, "ALL_SOURCES", {"f": fuente("f", [{**o, "description": TEXTO + " React y Node.js."}
                                                                     for o in listado])})
        runner.run_search("prueba", fuentes=["f"], en_ci=en_ci)
        assert sum(j["repetida_de"] is not None for j in db.all_jobs()) == 1

    def test_al_recalcular_las_reglas_tambien(self, base):
        db.set_meta("firma_reglas", "vieja")
        for uid in "ab":
            guardar(uid, "Desarrollador React Jr", texto="Perfil junior con React y Node.js. " + TEXTO, lugar="CABA")
        assert runner.recalcular_si_cambiaron_reglas(load_config()) == 2
        assert sum(j["repetida_de"] is not None for j in db.all_jobs()) == 1
