"""Filtro y puntaje por reglas (rápido, sin IA). La IA afina después sobre las mejores.

Las reglas de cada perfil y las de texto viven en `radar/reglas/`; este módulo las junta en `evaluate` y
reexporta todo, así que `scoring.find_term` o `from radar.scoring import stack_core` siguen funcionando.
"""

import hashlib
import json
import re

from .reglas import desarrollo as reglas_desarrollo
from .reglas import funcional as reglas_funcional
from .reglas import soporte as reglas_soporte
from .reglas.desarrollo import (
    DESC_EXCLUYENTES_NO_DEV,
    DESC_STACK_AJENO_ESTRICTO,
    PUESTOS_OBJETIVO,
    STACK_COMPLEMENTARIO,
    STACK_CORE,
    STACK_CORE_NO_DISTINTIVO,
    STACK_CORE_NO_PRIMARIO,
    TITULO_AJENO_DURO,
    TITULO_STACK_AJENO,
    _nucleo_distintivo,
    puestos_objetivo,
    stack_ajeno,
    stack_core,
)
from .reglas.funcional import (
    DESC_EXCLUYENTES_FUNCIONAL,
    FUNCIONAL_DESC_EXCLUYENTES,
    FUNCIONAL_DESC_INFRA,
    FUNCIONAL_ERP,
    FUNCIONAL_HABILIDADES,
    FUNCIONAL_MARCAS_IT,
    FUNCIONAL_PUNTOS_POR_HABILIDAD,
    FUNCIONAL_RUBROS,
    FUNCIONAL_TITULO_NO_IT,
    FUNCIONAL_TITULOS,
    FUNCIONAL_TITULOS_AMBIGUOS,
    FUNCIONAL_TOPE_HABILIDADES,
    _desc_de_desarrollo,
    es_de_funcional,
    funcional_cfg,
    funcional_habilitado,
    habilidades_funcional,
    palabras_clave_funcional,
)
from .reglas.soporte import (
    SOPORTE_DESC_EXCLUYENTES,
    SOPORTE_HABILIDADES,
    SOPORTE_NIVEL_1,
    SOPORTE_NIVEL_2,
    SOPORTE_PUNTOS_POR_HABILIDAD,
    SOPORTE_SENALES_IT,
    SOPORTE_TITULO_AJENO,
    SOPORTE_TITULO_NO_IT,
    SOPORTE_TITULOS,
    SOPORTE_TOPE_HABILIDADES,
    es_de_soporte,
    habilidades_soporte,
    palabras_clave_soporte,
    soporte_cfg,
    soporte_habilitado,
)
from .reglas.texto import (
    ACEPTA_SIN_EXPERIENCIA,
    ALTERNATIVA_DE_ANIOS,
    ANIOS_DE_LA_EMPRESA,
    ANIOS_EN_LETRAS,
    DESEABLE,
    DIAS_REMOTOS,
    DISTANCIA_MARCA,
    FIN_DE_ORACION,
    HIBRIDO,
    INGLES_AVANZADO,
    JUNIOR_O_SEMI_SENIOR,
    MINIMO_DE_ANIOS,
    NO_REMOTO,
    NUMERO_EN_LETRAS,
    NUMERO_ESCRITO,
    NUMEROS,
    OTRA_MODALIDAD,
    PALABRAS_EXACTAS,
    PRESENCIAL,
    RANGO_B2_A_AVANZADO,
    REMOTO,
    REMOTO_GENERICO,
    REMOTO_TAREA,
    REMOTO_TOTAL,
    REQUISITO,
    _anios_en_cifras,
    _anios_por_oracion,
    _califica,
    _es_deseable,
    _es_titulo_de_seccion,
    _is_mostly_english,
    _limites_oracion,
    _menciones_anios,
    _oracion,
    _patron_flexible,
    _rx,
    _sin_contenidos,
    dias_desde,
    exigencia_ingles,
    find_all,
    find_term,
    modalidad,
    requisito_en_texto,
    years_deseables,
    years_required,
)
from .util import empresa_normalizada, norm, texto_republicado

# Versión de las reglas (este archivo y los de radar/reglas/): subila cuando cambie cómo se filtra o se puntúa. Junto
# con los filtros y el perfil de config.json arma la «firma» de las reglas; si la firma cambia, las ofertas guardadas se
# recalculan solas.
VERSION_REGLAS = "2026-12-22.6"

# Qué tan completa es la descripción de una oferta (marcas en `extra`). Las ponen las fuentes cuyo listado trae solo un
# fragmento del aviso, como Talent.com; una oferta sin ninguna de las dos tiene el aviso completo (o ninguno).
# - DESC_PARCIAL: solo el fragmento del listado, todavía sin pedir el aviso. El filtro decide con el título y la zona.
# - DESC_INCOMPLETA: se pidió el aviso completo y no se consiguió. El filtro usa lo que hay, pero no descarta por lo que
#   falta (el nivel, que acepte Argentina, el stack, el idioma de todo el aviso).
DESC_PARCIAL = "descripcion_parcial"
DESC_INCOMPLETA = "descripcion_incompleta"
# Marca en `extra` de un aviso que el mismo portal publicó más de una vez: {"primera": fecha, "ultima": fecha}.
REPUBLICADA = "republicada"

# «Engineer I», «Desarrollador 1»: el nivel de entrada de las grillas corporativas (no «II», «III» ni «I+D»).
NIVEL_INICIAL_EN_TITULO = re.compile(
    r"(?<![a-z0-9])(?:engineer|developer|desarrollador|desarrolladora|programador|programadora)\s+(?:i|1)(?![a-z0-9+/&])"
)

# Frases de la descripción que delatan un perfil senior aunque el título no lo diga.
SENIOR_EN_DESCRIPCION = [
    "perfil senior", "nivel senior", "senior developer", "senior engineer", "desarrollador senior",
    "developer senior", "seniority: senior", "seniority senior", "ssr/sr", "sr/ssr",
]

# Palabras técnicas que cuentan sólo en el título: «Salesforce Admin Jr» es IT, pero un «Customer Success Jr» que
# carga clientes «en Salesforce» no.
PALABRAS_TECNICAS_SOLO_TITULO = ("salesforce",)

# Puestos de IT que no nombran ninguna de `filtros.palabras_tecnicas`: los de IA o machine learning son de desarrollo.
# «AI» suelto no alcanza («GEO & AI Visibility Analyst» es de marketing). Valen sólo en el título.
PUESTOS_IT_EXTRA = (
    "ai engineer", "ia engineer", "ingeniero de ia", "ingeniera de ia", "ingeniero ia", "ingeniera ia",
    "ai developer", "desarrollador ia", "desarrollador de ia", "machine learning", "ml engineer",
    "inteligencia artificial",
)
# «Analista de Calidad» suele ser QA, pero también hay calidad de planta o de alimentos: sin el aviso cuenta como IT
# (se pide el aviso); con el aviso, sólo si el aviso nombra alguna palabra técnica («testing», «SQL»...).
PUESTOS_CALIDAD = ("calidad",)

# Búsquedas de entrada sin stack: una base de talentos o un programa de jóvenes profesionales de IT no se descarta
# por no nombrar tecnologías.
BUSQUEDA_INICIAL = (
    "base de talentos", "banco de talentos", "talent pool", "semillero", "jovenes profesionales", "graduate program",
    "programa de graduados", "early career", "early careers",
)

# Exigencia de experiencia previa sin años: sin ninguna señal de puesto de entrada, no es un primer empleo.
EXPERIENCIA_COMPROBABLE = (
    "experiencia comprobable", "experiencia demostrable", "experiencia laboral comprobable", "experiencia excluyente",
    "experiencia previa excluyente", "proven experience", "demonstrated experience",
)

# Pasantías y trainee: ahí una exigencia de inglés avanzado no descarta, resta fuerte.
ES_PASANTIA = (
    "trainee", "pasante", "pasantes", "pasantia", "pasantias", "intern", "interns", "internship", "practicante",
    "becario", "becaria",
)

# «Inicial» en una descripción casi nunca habla del nivel del puesto («capacitación inicial», «inversión inicial»):
# sólo vale en el título o dicho como «nivel inicial» / «perfil inicial».
SENALES_JUNIOR_SOLO_TITULO = ("inicial",)
SENALES_JUNIOR_EN_DESCRIPCION = ("nivel inicial", "perfil inicial", "posicion inicial")

# Cuánto pesa la antigüedad de la publicación: postular en los primeros días rinde más, y un aviso viejo
# suele estar cubierto o abierto «para siempre».
DIAS_MUY_FRESCA = 1
DIAS_FRESCA = 3
DIAS_VIEJA = 30

# Jornada parcial o por proyecto: resta puntos pero no excluye (se prefiere full time).
JORNADA_PARCIAL = [
    "part time", "part-time", "parttime", "medio tiempo", "jornada parcial", "jornada reducida",
    "freelance", "freelancer",
]


# Un remoto desde el exterior sólo sirve si el aviso dice que acepta Argentina / LATAM / cualquier lugar.
ACEPTA_ARGENTINA = [
    "argentina", "latam", "latinoamerica", "latin america", "anywhere", "worldwide",
    "cualquier parte del mundo", "cualquier lugar del mundo",
]

# Exigencias de residencia o permiso de trabajo en otro país: excluyen aunque el puesto sea remoto.
EXIGE_RESIDENCIA = [
    "must reside", "must be located in", "residir en", "residentes en", "residencia en", "us citizen",
    "us only", "u.s. citizen", "work authorization", "authorized to work in", "legally authorized",
    "right to work in",
]

# Países y regiones fuera de Argentina a excluir estrictamente (incluso si dicen 'remoto')
PAISES_EXTRANJEROS = [
    "estados unidos", "united states", "eeuu", "ee.uu.", "usa", "u.s.a.", "u.s.", "us only", "us citizen",
    "california", "florida", "texas", "new york", "miami", "san francisco", "austin", "seattle", "chicago",
    "chile", "santiago de chile", "colombia", "bogota", "medellin", "cali",
    "mexico", "méxico", "cdmx", "guadalajara", "monterrey",
    "peru", "perú", "lima",
    "uruguay", "montevideo",
    "espana", "españa", "madrid", "barcelona", "valencia",
    "ecuador", "quito", "guayaquil",
    "brasil", "brazil", "sao paulo",
    "venezuela", "caracas",
    "costa rica", "san jose",
    "panama", "panamá",
    "canada", "canadá", "toronto", "vancouver",
    "reino unido", "uk", "london", "alemania", "germany", "berlin",
]

# Menciones de Argentina en la ubicación: si aparecen, el aviso no cuenta como "fuera de Argentina"
EN_ARGENTINA = ["argentina", "buenos aires", "caba"]

# Provincias argentinas alejadas de Buenos Aires (solo excluyen si es presencial o híbrido)
PROVINCIAS_LEJANAS = [
    "cordoba", "rosario", "santa fe", "mendoza", "tucuman", "neuquen", "salta", "jujuy", "chubut",
    "mar del plata", "bahia blanca", "tandil", "san juan", "san luis", "misiones", "corrientes",
    "entre rios", "parana", "rio negro", "bariloche", "la pampa", "santiago del estero", "catamarca",
    "la rioja", "formosa", "chaco", "santa cruz", "tierra del fuego",
]


def firma_reglas(cfg: dict) -> str:
    """Huella de las reglas con las que se puntúa: la versión de este archivo más `filtros` y `perfil` de config.json."""
    datos = json.dumps({"version": VERSION_REGLAS, "filtros": cfg.get("filtros"), "perfil": cfg.get("perfil")},
                       sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(datos.encode("utf-8")).hexdigest()[:16]


def empresas_excluidas(cfg: dict) -> list[str]:
    """Tu lista negra de empresas (`filtros.empresas_excluidas`): un texto suelto cuenta como una lista de uno, y lo que
    no es texto se ignora (un número o un `true` no rompen la búsqueda)."""
    lista = cfg.get("filtros", {}).get("empresas_excluidas")
    if isinstance(lista, str):
        lista = [lista]
    if not isinstance(lista, list):
        return []
    return [e.strip() for e in lista if isinstance(e, str) and e.strip()]


def empresa_excluida(company: str | None, cfg: dict) -> str | None:
    """La entrada de tu lista negra que coincide con la empresa («Globex» excluye «Globex S.A.»), o None.

    Una empresa sin nombre («Confidencial») nunca coincide.
    """
    nombre = empresa_normalizada(company)
    if not nombre:
        return None
    return next((e for e in empresas_excluidas(cfg) if empresa_normalizada(e) == nombre), None)


def palabras_clave_perfiles(cfg: dict) -> list:
    """Las búsquedas extra de los perfiles opcionales encendidos: primero funcional y después soporte."""
    return palabras_clave_funcional(cfg) + palabras_clave_soporte(cfg)


def es_puesto_objetivo(title: str | None, cfg: dict) -> bool:
    """True si el título nombra uno de tus puestos objetivo o un puesto de los perfiles opcionales encendidos
    (funcional, soporte). Se usa para decidir qué avisos completos pedir primero."""
    titulo = norm(title or "")
    if find_term(titulo, [t for terms in puestos_objetivo(cfg).values() for t in terms]):
        return True
    if soporte_habilitado(cfg) and find_term(titulo, soporte_cfg(cfg).get("titulos") or SOPORTE_TITULOS):
        return True
    return es_de_funcional(title, None, cfg)


def perfil_de_oferta(title: str | None, description: str | None, cfg: dict) -> str:
    """«funcional» si es de Analista Funcional / Business Analyst y «soporte» si es de soporte técnico (cada uno con su
    perfil habilitado), «datos» si es de Analista de Datos / BI y «desarrollo» en cualquier otro caso.

    Entre datos y desarrollo manda el título: uno de datos sin términos de otro puesto objetivo es de datos («Analista de Datos Jr»), y uno
    con ambos («Data Analyst / Python Developer») se trata como desarrollo. Si el título no da pistas, decide el
    stack: dos o más tecnologías de datos / BI en el aviso.
    """
    if es_de_funcional(title, description, cfg):
        return "funcional"
    if es_de_soporte(title, description, cfg):
        return "soporte"
    titulo = norm(title or "")
    objetivos = puestos_objetivo(cfg)
    de_datos =[t for nombre, terms in objetivos.items() if "datos" in norm(nombre) for t in terms]
    de_otros = [t for nombre, terms in objetivos.items() if "datos" not in norm(nombre) for t in terms]
    if find_term(titulo, de_otros):
        return "desarrollo"
    if find_term(titulo, de_datos):
        return "datos"
    senales = find_all(norm(f"{title or ''} {description or ''}"), stack_core(cfg).get("Datos/BI", []))
    return "datos" if len(senales) >= 2 else "desarrollo"


def evaluate(job: dict, cfg: dict) -> dict:
    """Filtra y puntúa una oferta contra el perfil: puntaje, motivos, descarte, etiqueta y perfil."""
    f = cfg["filtros"]
    extra = job.get("extra") or {}
    parcial = bool(extra.get(DESC_PARCIAL))  # el fragmento del listado no cuenta: decide el título y la zona
    descripcion = "" if parcial else job.get("description")
    title = norm(job.get("title"))
    desc = norm(descripcion)
    # Con solo el título y la zona (sin aviso o con el fragmento del listado) descartan únicamente las exclusiones
    # explícitas: seniority, puesto no IT, tecnología ajena o zona. Lo que no se sabe se confirma pidiendo el aviso.
    solo_titulo = not desc.strip()
    incompleta = not solo_titulo and bool(extra.get(DESC_INCOMPLETA))  # no descarta por lo que falta del aviso
    sin_aviso = solo_titulo or incompleta
    loc = norm(job.get("location"))
    modality = norm(job.get("modality"))
    reasons = []
    exclude = None

    def add(points: int, text: str) -> None:
        """Suma un motivo (puntos y texto) a la lista de la oferta."""
        reasons.append({"p": points, "t": text})

    # Los avisos funcionales y los de soporte técnico siguen otras reglas (sin stack de desarrollo): ver FUNCIONAL_* y
    # SOPORTE_* más arriba. Un título funcional manda sobre uno de soporte, salvo que nombre un puesto de soporte técnico.
    funcional = es_de_funcional(job.get("title"), descripcion, cfg)
    soporte = not funcional and es_de_soporte(job.get("title"), descripcion, cfg)
    propio = funcional or soporte  # un perfil opcional, con reglas propias
    # Las reglas que cambian según el perfil (radar/reglas/desarrollo.py, funcional.py y soporte.py).
    reglas = reglas_funcional if funcional else reglas_soporte if soporte else reglas_desarrollo

    full = f"{title} {desc}"
    matched_core = [name for name, aliases in reglas.habilidades(cfg).items() if find_term(full, aliases)]
    matched_comp = ([name for name, aliases in STACK_COMPLEMENTARIO.items() if find_term(full, aliases)]
                    if reglas.COMPLEMENTARIAS else [])
    matched = matched_core + matched_comp

    # Tecnologías de desarrollo web/datos/cloud del candidato para validar si la oferta es de su perfil
    has_primary_dev_stack = not propio and any(k not in STACK_CORE_NO_PRIMARIO for k in matched_core)

    # ---------- exclusiones duras ----------
    # 1. Seniority alto o Semi-Senior en el título
    acepta_junior = bool(JUNIOR_O_SEMI_SENIOR.search(title))  # «Jr/SSR»: ese «ssr» no descarta; un «sr» aparte, sí
    hit = find_term(JUNIOR_O_SEMI_SENIOR.sub(" junior ", title), f["excluir_titulo"])
    if hit:
        exclude = f"Seniority excluido en el título («{hit}»)"

    # 1 bis. Empresa de tu lista negra
    if not exclude:
        excluida = empresa_excluida(job.get("company"), cfg)
        if excluida:
            exclude = f"Empresa de tu lista negra («{excluida}»)"

    # 2. Títulos no técnicos o no IT
    if not exclude:
        exclude = reglas.excluye_titulo(title, f, cfg)

    # 3. Tecnología o rubro en el título que no coincide con el perfil del candidato (.NET, Java, Angular, SAP, PLC, Soporte, etc.)
    ajeno_con_stack_propio = None  # tecnología ajena en el título junto a una de tu stack: se conserva, con penalización
    if not exclude:
        exclude, ajeno_con_stack_propio = reglas.excluye_titulo_ajeno(title, cfg, matched_core)

    # Un título que nombra uno de tus puestos objetivo («Business Intelligence Analyst») es de IT aunque no use
    # ninguna de las palabras técnicas de la lista.
    puesto = next((n for n, terms in puestos_objetivo(cfg).items() if find_term(title, terms)), None)
    en_desc = [t for t in f["palabras_tecnicas"] if norm(t).strip() not in PALABRAS_TECNICAS_SOLO_TITULO]
    it_extra = bool(find_term(title, PUESTOS_IT_EXTRA)
                    or (find_term(title, PUESTOS_CALIDAD) and (sin_aviso or find_term(desc, en_desc))))
    if (not exclude and not propio and not puesto and not find_term(title, f["palabras_tecnicas"])
            and not it_extra):
        if not (find_term(title, f["senales_junior"]) and find_term(desc, en_desc)):
            exclude = "No parece un puesto de desarrollo / IT"

    # 4. Seniority según metadatos del portal (Get on Board, LinkedIn)
    sen_id = extra.get("seniority_id")
    if not exclude and sen_id in (3, 4, 5):
        exclude = f"Seniority {extra.get('nivel', 'Semi Senior / Senior')} según el portal"

    sen_txt = norm(extra.get("seniority_text", ""))
    if not exclude and sen_txt:
        if any(k in sen_txt for k in ("intermedio", "mid-senior", "mid senior", "mid level", "semi senior", "semisenior", "senior", "director", "ejecutivo", "lead")):
            exclude = f"Seniority no junior según el portal («{extra.get('seniority_text')}»)"

    # 5. Señal de Junior / Trainee / Pasante / Estudiante / Primer Empleo. Sin ella el aviso no se descarta si es
    #    claramente de tu stack: muchas empresas piden perfil inicial sin escribir «junior» (se marca «revisá el nivel»).
    years = years_required(desc)
    years_valorados = years_deseables(desc) if years is None else None
    has_jr_title = bool(find_term(title, f["senales_junior"])) or bool(NIVEL_INICIAL_EN_TITULO.search(title))
    senales_desc = [s for s in f["senales_junior"] if s not in SENALES_JUNIOR_SOLO_TITULO]
    has_jr_desc = (bool(find_term(desc, senales_desc + list(SENALES_JUNIOR_EN_DESCRIPCION)))
                   or any(p in desc for p in ACEPTA_SIN_EXPERIENCIA)
                   or reglas.nivel_de_entrada(full))  # «Soporte N1» es el nivel de entrada
    has_jr_portal = (sen_id in (1, 2)) or any(k in sen_txt for k in ("sin experiencia", "practicas", "entry", "intern"))
    has_jr_exp = (years is not None and years <= 1) or (years_valorados is not None and years_valorados <= 1)
    nivel_no_declarado = False
    if not exclude and not (has_jr_title or has_jr_desc or has_jr_portal or has_jr_exp):
        stack = stack_core(cfg)
        # Un puesto funcional o de soporte sin nivel declarado se conserva (el título ya dice que es de tu perfil):
        # se marca «revisá el nivel».
        es_de_tu_palo = propio or len(_nucleo_distintivo(full, stack)) >= 2 or bool(_nucleo_distintivo(title, stack))
        senior_en_desc = find_term(desc, SENIOR_EN_DESCRIPCION)
        # Con años explícitos deciden los años (paso 6); sin cifra, «experiencia comprobable» ya dice que no es de entrada.
        exp_comprobable = requisito_en_texto(desc, EXPERIENCIA_COMPROBABLE) if years is None else None
        if senior_en_desc:
            exclude = f"El aviso pide perfil senior («{senior_en_desc}»)"
        elif exp_comprobable:
            exclude = f"Pide experiencia previa («{exp_comprobable}») y no dice que acepte perfiles iniciales"
        elif es_de_tu_palo or sin_aviso:  # sin el aviso completo, que no diga el nivel no es motivo para descartar
            nivel_no_declarado = True
        else:
            exclude = "No está orientada a perfiles Junior / Trainee / Estudiantes"

    # 6. Años de experiencia o mención explícita de Semi Senior en la descripción
    if not exclude and years is not None and years >= 3:
        exclude = f"Exige {years}+ años de experiencia (buscás primer empleo / trainee / junior)"
    aplica_igual = years == 2 or bool(ajeno_con_stack_propio)  # no se excluye: se avisa que conviene postular igual

    if not exclude and not acepta_junior and any(k in desc for k in (
        "semi senior", "semisenior", "semi-senior", "perfil ssr", "desarrollador ssr", "programador ssr",
        "jr/ssr", "jr / ssr", "jr o ssr", "jr a ssr",
    )):
        exclude = "El texto del aviso indica perfil Semi Senior (SSR)"

    # 7. Ubicación: Argentina. Un remoto desde el exterior se acepta si dice que admite Argentina/LATAM.
    is_remote, remoto_total = modalidad(title, desc, loc, modality)

    pais_extranjero = find_term(f"{loc} {title}", PAISES_EXTRANJEROS)
    countries = extra.get("countries")
    # Un aviso abierto en varios países que incluye Argentina ("Argentina / Perú") se puede tomar desde acá.
    incluye_argentina = bool(find_term(loc, EN_ARGENTINA)) or (countries is not None and "Argentina" in countries)
    fuera_de_argentina = not incluye_argentina and (bool(pais_extranjero) or countries is not None)
    remoto_exterior = False
    if not exclude and fuera_de_argentina:
        lugar = pais_extranjero.title() if pais_extranjero else (", ".join(countries) or "Exterior")
        residencia = find_term(full, EXIGE_RESIDENCIA)
        if residencia:
            exclude = f"Exige residir/trabajar en otro país («{residencia}», {lugar})"
        elif not remoto_total:
            exclude = f"Presencial/híbrido fuera de Argentina ({lugar})"
        elif not sin_aviso and not find_term(full, ACEPTA_ARGENTINA):
            exclude = f"Remoto desde el exterior sin aclarar que acepta Argentina/LATAM ({lugar})"
        else:
            remoto_exterior = True

    # 8. Presencial o híbrido fuera de Buenos Aires (CABA / GBA)
    if not exclude and not is_remote:
        far_local = find_term(loc, PROVINCIAS_LEJANAS)
        if far_local:
            exclude = f"Presencial/híbrido fuera de Buenos Aires ({far_local.title()})"

    # 9. Inglés avanzado / bilingüe como requisito, o aviso íntegro en inglés que no acepta Argentina. En una pasantía o
    #    un trainee el inglés exigido no descarta (resta fuerte); deseable, o un aviso en inglés desde Argentina, resta.
    ingles_pasantia = ingles_deseable = aviso_en_ingles = None
    if not exclude:
        hit_eng, eng_deseable = exigencia_ingles(full)
        if hit_eng and eng_deseable:
            ingles_deseable = hit_eng
        elif hit_eng and find_term(title, ES_PASANTIA):
            ingles_pasantia = hit_eng
        elif hit_eng:
            exclude = f"Exige inglés avanzado/bilingüe («{hit_eng}»; tu CV indica B2 lectura técnica)"
        if not exclude and not sin_aviso and _is_mostly_english(desc):  # de un fragmento no se sabe el idioma
            if incluye_argentina or find_term(full, ACEPTA_ARGENTINA):
                aviso_en_ingles = True
            else:
                exclude = "Aviso redactado íntegramente en inglés sin aclarar que acepta Argentina (contractor internacional)"

    # 10. Descripción de soporte / mesa de ayuda / hardware o stack excluyente que no manejás
    if not exclude:
        hit_nodev = find_term(desc, reglas.EXCLUYENTES_DESC)
        if hit_nodev:
            exclude = f"No aplicable a tu perfil («{hit_nodev}»)"

    if not exclude and desc and not propio:
        hit_strict_foreign = find_all(desc, DESC_STACK_AJENO_ESTRICTO)
        # Si pide explícitamente .NET, Java/Spring, Angular, SAP, GeneXus, etc. y NO menciona Node, React, Python ni JS
        if hit_strict_foreign and not any(k in matched_core for k in ("Node.js", "Express", "React", "Python", "Django")):
            exclude = "Pide stack que no manejás (" + ", ".join(hit_strict_foreign[:3]) + ")"

    # Regla de portfolio: tiene que mencionar tecnología de tu stack core o encajar con uno de tus puestos objetivo. Una
    # búsqueda de entrada de IT sin stack no se descarta: el título tiene que ser de IT y, si es un junior o trainee
    # suelto, el aviso no tiene que pedir tecnologías ajenas ni infraestructura. Una base de talentos o un programa de
    # graduados enumera áreas («SAP, RPA, Data, Desarrollo»): ahí nombrar una ajena no la vuelve un puesto de esa.
    titulo_it = bool(puesto or find_term(title, f["palabras_tecnicas"]) or it_extra)
    sin_stack = not find_term(desc, stack_ajeno(cfg)) and not find_term(desc, FUNCIONAL_DESC_INFRA)
    busqueda_inicial = titulo_it and (bool(find_term(full, BUSQUEDA_INICIAL))
                                      or (sin_stack and (has_jr_title or has_jr_desc or has_jr_portal)))
    if (not exclude and not sin_aviso and not propio and not has_primary_dev_stack and not puesto
            and not busqueda_inicial):
        exclude = "No menciona tecnologías de tu stack ni encaja con tus puestos objetivo (Desarrollo, Datos/BI, Cloud)"

    # ---------- puntaje ----------
    score = 35

    if parcial:
        add(0, "Solo se evaluaron el título y la zona: el aviso completo todavía no se bajó")
    elif solo_titulo:
        add(0, "Sin descripción: solo se evaluaron el título y la zona")
    elif incompleta:
        add(0, "Descripción incompleta: no se pudo bajar el aviso completo, así que no se descarta por lo que falta")

    if has_jr_title:
        score += 25
        add(25, "Junior / Trainee / Pasante en el título")
    elif sen_id in (1, 2):
        score += 25
        add(25, "El portal la marca como Junior / Sin experiencia")
    elif has_jr_desc:
        score += 15
        add(15, "Menciona perfil junior / estudiante en la descripción")

    if any(p in desc for p in ACEPTA_SIN_EXPERIENCIA):
        score += 10
        add(10, "Acepta experiencia académica / proyectos / primer empleo")

    if years == 1:
        add(0, "Piden hasta 1 año de experiencia (podés postular con tus proyectos)")
    elif years == 2:
        score -= 10
        add(-10, "Piden 2 años de experiencia: aplicá igual, destacando tus proyectos")
    elif years_valorados is not None and years_valorados >= 2:
        pts = 10 if years_valorados >= 3 else 5
        score -= pts
        add(-pts, f"Valoran {years_valorados} años de experiencia, pero no es requisito")

    if nivel_no_declarado and incompleta:  # no es que no lo diga: no se pudo leer el aviso entero
        add(0, "No se sabe el nivel (el aviso está incompleto): confirmá que aceptan perfiles iniciales")
    elif nivel_no_declarado and solo_titulo:  # no se descarta (se pide el aviso), pero tampoco se muestra a ciegas
        score -= 15
        add(-15, "Sin el aviso completo no se sabe el nivel: confirmá que aceptan perfiles iniciales")
    elif nivel_no_declarado:
        score -= 15
        add(-15, "No dice el nivel (ni junior ni años de experiencia): confirmá que aceptan perfiles iniciales")
    if ajeno_con_stack_propio:
        score -= 10
        add(-10, f"El título pide también «{ajeno_con_stack_propio}», que no está en tu CV: aplicá igual si dominás lo otro")

    dias = dias_desde(job.get("published_at"))
    dias_reales = dias  # la frescura se cuenta desde la primera publicación: republicar no hace nuevo a un aviso
    if extra.get(REPUBLICADA):
        dias_reales = dias_desde(extra[REPUBLICADA]["primera"])
        add(0, f"Republicado: {texto_republicado(extra[REPUBLICADA])}")
    if dias is not None:
        if dias_reales <= DIAS_MUY_FRESCA:
            score += 8
            add(8, "Publicada hoy o ayer: postularte temprano mejora tus chances")
        elif dias_reales <= DIAS_FRESCA:
            score += 4
            add(4, f"Publicada hace {dias_reales} días: todavía estás a tiempo de ser de los primeros")
        elif dias >= DIAS_VIEJA:
            score -= 10
            add(-10, f"Publicada hace {dias} días: puede estar cubierta o abierta sin urgencia")

    if matched_core:
        pts, motivo = reglas.puntos_por_habilidades(len(matched_core))
        score += pts
        add(pts, motivo + ", ".join(matched_core))
    if matched_comp:
        pts = min(9, 3 * len(matched_comp))
        score += pts
        add(pts, "Herramientas de tu CV: " + ", ".join(matched_comp))

    # En soporte «Android» o «iOS» no restan, y en funcional el stack del equipo de desarrollo tampoco: sí el ERP.
    foreign_desc = reglas.ajenos_en_desc(desc, f)
    if foreign_desc:
        pts = min(9, 3 * len(foreign_desc))
        score -= pts
        add(-pts, "También mencionan: " + ", ".join(foreign_desc[:5]))

    if ingles_pasantia:
        score -= 20
        add(-20, f"Piden inglés avanzado («{ingles_pasantia}»): por ser pasantía o trainee se muestra igual")
    elif ingles_deseable:
        score -= 5
        add(-5, f"Valoran inglés avanzado («{ingles_deseable}»), pero no es requisito")
    if aviso_en_ingles:
        score -= 10
        add(-10, "Aviso escrito en inglés: la entrevista y el trabajo pueden ser en inglés")

    jornada = find_term(f"{title} {desc} {modality}", JORNADA_PARCIAL)
    if jornada:
        score -= 10
        add(-10, f"Jornada parcial o freelance («{jornada}»): preferís full time")

    if is_remote:
        score += 10
        add(10, "Modalidad remota")
    if remoto_exterior:
        score -= 5
        add(-5, "Remoto desde el exterior (acepta Argentina/LATAM)")
    if find_term(loc, f["zona_sur"]):
        score += 15
        add(15, "En Zona Sur, cerca tuyo")
    elif find_term(loc, f["zona_preferida"]):
        score += 12
        add(12, "En CABA")
    elif find_term(loc, f["gba_lejano"]):
        far = find_term(loc, f["gba_lejano"])
        score -= 12
        add(-12, f"GBA alejado de Zona Sur ({far.title()})")
    elif "buenos aires" in loc or "gba" in loc:
        score += 5
        add(5, "Buenos Aires / AMBA")
    elif countries and "Argentina" in countries:
        score += 5
        add(5, "Argentina")

    score = max(0, min(100, score))
    if exclude:
        reasons.insert(0, {"p": None, "t": "Filtrada: " + exclude})
    if exclude:
        etiqueta = None
    elif aplica_igual:
        etiqueta = "aplicá igual"
    elif nivel_no_declarado:
        etiqueta = "revisá el nivel"
    else:
        etiqueta = "encaja"
    return {"score": score, "reasons": reasons, "excluded": bool(exclude), "exclude_reason": exclude,
            "matched_stack": matched, "etiqueta": etiqueta,
            "perfil": perfil_de_oferta(job.get("title"), descripcion, cfg)}

# Todo lo que se podía importar de este módulo antes de separarlo, más lo nuevo.
__all__ = [
    "ACEPTA_ARGENTINA",
    "ACEPTA_SIN_EXPERIENCIA",
    "ALTERNATIVA_DE_ANIOS",
    "ANIOS_DE_LA_EMPRESA",
    "ANIOS_EN_LETRAS",
    "BUSQUEDA_INICIAL",
    "DESC_EXCLUYENTES_FUNCIONAL",
    "DESC_EXCLUYENTES_NO_DEV",
    "DESC_INCOMPLETA",
    "DESC_PARCIAL",
    "DESC_STACK_AJENO_ESTRICTO",
    "DESEABLE",
    "DIAS_FRESCA",
    "DIAS_MUY_FRESCA",
    "DIAS_REMOTOS",
    "DIAS_VIEJA",
    "DISTANCIA_MARCA",
    "EN_ARGENTINA",
    "ES_PASANTIA",
    "EXIGE_RESIDENCIA",
    "EXPERIENCIA_COMPROBABLE",
    "FIN_DE_ORACION",
    "FUNCIONAL_DESC_EXCLUYENTES",
    "FUNCIONAL_DESC_INFRA",
    "FUNCIONAL_ERP",
    "FUNCIONAL_HABILIDADES",
    "FUNCIONAL_MARCAS_IT",
    "FUNCIONAL_PUNTOS_POR_HABILIDAD",
    "FUNCIONAL_RUBROS",
    "FUNCIONAL_TITULOS",
    "FUNCIONAL_TITULOS_AMBIGUOS",
    "FUNCIONAL_TITULO_NO_IT",
    "FUNCIONAL_TOPE_HABILIDADES",
    "HIBRIDO",
    "INGLES_AVANZADO",
    "JORNADA_PARCIAL",
    "JUNIOR_O_SEMI_SENIOR",
    "MINIMO_DE_ANIOS",
    "NIVEL_INICIAL_EN_TITULO",
    "NO_REMOTO",
    "NUMERO_EN_LETRAS",
    "NUMERO_ESCRITO",
    "NUMEROS",
    "OTRA_MODALIDAD",
    "PAISES_EXTRANJEROS",
    "PALABRAS_EXACTAS",
    "PALABRAS_TECNICAS_SOLO_TITULO",
    "PRESENCIAL",
    "PROVINCIAS_LEJANAS",
    "PUESTOS_CALIDAD",
    "PUESTOS_IT_EXTRA",
    "PUESTOS_OBJETIVO",
    "RANGO_B2_A_AVANZADO",
    "REMOTO",
    "REMOTO_GENERICO",
    "REMOTO_TAREA",
    "REMOTO_TOTAL",
    "REQUISITO",
    "SENALES_JUNIOR_EN_DESCRIPCION",
    "SENALES_JUNIOR_SOLO_TITULO",
    "SENIOR_EN_DESCRIPCION",
    "SOPORTE_DESC_EXCLUYENTES",
    "SOPORTE_HABILIDADES",
    "SOPORTE_NIVEL_1",
    "SOPORTE_NIVEL_2",
    "SOPORTE_PUNTOS_POR_HABILIDAD",
    "SOPORTE_SENALES_IT",
    "SOPORTE_TITULOS",
    "SOPORTE_TITULO_AJENO",
    "SOPORTE_TITULO_NO_IT",
    "SOPORTE_TOPE_HABILIDADES",
    "STACK_COMPLEMENTARIO",
    "STACK_CORE",
    "STACK_CORE_NO_DISTINTIVO",
    "STACK_CORE_NO_PRIMARIO",
    "TITULO_AJENO_DURO",
    "TITULO_STACK_AJENO",
    "VERSION_REGLAS",
    "_anios_en_cifras",
    "_anios_por_oracion",
    "_califica",
    "_desc_de_desarrollo",
    "_es_deseable",
    "_es_titulo_de_seccion",
    "_is_mostly_english",
    "_limites_oracion",
    "_menciones_anios",
    "_nucleo_distintivo",
    "_oracion",
    "_patron_flexible",
    "_rx",
    "_sin_contenidos",
    "dias_desde",
    "empresa_excluida",
    "empresas_excluidas",
    "es_de_funcional",
    "es_de_soporte",
    "es_puesto_objetivo",
    "evaluate",
    "exigencia_ingles",
    "find_all",
    "find_term",
    "firma_reglas",
    "funcional_cfg",
    "funcional_habilitado",
    "habilidades_funcional",
    "habilidades_soporte",
    "modalidad",
    "norm",
    "palabras_clave_funcional",
    "palabras_clave_perfiles",
    "palabras_clave_soporte",
    "perfil_de_oferta",
    "puestos_objetivo",
    "requisito_en_texto",
    "soporte_cfg",
    "soporte_habilitado",
    "stack_ajeno",
    "stack_core",
    "years_deseables",
    "years_required",
]
