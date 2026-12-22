"""Seguimiento en dos tiempos: un mensaje a los 7 días de postularte, otro 7 días después y la oferta sale de la lista."""

from datetime import datetime, timedelta

import pytest

from radar import db, demo
from radar.notifiers import formato
from tests.helpers import guardar


def hace(dias: int) -> str:
    return (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds")


def postulada(dias: int, uid: str = "a", seguimientos: int = 0, ultimo: int | None = None) -> int:
    """Una postulación de hace `dias` días, con `seguimientos` mensajes ya anotados (el último hace `ultimo` días)."""
    job_id = guardar(uid=uid)
    db.set_status(job_id, "postulada")
    with db.connect() as conn:
        conn.execute("UPDATE jobs SET status_at = ?, postulada_at = ?, seguimientos = ?, seguimiento_at = ? WHERE id = ?",
                     (hace(dias), hace(dias), seguimientos, hace(ultimo) if ultimo is not None else None, job_id))
    return job_id


def pendientes() -> list[int]:
    return [j["id"] for j in db.sin_novedades()]


class TestCuandoToca:
    @pytest.mark.parametrize("dias, seguimientos, ultimo, toca", [
        (6, 0, None, False),
        (7, 0, None, True),  # el primero, a la semana de postularte
        (13, 1, 6, False),
        (14, 1, 7, True),  # el segundo, 7 días después de haber escrito
        (30, 1, 3, False),  # si el primero salió tarde, el segundo también se corre
        (60, 2, 40, False),  # después del segundo no se insiste
    ])
    def test_a_los_7_dias_y_7_dias_despues_de_escribir(self, base, dias, seguimientos, ultimo, toca):
        job_id = postulada(dias, seguimientos=seguimientos, ultimo=ultimo)
        assert (pendientes() == [job_id]) is toca
        assert db.toca_seguimiento(db.get_job(job_id)) is toca

    def test_ya_escribi_la_saca_de_la_lista_y_despues_del_segundo_no_vuelve(self, base):
        job_id = postulada(9)
        assert db.anotar_seguimiento(job_id) and pendientes() == []
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET seguimiento_at = ?", (hace(7),))
        assert pendientes() == [job_id]
        assert db.anotar_seguimiento(job_id)
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET seguimiento_at = ?", (hace(90),))
        assert pendientes() == [] and db.get_job(job_id)["seguimientos"] == 2

    def test_un_doble_clic_cuenta_una_sola_vez(self, base):
        job_id = postulada(9)
        assert db.anotar_seguimiento(job_id) and not db.anotar_seguimiento(job_id)
        assert db.get_job(job_id)["seguimientos"] == 1

    @pytest.mark.parametrize("estado", ["entrevista", "rechazada", "descartada"])
    def test_si_hubo_novedades_no_toca(self, base, estado):
        job_id = postulada(9)
        db.set_status(job_id, estado)
        assert not db.toca_seguimiento(db.get_job(job_id)) and not db.anotar_seguimiento(job_id)

    def test_volver_a_postularte_empieza_de_cero(self, base):
        job_id = postulada(30, seguimientos=2, ultimo=10)
        assert "los mensajes de seguimiento que anotaste" in db.lo_que_borraria(db.get_job(job_id), "nueva")
        db.set_status(job_id, "nueva")
        db.set_status(job_id, "postulada")
        job = db.get_job(job_id)
        assert not job["seguimientos"] and job["seguimiento_at"] is None

    def test_una_base_vieja_suma_las_columnas(self, base):
        job_id = postulada(9)
        with db.connect() as conn:
            conn.execute("ALTER TABLE jobs DROP COLUMN seguimientos")
            conn.execute("ALTER TABLE jobs DROP COLUMN seguimiento_at")
        db.init_db()
        assert pendientes() == [job_id]


class TestMensaje:
    def test_el_segundo_dice_que_ya_escribiste(self, base):
        primero = formato.mensaje_seguimiento(db.get_job(postulada(9, "a")), nombre="Ana Prueba")
        segundo = formato.mensaje_seguimiento(db.get_job(postulada(16, "b", 1, 7)), nombre="Ana Prueba")
        assert "me postulé" in primero and "Te escribí" not in primero
        assert segundo.startswith("Hola, ¿cómo estás? Te escribí la semana pasada por mi postulación a")
        assert "ACME" in segundo and segundo.endswith("Ana Prueba")

    def test_si_paso_mas_tiempo_no_dice_la_semana_pasada(self, base):
        segundo = formato.mensaje_seguimiento(db.get_job(postulada(60, "b", 1, 30)), nombre="")
        assert "Te escribí hace 30 días" in segundo and len(segundo) <= 300


class TestPanel:
    def test_el_boton_esta_en_hoy_y_vuelve_a_la_lista(self, panel):
        cliente = panel[0]
        job_id = postulada(9)
        html = cliente.get("/hoy?perfil=desarrollo").get_data(as_text=True)
        assert "Ya escribí" in html and "Primer mensaje" in html
        r = cliente.post(f"/oferta/{job_id}/seguimiento", data={"volver": "hoy", "perfil": "desarrollo"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/hoy?perfil=desarrollo#seguimiento")
        html = cliente.get("/hoy").get_data(as_text=True)
        assert "Ya escribí</button>" not in html and "Seguimiento anotado" in html

    def test_el_segundo_se_anuncia_como_ultimo(self, panel):
        postulada(16, "b", 1, 7)
        assert "Segundo y último mensaje" in panel[0].get("/hoy").get_data(as_text=True)

    def test_en_la_oferta_se_ve_que_ya_escribiste_y_cuando_sigue(self, panel):
        cliente = panel[0]
        job_id = postulada(9)
        assert "Ya escribí" in cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        r = cliente.post(f"/oferta/{job_id}/seguimiento")
        assert r.headers["Location"].endswith(f"/oferta/{job_id}#seguimiento")
        html = cliente.get(f"/oferta/{job_id}").get_data(as_text=True)
        proximo = (datetime.now() + timedelta(days=7)).strftime("%d/%m/%Y")
        assert "Ya escribí</button>" not in html and f"te lo recuerdo el {proximo}" in html

    def test_si_todavia_no_toca_no_anota_nada(self, panel):
        job_id = postulada(2)
        panel[0].post(f"/oferta/{job_id}/seguimiento")
        assert not db.get_job(job_id)["seguimientos"]


def test_la_demo_muestra_los_dos_tiempos(base):
    demo.sembrar()
    assert sorted(j["seguimientos"] or 0 for j in db.sin_novedades()) == [0, 1]


def test_hoy_manda_a_rechazada_si_te_dijeron_que_no(panel):
    """«Descartada» es tu decisión; una respuesta negativa es «Rechazada» y cuenta en la efectividad."""
    postulada(9)
    html = panel[0].get("/hoy").get_data(as_text=True)
    assert "cambiá el estado a <b>Entrevista</b> o <b>Rechazada</b>" in html
