"""Funciones auxiliares: normalización de texto, HTTP y fechas."""

import html
import re
import time
import unicodedata
from datetime import datetime, timedelta

import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    ),
    "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
}

_session = requests.Session()
_session.headers.update(HEADERS)


def http_get(url, **kwargs):
    """GET con la sesión compartida (cabeceras de navegador) y 25 segundos de timeout por defecto."""
    kwargs.setdefault("timeout", 25)
    return _session.get(url, **kwargs)


def http_post(url, **kwargs):
    """POST con la sesión compartida (cabeceras de navegador) y 25 segundos de timeout por defecto."""
    kwargs.setdefault("timeout", 25)
    return _session.post(url, **kwargs)


def pause(cfg: dict) -> None:
    """Espera `busqueda.pausa_entre_pedidos_seg` (1 segundo por defecto) entre pedidos a un portal."""
    time.sleep(float(cfg.get("busqueda", {}).get("pausa_entre_pedidos_seg", 1.0)))


def norm(text: str) -> str:
    """Minúsculas y sin acentos, para comparar palabras clave."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


def dice_cubierta(titulo: str) -> bool:
    """True si el título avisa que la búsqueda terminó («Desarrollador Jr - POSICIÓN CUBIERTA»)."""
    return bool(re.search(r"\b(?:posicion|puesto|vacante|busqueda)\s+(?:ya\s+)?(?:cubiert|cerrad|finalizad)[ao]\b",
                          norm(titulo)))


def html_to_text(raw: str) -> str:
    """Pasa HTML a texto plano conservando párrafos y viñetas."""
    if not raw:
        return ""
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>|</h\d>", "\n", raw)
    raw = re.sub(r"(?i)<li[^>]*>", "• ", raw)
    raw = re.sub(r"<[^>]+>", "", raw)
    raw = html.unescape(raw)
    raw = re.sub(r"[ \t\r\f\v]+", " ", raw)
    raw = re.sub(r"\n\s*\n+", "\n\n", raw)
    return raw.strip()


def clean(text: str) -> str:
    """Decodifica entidades HTML y deja un solo espacio entre palabras."""
    return re.sub(r"\s+", " ", html.unescape(text or "")).strip()


def relative_date(text: str) -> str | None:
    """Convierte 'Hace 3 días', 'Ayer', 'Hace 5 horas' a fecha ISO (aproximada)."""
    t = norm(text)
    now = datetime.now()
    if not t:
        return None
    if "hoy" in t or "hora" in t or "minuto" in t:
        return now.date().isoformat()
    if "ayer" in t:
        return (now - timedelta(days=1)).date().isoformat()
    m = re.search(r"(\d+)\s*(dia|semana|mes)", t)
    if m:
        n = int(m.group(1))
        days = {"dia": 1, "semana": 7, "mes": 30}[m.group(2)] * n
        return (now - timedelta(days=days)).date().isoformat()
    m = re.search(r"\b(un|una)\s*(dia|semana|mes)", t)
    if m:
        days = {"dia": 1, "semana": 7, "mes": 30}[m.group(2)]
        return (now - timedelta(days=days)).date().isoformat()
    return None


# Empresas que el portal publica sin nombre («Confidencial», «Importante empresa del sector», «Empresa líder…»): no
# alcanzan para decir que dos avisos con el mismo título son la misma búsqueda, ni para buscarles un recruiter. Es la
# única lista: la usan la huella, la nube (`estado_ci`), los avisos y las cartas. «Empresa Distribuidora Sur» sí tiene
# nombre: después de «empresa» sólo cuentan las palabras que la describen sin nombrarla.
EMPRESA_SIN_NOMBRE = re.compile(
    r"\b(?:confidencial|reservad[oa])\b"
    r"|^(?:importante|reconocida|prestigiosa|destacada)\s+(?:empresa|compania|consultora|firma|grupo|organizacion)\b"
    r"|^empresa(?:$|\s+(?:lider|del|de\s+(?:la|el|los|las)|dedicada|en|con|importante|reconocida|prestigiosa"
    r"|multinacional|internacional|nacional|joven|familiar)\b)")
# Sufijos que no cambian la empresa: forma societaria, «.com», «Argentina» («Globex S.A.» = «Globex»).
SUFIJOS_EMPRESA = {"sa", "sau", "sas", "srl", "saic", "saci", "sacif", "sacifia", "sca", "inc", "llc", "ltd", "ltda",
                   "corp", "co", "gmbh", "plc", "sl", "bv", "com", "ar", "argentina", "de"}
# «Ref. 21636: Soporte Técnico / Olivos»: el código de referencia de la consultora identifica la búsqueda aunque el
# resto del título cambie entre una publicación y otra.
REFERENCIA = re.compile(r"\bref(?:erencia)?\s*\.?\s*(?:n(?:ro|um|o)?\s*[°º.]?\s*)?[:#]?\s*(\d{3,})")
# Lenguajes que se distinguen por un símbolo: sin esto «C#» y «C++» darían la misma huella.
SIMBOLOS_DE_LENGUAJE = (("c#", " csharp "), ("c++", " cpp "), ("f#", " fsharp "), (".net", " dotnet "))


def empresa_normalizada(company: str | None) -> str:
    """El nombre de una empresa listo para comparar (sin sufijos ni forma societaria); vacío si no tiene nombre."""
    return _empresa_de_la_huella(company or "")


def empresa_sin_nombre(company: str | None) -> bool:
    """True si el aviso no nombra la empresa: vacía, «Confidencial», «Importante empresa del sector», «S.A.» sola."""
    return not _empresa_de_la_huella(company or "")


def _empresa_de_la_huella(company: str) -> str:
    """La empresa sin paréntesis ni sufijos («Hooli de Argentina S.A. (antes…)» → «hooli»); vacía si no tiene nombre."""
    c = re.sub(r"\([^)]*\)", " ", norm(company))
    tokens = re.sub(r"[^a-z0-9]+", " ", c).split()
    if EMPRESA_SIN_NOMBRE.search(" ".join(tokens)):
        return ""
    letras = len(tokens)
    while letras > 0 and len(tokens[letras - 1]) == 1:  # «s a u» → «sau»
        letras -= 1
    if len(tokens) - letras >= 2:
        tokens = tokens[:letras] + ["".join(tokens[letras:])]
    while len(tokens) > 1 and tokens[-1] in SUFIJOS_EMPRESA:
        tokens.pop()
    if len(tokens) == 1 and tokens[0] in SUFIJOS_EMPRESA:  # «S.A.» sola
        return ""
    return "".join(tokens)


def fingerprint(title: str, company: str) -> str:
    """Huella para reconocer la misma búsqueda (en otro portal o republicada en el mismo): puesto + empresa.

    «Jr» y «Junior» valen lo mismo; la empresa no cuenta su forma societaria ni «.com»; un «Ref. 12345» de consultora
    reemplaza al resto del título. Si la empresa no tiene nombre, la huella termina en «|» y no sirve para unir; sin
    título, queda vacía.
    """
    t = norm(title or "")
    referencia = REFERENCIA.search(t)
    if referencia:
        t = f"ref {referencia.group(1)}"
    else:
        for simbolo, nombre in SIMBOLOS_DE_LENGUAJE:
            t = t.replace(simbolo, nombre)
        t = re.sub(r"[^a-z0-9 ]", " ", t)
        t = re.sub(r"\bjunior\b", "jr", t)
        t = re.sub(r"\b(a|o|de|la|el|en|para|con|y)\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return f"{t}|{_empresa_de_la_huella(company or '')}" if t else ""


def misma_ciudad(a: str | None, b: str | None) -> bool:
    """True si dos ubicaciones del mismo portal nombran la misma ciudad (la primera parte, antes de la coma) o si a
    una le falta. «Bahía Blanca» y «Rosario» no: un mismo título en otra ciudad es otro puesto."""
    ciudad_a, ciudad_b = (norm(x or "").split(",")[0].strip() for x in (a, b))
    return not ciudad_a or not ciudad_b or ciudad_a == ciudad_b


def sin_links(texto: str) -> str:
    """El texto sin direcciones web, para el log: en la nube queda guardado en GitHub y no tiene que nombrar avisos."""
    texto = re.sub(r"https?://[^\s)>\]\"']+", "(link)", texto)
    return re.sub(r"(?<=url: )/\S*", "(link)", texto)  # requests: «Max retries exceeded with url: /view?id=…»


def texto_republicado(marca: dict | None) -> str:
    """«publicado el 17/11/2026 y de nuevo el 22/12/2026», según la marca de republicado de la oferta; vacío si no
    tiene."""
    if not marca:
        return ""
    primera, ultima = ("/".join(reversed(marca[k].split("-"))) for k in ("primera", "ultima"))
    return f"publicado el {primera} y de nuevo el {ultima}"


def huella_anterior(title: str, company: str) -> str:
    """La huella de antes del 22/12/2026. Sólo sirve para reconocer lo que la nube ya avisó con ella."""
    t = re.sub(r"[^a-z0-9 ]", " ", norm(title))
    t = re.sub(r"\b(a|o|de|la|el|en|para|con|y)\b", " ", t)
    c = re.sub(r"[^a-z0-9]", "", norm(company or ""))
    return re.sub(r"\s+", " ", t).strip() + "|" + c
