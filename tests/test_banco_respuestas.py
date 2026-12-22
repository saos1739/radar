"""Banco de respuestas: tus textos de perfil/respuestas.md en la página «Respuestas» y la marca «trae preguntas»."""

import pytest

from radar import config, db, demo, respuestas, web
from tests.helpers import guardar

BANCO = """# Mis respuestas

> Nota general: no se muestra.

## Contanos de vos
> Hasta 500 caracteres.
Soy Ana y estudio programación.

Hago proyectos con React.

## ¿Por qué querés trabajar acá?

## Remuneración pretendida
$ 1 (dato de prueba)
"""


@pytest.fixture
def archivo(tmp_path, monkeypatch):
    """La ruta de un perfil/respuestas.md de prueba (sin crear)."""
    ruta = tmp_path / "respuestas.md"
    monkeypatch.setattr(config, "RESPUESTAS_PATH", ruta)
    return ruta


class TestBanco:
    def test_cada_titulo_es_una_pregunta_con_su_texto_y_su_nota(self):
        assert respuestas.banco(BANCO)[0] == {
            "pregunta": "Contanos de vos", "nota": "Hasta 500 caracteres.",
            "respuesta": "Soy Ana y estudio programación.\n\nHago proyectos con React."}

    def test_una_pregunta_sin_texto_se_omite(self):
        assert [r["pregunta"] for r in respuestas.banco(BANCO)] == ["Contanos de vos", "Remuneración pretendida"]

    def test_sin_archivo_no_hay_banco(self, archivo):
        assert respuestas.banco(config.load_respuestas()) == []

    def test_acepta_el_bom_y_los_finales_de_linea_del_bloc_de_notas(self, archivo):
        archivo.write_bytes("\ufeff## Hola\r\nTexto con eñe\r\n".encode())
        assert respuestas.banco(config.load_respuestas()) == [
            {"pregunta": "Hola", "respuesta": "Texto con eñe", "nota": ""}]

    def test_un_archivo_que_no_esta_en_utf8_avisa_y_no_corta_nada(self, archivo, capsys):
        archivo.write_bytes("## Años\nmañana".encode("cp1252"))
        assert config.load_respuestas() == "" and "respuestas.md" in capsys.readouterr().err

    def test_el_ejemplo_trae_las_preguntas_de_la_spec(self):
        preguntas = " ".join(r["pregunta"] for r in respuestas.banco(
            config.RESPUESTAS_EJEMPLO.read_text(encoding="utf-8"))).lower()
        for tema in ("contanos de vos", "remuneración", "empezar", "inglés"):
            assert tema in preguntas


class TestPagina:
    def test_muestra_tus_textos_con_boton_para_copiar(self, panel, archivo):
        archivo.write_text(BANCO, encoding="utf-8")
        html = panel[0].get("/respuestas").get_data(as_text=True)
        assert "Soy Ana y estudio programación." in html and 'data-target="banco-1"' in html
        assert "Hasta 500 caracteres." in html

    def test_sin_archivo_dice_como_crearlo(self, panel, archivo):
        html = panel[0].get("/respuestas").get_data(as_text=True)
        assert "perfil/respuestas.example.md" in html

    def test_la_demo_nunca_muestra_tus_textos(self, panel, archivo, monkeypatch):
        archivo.write_text("## Contanos de vos\nTexto privado", encoding="utf-8")
        monkeypatch.setitem(web.app.config, "DEMO", True)
        html = panel[0].get("/respuestas").get_data(as_text=True)
        assert "Texto privado" not in html and 'data-target="banco-1"' in html


class TestTraePreguntas:
    @pytest.mark.parametrize("valor, se_ve", [(True, True), (False, False), (None, False)])
    def test_se_ve_en_la_lista_en_hoy_y_en_la_oferta(self, panel, valor, se_ve):
        job_id = guardar(uid="a")
        db.set_extra(job_id, {"tiene_preguntas": valor})
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET rule_score = 90, published_at = found_at WHERE id = ?", (job_id,))
        for ruta in ("/", "/hoy", f"/oferta/{job_id}"):
            assert ("trae preguntas" in panel[0].get(ruta).get_data(as_text=True)) is se_ve, ruta

    def test_la_demo_tiene_un_ejemplo(self, base):
        demo.sembrar()
        with db.connect() as conn:
            assert any(web.trae_preguntas(j) for j in conn.execute("SELECT * FROM jobs"))
