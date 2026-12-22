"""Canal de correo: resumen diario con las ofertas nuevas que encajan con el perfil (Gmail SMTP)."""

import os
import smtplib
import ssl
from collections.abc import Sequence
from datetime import datetime
from email.message import EmailMessage
from html import escape

from ..config import destinatario
from .base import Contexto, Notificador, Resultado
from .formato import (
    analisis_ia,
    antiguedad,
    consejo,
    es_reciente,
    etiqueta,
    faltantes,
    marca_perfil,
    mensaje_recruiter,
    motivos,
    puntaje,
    republicado,
    sin_leer,
    url_buscar_recruiter,
)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
PANEL_URL = "http://127.0.0.1:5050"


def gmail_user() -> str:
    """La cuenta de Gmail que envía el resumen (GMAIL_USER)."""
    return os.environ.get("GMAIL_USER", "").strip()


def gmail_password() -> str:
    # Las contraseñas de aplicación de Google se muestran con espacios: se quitan.
    """La contraseña de aplicación de Gmail (GMAIL_APP_PASSWORD), sin los espacios que muestra Google."""
    return os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()


def configured() -> bool:
    """True si están la cuenta y la contraseña de aplicación de Gmail."""
    return bool(gmail_user() and gmail_password())


def _settings(cfg: dict) -> dict:
    n = cfg.get("notificaciones", {})
    return {
        "habilitado": n.get("email_habilitado", True),
        "destinatario": destinatario(),
        "hora": int(n.get("hora_resumen", 8)),
        "minimo": int(n.get("puntaje_minimo_email", 60)),
        "enviar_vacio": bool(n.get("enviar_si_no_hay_novedades", False)),
    }


def _send(to: str, subject: str, html: str, text: str) -> None:
    if not configured():
        raise RuntimeError("Falta configurar GMAIL_USER y GMAIL_APP_PASSWORD (Configuración → Correo).")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Radar de Empleo <{gmail_user()}>"
    msg["To"] = to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ssl.create_default_context(), timeout=30) as s:
        s.login(gmail_user(), gmail_password())
        s.send_message(msg)


def _etiqueta_html(job) -> str:
    texto = etiqueta(job)
    if not texto:
        return ""
    colores = ("background:#fef3c7;color:#92400e" if texto in ("aplicá igual", "revisá el nivel")
               else "background:#dbeafe;color:#1e40af")
    return (f'<span style="display:inline-block;padding:2px 8px;margin-left:6px;border-radius:6px;'
            f'{colores};font-size:12px;font-weight:600">{escape(texto)}</span>')


def _perfil_html(job) -> str:
    """Marca las ofertas de funcional y de soporte, que van al final del resumen, después de las de desarrollo y datos."""
    marca = marca_perfil(job)
    if not marca:
        return ""
    return ('<span style="display:inline-block;padding:2px 8px;margin-left:6px;border-radius:6px;'
            f'background:#e0e7ff;color:#3730a3;font-size:12px;font-weight:600">{marca}</span>')


def _kit_html(job) -> str:
    """Lo necesario para postularte hoy: qué destacar, qué te falta, mensaje listo y dónde buscar al recruiter."""
    ia = analisis_ia(job)
    partes = []
    if ia.get("resumen"):
        partes.append(f'<div style="margin-bottom:4px"><b>El puesto:</b> {escape(str(ia["resumen"]))}</div>')
    if consejo(job):
        partes.append(f'<div style="margin-bottom:4px"><b>Qué destacar:</b> {escape(consejo(job))}</div>')
    if faltantes(job):
        partes.append('<div style="margin-bottom:4px"><b>Te falta en el CV:</b> '
                      f'{escape("; ".join(faltantes(job)))}</div>')
    partes.append('<div><b>Mensaje para el recruiter</b> (copialo y mandalo después de postularte):<br>'
                  f'<i>{escape(mensaje_recruiter(job))}</i></div>')
    buscador = url_buscar_recruiter(job)
    if buscador:
        partes.append(f'<div style="margin-top:4px"><a href="{escape(buscador)}" style="color:#2563eb">'
                      f'Buscar recruiters de {escape(job["company"])} en LinkedIn</a></div>')
    return ('<div style="background:#f3f4f6;border-left:3px solid #2563eb;padding:8px 10px;margin:8px 0;'
            f'font-size:13px;color:#374151">{"".join(partes)}</div>')


def _job_html(job, con_panel: bool = True) -> str:
    meta = " · ".join(escape(x) for x in (job["company"], job["location"], job["modality"], job["salary"]) if x)
    edad = antiguedad(job)
    if edad:
        color = "#166534;font-weight:600" if es_reciente(job) else "#4b5563"
        meta += f' · <span style="color:{color}">{escape(edad)}</span>'
    if republicado(job):
        meta += f' · <span title="{escape(republicado(job))}">republicado</span>'
    if sin_leer(job):
        meta += (' · <span style="color:#92400e;font-weight:600" title="El puntaje sale sólo del título y la zona: leé el '
                 'aviso antes de postularte">sin leer completo</span>')
    reasons = "".join(f"<li>{escape(r)}</li>" for r in motivos(job))
    enlace_panel = (
        f"""&nbsp;·&nbsp;
      <a href="{PANEL_URL}/oferta/{job["id"]}" style="color:#2563eb;font-size:13px">Abrir en el panel (carta lista)</a>"""
        if con_panel else ""
    )
    return f"""
    <tr><td style="padding:14px 0;border-bottom:1px solid #e5e7eb">
      <div style="font-size:16px;font-weight:600;color:#111827">
        <span style="display:inline-block;min-width:38px;padding:2px 6px;margin-right:6px;border-radius:6px;
              background:#dcfce7;color:#166534;font-size:13px;text-align:center">{puntaje(job)}</span>
        {escape(job["title"])}
        {_perfil_html(job)}{_etiqueta_html(job)}
      </div>
      <div style="color:#4b5563;font-size:13px;margin:4px 0">{meta} · <i>{escape(job["source"])}</i></div>
      <ul style="margin:6px 0 8px 18px;padding:0;color:#374151;font-size:13px">{reasons}</ul>
      {_kit_html(job)}
      <a href="{escape(job["url"] or "")}" style="color:#2563eb;font-size:13px">Ver aviso en {escape(job["source"])}</a>
      {enlace_panel}
    </td></tr>"""


def _job_text(job) -> str:
    meta = " · ".join(x for x in (job["company"], job["location"], job["modality"], job["salary"], antiguedad(job),
                                  "republicado" if republicado(job) else "", "sin leer completo" if sin_leer(job) else "")
                      if x)
    reasons = "\n".join(f"   - {r}" for r in motivos(job))
    marca = f" ({etiqueta(job)})" if etiqueta(job) else ""
    if marca_perfil(job):
        marca = f" [{marca_perfil(job)}]{marca}"
    kit = []
    if consejo(job):
        kit.append(f"   Qué destacar: {consejo(job)}")
    if faltantes(job):
        kit.append(f"   Te falta en el CV: {'; '.join(faltantes(job))}")
    kit.append(f"   Mensaje para el recruiter: {mensaje_recruiter(job)}")
    if url_buscar_recruiter(job):
        kit.append(f"   Buscar recruiter: {url_buscar_recruiter(job)}")
    cabecera = f"[{puntaje(job)}]{marca} {job['title']}"
    return "\n".join([cabecera, f"   {meta} ({job['source']})", reasons, *kit, f"   {job['url']}"]) + "\n"


class EmailNotificador(Notificador):
    """Canal de correo: manda el resumen diario por Gmail SMTP (SSL, puerto 465)."""
    nombre = "email"

    def configurado(self) -> bool:
        """True si están la cuenta y la contraseña de aplicación de Gmail."""
        return configured()

    def enviar(self, ofertas: Sequence, contexto: Contexto = Contexto()) -> Resultado:
        """Envía el resumen. Sin ofertas manda el aviso de «sin novedades» (el orquestador decide si corresponde)."""
        st = _settings(self.cfg)
        today = datetime.now().strftime("%d/%m/%Y")
        n = len(ofertas)
        if ofertas:
            plural = "s" if n != 1 else ""
            subject = f"Radar de Empleo · {n} oferta{plural} nueva{plural} para vos ({today})"
            intro = (f"Encontré <b>{n}</b> oferta{plural} nueva{plural} "
                     "en Argentina (Junior / Trainee / Pasantía) que encajan con tu CV.")
            rows = "".join(_job_html(j, contexto.con_panel) for j in ofertas)
            body_txt = "\n".join(_job_text(j) for j in ofertas)
        else:
            subject = f"Radar de Empleo · Sin ofertas nuevas hoy ({today})"
            intro = "Hoy no aparecieron ofertas nuevas que encajen con tu perfil. El radar sigue buscando."
            rows = ""
            body_txt = "Hoy no aparecieron ofertas nuevas que encajen con tu perfil."

        if contexto.fuentes_fallidas:
            fallidas = ", ".join(contexto.fuentes_fallidas)
            aviso_html = (f'<p style="color:#92400e;background:#fef3c7;padding:8px 10px;border-radius:6px;'
                          f'font-size:13px">⚠ Fuentes que fallaron hoy: {escape(fallidas)}. Se reintentan en la próxima corrida.</p>')
            body_txt += f"\n\n⚠ Fuentes que fallaron hoy: {fallidas}."
        else:
            aviso_html = ""
        pie = ("Los links “Abrir en el panel” funcionan con el Radar abierto en tu PC (iniciar_radar.bat). "
               f"Puntaje mínimo para avisar: {st['minimo']}. Podés cambiarlo en Configuración → Correo."
               if contexto.con_panel else
               f"Resumen generado en la nube (GitHub Actions). Puntaje mínimo para avisar: {st['minimo']}.")

        html = f"""<div style="font-family:Segoe UI,Arial,sans-serif;max-width:640px;margin:auto;color:#111827">
      <h2 style="margin:0 0 6px">Radar de Empleo</h2>
      <p style="color:#374151;margin:0 0 10px">{intro}</p>
      {aviso_html}
      <table style="width:100%;border-collapse:collapse">{rows}</table>
      <p style="color:#6b7280;font-size:12px;margin-top:18px">{pie}</p></div>"""

        _send(st["destinatario"], subject, html, f"{subject}\n\n{body_txt}")
        return Resultado(self.nombre, True, [j["id"] for j in ofertas])

    def enviar_prueba(self) -> None:
        """Manda un correo de prueba al destinatario configurado."""
        st = _settings(self.cfg)
        _send(
            st["destinatario"],
            "Radar de Empleo · Correo de prueba",
            "<p>¡Funciona! A partir de ahora vas a recibir el resumen diario de ofertas nuevas "
            f"a las {st['hora']}:00 aprox.</p>",
            f"¡Funciona! Vas a recibir el resumen diario de ofertas nuevas a las {st['hora']}:00 aprox.",
        )
