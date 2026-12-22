"""Alertas de empleo que te llegan por mail, leídas por IMAP desde una sola etiqueta de Gmail (base, apagada).

Muchos portales mandan alertas («10 empleos nuevos de Analista de Datos»). Esta fuente las lee de una única etiqueta
(`alertas_mail.etiqueta`, por ejemplo «Radar/Alertas», que armás con un filtro de Gmail) y las convierte en ofertas
con un lector por portal. Está apagada por defecto: se prende sumando `alertas_mail` a las fuentes activas.

Garantías:
- **Solo lectura.** La etiqueta se abre con EXAMINE (`select(..., readonly=True)`) y los mensajes se bajan con
  `BODY.PEEK[]`, que no los marca como leídos. Nunca se mueve, borra, etiqueta ni envía nada.
- **Una sola etiqueta.** No lee la bandeja de entrada ni ninguna otra carpeta.
- **Nada del contenido en los logs.** Sólo cantidades: ni asuntos, ni remitentes, ni textos. Los errores de IMAP se
  traducen a mensajes propios.
- **Nunca en la nube**, aunque la corrida de GitHub Actions tenga la cuenta de Gmail para mandar el resumen.

Todavía no hay lectores: el formato de cada alerta sale de ejemplos reales, que hacen falta (ver
`docs/alertas-mail.md`). Mientras tanto la fuente cuenta los mensajes y no crea ofertas.
"""

import base64
import imaplib
import os
import re
import ssl
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from email import message_from_bytes, policy
from email.utils import parseaddr, parsedate_to_datetime
from typing import Callable

from bs4 import BeautifulSoup

from ..notifiers.email import gmail_password, gmail_user
from .base import Source

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993
TIMEOUT = 30
ETIQUETA_POR_DEFECTO = "Radar/Alertas"
DIAS_POR_DEFECTO = 3
MAX_POR_DEFECTO = 50
# Los meses van en inglés en IMAP («20-Dec-2026»), sin importar el idioma de la PC: strftime("%b") no sirve.
MESES_IMAP = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass
class MensajeAlerta:
    """Un mail de alerta ya decodificado, listo para el lector de su portal."""
    remitente: str  # la dirección («alertas@portal.com»)
    asunto: str
    fecha: datetime | None
    texto: str  # el cuerpo en texto plano (o el HTML pasado a texto)
    html: str = ""
    enlaces: list[tuple[str, str]] = field(default_factory=list)  # (texto, href), solo http(s)

    @property
    def dominio(self) -> str:
        """El dominio del remitente («portal.com»); vacío si el remitente no es una dirección."""
        return self.remitente.rpartition("@")[2].lower() if "@" in self.remitente else ""


# Un lector por portal: recibe el mensaje y devuelve ofertas (dicts de `Source.make_job`). La clave es el dominio del
# remitente («portal.com» también cubre «mail.portal.com»). Vacío hasta tener ejemplos reales de cada alerta.
LECTORES: dict[str, Callable[["AlertasMail", MensajeAlerta], list[dict]]] = {}


def lector_para(dominio: str):
    """El lector registrado para ese dominio o uno de sus padres («mail.portal.com» → «portal.com»), o None."""
    partes = (dominio or "").lower().split(".")
    for i in range(len(partes) - 1):
        lector = LECTORES.get(".".join(partes[i:]))
        if lector:
            return lector
    return None


def conf(cfg: dict) -> dict:
    """La sección `alertas_mail` con sus valores por defecto (etiqueta, días hacia atrás y tope de mensajes)."""
    c = cfg.get("alertas_mail") or {}
    etiqueta = c.get("etiqueta")
    dias, maximo = c.get("dias"), c.get("max_mensajes")
    return {
        "etiqueta": etiqueta.strip() if isinstance(etiqueta, str) and etiqueta.strip() else ETIQUETA_POR_DEFECTO,
        "dias": max(1, int(dias)) if isinstance(dias, int) and not isinstance(dias, bool) else DIAS_POR_DEFECTO,
        "max_mensajes": (max(1, int(maximo)) if isinstance(maximo, int) and not isinstance(maximo, bool)
                         else MAX_POR_DEFECTO),
    }


def fecha_imap(dia: date) -> str:
    """La fecha en el formato de IMAP («20-Dec-2026»), siempre con el mes en inglés."""
    return f"{dia.day:02d}-{MESES_IMAP[dia.month - 1]}-{dia.year}"


def nombre_buzon(etiqueta: str) -> str:
    """La etiqueta de Gmail como nombre de buzón IMAP: UTF-7 modificado (RFC 3501) y entre comillas.

    «Radar/Alertas» → «"Radar/Alertas"»; «Búsquedas» → «"B&APo-squedas"».
    """
    if any(c in etiqueta for c in '"\\\r\n'):
        raise ValueError("La etiqueta no puede tener comillas, barras invertidas ni saltos de línea.")
    salida, pendiente = [], []

    def volcar():
        if pendiente:
            crudo = base64.b64encode("".join(pendiente).encode("utf-16-be")).decode("ascii").rstrip("=")
            salida.append("&" + crudo.replace("/", ",") + "-")
            pendiente.clear()

    for c in etiqueta:
        if 0x20 <= ord(c) <= 0x7E:
            volcar()
            salida.append("&-" if c == "&" else c)
        else:
            pendiente.append(c)
    volcar()
    return '"' + "".join(salida) + '"'


def _texto_de_html(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)


def decodificar(crudo: bytes) -> MensajeAlerta:
    """Arma el `MensajeAlerta` de un mail crudo: remitente, asunto, fecha, texto y enlaces http(s)."""
    msg = message_from_bytes(crudo, policy=policy.default)
    remitente = parseaddr(str(msg.get("From", "")))[1].strip().lower()
    try:
        fecha = parsedate_to_datetime(str(msg.get("Date", ""))) if msg.get("Date") else None
    except (TypeError, ValueError):
        fecha = None
    plano = msg.get_body(preferencelist=("plain",))
    html_parte = msg.get_body(preferencelist=("html",))
    html = html_parte.get_content() if html_parte is not None else ""
    texto = plano.get_content() if plano is not None else (_texto_de_html(html) if html else "")
    enlaces = []
    if html:
        for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
            href = a["href"].strip()
            if re.match(r"https?://", href, re.I):
                enlaces.append((a.get_text(" ", strip=True), href))
    return MensajeAlerta(remitente=remitente, asunto=str(msg.get("Subject", "")).strip(), fecha=fecha,
                         texto=texto.strip(), html=html, enlaces=enlaces)


def conectar_imap():
    """Abre la conexión cifrada con Gmail (los tests la reemplazan por una falsa)."""
    return imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT, ssl_context=ssl.create_default_context(), timeout=TIMEOUT)


@dataclass
class Lectura:
    """Lo que se bajó de la etiqueta: los mails crudos (los más nuevos) y cuántos había en el período."""
    crudos: list[bytes]
    total: int


def leer_mensajes(etiqueta: str, dias: int, maximo: int, usuario: str, clave: str) -> Lectura:
    """Baja, en solo lectura, los mails de los últimos `dias` días de la etiqueta (los más nuevos, hasta `maximo`).

    Todo error sale como RuntimeError con un mensaje propio, sin nada del contenido de los mails ni de la cuenta.
    """
    if en_la_nube():  # la corrida de GitHub Actions tiene la cuenta de Gmail para el resumen: nunca lee el correo
        raise RuntimeError("Las alertas por mail no corren en la nube.")
    if not (usuario and clave):
        raise RuntimeError("Faltan GMAIL_USER y GMAIL_APP_PASSWORD en el .env (los mismos del resumen por mail).")
    try:
        buzon = nombre_buzon(etiqueta)
    except ValueError as e:
        raise RuntimeError(str(e)) from None
    maximo = max(1, maximo)  # con 0, uids[-0:] serían todos
    try:
        imap = conectar_imap()
    except Exception:
        raise RuntimeError(f"No se pudo conectar con {IMAP_HOST}.") from None
    try:
        try:
            imap.login(usuario, clave)
        except Exception:  # también una clave con caracteres que no son ASCII: el error mostraría parte de ella
            raise RuntimeError("Gmail no aceptó el inicio de sesión por IMAP: revisá la contraseña de aplicación y "
                               "que IMAP esté activado en Gmail.") from None
        estado, _ = imap.select(buzon, readonly=True)  # EXAMINE: el servidor no deja cambiar nada
        if estado != "OK":
            raise RuntimeError(f"No existe la etiqueta «{etiqueta}» en Gmail (revisá el nombre exacto).")
        desde = fecha_imap(date.today() - timedelta(days=dias))
        estado, datos = imap.uid("SEARCH", None, "SINCE", desde)
        if estado != "OK":
            raise RuntimeError("Gmail no respondió la búsqueda de la etiqueta.")
        uids = (datos[0] or b"").split() if datos else []
        crudos = []
        for uid in uids[-maximo:]:
            estado, partes = imap.uid("FETCH", uid, "(BODY.PEEK[])")  # PEEK: no lo marca como leído
            if estado != "OK":
                continue
            crudos.extend(p[1] for p in partes if isinstance(p, tuple) and len(p) > 1 and isinstance(p[1], bytes))
        return Lectura(crudos=crudos, total=len(uids))
    except RuntimeError:
        raise
    except (OSError, imaplib.IMAP4.error):
        raise RuntimeError("Se cortó la conexión IMAP con Gmail.") from None
    except Exception as e:  # sólo el tipo: el mensaje podría traer datos de la respuesta
        raise RuntimeError(f"Falló la lectura IMAP ({type(e).__name__}).") from None
    finally:
        try:
            imap.logout()
        except Exception:  # con la conexión muerta, LOGOUT falla y no cierra el socket
            try:
                imap.shutdown()
            except Exception:
                pass


def resumen_de_prueba(c: dict) -> str:
    """Para `python -m radar probar-alertas`: cuántos mails hay en la etiqueta y de qué dominios (sin asuntos ni
    textos), y cuáles tienen lector. Sirve para saber de qué portales hacen falta ejemplos."""
    lectura = leer_mensajes(c["etiqueta"], c["dias"], c["max_mensajes"], gmail_user(), gmail_password())
    dominios: dict[str, int] = {}
    for crudo in lectura.crudos:
        try:
            dominio = decodificar(crudo).dominio or "(sin remitente)"
        except Exception:
            dominio = "(mal formado)"
        dominios[dominio] = dominios.get(dominio, 0) + 1
    lineas = [f"Etiqueta «{c['etiqueta']}», desde hace {c['dias']} días: {lectura.total} mensajes"
              + (f" (se leyeron los {len(lectura.crudos)} más nuevos)" if len(lectura.crudos) < lectura.total else "")
              + ". Sólo lectura."]
    for dominio, n in sorted(dominios.items(), key=lambda d: (-d[1], d[0])):
        lineas.append(f"  {dominio}: {n} {'(con lector)' if lector_para(dominio) else '(sin lector todavía)'}")
    return "\n".join(lineas)


def en_la_nube() -> bool:
    """True si corre en GitHub Actions."""
    return os.environ.get("GITHUB_ACTIONS", "").lower() == "true"


class AlertasMail(Source):
    """Ofertas de las alertas por mail de una etiqueta de Gmail. Apagada salvo que esté en las fuentes activas."""
    name = "alertas_mail"
    label = "Alertas por mail"

    def search(self):
        """Lee la etiqueta en solo lectura y pasa cada mail por el lector de su portal. Loguea sólo cantidades."""
        if en_la_nube():
            self.log("Alertas por mail: no corre en la nube.")
            return
        c = conf(self.cfg)
        lectura = leer_mensajes(c["etiqueta"], c["dias"], c["max_mensajes"], gmail_user(), gmail_password())
        reconocidos = ofertas = fallidos = 0
        for crudo in lectura.crudos:
            try:
                mensaje = decodificar(crudo)
                lector = lector_para(mensaje.dominio)
                trabajos = list(lector(self, mensaje) or []) if lector else None
            except Exception:  # un mail mal formado o un lector que falla no cortan la lectura ni se loguean
                fallidos += 1
                continue
            if trabajos is None:
                continue
            reconocidos += 1
            for job in trabajos:
                if job.get("url") and not re.match(r"https?://", job["url"], re.I):
                    continue
                ofertas += 1
                yield job
        leidos = f" (se leyeron los {len(lectura.crudos)} más nuevos)" if len(lectura.crudos) < lectura.total else ""
        self.log(f"Alertas por mail: {lectura.total} mensajes en la etiqueta{leidos}, {reconocidos} de portales "
                 f"conocidos, {ofertas} ofertas" + (f", {fallidos} que no se pudieron leer." if fallidos else "."))
