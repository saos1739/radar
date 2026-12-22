"""El mail marca «sin leer completo» las ofertas cuyo aviso no se llegó a pedir."""

import pytest

from radar import db, scoring
from radar.notifiers.email import _job_html, _job_text
from tests.helpers import guardar

MARCA = "sin leer completo"


class TestMarcaEnElMail:
    @pytest.mark.parametrize("descripcion, extra, marcada", [
        ("", {}, True),  # sólo el título: quedó fuera del tope
        ("Fragmento…", {scoring.DESC_PARCIAL: True}, True),  # sólo el fragmento del listado
        ("Aviso completo con React.", {}, False),
        ("", {scoring.DESC_INCOMPLETA: True}, False),  # se pidió y no se consiguió: es otra cosa
        ("", {"manual": True}, False),  # la cargaste vos
    ])
    def test_solo_las_que_no_se_pidieron(self, base, descripcion, extra, marcada):
        job_id = guardar(descripcion)
        db.set_extra(job_id, extra)
        job = db.get_job(job_id)
        assert (MARCA in _job_html(job)) is marcada
        assert (MARCA in _job_text(job)) is marcada
