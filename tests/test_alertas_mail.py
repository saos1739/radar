"""Alertas por mail (IMAP): solo lectura, una sola etiqueta, nada del contenido en los logs y nunca en la nube.

Todo con un servidor IMAP falso: ningún test se conecta a Gmail.
"""

import imaplib
from datetime import date
from email.message import EmailMessage

import pytest

from radar import ci
from radar.config import load_config
from radar.sources import ALL_SOURCES
from radar.sources import alertas_mail as am


def _mail(remitente="alertas@portal-ficticio.com", asunto="5 empleos nuevos: Analista de Datos Jr",
          texto="Analista de Datos Jr en Globex", html=None) -> bytes:
    msg = EmailMessage()
    msg["From"] = f"Portal Ficticio <{remitente}>"
    msg["To"] = "ana.demo@example.com"
    msg["Subject"] = asunto
    msg["Date"] = "Mon, 21 Dec 2026 09:30:00 -0300"
    msg.set_content(texto)
    if html:
        msg.add_alternative(html, subtype="html")
    return msg.as_bytes()


class ImapFalso:
    """Registra cada comando; los que modifican el buzón hacen fallar el test."""

    def __init__(self, mensajes=(), etiquetas=("Radar/Alertas",), login_ok=True):
        self.mensajes = list(mensajes)
        self.etiquetas = {am.nombre_buzon(e) for e in etiquetas}
        self.login_ok = login_ok
        self.comandos = []
        self.seleccion = None

    def login(self, usuario, clave):
        self.comandos.append(("login", usuario))
        if not self.login_ok:
            raise imaplib.IMAP4.error(b"[AUTHENTICATIONFAILED] Invalid credentials (Failure)")
        return "OK", [b"ok"]

    def select(self, buzon="INBOX", readonly=False):
        self.comandos.append(("select", buzon, readonly))
        if buzon not in self.etiquetas:
            return "NO", [b"[NONEXISTENT] Unknown Mailbox"]
        self.seleccion = (buzon, readonly)
        return "OK", [str(len(self.mensajes)).encode()]

    def uid(self, comando, *args):
        self.comandos.append(("uid", comando, *args))
        if comando == "SEARCH":
            return "OK", [b" ".join(str(i + 1).encode() for i in range(len(self.mensajes)))]
        if comando == "FETCH":
            assert args[1] == "(BODY.PEEK[])", "un FETCH sin PEEK marca el mail como leído"
            i = int(args[0]) - 1
            return "OK", [(f"{i + 1} (UID {i + 1} BODY[] {{1}}".encode(), self.mensajes[i]), b")"]
        raise AssertionError(f"comando no permitido: UID {comando}")

    def logout(self):
        self.comandos.append(("logout",))
        return "BYE", [b"bye"]

    def __getattr__(self, nombre):  # store, copy, move, expunge, append, delete…
        raise AssertionError(f"la lectura no puede usar {nombre}()")


@pytest.fixture
def imap(monkeypatch):
    """Instala un IMAP falso con credenciales de prueba; devuelve una función para cargarle mensajes."""
    monkeypatch.setenv("GMAIL_USER", "ana.demo@example.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "clave de prueba")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    estado = {}

    def instalar(**kwargs):
        estado["imap"] = ImapFalso(**kwargs)
        monkeypatch.setattr(am, "conectar_imap", lambda: estado["imap"])
        return estado["imap"]
    return instalar


def _fuente(cfg=None, logs=None):
    return am.AlertasMail(cfg or load_config(), (logs if logs is not None else []).append)


class TestSoloLectura:
    def test_abre_la_etiqueta_con_examine_y_baja_con_peek(self, imap):
        falso = imap(mensajes=[_mail(), _mail()])
        crudos = am.leer_mensajes("Radar/Alertas", 3, 50, "ana.demo@example.com", "x")
        assert len(crudos) == 2
        assert falso.seleccion == ('"Radar/Alertas"', True)
        assert [c[0] for c in falso.comandos] == ["login", "select", "uid", "uid", "uid", "logout"]

    def test_lee_solo_la_etiqueta_configurada(self, imap):
        falso = imap(mensajes=[_mail()], etiquetas=("Radar/Alertas", "INBOX"))
        am.leer_mensajes("Radar/Alertas", 3, 50, "u", "x")
        assert [c for c in falso.comandos if c[0] == "select"] == [("select", '"Radar/Alertas"', True)]

    def test_respeta_el_tope_y_se_queda_con_los_mas_nuevos(self, imap):
        falso = imap(mensajes=[_mail(asunto=f"alerta {i}") for i in range(5)])
        assert len(am.leer_mensajes("Radar/Alertas", 3, 2, "u", "x")) == 2
        assert [c[2] for c in falso.comandos if c[:2] == ("uid", "FETCH")] == [b"4", b"5"]

    def test_busca_desde_n_dias_con_el_mes_en_ingles(self, imap, monkeypatch):
        falso = imap(mensajes=[])
        am.leer_mensajes("Radar/Alertas", 3, 50, "u", "x")
        busqueda = next(c for c in falso.comandos if c[:2] == ("uid", "SEARCH"))
        assert busqueda[3] == "SINCE" and busqueda[4] == am.fecha_imap(date.today().fromordinal(
            date.today().toordinal() - 3))
        assert am.fecha_imap(date(2026, 12, 5)) == "05-Dec-2026"
        assert am.fecha_imap(date(2027, 1, 20)) == "20-Jan-2027"


class TestErrores:
    def test_sin_credenciales_no_se_conecta(self, imap, monkeypatch):
        falso = imap(mensajes=[_mail()])
        monkeypatch.setenv("GMAIL_APP_PASSWORD", "")
        with pytest.raises(RuntimeError, match="Faltan GMAIL_USER"):
            list(_fuente().search())
        assert falso.comandos == []

    def test_login_rechazado_da_un_mensaje_propio_y_cierra(self, imap):
        falso = imap(login_ok=False)
        with pytest.raises(RuntimeError, match="contraseña de aplicación") as e:
            am.leer_mensajes("Radar/Alertas", 3, 50, "u", "x")
        assert "AUTHENTICATIONFAILED" not in str(e.value)
        assert falso.comandos[-1] == ("logout",)

    def test_etiqueta_inexistente(self, imap):
        imap(etiquetas=("Otra",))
        with pytest.raises(RuntimeError, match="No existe la etiqueta «Radar/Alertas»"):
            am.leer_mensajes("Radar/Alertas", 3, 50, "u", "x")

    def test_sin_conexion(self, imap, monkeypatch):
        def caida():
            raise OSError("getaddrinfo failed")
        monkeypatch.setattr(am, "conectar_imap", caida)
        with pytest.raises(RuntimeError, match="No se pudo conectar"):
            am.leer_mensajes("Radar/Alertas", 3, 50, "u", "x")

    @pytest.mark.parametrize("etiqueta", ['Radar"Alertas', "Radar\\Alertas", "Radar\r\nAlertas"])
    def test_etiquetas_que_romperian_el_comando(self, etiqueta):
        with pytest.raises(ValueError):
            am.nombre_buzon(etiqueta)


class TestNombreDeLaEtiqueta:
    @pytest.mark.parametrize("etiqueta, buzon", [
        ("Radar/Alertas", '"Radar/Alertas"'),
        ("Búsquedas", '"B&APo-squedas"'),
        ("Entwürfe", '"Entw&APw-rfe"'),  # el ejemplo clásico del UTF-7 modificado
        ("I&D", '"I&-D"'),
        ("台北", '"&U,BTFw-"'),  # RFC 3501: «/» del base64 pasa a «,»
    ])
    def test_utf7_modificado_y_entre_comillas(self, etiqueta, buzon):
        assert am.nombre_buzon(etiqueta) == buzon


class TestSinContenidoEnLosLogs:
    def test_el_log_solo_tiene_cantidades(self, imap):
        imap(mensajes=[_mail(remitente="alertas@portal-secreto.com", asunto="Asunto privado",
                             texto="Texto privado del mail")])
        logs = []
        assert list(_fuente(logs=logs).search()) == []
        assert logs == ["Alertas por mail: 1 mensajes en la etiqueta, 0 de portales conocidos, 0 ofertas."]

    def test_un_mail_mal_formado_no_corta_ni_se_loguea(self, imap, monkeypatch):
        imap(mensajes=[_mail(), b"\x00\xff basura"])
        monkeypatch.setattr(am, "decodificar", lambda crudo: (_ for _ in ()).throw(ValueError("Texto privado")))
        logs = []
        assert list(_fuente(logs=logs).search()) == []
        assert "privado" not in " ".join(logs)


class TestLectores:
    def test_decodifica_remitente_asunto_fecha_texto_y_enlaces_http(self):
        html = ('<p>Analista de Datos Jr</p><a href="https://portal-ficticio.com/empleo/1">Ver</a>'
                '<a href="javascript:alert(1)">x</a><a href="mailto:a@b.com">y</a>')
        m = am.decodificar(_mail(html=html))
        assert m.remitente == "alertas@portal-ficticio.com" and m.dominio == "portal-ficticio.com"
        assert m.asunto.startswith("5 empleos nuevos") and m.fecha.year == 2026
        assert "Globex" in m.texto
        assert m.enlaces == [("Ver", "https://portal-ficticio.com/empleo/1")]

    def test_solo_html(self):
        msg = EmailMessage()
        msg["From"] = "x@portal-ficticio.com"
        msg.set_content("<b>Desarrollador Jr</b>", subtype="html")
        assert am.decodificar(msg.as_bytes()).texto == "Desarrollador Jr"

    def test_el_lector_del_portal_crea_ofertas_y_descarta_links_raros(self, imap, monkeypatch):
        imap(mensajes=[_mail(remitente="alertas@mail.portal-ficticio.com"), _mail(remitente="otro@ajeno.com")])

        def lector(fuente, mensaje):
            return [fuente.make_job("1", "Analista de Datos Jr", "Globex", url="https://portal-ficticio.com/1"),
                    fuente.make_job("2", "Trampa", "Globex", url="javascript:alert(1)")]
        monkeypatch.setitem(am.LECTORES, "portal-ficticio.com", lector)
        logs = []
        ofertas = list(_fuente(logs=logs).search())
        assert [o["title"] for o in ofertas] == ["Analista de Datos Jr"]
        assert ofertas[0]["source"] == "Alertas por mail" and ofertas[0]["uid"] == "alertas_mail:1"
        assert logs[-1] == "Alertas por mail: 2 mensajes en la etiqueta, 1 de portales conocidos, 1 ofertas."

    def test_lector_por_dominio_padre_sin_confundir_sufijos(self, monkeypatch):
        monkeypatch.setitem(am.LECTORES, "portal.com", lambda f, m: [])
        assert am.lector_para("mail.portal.com") is am.LECTORES["portal.com"]
        assert am.lector_para("otroportal.com") is None
        assert am.lector_para("portal.com.ar") is None

    def test_hoy_no_hay_lectores(self):
        assert am.LECTORES == {}  # se escriben con ejemplos reales: ver docs/alertas-mail.md


class TestApagadaYSoloEnTuPc:
    def test_apagada_por_defecto(self):
        cfg = load_config()
        assert "alertas_mail" in ALL_SOURCES
        assert "alertas_mail" not in cfg["busqueda"]["fuentes_activas"]
        assert "alertas_mail" not in cfg["busqueda"]["fuentes_ci"]

    def test_nunca_corre_en_la_nube(self, imap, monkeypatch):
        falso = imap(mensajes=[_mail()])
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        logs = []
        assert list(_fuente(logs=logs).search()) == []
        assert falso.comandos == [] and logs == ["Alertas por mail: no corre en la nube."]

    def test_la_corrida_de_la_nube_la_saca_aunque_este_en_la_lista(self):
        cfg = load_config()
        cfg["busqueda"] = {**cfg["busqueda"], "fuentes_ci": ["getonbrd", "alertas_mail"]}
        assert ci.fuentes_ci(cfg) == ["getonbrd"]
        sin_lista = {**cfg["busqueda"], "fuentes_activas": ["getonbrd", "alertas_mail"]}
        sin_lista.pop("fuentes_ci")
        assert ci.fuentes_ci({**cfg, "busqueda": sin_lista}) == ["getonbrd"]

    @pytest.mark.parametrize("seccion, esperado", [
        (None, {"etiqueta": "Radar/Alertas", "dias": 3, "max_mensajes": 50}),
        ({"etiqueta": "  ", "dias": True, "max_mensajes": "x"}, {"etiqueta": "Radar/Alertas", "dias": 3,
                                                                 "max_mensajes": 50}),
        ({"etiqueta": "Empleo", "dias": 0, "max_mensajes": 500}, {"etiqueta": "Empleo", "dias": 1,
                                                                  "max_mensajes": 500}),
    ])
    def test_configuracion_con_valores_por_defecto(self, seccion, esperado):
        assert am.conf({"alertas_mail": seccion} if seccion is not None else {}) == esperado


class TestProbarAlertas:
    def test_cuenta_por_dominio_sin_asuntos(self, imap):
        imap(mensajes=[_mail(remitente="a@portal-ficticio.com", asunto="Asunto privado"),
                       _mail(remitente="b@portal-ficticio.com"), _mail(remitente="c@otro.com")])
        salida = am.resumen_de_prueba(am.conf({}))
        assert "3 mensajes" in salida and "portal-ficticio.com: 2 (sin lector todavía)" in salida
        assert "privado" not in salida
