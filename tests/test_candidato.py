"""Tus datos para las respuestas, la IA y las plantillas viven en perfil/candidato.json, que no se versiona.

El código y la nube funcionan sin ese archivo (con textos genéricos), el ejemplo versionado es ficticio y, si tu archivo
existe, ninguno de sus datos aparece en un archivo versionado.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from radar import ai, config, respuestas

RAIZ = Path(__file__).resolve().parent.parent
REAL = RAIZ / "perfil" / "candidato.json"
GIT_WINDOWS = Path("C:/Program Files/Git/cmd/git.exe")
# Tus documentos (la spec y el historial de cambios) nombran tu formación: decidís vos si los generalizás.
SIN_CONTROLAR = ("docs/", "CHANGELOG.md")
LARGO_MINIMO = 40  # textos más cortos («Inmediata», «Full time») pueden coincidir sin ser tuyos

DESARROLLO = {"title": "Desarrollador Full Stack Jr", "company": "ACME", "description": "React y Node.js."}
DATOS = {"title": "Analista de Datos Jr", "company": "ACME", "description": "SQL y Pandas."}
FUNCIONAL = {"title": "Analista Funcional Jr", "company": "ACME", "description": "Relevamiento de requerimientos."}
SOPORTE = {"title": "Técnico de Soporte IT Jr", "company": "ACME", "description": "Mesa de ayuda y Windows."}
AVISOS = [DESARROLLO, DATOS, FUNCIONAL, SOPORTE]


def _textos_con_ruta(valor, prefijo=""):
    """(«carta.datos.formacion», texto) de cada texto del JSON: los fallos nombran la clave, nunca tu dato."""
    if isinstance(valor, dict):
        for k, v in valor.items():
            yield from _textos_con_ruta(v, f"{prefijo}.{k}" if prefijo else k)
    elif isinstance(valor, list):
        for i, v in enumerate(valor):
            yield from _textos_con_ruta(v, f"{prefijo}[{i}]")
    elif isinstance(valor, str):
        yield prefijo, valor


def _claves(valor, prefijo=""):
    """Las rutas de claves de un JSON («carta.datos.formacion»), sin las notas que empiezan con «_»."""
    if not isinstance(valor, dict):
        return {prefijo}
    rutas = set()
    for k, v in valor.items():
        if not k.startswith("_"):
            rutas |= _claves(v, f"{prefijo}.{k}" if prefijo else k)
    return rutas


def _versionados() -> list[Path]:
    git = shutil.which("git") or (str(GIT_WINDOWS) if GIT_WINDOWS.exists() else None)
    if not git:
        pytest.skip("git no está instalado")
    try:
        salida = subprocess.run([git, "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("la carpeta no es un repo de git")
    return [RAIZ / r for r in salida.decode("utf-8").split("\0") if r and not r.startswith(SIN_CONTROLAR)]


def _en_versionados(buscados: dict) -> list[str]:
    """Dónde aparece cada texto ({clave: texto}) entre los archivos versionados; nombra la clave, nunca el texto."""
    encontrados = []
    for ruta in _versionados():
        try:
            texto = ruta.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        encontrados += [f"{ruta.relative_to(RAIZ)}: el texto de «{clave}»" for clave, b in buscados.items() if b in texto]
    return encontrados


@pytest.fixture
def sin_archivo(tmp_path, monkeypatch):
    """Como en la nube o en un clon nuevo: no hay candidato.json ni la variable."""
    monkeypatch.setattr(config, "CANDIDATO_PATH", tmp_path / "no_existe.json")


class TestNoSeVersiona:
    def test_candidato_json_esta_en_el_gitignore_y_el_ejemplo_no(self):
        reglas = (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
        assert "perfil/candidato.json" in reglas
        assert not any(r.strip() in ("perfil/", "perfil/*", "perfil/*.json") for r in reglas)

    def test_el_config_versionado_ya_no_trae_tus_datos(self):
        assert "candidato" not in json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))

    def test_si_tenes_el_archivo_sus_datos_no_aparecen_en_ningun_archivo_versionado(self):
        if not REAL.is_file():
            pytest.skip("sin perfil/candidato.json (la nube o un clon nuevo)")
        real = json.loads(REAL.read_text(encoding="utf-8"))
        buscados = {clave: t.strip() for clave, t in _textos_con_ruta({k: v for k, v in real.items() if k != "_nota"})
                    if t.strip() and (clave.startswith("vigilar") or len(t.strip()) >= LARGO_MINIMO)}
        encontrados = _en_versionados(buscados)
        assert not encontrados, "Datos de tu candidato.json en archivos versionados:\n" + "\n".join(encontrados)

    def test_el_banco_de_respuestas_esta_en_el_gitignore_y_sus_textos_en_ningun_archivo_versionado(self):
        assert "perfil/respuestas.md" in (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
        real = RAIZ / "perfil" / "respuestas.md"
        if not real.is_file():
            pytest.skip("sin perfil/respuestas.md (la nube o un clon nuevo)")
        ejemplo = config.RESPUESTAS_EJEMPLO.read_text(encoding="utf-8")  # lo que dejaste igual al ejemplo no es tuyo
        buscados = {f"renglón {n}": r.strip() for n, r in enumerate(real.read_text(encoding="utf-8-sig").splitlines(), 1)
                    if len(r.strip()) >= LARGO_MINIMO and r.strip() not in ejemplo}
        encontrados = _en_versionados(buscados)
        assert not encontrados, "Textos de tu respuestas.md en archivos versionados:\n" + "\n".join(encontrados)

    def test_tu_archivo_no_tiene_claves_que_el_ejemplo_no_documente(self):
        if not REAL.is_file():
            pytest.skip("sin perfil/candidato.json")
        real = json.loads(REAL.read_text(encoding="utf-8"))
        ejemplo = json.loads(config.CANDIDATO_EJEMPLO.read_text(encoding="utf-8"))
        sobrantes = {r for r in _claves(real) - _claves(ejemplo) if not r.startswith(("candidato.", "vigilar"))}
        assert not sobrantes


class TestEjemploFicticio:
    EJEMPLO = json.loads(config.CANDIDATO_EJEMPLO.read_text(encoding="utf-8"))

    def test_tiene_todas_las_secciones_que_lee_el_codigo(self):
        for seccion, tipo in config.SECCIONES_CANDIDATO.items():
            assert isinstance(self.EJEMPLO.get(seccion), tipo), seccion
        for perfil in ("desarrollo", "datos", "funcional", "soporte"):
            assert self.EJEMPLO["carta"][perfil]["formacion"] and self.EJEMPLO["mensaje"][perfil]
        for perfil in ("datos", "funcional", "soporte"):
            assert self.EJEMPLO["ia"][f"destacar_{perfil}"]

    def test_no_trae_mails_telefonos_ni_enlaces_reales(self):
        texto = json.dumps(self.EJEMPLO, ensure_ascii=False)
        assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", texto)
        assert not re.search(r"\+?\d[\d -]{7,}\d", texto)
        assert all("ana-demo" in enlace for enlace in self.EJEMPLO["enlaces"].values())

    def test_el_cv_de_ejemplo_tambien_es_ficticio(self):
        cv = (RAIZ / "perfil" / "cv.example.md").read_text(encoding="utf-8")
        assert "Ana Demo" in cv
        for mail in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", cv):
            assert mail.endswith("@example.com")
        for telefono in re.findall(r"\+54 ?9 ?\d+ ?[\d -]+", cv):
            assert "5555" in telefono


class TestSinElArchivo:
    """La nube y un clon nuevo no tienen candidato.json: todo funciona, sin datos de nadie."""

    def test_todas_las_secciones_quedan_vacias(self, sin_archivo):
        assert config.load_candidato() == {"candidato": {}, "enlaces": {}, "stack": "", "ia": {}, "carta": {},
                                           "mensaje": {}, "vigilar": []}

    @pytest.mark.parametrize("aviso", AVISOS, ids=["desarrollo", "datos", "funcional", "soporte"])
    def test_las_plantillas_son_genericas_y_completas(self, sin_archivo, aviso):
        carta = ai.template_letter(aviso, ["React"] if aviso is DESARROLLO else [])["carta"]
        mensaje = ai.mensaje_recruiter_plantilla(aviso, [])
        for texto in (carta, mensaje):
            assert "{" not in texto and "Busco mi primer empleo en IT" in texto
            assert "Ana Demo" not in texto and "ana-demo" not in texto and "GitHub" not in texto
        assert len(mensaje) <= 300

    def test_la_ia_recibe_reglas_y_enfoques_genericos(self, sin_archivo):
        assert ai.EXPERIENCIA_GENERICA in ai.system()
        for perfil in ("datos", "funcional", "soporte"):
            assert ai.DESTACAR_GENERICO[perfil] in ai.enfoque(perfil)
            assert "{" not in ai.enfoque(perfil)
        assert "PERFIL DEL CANDIDATO" in ai._candidate_context()

    def test_las_respuestas_se_omiten_salvo_la_pretension(self, sin_archivo):
        lista = respuestas.respuestas(config.load_candidato(), pretension_salarial="")
        assert [r["pregunta"] for r in lista] == ["¿Cuál es tu pretensión salarial?"]

    def test_la_nube_puede_pasarlo_por_variable(self, sin_archivo, monkeypatch):
        monkeypatch.setenv("RADAR_CANDIDATO_JSON", json.dumps({"enlaces": {"github": "github.com/de-la-nube"}}))
        assert "github.com/de-la-nube" in ai.mensaje_recruiter_plantilla(DESARROLLO, [])

    def test_un_archivo_roto_avisa_y_sigue_con_textos_genericos(self, tmp_path, monkeypatch, capsys):
        roto = tmp_path / "candidato.json"
        roto.write_text("{ esto no es json", encoding="utf-8")
        monkeypatch.setattr(config, "CANDIDATO_PATH", roto)
        assert config.load_candidato()["candidato"] == {}
        assert "No pude leer candidato.json" in capsys.readouterr().err

    def test_una_seccion_con_otro_tipo_cuenta_como_vacia(self, tmp_path, monkeypatch):
        raro = tmp_path / "candidato.json"
        raro.write_text(json.dumps({"enlaces": "github.com/x", "carta": {"datos": "texto suelto"}}), encoding="utf-8")
        monkeypatch.setattr(config, "CANDIDATO_PATH", raro)
        assert config.load_candidato()["enlaces"] == {}
        assert "analista de datos" in ai.template_letter(DATOS, [])["carta"]

    def test_un_archivo_que_no_esta_en_utf8_avisa_y_no_corta_nada(self, tmp_path, monkeypatch, capsys):
        ansi = tmp_path / "candidato.json"
        ansi.write_bytes('{"candidato": {"zona": "Lanús, fácil acceso"}}'.encode("cp1252"))
        monkeypatch.setattr(config, "CANDIDATO_PATH", ansi)
        assert config.load_candidato()["candidato"] == {}
        assert "Busco mi primer empleo en IT" in ai.template_letter(DESARROLLO, [])["carta"]
        assert "UTF-8" in capsys.readouterr().err

    def test_el_bom_del_bloc_de_notas_no_molesta(self, tmp_path, monkeypatch):
        con_bom = tmp_path / "candidato.json"
        con_bom.write_text('{"candidato": {"zona": "Lanús"}}', encoding="utf-8-sig")
        monkeypatch.setattr(config, "CANDIDATO_PATH", con_bom)
        assert config.load_candidato()["candidato"] == {"zona": "Lanús"}

    def test_valores_que_no_son_texto_cuentan_como_vacios(self, tmp_path, monkeypatch):
        raro = tmp_path / "candidato.json"
        raro.write_text(json.dumps({"ia": {"destacar_datos": ["Python", "SQL"], "experiencia": 3, "ubicacion": None},
                                    "carta": {"datos": {"formacion": None}, "cierre": ["x"]},
                                    "mensaje": {"datos": 7}, "enlaces": {"github": None}, "stack": "Python"}),
                        encoding="utf-8")
        monkeypatch.setattr(config, "CANDIDATO_PATH", raro)
        carta = ai.template_letter(DATOS, [])["carta"]
        assert "None" not in carta and "analista de datos" in carta
        assert ai.DESTACAR_GENERICO["datos"] in ai.enfoque("datos")
        assert ai.EXPERIENCIA_GENERICA in ai.system()
        assert "GitHub" not in ai.mensaje_recruiter_plantilla(DATOS, [])

    def test_sin_stack_la_plantilla_generica_no_inventa_uno(self, sin_archivo):
        carta = ai.template_letter(DESARROLLO, [])["carta"]
        mensaje = ai.mensaje_recruiter_plantilla(DESARROLLO, [])
        assert "desarrollo de software" not in carta + mensaje
        assert "Busco mi primer empleo en IT." in carta and "Busco mi primer empleo en IT." in mensaje
