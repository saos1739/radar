"""Demo en línea: exporta el modo demo como sitio estático para publicarlo en GitHub Pages.

`python -m radar exportar-demo [carpeta]` (por defecto `_site/`) arma una base de demo temporal (`radar/demo.py`,
nunca la real ni la de un `panel --demo` abierto), recorre el panel con el cliente de pruebas de Flask y guarda cada
página como HTML con links relativos. Sólo reemplaza una carpeta vacía o una exportación anterior (con `.nojekyll`).

Lo que en un sitio estático no puede funcionar se resuelve así:
- `?perfil=` y `?estado=`: cada combinación es una página pregenerada (`ofertas/<estado>-<perfil>.html`,
  `hoy/<perfil>.html`); en esas páginas de listado, un script redirige si alguien entra con esos parámetros en la URL.
- `?tema=dark|light`: ya lo resuelve el JavaScript del panel en el navegador, sin servidor.
- Formularios y cambios de estado: quedan deshabilitados con el aviso «demo de solo lectura».
"""

import gc
import json
import os
import posixpath
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from bs4 import BeautifulSoup

from . import db, demo, web

CARPETA = Path("_site")
REPO = "https://github.com/saos1739/radar"
URL_PUBLICA = "https://saos1739.github.io/radar/"

AVISO_SOLO_LECTURA = "Demo de solo lectura: en el panel real esto guarda los cambios."
BANNER = ("Demo con datos ficticios · las empresas, avisos y personas son inventados y esta copia es de solo lectura. "
          "El código y cómo usarlo, en ")

# Parámetros de la URL que cambian lo que muestra cada vista; el resto (orden, puntaje mínimo, volver) se ignora.
PARAMETROS = {"/": ("estado", "perfil"), "/hoy": ("perfil",)}
ESTADO_POR_DEFECTO = "nueva"

USO = ("Uso: python -m radar exportar-demo [carpeta]\n"
       "Exporta la demo como sitio estático en la carpeta (por defecto _site/). Sólo reemplaza una carpeta vacía o una "
       "exportación anterior (con .nojekyll).")


def archivo_de(url: str) -> str | None:
    """El archivo del sitio para una URL del panel, o None si no es una página que se exporte."""
    partes = urlsplit(url)
    ruta, args = partes.path.rstrip("/") or "/", dict(parse_qsl(partes.query))
    if ruta.startswith("/static/"):
        return ruta.lstrip("/")
    if ruta in ("/cv/foto", "/cv/principal"):
        return ruta.lstrip("/") + ".svg"
    if ruta == "/":
        estado = args.get("estado") or ESTADO_POR_DEFECTO
        perfil = args.get("perfil") if args.get("perfil") in db.PERFILES else None
        if estado == ESTADO_POR_DEFECTO and not perfil:
            return "index.html"
        return f"ofertas/{estado}-{perfil or 'todas'}.html"
    if ruta == "/hoy":
        perfil = args.get("perfil") if args.get("perfil") in db.PERFILES else None
        return f"hoy/{perfil}.html" if perfil else "hoy/index.html"
    if ruta == "/respuestas":
        return "respuestas/index.html"
    trozos = ruta.strip("/").split("/")
    if trozos[0] == "oferta" and len(trozos) >= 2 and trozos[1].isdigit():
        if len(trozos) == 2:
            return f"oferta/{trozos[1]}/index.html"
        if trozos[2:] == ["cv"]:
            return f"oferta/{trozos[1]}/cv/index.html"
    return None


def url_canonica(url: str) -> str:
    """La URL que se le pide al panel para generar `archivo_de(url)`: sólo con los parámetros que importan."""
    partes = urlsplit(url)
    ruta = partes.path.rstrip("/") or "/"
    args = dict(parse_qsl(partes.query))
    pares = [(k, args[k]) for k in PARAMETROS.get(ruta, ()) if args.get(k)]
    return ruta + ("?" + "&".join(f"{k}={v}" for k, v in pares) if pares else "")


def _relativo(desde: str, hacia: str) -> str:
    return posixpath.relpath(hacia, posixpath.dirname(desde) or ".")


def _redireccion(archivo: str, paginas: list) -> str:
    """Script que lleva `?perfil=`/`?estado=` a la página pregenerada (si existe) y deja pasar `?tema=`. Un perfil
    que no existe se ignora, como en el panel."""
    raiz = _relativo(archivo, "index.html")[: -len("index.html")]
    return ("(function(){var q=new URLSearchParams(location.search),p=q.get('perfil'),e=q.get('estado');"
            "if(" + json.dumps(list(db.PERFILES)) + ".indexOf(p)<0)p=null;"
            "if(!p&&!e)return;var paginas=" + json.dumps(paginas) + ",enHoy=" + json.dumps(archivo.startswith("hoy/"))
            + ",d=enHoy?(p?'hoy/'+p+'.html':'hoy/index.html'):((e||'nueva')==='nueva'&&!p?'index.html':"
            "'ofertas/'+(e||'nueva')+'-'+(p||'todas')+'.html');if(paginas.indexOf(d)<0)return;"
            "var t=q.get('tema');location.replace(" + json.dumps(raiz) + "+d+(t?'?tema='+t:''));})();")


def _solo_lectura(sopa: BeautifulSoup) -> None:
    """Deshabilita formularios y botones que guardan algo, con el aviso de solo lectura.

    Los textos quedan de solo lectura (se pueden leer y copiar) y los botones «Copiar» siguen andando.
    """
    for form in sopa.find_all("form"):
        form["onsubmit"] = "return false"
        form["aria-disabled"] = "true"
        for control in form.find_all(["input", "select", "textarea", "button"]):
            tipo = control.get("type", "")
            if tipo == "hidden" or "js-copy" in (control.get("class") or []):
                continue
            if control.name == "textarea" or (control.name == "input" and tipo in ("", "text", "search", "url",
                                                                                   "number", "email")):
                control["readonly"] = ""
            else:
                control["disabled"] = ""
        aviso = sopa.new_tag("p", attrs={"class": "demo-solo-lectura"})
        aviso.string = AVISO_SOLO_LECTURA
        form.insert(0, aviso)
    for boton in sopa.select(".js-status"):
        boton["disabled"] = ""
        boton["title"] = AVISO_SOLO_LECTURA
    run_box = sopa.find(id="runBox")
    if run_box:  # sin servidor no hay búsquedas que consultar
        del run_box["id"]


def _banner(sopa: BeautifulSoup) -> None:
    """Reemplaza el cartel del modo demo por el de la demo en línea, con el link al repo."""
    cartel = sopa.select_one(".demo-banner") or sopa.new_tag("div", attrs={"class": "demo-banner"})
    cartel.clear()
    cartel["class"] = "demo-banner demo-en-linea"
    cartel.append(BANNER)
    link = sopa.new_tag("a", href=REPO)
    link.string = "GitHub"
    cartel.append(link)
    cartel.append(".")
    if not cartel.parent:
        (sopa.body or sopa).insert(0, cartel)


def _reescribir(html: str, archivo: str, pendientes: list, paginas: list) -> str:
    """Links internos → relativos al archivo; anota las páginas nuevas que hay que exportar."""
    sopa = BeautifulSoup(html, "html.parser")
    for etiqueta, atributo in (("a", "href"), ("link", "href"), ("script", "src"), ("img", "src")):
        for nodo in sopa.find_all(etiqueta, attrs={atributo: True}):
            url = nodo[atributo]
            if not url.startswith("/") or url.startswith("//"):
                continue
            destino = archivo_de(url)
            if destino is None:  # rutas que en estático no existen (POST, configuración): sin link
                del nodo[atributo]
                continue
            fragmento = urlsplit(url).fragment
            nodo[atributo] = _relativo(archivo, destino) + (f"#{fragmento}" if fragmento else "")
            if destino.endswith(".html") or destino.endswith(".svg"):
                pendientes.append(url_canonica(url) if destino.endswith(".html") else url)
    _solo_lectura(sopa)
    if sopa.select_one(".topbar") or sopa.select_one(".demo-banner"):
        _banner(sopa)
    if es_listado(archivo):  # los parámetros sólo cambian los listados; en una oferta o un CV no se tocan
        script = sopa.new_tag("script")
        script.string = _redireccion(archivo, paginas)
        (sopa.head or sopa).append(script)
    return str(sopa)


def es_listado(archivo: str) -> bool:
    """True para las páginas de listado (inicio, `ofertas/` y `hoy/`), las únicas que cambian con `?perfil=`/`?estado=`."""
    return archivo == "index.html" or archivo.startswith(("ofertas/", "hoy/"))


def _paginas_iniciales() -> list:
    """Todas las combinaciones de perfil y estado, aunque ningún link lleve a alguna."""
    urls = ["/", "/hoy", "/respuestas"]
    for estado in [clave for clave, _ in web.TABS] + ["filtradas"]:
        urls.append(f"/?estado={estado}")
        urls += [f"/?estado={estado}&perfil={p}" for p in db.PERFILES]
    urls += [f"/hoy?perfil={p}" for p in db.PERFILES]
    return urls


def _preparar_carpeta(carpeta: Path) -> None:
    """Deja `carpeta` vacía. Sólo borra una exportación anterior (con `.nojekyll`): nunca una carpeta con otros archivos."""
    if carpeta.exists():
        if not carpeta.is_dir():
            raise ValueError(f"«{carpeta}» es un archivo, no una carpeta: no lo toco.")
        if any(carpeta.iterdir()) and not (carpeta / ".nojekyll").exists():
            raise ValueError(f"«{carpeta}» tiene archivos y no es una exportación anterior de la demo (le falta "
                             ".nojekyll): no la borro. Elegí una carpeta vacía o nueva.")
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True)


def exportar(carpeta: Path = CARPETA) -> list:
    """Genera el sitio en `carpeta` (vacía, nueva o una exportación anterior) y devuelve los archivos HTML exportados.

    La base de demo va a una carpeta temporal propia: no pisa la de un `panel --demo` abierto, y al terminar se
    restauran `RADAR_DB` y la configuración del panel.
    """
    carpeta = Path(carpeta)
    _preparar_carpeta(carpeta)
    temporal = Path(tempfile.mkdtemp(prefix="radar-demo-estatica-"))
    ruta_antes, db_antes = demo.RUTA_BASE, os.environ.get("RADAR_DB")
    antes = {clave: web.app.config.get(clave) for clave in ("DEMO", "TESTING")}
    try:
        demo.RUTA_BASE = temporal / "demo.db"
        demo.preparar()  # base descartable con las ofertas ficticias: la real no se abre
        web.app.config.update(DEMO=True, TESTING=True)
        exportadas = _recorrer(web.app.test_client(), carpeta)
    finally:
        web.app.config.update(antes)
        demo.RUTA_BASE = ruta_antes
        if db_antes is None:
            os.environ.pop("RADAR_DB", None)
        else:
            os.environ["RADAR_DB"] = db_antes
        gc.collect()  # sqlite3 no cierra la conexión al salir del `with`; en Windows eso traba el borrado
        shutil.rmtree(temporal, ignore_errors=True)

    for estatico in Path(web.app.static_folder).iterdir():
        if estatico.is_file():
            (carpeta / "static").mkdir(exist_ok=True)
            shutil.copy2(estatico, carpeta / "static" / estatico.name)
    (carpeta / "static" / "demo-en-linea.css").write_text(CSS, encoding="utf-8")
    for archivo in exportadas:  # la hoja de estilos extra va después de la del panel
        ruta = carpeta / archivo
        hoja = _relativo(archivo, "static/demo-en-linea.css")
        ruta.write_text(ruta.read_text(encoding="utf-8").replace(
            "</head>", f'<link rel="stylesheet" href="{hoja}"></head>', 1), encoding="utf-8")
    (carpeta / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages sirve los archivos tal cual
    return sorted(exportadas)


def _recorrer(cliente, carpeta: Path) -> list:
    """Pide cada página al panel de demo, la guarda con links relativos y sigue sus links internos."""
    pendientes = _paginas_iniciales()
    paginas = sorted({archivo_de(u) for u in pendientes})  # destinos posibles de la redirección por parámetros
    hechas, exportadas = set(), []
    while pendientes:
        url = pendientes.pop(0)
        archivo = archivo_de(url)
        if archivo is None or archivo in hechas:
            continue
        hechas.add(archivo)
        respuesta = cliente.get(url)
        if respuesta.status_code != 200:
            raise RuntimeError(f"La demo devolvió {respuesta.status_code} en {url}")
        destino = carpeta / archivo
        destino.parent.mkdir(parents=True, exist_ok=True)
        if archivo.endswith(".html"):
            nuevas = []
            html = _reescribir(respuesta.get_data(as_text=True), archivo, nuevas, paginas)
            destino.write_text(html, encoding="utf-8")
            pendientes += nuevas
            exportadas.append(archivo)
        else:
            destino.write_bytes(respuesta.get_data())
    return exportadas


CSS = """/* Sólo la demo en línea: aviso de solo lectura y cartel. */
.demo-solo-lectura { flex-basis: 100%; margin: 0 0 6px; font-size: 12px; color: var(--muted, #6b7280); font-style: italic; }
form[aria-disabled="true"] [disabled], form[aria-disabled="true"] [readonly], .js-status[disabled] { cursor: not-allowed; opacity: .7; }
.demo-en-linea a { color: inherit; font-weight: 600; text-decoration: underline; }
"""


def main(argv: list | None = None) -> None:
    """Punto de entrada de `python -m radar exportar-demo [carpeta]`."""
    argv = sys.argv[2:] if argv is None else argv
    if argv and argv[0].startswith("-"):
        print(USO)
        if argv[0] not in ("-h", "--help"):
            sys.exit(2)
        return
    carpeta = Path(argv[0]) if argv else CARPETA
    try:
        archivos = exportar(carpeta)
    except ValueError as e:
        print(e)
        sys.exit(1)
    print(f"Demo exportada: {len(archivos)} páginas en {carpeta.resolve()} (se publicará en {URL_PUBLICA})")
