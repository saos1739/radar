"""Reglas de texto que comparten todos los perfiles: búsqueda de términos, años pedidos, inglés exigido o deseable,
modalidad y antigüedad del aviso."""

import re
from datetime import date, datetime
from functools import lru_cache

from ..util import norm

# Marcas de «deseable» en la oración o en el título de la sección: lo que acompañan no es un requisito.
DESEABLE = (
    "deseable", "deseables", "valorable", "valorables", "se valora", "se valorara", "valoramos", "sera valorado",
    "plus", "un plus", "suma", "sumara", "nice to have", "a plus", "is a plus", "preferred", "preferably",
    "preferable", "preferentemente", "preferiblemente", "bonus", "no excluyente", "no excluyentes",
    "no es excluyente", "no requerido", "not required", "opcional",
)

# Marcas de requisito: en la oración, o como título de una sección («Requisitos:», «Requirements»).
REQUISITO = (
    "excluyente", "excluyentes", "requisito", "requisitos", "requerimientos", "requerido", "requerida", "required",
    "requirements", "must", "must have", "indispensable", "imprescindible", "obligatorio", "que buscamos",
    "perfil buscado", "what you need", "what we need", "responsabilidades", "responsibilities", "tareas",
)

# Distancia máxima (en caracteres) entre una marca de «deseable» o de requisito y lo que califica, en la misma oración.
DISTANCIA_MARCA = 80

# Términos que se buscan como palabra entera aunque sean largos: «intern» no es «internacional», «internet» ni
# «sistemas internos».
PALABRAS_EXACTAS = {"intern"}

REMOTO = ["remoto", "remote", "home office", "teletrabajo", "100% remoto", "fully remote"]

# Exigencia de inglés avanzado / bilingüe. El candidato tiene B2: «intermedio», «intermedio-avanzado» y
# «upper intermediate» alcanzan, así que no figuran acá.
INGLES_AVANZADO = [
    "ingles avanzado", "ingles bilingue", "ingles fluido", "ingles nativo", "ingles c1", "ingles c2",
    "advanced english", "fluent english", "proficient english", "english proficient", "bilingual english",
    "nivel de ingles avanzado", "ingles oral avanzado", "ingles nivel avanzado", "excelente nivel de ingles",
    "english c1", "english c2", "c1 english", "c2 english", "bilingue", "bilingual", "english advanced",
    "english level advanced", "english fluent", "advanced level of english", "excellent english",
    "excellent command of english", "fluent in english", "fluency in english", "proficient in english",
    "proficiency in english", "excellent written and verbal communication skills in english",
    "excellent verbal and written communication skills in english",
]

# Rangos que arrancan en B2 («intermedio-avanzado», «upper intermediate to advanced»): se ignoran al buscar
# exigencias de inglés avanzado, porque el piso del rango ya lo cubre B2.
RANGO_B2_A_AVANZADO = re.compile(
    r"(?:upper[- ]intermediate|intermediate|intermedio)\s*(?:-|/|to|a|o)\s*(?:advanced|avanzado)"
)

# Frases que indican que el aviso acepta explícitamente candidatos sin experiencia laboral formal
ACEPTA_SIN_EXPERIENCIA = [
    "sin experiencia laboral", "sin experiencia previa", "experiencia academica", "proyectos personales",
    "proyectos academicos", "primer empleo", "primer trabajo", "formacion en bootcamps",
    "aprendizaje autodidacta", "pasantia", "programa de pasantias", "jovenes profesionales",
]

HIBRIDO = ["hibrido", "hybrid"]
PRESENCIAL = ["presencial", "on-site", "onsite", "on site"]

# Modalidad leída del aviso completo. «Remoto» que habla de la tarea («soporte remoto a usuarios») no es la modalidad.
REMOTO_TAREA = re.compile(
    r"(?<![a-z])(?:soporte|asistencia|acceso|atencion|conexion|conexiones|escritorio|monitoreo)"
    r"(?:\s+tecnic[oa]s?)?\s+(?:remot[oa]s?|a\s+distancia)(?![a-z])"
    r"|(?<![a-z])remote\s+(?:support|assistance|access|desktop|troubleshooting)(?![a-z])"
)
# «No es remoto», «no es 100% remoto»: el aviso aclara que no lo es.
NO_REMOTO = re.compile(
    r"(?<![a-z])no\s+(?:es\s+)?(?:un\s+puesto\s+|una\s+posicion\s+|un\s+trabajo\s+|una\s+busqueda\s+)?"
    r"(?:100\s?%\s*)?(?:remot[oa]|home\s*office|teletrabajo|full\s+remote)(?![a-z])"
    r"|(?<![a-z])not\s+(?:a\s+)?(?:fully\s+|100\s?%\s*)?remote(?![a-z])"
    r"|(?<![a-z])(?:no\s+(?:se\s+)?(?:ofrece|ofrecemos|hay|admite|acepta|contempla)|sin(?:\s+posibilidad\s+de)?)\s+"
    r"(?:trabajo\s+|modalidad\s+)?(?:remot[oa]|home\s*office|teletrabajo)(?![a-z])"
)
# «Un día remoto», «2 días de home office», «2 veces por semana trabajo remoto»: es híbrido aunque diga «remoto».
DIAS_REMOTOS = re.compile(
    r"(?<![a-z0-9])(?:un|uno|una|dos|tres|cuatro|[1-4])\s+(?:dias?|veces)\s+"
    r"(?:a\s+la\s+semana\s+|por\s+semana\s+|semanales?\s+)?"
    r"(?:de\s+)?(?:remoto|home\s*office|teletrabajo|trabajo\s+remoto)(?![a-z])"
    r"|(?<![a-z])(?:remoto|home\s*office|teletrabajo)\s+(?:los\s+|por\s+)?(?:un|uno|una|dos|tres|cuatro|[1-4])\s+"
    r"(?:dias?|veces)(?![a-z])"
)
# Remoto total dicho en el aviso: vale más que la ciudad y que la modalidad que carga el portal.
REMOTO_TOTAL = re.compile(
    r"(?<![a-z0-9])(?:100\s?%\s*(?:remot[oa]|remote|home\s*office|teletrabajo)"
    r"|(?:remot[oa]|remote|home\s*office)\s*100\s?%"
    r"|full(?:y|-)?\s*remote|totalmente\s+remot[oa]|completamente\s+remot[oa]|modalidad\s*:?\s*remot[oa]"
    r"|remote[- ]first)(?![a-z])"
)
# «Trabajo remoto», «work from home»: remoto total sólo si el aviso no nombra otra modalidad («híbrido, 2 veces por
# semana trabajo remoto», «3 días presenciales y 2 de work from home»).
REMOTO_GENERICO = re.compile(r"(?<![a-z0-9])(?:trabajo\s+remoto|work\s+from\s+home|desde\s+(?:tu|su)\s+casa)(?![a-z])")
OTRA_MODALIDAD = re.compile(r"(?<![a-z])(?:hibrid[oa]s?|hybrid|presencial(?:es|idad)?|on-?site|on\s+site)(?![a-z])")


# «Junior / Semi Senior», «Jr/SSR», «JR SSR», «Ssr o Jr»: el título acepta los dos niveles, así que un junior entra.
JUNIOR_O_SEMI_SENIOR = re.compile(r"""(?<![a-z0-9])(?:
      (?:junior|jr\.?|trainee) (?:\s*\+?\s*[/|,–-]\s*|\s+(?:o|y|a)\s+|\s+) (?:semi[\s_-]?senior|ssr\.?)
    | (?:semi[\s_-]?senior|ssr\.?) (?:\s*[/|,–-]\s*|\s+(?:o|y|a)\s+|\s+) (?:junior|jr\.?|trainee)
    )(?![a-z0-9])""", re.VERBOSE)


@lru_cache(maxsize=2048)
def _rx(term: str) -> re.Pattern:
    t = norm(term.strip())
    # Términos cortos (o que terminan en símbolo) van como palabra exacta; los largos aceptan sufijos
    # (ej. "desarroll" -> desarrollador, "senior" -> seniority).
    right = r"(?![a-z0-9])" if len(t) <= 5 or not t[-1].isalnum() or t in PALABRAS_EXACTAS else ""
    return re.compile(r"(?<![a-z0-9])" + re.escape(t) + right)


def find_term(text: str, terms) -> str | None:
    """El primer término que aparece en el texto como palabra (no como parte de otra), o None."""
    for term in terms:
        if term.strip() and _rx(term).search(text):
            return term.strip()
    return None


def find_all(text: str, terms) -> list:
    """Todos los términos que aparecen en el texto como palabra."""
    return [t.strip() for t in terms if t.strip() and _rx(t).search(text)]


# «Al menos 2 años», «minimum 3 years»: justo antes de la cifra, dice que es un piso de experiencia.
MINIMO_DE_ANIOS = r"(?:at least|minimum(?: of)?|minimo(?: de)?|al menos|como minimo|min\.)\s*$"
# «5+ años en el mercado», «8 años de trayectoria»: hablan de la empresa, no de lo que se pide.
ANIOS_DE_LA_EMPRESA = re.compile(
    r"\s*(?:de\s+experiencia\s+)?(?:en\s+el\s+(?:mercado|rubro|sector)|en\s+la\s+industria|de\s+trayectoria"
    r"|de\s+historia|in\s+the\s+(?:market|industry)|in\s+business)(?![a-z])"
)

# Los años escritos en letras, solos o junto a la cifra: «tres años», «tres (3) años», «3 (tres) años», «2 dos años».
NUMEROS = {"un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
           "diez": 10, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
           "ten": 10}
NUMERO_EN_LETRAS = f"(?:{'|'.join(NUMEROS)})"
NUMERO_ESCRITO = (
    rf"(?:{NUMERO_EN_LETRAS}\s*\(\s*\d{{1,2}}\s*\)|\d{{1,2}}\s*\(\s*{NUMERO_EN_LETRAS}\s*\)"
    rf"|\d{{1,2}}\s+{NUMERO_EN_LETRAS}|\d{{1,2}}|{NUMERO_EN_LETRAS})"
)
ANIOS_EN_LETRAS = re.compile(
    rf"(?<![a-z\d])(?:({NUMERO_ESCRITO})(\s*(?:a|-|–|o|y|to)\s*))?({NUMERO_ESCRITO})(\s*(?:\+|o\s+mas|or\s+more))?"
    r"(?=\s*(?:anos?|years?|yrs?)(?![a-z]))"
)


def _anios_en_cifras(desc: str) -> str:
    """El texto con los años en cifras: «tres (3) años» y «tres años» pasan a «3 años», y «3 o más años» a «3+ años»."""
    def cifra(numero: str) -> str:
        digitos = re.search(r"\d+", numero)
        return digitos.group(0) if digitos else str(NUMEROS[numero])

    def reemplazo(m) -> str:
        desde, union, hasta, o_mas = m.groups()
        return (cifra(desde) + union if desde else "") + cifra(hasta) + ("+" if o_mas else "")

    return ANIOS_EN_LETRAS.sub(reemplazo, desc)


def _menciones_anios(desc: str) -> list:
    """Cada «X años de experiencia» del texto como (años, inicio, fin). En un rango vale el mínimo («0 a 4» es 0);
    «hasta X años» no cuenta."""
    found = []
    rangos = []
    unidad = r"(?:anos?|years?|yrs?)(?![a-z])"  # «1 año», «2 años», «3 years»
    for m in re.finditer(rf"(\d{{1,2}})\s*(?:a|-|–|o|y|to)\s*(\d{{1,2}})\s*\+?\s*{unidad}", desc):
        ctx = desc[max(0, m.start() - 50): m.end() + 50]
        if "experien" in ctx:
            found.append((int(m.group(1)), m.start(), m.end()))
            rangos.append((m.start(), m.end()))
    for m in re.finditer(rf"(\d{{1,2}})\s*(\+)?\s*{unidad}", desc):
        if any(a <= m.start() < b for a, b in rangos):  # el tope de un rango ya contado
            continue
        before = desc[max(0, m.start() - 35): m.start()]
        if any(w in before for w in ("hasta", "menos de", "maximo")) or ANIOS_DE_LA_EMPRESA.match(desc, m.end()):
            continue
        ctx = desc[max(0, m.start() - 50): m.end() + 50]
        # «5+ years in analytics» o «al menos 2 años» hablan del candidato aunque no digan «experiencia»;
        # «10 años en el mercado» no.
        del_candidato = bool(m.group(2)) or bool(re.search(MINIMO_DE_ANIOS, before))
        if "experien" in ctx or del_candidato:
            found.append((int(m.group(1)), m.start(), m.end()))
    return [(n, a, b) for n, a, b in found if 0 <= n <= 10]


# «5 años, o 3 con un máster»: la segunda cifra es una alternativa y no una parte del total.
ALTERNATIVA_DE_ANIOS = re.compile(r"(?<![a-z])(?:o|or)(?:\s+bien)?\s*(?:al menos\s*|at least\s*)?$")


def _anios_por_oracion(desc: str, menciones: list) -> list:
    """Los años que pide cada oración. Con dos cifras en la misma vale la mayor: «3 años en soporte, con al menos 1 en
    nivel 3» pide 3. Si la segunda es una alternativa («5 años, o 3 con un máster»), vale la menor."""
    por_oracion = {}
    for n, a, b in sorted(menciones, key=lambda m: m[1]):
        clave = _limites_oracion(desc, a, b)
        elegir = min if ALTERNATIVA_DE_ANIOS.search(desc[max(0, a - 30): a]) else max
        por_oracion[clave] = elegir(por_oracion[clave], n) if clave in por_oracion else n
    return list(por_oracion.values())


def years_required(desc: str) -> int | None:
    """Detecta 'X años de experiencia' como requisito. Ignora 'hasta X años' y lo marcado como deseable.

    Si el aviso dice que acepta sin experiencia (proyectos personales, pasantía…) devuelve 0, salvo que pida
    3 años o más en otra parte del texto: un requisito explícito pesa más que una frase de bienvenida. Una cifra
    en la misma oración que esa frase («3 años o proyectos equivalentes») no cuenta como requisito.
    """
    desc = _anios_en_cifras(desc)
    found = [(n, a, b) for n, a, b in _menciones_anios(desc) if not _es_deseable(desc, a, b)]
    if any(p in desc for p in ACEPTA_SIN_EXPERIENCIA):
        firmes = _anios_por_oracion(desc, [(n, a, b) for n, a, b in found
                                           if not any(p in _oracion(desc, a, b) for p in ACEPTA_SIN_EXPERIENCIA)])
        return min(firmes) if firmes and min(firmes) >= 3 else 0
    return min(_anios_por_oracion(desc, found)) if found else None


def years_deseables(desc: str) -> int | None:
    """Los años de experiencia que el aviso marca como deseables (no como requisito), o None."""
    desc = _anios_en_cifras(desc)
    found = [n for n, a, b in _menciones_anios(desc) if _es_deseable(desc, a, b)]
    return min(found) if found else None


def _califica(oracion: str, inicio: int, fin: int, terminos) -> int | None:
    """La distancia a la marca de `terminos` más cercana que califica a oracion[inicio:fin], o None si no hay.

    Una marca que va después califica sólo si cierra la frase («inglés avanzado (deseable)», «… es un plus.»):
    «5 años, preferentemente en banca» habla de la banca, no de los años. Una que va antes califica si la siguen dos
    puntos («Deseable: …») o si no hay una coma de por medio («Se valorará inglés avanzado»). «No excluyente» no es
    una marca de requisito.
    """
    mejor = None
    for t in terminos:
        for m in _rx(t).finditer(oracion):
            if norm(t).startswith("excluyente") and re.search(r"(?<![a-z])no\s+(?:es\s+)?$", oracion[:m.start()]):
                continue
            if m.start() >= fin:
                if not re.match(r"[\s)]*(?:[a-z]{1,10}\s*)?(?:[.,;)!\n]|$)", oracion[m.end():]):
                    continue
                distancia = m.start() - fin
            elif m.end() <= inicio:
                entre = oracion[m.end():inicio]
                if not entre.lstrip().startswith(":") and re.search(r"[,;]", entre):
                    continue
                distancia = inicio - m.end()
            else:
                continue
            if distancia <= DISTANCIA_MARCA and (mejor is None or distancia < mejor):
                mejor = distancia
    return mejor


FIN_DE_ORACION = re.compile(r"\.(?=\s|$)|\n")


def _limites_oracion(texto: str, inicio: int, fin: int) -> tuple:
    """(desde, hasta) de la oración que contiene texto[inicio:fin]: la cortan un salto de línea o un punto seguido de
    un espacio o del final («Node.js» o «ASP.NET» no la cortan)."""
    ant = texto.rfind("\n", 0, inicio)
    punto = texto.rfind(".", 0, inicio)
    while punto > ant and punto + 1 < len(texto) and not texto[punto + 1].isspace():
        punto = texto.rfind(".", 0, punto)
    m = FIN_DE_ORACION.search(texto, fin)
    return max(ant, punto) + 1, m.start() if m else len(texto)


def _es_deseable(texto: str, inicio: int, fin: int) -> bool:
    """True si lo que está en texto[inicio:fin] figura como deseable y no como requisito.

    Mira primero la oración (sin los paréntesis que hablan de otra cosa): manda la marca más cercana que lo califica,
    de deseable o de requisito (ver `_califica`). Si la oración no aclara, mira el título de la sección en la que está.
    Si nada aclara, es requisito.
    """
    ant, hasta = _limites_oracion(texto, inicio, fin)
    oracion = texto[ant:hasta]
    ini, fn = inicio - ant, fin - ant
    for m in re.finditer(r"\([^()]*\)", oracion):  # «(se valorará Java)» más adelante habla de otra cosa
        contiene = m.start() <= ini and fn <= m.end()
        pegado = 0 <= m.start() - fn <= 3  # «inglés avanzado (deseable)» sí lo califica
        if not (contiene or pegado):
            oracion = oracion[:m.start()] + " " * (m.end() - m.start()) + oracion[m.end():]
    a_deseable = _califica(oracion, ini, fn, DESEABLE)
    a_requisito = _califica(oracion, ini, fn, REQUISITO)
    if a_deseable is not None or a_requisito is not None:
        return a_requisito is None or (a_deseable is not None and a_deseable < a_requisito)
    for linea in reversed(texto[:ant].split("\n")[:-1][-15:]):  # el título de la sección, en las líneas anteriores
        linea = linea.strip(" \t•-*·")
        if not linea or not _es_titulo_de_seccion(linea):
            continue
        if find_term(linea, DESEABLE):
            return True
        if find_term(linea, REQUISITO):
            return False
    return False


def _es_titulo_de_seccion(linea: str) -> bool:
    """«Requisitos:», «Deseables», «Nice to have»: una línea que termina en dos puntos, o corta y que arranca con una
    marca de deseable o de requisito («Python deseable» es un ítem, no un título)."""
    if linea.endswith(":"):
        return True
    if len(linea.split()) > 4 or "," in linea or linea.endswith("."):
        return False
    return any(_rx(t).match(linea) for t in (*DESEABLE, *REQUISITO))


@lru_cache(maxsize=256)
def _patron_flexible(termino: str) -> re.Pattern:
    """Un término de varias palabras que acepta signos entre ellas («inglés: avanzado», «English (fluent)»)."""
    palabras = [re.escape(p) for p in norm(termino).split()]
    return re.compile(r"(?<![a-z0-9])" + r"[\s:()\-–/]+".join(palabras) + r"(?![a-z0-9])")


def exigencia_ingles(texto: str) -> tuple:
    """(término, deseable) de la exigencia de inglés avanzado o bilingüe del texto; (None, False) si no hay.

    Si alguna mención es requisito, gana esa; si todas son deseables, se devuelve la primera con deseable=True. Los
    rangos que arrancan en B2 («intermedio-avanzado») no cuentan.
    """
    limpio = RANGO_B2_A_AVANZADO.sub(lambda m: " " * len(m.group()), texto)  # mantiene las posiciones
    deseable = None
    for termino in INGLES_AVANZADO:
        for m in _patron_flexible(termino).finditer(limpio):
            if not _es_deseable(limpio, m.start(), m.end()):
                return termino, False
            deseable = deseable or termino
    return (deseable, True) if deseable else (None, False)


def requisito_en_texto(texto: str, terminos) -> str | None:
    """El primer término de la lista que figura en el texto como requisito (no como deseable), o None."""
    for t in terminos:
        for m in _rx(t).finditer(texto):
            if not _es_deseable(texto, m.start(), m.end()):
                return t
    return None


def modalidad(title: str, desc: str, loc: str, modality: str) -> tuple:
    """(remoto, remoto_total) leyendo el aviso completo además de lo que carga el portal (todo ya normalizado).

    «100% remoto» en el aviso vale más que la ciudad y que la modalidad del portal. «No es remoto» o «un día remoto»
    lo dejan en presencial o híbrido, y «soporte remoto» habla de la tarea, no de la modalidad.
    """
    texto = REMOTO_TAREA.sub(" ", f"{title}\n{desc}")
    negado = bool(NO_REMOTO.search(texto))
    texto = NO_REMOTO.sub(" presencial ", texto)
    algunos_dias = bool(DIAS_REMOTOS.search(texto))
    texto = DIAS_REMOTOS.sub(" hibrido ", texto)
    if REMOTO_TOTAL.search(texto) or (REMOTO_GENERICO.search(texto) and not OTRA_MODALIDAD.search(texto)):
        return True, True
    if negado or algunos_dias:
        return False, False
    portal = REMOTO_TAREA.sub(" ", f"{loc} {modality} {title}")
    remoto = bool(find_term(portal, REMOTO))
    otra = bool(find_term(texto, HIBRIDO) or find_term(portal, PRESENCIAL))
    return remoto, remoto and not otra


def _sin_contenidos(terminos: list) -> list:
    """Saca los términos que están dentro de otro de la lista («.net» si también está «asp.net»)."""
    return [t for t in terminos if not any(t != o and norm(t) in norm(o) for o in terminos)]


def _oracion(texto: str, inicio: int, fin: int) -> str:
    """La oración (hasta el punto o el salto de línea más cercano) que contiene texto[inicio:fin]."""
    ant, hasta = _limites_oracion(texto, inicio, fin)
    return texto[ant:hasta]


def dias_desde(fecha, hoy: date | None = None) -> int | None:
    """Días desde una fecha ISO («2026-11-02» o con hora). None si falta o no se entiende; nunca negativo."""
    if not fecha:
        return None
    try:
        dia = datetime.fromisoformat(str(fecha)[:19]).date() if "T" in str(fecha) else date.fromisoformat(str(fecha)[:10])
    except ValueError:
        return None
    return max(0, ((hoy or date.today()) - dia).days)


def _is_mostly_english(text: str) -> bool:
    if len(text) < 120:
        return False
    es_hits = sum(1 for w in (" de ", " la ", " el ", " en ", " con ", " para ", " que ", " por ", " los ", " las ") if w in text)
    en_hits = sum(1 for w in (" the ", " and ", " with ", " for ", " you ", " our ", " will ", " work ", " team ", " experience ") if w in text)
    return en_hits >= 5 and en_hits > es_hits * 2
