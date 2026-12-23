"""Fase 25: «Hoy» muestra una oferta por vez, con tu CV a mano, y pasa a la siguiente cuando decís qué hiciste."""

import json
import re
from datetime import date, timedelta

import pytest
from bs4 import BeautifulSoup

from radar import ai, cv_pdf, db, demo, hoy, web
from radar.notifiers import formato
from tests.helpers import oferta

PUNTAJE = {"score": 80, "reasons": [], "excluded": False, "exclude_reason": None, "etiqueta": "encaja",
           "perfil": "desarrollo"}


def guardar(uid, puntaje=80, **cambios) -> int:
    """Una oferta publicada hoy, lista para postularse; cuanto más puntaje, más arriba en la cola."""
    extra = {k: cambios.pop(k) for k in ("reasons", "perfil") if k in cambios}
    job = {**oferta(uid, titulo=f"Oferta {uid}"), "published_at": date.today().isoformat(), **cambios}
    return db.insert_job(job, {**PUNTAJE, "score": puntaje, **extra})


def cola() -> list:
    return [j["id"] for j in hoy.cola()]


@pytest.fixture
def tres(base):
    """Tres ofertas, de la mejor a la peor."""
    return guardar("a", 90), guardar("b", 80), guardar("c", 70)


class TestCola:
    def test_van_todas_y_no_solo_diez(self, base):
        for i in range(12):
            guardar(str(i))
        assert len(hoy.cola()) == 12

    def test_mas_tarde_la_manda_al_final(self, tres):
        a, b, c = tres
        assert cola() == [a, b, c]
        hoy.decidir(a, "mas_tarde")
        assert cola() == [b, c, a]
        hoy.decidir(b, "mas_tarde")
        assert cola() == [c, a, b]  # primero la que hace más que espera

    def test_si_la_volves_a_dejar_va_otra_vez_al_final(self, tres):
        a, b, c = tres
        for job_id in (a, b, c, a):
            hoy.decidir(job_id, "mas_tarde")
        assert cola() == [b, c, a]

    def test_manana_vuelve_a_su_lugar(self, tres):
        hoy.decidir(tres[0], "mas_tarde")
        ayer = json.loads(db.get_meta(hoy.CLAVE)) | {"dia": (date.today() - timedelta(days=1)).isoformat()}
        db.set_meta(hoy.CLAVE, json.dumps(ayer))
        assert cola() == list(tres) and hoy.ultima() is None

    def test_un_registro_roto_no_rompe_la_cola(self, tres):
        for roto in ("no es json", "[]", '{"dia": "%s", "mas_tarde": "x", "ultima": 3}' % date.today().isoformat()):
            db.set_meta(hoy.CLAVE, roto)
            assert cola() == list(tres) and hoy.ultima() is None


class TestDecidir:
    @pytest.mark.parametrize("decision", ["postulada", "descartada"])
    def test_cambia_el_estado_y_aparece_la_siguiente(self, tres, decision):
        a, b, c = tres
        assert hoy.decidir(a, decision)
        assert db.get_job(a)["status"] == decision and cola() == [b, c]

    def test_mas_tarde_no_cambia_el_estado(self, tres):
        assert hoy.decidir(tres[0], "mas_tarde")
        assert db.get_job(tres[0])["status"] == "nueva"

    def test_un_doble_clic_no_la_decide_dos_veces(self, tres):
        hoy.decidir(tres[0], "postulada")
        assert not hoy.decidir(tres[0], "descartada")
        assert db.get_job(tres[0])["status"] == "postulada" and hoy.ultima()["antes"] == "nueva"

    def test_un_doble_clic_en_mas_tarde_se_puede_deshacer(self, tres):
        assert hoy.decidir(tres[0], "mas_tarde") and not hoy.decidir(tres[0], "mas_tarde")
        hoy.deshacer()
        assert cola() == list(tres)

    def test_no_acepta_otra_cosa(self, tres):
        with pytest.raises(ValueError):
            hoy.decidir(tres[0], "rechazada")


class TestDeshacer:
    @pytest.mark.parametrize("decision", ["postulada", "descartada", "mas_tarde"])
    @pytest.mark.parametrize("antes", ["nueva", "interesa"])
    def test_la_ultima_vuelve_a_donde_estaba(self, tres, decision, antes):
        a, b, c = tres
        db.set_status(a, antes)
        hoy.decidir(a, decision)
        assert hoy.ultima()["job"]["id"] == a and hoy.ultima()["decision"] == decision
        assert hoy.deshacer()
        job = db.get_job(a)
        assert (job["status"], job["postulada_at"], job["cv_enviado"]) == (antes, None, None)
        assert cola() == [a, b, c] and hoy.ultima() is None

    def test_deshacer_mas_tarde_no_toca_las_otras_que_dejaste(self, tres):
        a, b, c = tres
        hoy.decidir(a, "mas_tarde")
        hoy.decidir(b, "mas_tarde")
        hoy.deshacer()
        assert cola() == [b, c, a]

    def test_deshacer_una_postulacion_conserva_lo_que_habias_dejado(self, tres):
        a, b, c = tres
        hoy.decidir(a, "mas_tarde")
        hoy.decidir(b, "postulada")
        hoy.deshacer()
        assert cola() == [b, c, a]

    def test_si_despues_la_cambiaste_no_se_deshace(self, tres):
        """La marcaste «Entrevista» desde su página: volver a «Nueva» borraría esas fechas."""
        hoy.decidir(tres[0], "postulada")
        db.set_status(tres[0], "entrevista")
        assert hoy.ultima() is None and not hoy.deshacer()
        assert db.get_job(tres[0])["status"] == "entrevista"

    def test_sin_nada_para_deshacer(self, tres):
        assert hoy.ultima() is None and not hoy.deshacer()


class TestPorQueYQueMirar:
    REGLAS = [{"p": 0, "t": "Piden hasta 1 año de experiencia (podés postular con tus proyectos)"},
              {"p": 25, "t": "Junior / Trainee / Pasante en el título"},
              {"p": 8, "t": "Publicada hoy o ayer: postularte temprano mejora tus chances"},
              {"p": 0, "t": "Republicado: publicado el 01/12/2026 y de nuevo el 09/12/2026"},
              {"p": 21, "t": "Coincide con tu stack principal: Python, SQL"},
              {"p": -10, "t": "Aviso escrito en inglés: la entrevista y el trabajo pueden ser en inglés"},
              {"p": 12, "t": "En CABA"}, {"p": 10, "t": "Modalidad remota"}]

    def analizada(self, **analisis) -> int:
        job_id = guardar("a", reasons=self.REGLAS)
        db.set_ai(job_id, {"puntaje": 80, **analisis})
        return db.get_job(job_id)

    def test_sin_ia_salen_de_las_reglas(self, base):
        job = db.get_job(guardar("a", reasons=self.REGLAS))
        assert formato.te_sirve(job) == ["Junior / Trainee / Pasante en el título",
                                         "Coincide con tu stack principal: Python, SQL", "En CABA"]
        # La antigüedad y «republicado» ya se ven al lado de la empresa.
        assert formato.ojo(job) == ["Piden hasta 1 año de experiencia (podés postular con tus proyectos)",
                                    "Aviso escrito en inglés: la entrevista y el trabajo pueden ser en inglés"]

    def test_con_ia_manda_lo_que_encontro_y_suma_lo_que_falta_en_el_cv(self, base):
        job = self.analizada(a_favor=["Pide SQL", "Es híbrido", "Es junior", "Otra"], requisitos_faltantes=["Power BI"])
        assert formato.te_sirve(job) == ["Pide SQL", "Es híbrido", "Es junior"]
        assert formato.ojo(job)[-1] == "No está en tu CV: Power BI"

    def test_un_analisis_raro_no_rompe_nada(self, base):
        job = self.analizada(a_favor="texto suelto", requisitos_faltantes=None)
        assert formato.te_sirve(job)[0] == "Junior / Trainee / Pasante en el título" and len(formato.ojo(job)) == 2


class TestPantalla:
    @pytest.fixture
    def ver(self, panel):
        """Abre «Hoy» y devuelve la página, siguiendo el POST si se le pasa uno."""
        cliente = panel[0]

        def _ver(ruta="/hoy", enviar=None):
            r = cliente.get(ruta) if enviar is None else cliente.post(ruta, data=enviar, follow_redirects=True)
            assert r.status_code == 200
            return BeautifulSoup(r.get_data(as_text=True), "html.parser")
        return _ver

    @pytest.fixture
    def tres(self, panel):
        return guardar("a", 90), guardar("b", 80), guardar("c", 70)

    def en_pantalla(self, pagina) -> str:
        titulos = pagina.select("#para-postular h2")
        assert len(titulos) <= 1
        return titulos[0].get_text(strip=True) if titulos else ""

    def test_muestra_una_sola_y_cuantas_quedan(self, ver, tres):
        pagina = ver()
        assert self.en_pantalla(pagina) == "Oferta a"
        texto = pagina.get_text(" ", strip=True)
        assert "Oferta b" not in texto and "Oferta c" not in texto and "Quedan 3 ofertas" in texto

    @pytest.mark.parametrize("decision, dice", [("postulada", "Te postulaste a"), ("descartada", "Descartaste"),
                                                ("mas_tarde", "Dejaste para más tarde")])
    def test_al_decir_que_hiciste_aparece_la_siguiente_y_se_puede_deshacer(self, ver, tres, decision, dice):
        pagina = ver(f"/oferta/{tres[0]}/decidir", {"decision": decision})
        assert self.en_pantalla(pagina) == "Oferta b"
        aviso = pagina.select_one(".deshacer")
        assert dice in aviso.get_text() and "Oferta a" in aviso.get_text()
        pagina = ver(aviso.form["action"], {})
        assert self.en_pantalla(pagina) == "Oferta a" and not pagina.select_one(".deshacer")
        assert db.get_job(tres[0])["status"] == "nueva"

    def test_las_tres_respuestas_estan_en_un_solo_formulario(self, ver, tres):
        """Así la demo en línea, que es de solo lectura, muestra un aviso y no tres."""
        form, = ver().select("#para-postular form")
        assert form["action"] == f"/oferta/{tres[0]}/decidir"
        assert [b["value"] for b in form.select("button[name=decision]")] == ["postulada", "descartada", "mas_tarde"]

    def test_una_respuesta_rara_avisa_y_no_cambia_nada(self, ver, tres):
        pagina = ver(f"/oferta/{tres[0]}/decidir", {"decision": "entrevista"})
        assert pagina.select_one(".flash.error") and self.en_pantalla(pagina) == "Oferta a"

    def test_deshacer_sin_nada_que_deshacer_lo_dice(self, ver, tres):
        assert "No hay nada para deshacer" in ver("/hoy/deshacer", {}).get_text()

    @pytest.mark.parametrize("ruta", ["/oferta/{}/decidir", "/hoy/deshacer"])
    def test_vuelve_al_perfil_que_estabas_mirando(self, panel, ruta):
        job_id = guardar("a", perfil="datos")
        r = panel[0].post(ruta.format(job_id), data={"decision": "mas_tarde", "perfil": "datos"})
        assert r.headers["Location"].endswith("/hoy?perfil=datos")

    def test_dice_por_que_te_sirve_y_que_mirar(self, ver):
        guardar("a", reasons=TestPorQueYQueMirar.REGLAS)
        texto = ver().select_one("#para-postular").get_text(" ", strip=True)
        assert "Te sirve" in texto and "En CABA" in texto and "Ojo" in texto and "Aviso escrito en inglés" in texto

    def test_el_link_y_la_descripcion_estan_a_mano(self, ver):
        guardar("a", description="Buscamos perfil junior con React.")
        tarjeta = ver().select_one("#para-postular")
        assert tarjeta.find("a", href="https://example.com/a")
        plegado, = tarjeta.select("details")
        assert not plegado.has_attr("open") and "Buscamos perfil junior con React." in plegado.get_text()
        assert "Leerlo acá" in plegado.summary.get_text()

    def test_si_el_radar_leyo_solo_un_fragmento_no_lo_hace_pasar_por_el_aviso(self, ver):
        guardar("a", extra={"descripcion_parcial": True}, description="Un pedacito del aviso")
        plegado, = ver().select("#para-postular details")
        assert "Leerlo acá" not in plegado.summary.get_text() and "Un pedacito del aviso" in plegado.get_text()

    def test_un_aviso_cargado_a_mano_sin_link_no_ofrece_abrirlo(self, ver):
        guardar("a", url=None)
        tarjeta = ver().select_one("#para-postular")
        assert not tarjeta.find("a", string=re.compile("Abrir el aviso")) and "None" not in str(tarjeta)

    def test_el_resto_esta_plegado_y_no_se_perdio_nada(self, ver, tres):
        pagina = ver()
        for seccion in ("cargar", "embudo", "perfiles"):
            assert pagina.find("details", id=seccion) and not pagina.find("details", id=seccion).has_attr("open")
        assert pagina.find("details", id="perfiles").find("a", href="/hoy?perfil=datos")
        assert pagina.select_one(f'#para-postular a[href^="/oferta/{tres[0]}?"][href$="#carta"]')

    def test_viendo_un_perfil_lo_dice_y_deja_volver(self, ver):
        guardar("a", perfil="desarrollo")
        guardar("b", 70, perfil="datos")
        pagina = ver("/hoy?perfil=datos")
        assert self.en_pantalla(pagina) == "Oferta b" and "Queda 1 oferta" in pagina.get_text(" ", strip=True)
        assert pagina.find("details", id="perfiles").has_attr("open")
        assert pagina.select_one('#para-postular a[href="/hoy"]')

    def test_sin_ofertas_dice_que_hacer(self, ver):
        assert "No hay ofertas frescas" in ver().get_text() and not ver().select("#para-postular form")

    def test_el_seguimiento_aparece_solo_si_hay_a_quien_escribirle(self, ver, tres):
        assert not ver().find(id="seguimiento")
        db.set_status(tres[0], "postulada")
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET status_at = '2026-01-05T10:00:00' WHERE id = ?", (tres[0],))
        assert "Oferta a" in ver().find(id="seguimiento").get_text()


class TestTuCVaMano:
    @pytest.fixture
    def tarjeta(self, panel):
        guardar("a")
        return lambda: BeautifulSoup(panel[0].get("/hoy").get_data(as_text=True), "html.parser").select_one("#para-postular")

    @pytest.fixture
    def pdf(self, tmp_path, monkeypatch):
        ruta = tmp_path / "Ana_Prueba_CV.pdf"
        ruta.write_bytes(b"%PDF-1.4")
        monkeypatch.setenv("CANDIDATO_CV_PDF", str(ruta))
        return ruta

    def copia(self, tarjeta, texto: str) -> str:
        """Lo que copia el botón que dice eso."""
        boton = tarjeta.find("button", string=re.compile(texto))
        campo = tarjeta.find(id=boton["data-target"])
        return campo.get("value") if campo.name == "input" else campo.get_text()

    def test_copia_su_ubicacion_y_lo_abre(self, tarjeta, pdf):
        assert self.copia(tarjeta(), "Copiar la ubicación") == str(pdf)
        assert tarjeta().find("a", href="/cv/principal")

    def test_sin_configurarlo_dice_como(self, tarjeta):
        t = tarjeta()
        assert "CANDIDATO_CV_PDF" in t.get_text() and not t.find("a", href="/cv/principal")

    def test_al_postularte_queda_anotado_ese_aunque_haya_uno_adaptado(self, panel, pdf):
        job_id = guardar("a")
        db.set_cv_adaptado(job_id, {"titulo": "x"})
        panel[0].post(f"/oferta/{job_id}/decidir", data={"decision": "postulada"})
        assert db.cv_enviado(db.get_job(job_id))["tipo"] == "principal"

    def test_el_mensaje_es_el_que_guardaste_con_la_carta(self, tarjeta):
        assert "Oferta a" in self.copia(tarjeta(), "Copiar mensaje")
        db.set_letter(1, "Carta", "Mi mensaje corregido", by_ai=False)
        assert self.copia(tarjeta(), "Copiar mensaje") == "Mi mensaje corregido"

    def test_la_demo_no_usa_nada_tuyo(self, tarjeta, pdf, monkeypatch):
        def prohibido(*a, **k):
            pytest.fail("la demo no usa tu CV ni tus textos")
        monkeypatch.setitem(web.app.config, "DEMO", True)
        monkeypatch.setattr(cv_pdf, "para", prohibido)
        monkeypatch.setattr(ai, "mensaje_recruiter_plantilla", prohibido)
        t = tarjeta()
        assert self.copia(t, "Copiar la ubicación") == str(demo.CV_PRINCIPAL)
        assert "ana-demo" in self.copia(t, "Copiar mensaje") and str(pdf) not in str(t)


class TestEntrada:
    def test_el_nombre_del_radar_lleva_a_hoy(self, panel):
        pagina = BeautifulSoup(panel[0].get("/").get_data(as_text=True), "html.parser")
        assert pagina.select_one(".brand")["href"] == "/hoy"

    @pytest.mark.parametrize("en_demo", [False, True])
    def test_el_panel_se_abre_en_hoy(self, base, monkeypatch, tmp_path, en_demo):
        abiertas = []
        monkeypatch.setattr(web.webbrowser, "open", abiertas.append)
        monkeypatch.setattr(web.threading, "Timer", lambda _, f: type("Ya", (), {"start": staticmethod(f)}))
        monkeypatch.setattr(web.threading, "Thread", lambda **k: type("Nada", (), {"start": staticmethod(lambda: None)}))
        monkeypatch.setattr(web.app, "run", lambda **k: None)
        monkeypatch.setattr(web.acceso, "escucha_alguien", lambda puerto: False)
        monkeypatch.setattr(demo, "RUTA_BASE", tmp_path / "demo" / "demo.db")
        for clave in ("DEMO", "HUELLA"):  # `serve` los cambia: así vuelven a como estaban
            monkeypatch.setitem(web.app.config, clave, None)
        web.serve(demo=en_demo)
        assert abiertas == [f"http://127.0.0.1:{demo.PUERTO if en_demo else web.PORT}/hoy"]
