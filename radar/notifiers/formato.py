"""Datos de una oferta tal como se muestran en los avisos (comunes a todos los canales)."""

import json
from datetime import datetime
from urllib.parse import quote

from .. import ai
from ..config import nombre_candidato
from ..scoring import DESC_INCOMPLETA, DESC_PARCIAL, REPUBLICADA, dias_desde
from ..util import empresa_sin_nombre, texto_republicado

PREFIJO_STACK = "Coincide con tu stack principal: "


def puntaje(job) -> int:
    """El puntaje que manda: el de la IA si existe, si no el de las reglas."""
    return job["ai_score"] if job["ai_score"] is not None else job["rule_score"]


def etiqueta(job) -> str:
    """«encaja», «aplicá igual» o «revisá el nivel»; vacía en ofertas guardadas antes de la v2 hasta que se recalculen."""
    return job["etiqueta"] or ""


def perfil_guardado(job) -> str:
    """El perfil guardado de la oferta («desarrollo», «datos», «funcional», «soporte»); vacío si no trae."""
    try:
        return job["perfil"] or ""
    except (KeyError, IndexError, TypeError):
        return ""


def es_de_soporte(job) -> bool:
    """True si la oferta es del perfil «soporte» (se marca aparte en los avisos). Falso si no trae perfil."""
    return perfil_guardado(job) == "soporte"


# Perfiles opcionales que se marcan en los avisos (desarrollo y datos son los de siempre y no llevan marca).
MARCA_PERFIL = {"funcional": "Funcional", "soporte": "Soporte"}


def marca_perfil(job) -> str:
    """«Funcional» o «Soporte» para las ofertas de esos perfiles, que van al final del resumen; vacío en las demás."""
    return MARCA_PERFIL.get(perfil_guardado(job), "")


def _motivos_de_reglas(job) -> list:
    """Los motivos del puntaje por reglas, sin la antigüedad: se muestra aparte y calculada hoy, porque el motivo
    guardado puede estar desactualizado."""
    try:
        items = json.loads(job["rule_reasons"] or "[]")
    except ValueError:
        return []
    return [r for r in items if not str(r.get("t", "")).startswith("Publicada ")]


def motivos(job, limit: int = 3) -> list:
    """Los mejores motivos a favor y, aparte, todas las advertencias (penalizaciones) marcadas con ⚠."""
    items = _motivos_de_reglas(job)
    a_favor = [r["t"] for r in items if (r.get("p") or 0) > 0][:limit]
    advertencias = [f"⚠ {r['t']}" for r in items if (r.get("p") or 0) < 0]
    return a_favor + advertencias


def te_sirve(job, limit: int = 3) -> list:
    """Por qué conviene postularse: lo que la IA encontró a favor o, sin análisis, los mejores motivos de las reglas."""
    return _lista_ia(job, "a_favor", limit) or [r["t"] for r in _motivos_de_reglas(job) if (r.get("p") or 0) > 0][:limit]


def ojo(job, limit: int = 3) -> list:
    """Qué mirar antes de postularse: lo que advierten las reglas y lo que pide el aviso y no está en el CV, según la IA.
    «Republicado» no va: ya se ve al lado de la fecha."""
    de_reglas = [r["t"] for r in _motivos_de_reglas(job)
                 if (r.get("p") or 0) <= 0 and not r["t"].startswith("Republicado: ")]
    return (de_reglas + [f"No está en tu CV: {x}" for x in faltantes(job)])[:limit]


def antiguedad(job) -> str:
    """«publicada hoy», «publicada ayer» o «publicada hace N días». Vacía si el portal no informó la fecha.

    Sólo usa la fecha de publicación del portal, no la de hallazgo: cada corrida en la nube «descubre» todo de nuevo.
    """
    dias = dias_desde(job["published_at"])
    if dias is None:
        return ""
    if dias == 0:
        return "publicada hoy"
    if dias == 1:
        return "publicada ayer"
    return f"publicada hace {dias} días"


def _extra(job) -> dict:
    """Los datos sueltos de la oferta (`extra`), o {} si no trae o no se pueden leer."""
    try:
        datos = json.loads(job["extra"] or "{}")
    except (KeyError, IndexError, TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _marca_republicada(job) -> dict | None:
    return _extra(job).get(REPUBLICADA)


def sin_leer(job) -> bool:
    """True si todavía no se pidió el aviso completo (quedó fuera del tope de la búsqueda): el puntaje sale sólo del
    título y la zona. Las que se pidieron sin éxito y las que cargaste a mano no cuentan."""
    extra = _extra(job)
    if extra.get(DESC_INCOMPLETA) or extra.get("manual"):
        return False
    return bool(extra.get(DESC_PARCIAL)) or not (job["description"] or "").strip()


def republicado(job) -> str:
    """«Publicado el 17/11/2026 y de nuevo el 22/12/2026» si el portal publicó el aviso más de una vez; si no, vacío."""
    texto = texto_republicado(_marca_republicada(job))
    return texto[:1].upper() + texto[1:]


def es_reciente(job) -> bool:
    """True si se publicó hoy o ayer: las primeras postulaciones son las que más se leen. En un aviso republicado
    cuenta la primera vez."""
    dias = dias_desde((_marca_republicada(job) or {}).get("primera") or job["published_at"])
    return dias is not None and dias <= 1


def analisis_ia(job) -> dict:
    """El análisis de Gemini guardado en la oferta, o {} si no hay (o no se puede leer)."""
    try:
        datos = json.loads(job["ai_json"] or "{}")
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


def _stack_coincidente(job) -> list:
    """Las tecnologías que el scoring encontró en el aviso (se guardan sólo como texto en los motivos)."""
    try:
        items = json.loads(job["rule_reasons"] or "[]")
    except ValueError:
        return []
    for r in items:
        if str(r.get("t", "")).startswith(PREFIJO_STACK):
            return [t.strip() for t in r["t"][len(PREFIJO_STACK):].split(",") if t.strip()]
    return []


def mensaje_recruiter(job) -> str:
    """Mensaje corto para el recruiter: el de la IA si analizó la oferta; si no, la plantilla con el stack en común."""
    de_ia = analisis_ia(job).get("mensaje_recruiter")
    if isinstance(de_ia, str) and de_ia.strip():
        return de_ia.strip()
    return ai.mensaje_recruiter_plantilla(job, _stack_coincidente(job))


def empresa_conocida(job) -> bool:
    """True si el aviso nombra la empresa (no es una consultora anónima ni está vacío): sólo así tiene sentido buscarle
    un recruiter. La lista de nombres anónimos es la de la huella (`util.EMPRESA_SIN_NOMBRE`)."""
    return not empresa_sin_nombre(job["company"])


def url_buscar_recruiter(job) -> str:
    """Búsqueda de LinkedIn para encontrar al recruiter de la empresa. Vacía si la empresa es anónima.

    Es sólo un link: la herramienta no inicia sesión ni escribe a nadie, el contacto lo hacés vos.
    """
    if not empresa_conocida(job):
        return ""
    return "https://www.linkedin.com/search/results/people/?keywords=" + quote(f"recruiter {job['company'].strip()}")


def consejo(job) -> str:
    """Qué destacar al postular: el consejo de la IA o, sin IA, el stack en común con el aviso."""
    texto = analisis_ia(job).get("consejo")
    if isinstance(texto, str) and texto.strip():
        return texto.strip()
    stack = _stack_coincidente(job)
    return f"Destacá tus proyectos con {', '.join(stack[:4])}." if stack else ""


def _lista_ia(job, clave: str, limit: int) -> list:
    """Una lista del análisis de la IA como textos; vacía si no hay análisis o vino en otro formato."""
    items = analisis_ia(job).get(clave)
    return [str(x) for x in items[:limit]] if isinstance(items, list) else []


def faltantes(job, limit: int = 3) -> list:
    """Requisitos del aviso que no figuran en el CV, según la IA (para saberlo antes de postular)."""
    return _lista_ia(job, "requisitos_faltantes", limit)


def dias_desde_postulacion(job) -> int | None:
    """Días desde que te postulaste (la fecha de postulación o, si falta, la del último cambio de estado)."""
    claves = job.keys() if hasattr(job, "keys") else []
    valor = (job["postulada_at"] if "postulada_at" in claves else None) or job["status_at"]
    try:
        return max(0, (datetime.now() - datetime.fromisoformat(valor)).days)
    except (TypeError, ValueError):
        return None


def _seguimientos(job) -> int:
    """Cuántos mensajes de seguimiento anotaste; 0 si la oferta no trae el dato."""
    try:
        return job["seguimientos"] or 0
    except (KeyError, IndexError):
        return 0


def mensaje_seguimiento(job, nombre: str | None = None) -> str:
    """Mensaje corto (300 caracteres) para preguntarle al recruiter por una postulación sin novedades. Sin IA.

    El segundo mensaje (si ya anotaste uno) recuerda el anterior en lugar de repetirlo.

    Sólo usa el puesto, la empresa (si no es anónima) y el nombre que firma: `nombre` o, si es None, el del .env. No
    afirma nada que no sepas.
    """
    dias = dias_desde_postulacion(job)
    cuando = "La semana pasada" if dias is not None and dias < 14 else (f"Hace {dias} días" if dias else "Hace unos días")
    desde_el_primero = dias_desde(job["seguimiento_at"]) if _seguimientos(job) else None
    empresa = job["company"].strip() if empresa_conocida(job) else ""
    nombre = nombre_candidato() if nombre is None else nombre.strip()
    firma = f" {nombre}" if nombre else ""
    titulo = (job["title"] or "el puesto").strip()
    for con_empresa, largo_titulo in ((True, None), (False, None), (False, 80)):
        t = titulo if largo_titulo is None or len(titulo) <= largo_titulo else titulo[:largo_titulo - 1].rstrip() + "…"
        en = f" en {empresa}" if empresa and con_empresa else ""
        if desde_el_primero is not None:
            escribi = "la semana pasada" if desde_el_primero < 14 else f"hace {desde_el_primero} días"
            mensaje = (f"Hola, ¿cómo estás? Te escribí {escribi} por mi postulación a {t}{en}. ¿Hubo alguna novedad del "
                       f"proceso? Me sigue interesando y quedo a disposición. ¡Gracias!{firma}")
        else:
            mensaje = (f"Hola, ¿cómo estás? {cuando} me postulé a {t}{en} y quería saber si el proceso sigue abierto. "
                       f"Me sigue interesando mucho el puesto y tengo disponibilidad inmediata para una entrevista. "
                       f"¡Gracias!{firma}")
        if len(mensaje) <= 300:
            return mensaje
    return mensaje[:300]
