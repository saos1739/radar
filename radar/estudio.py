"""«Qué estudiar»: los temas que más piden las ofertas analizadas y que no están en tu CV (sin IA).

La IA escribe los requisitos faltantes con sus palabras («Experiencia con Docker (excluyente)»), así que no se pueden
contar tal cual: cada uno se busca en un vocabulario de temas con sus variantes. Cada oferta cuenta una sola vez por tema.
"""

from . import db
from .cv_adaptado import aparece, nombre_visible, vocabulario_del_aviso
from .util import norm

MINIMO_OFERTAS = 2  # lo que pide una sola oferta no es una tendencia
MAX_TEMAS = 8

# Temas que se piden de varias formas (normalizadas, sin acentos). Lo demás sale del vocabulario que controla el CV.
TEMAS = {
    "Active Directory": ("active directory", "azure ad", "entra id"),
    "Microsoft 365": ("microsoft 365", "office 365", "m365", "o365"),
    "Redes": ("redes", "networking", "vlan", "vlans", "switches", "routers", "cableado estructurado"),
    "TCP/IP, DNS y DHCP": ("tcp/ip", "dns", "dhcp"),
    "Mesa de ayuda (tickets)": ("ticketing", "tickets", "ticketera", "remedy", "glpi", "invgate", "servicenow"),
    "ITIL": ("itil",),
    "Linux": ("linux", "ubuntu", "debian", "red hat", "centos"),
    "PowerShell": ("powershell",),
    "Virtualización": ("virtualizacion", "vmware", "hyper-v"),
    "VPN": ("vpn", "vpns"),
    "Monitoreo": ("monitoreo", "grafana", "zabbix", "prometheus"),
    "Docker": ("docker", "contenedores"),
    "Kubernetes": ("kubernetes", "k8s"),
    "Ansible": ("ansible",),
    "macOS": ("macos", "mac os"),
}


def _temas(cfg: dict) -> list:
    """(nombre, variantes) de todos los temas: los de arriba y los del vocabulario del CV que no estén ya incluidos."""
    incluidas = {variante for variantes in TEMAS.values() for variante in variantes}
    otros = [(nombre_visible(nombre), alias) for nombre, alias in vocabulario_del_aviso(cfg)
             if not incluidas & {norm(a) for a in alias}]
    return [*TEMAS.items(), *otros]


def que_estudiar(cv: str, cfg: dict, perfil: str | None = None) -> dict:
    """{"temas": [{"tema", "ofertas"}], "total"}: en cuántas de las `total` ofertas analizadas falta cada tema.

    Primero los que más se repiten. No incluye lo que ya nombra tu CV ni lo que pide una sola oferta.
    """
    ofertas = [norm("\n".join(requisitos)).replace("redes sociales", "") for requisitos in db.requisitos_faltantes(perfil)]
    propio = norm(cv)
    cuenta = {}
    for tema, variantes in _temas(cfg):
        if not aparece(propio, variantes):
            cuenta[tema] = max(cuenta.get(tema, 0), sum(aparece(texto, variantes) for texto in ofertas))
    repetidos = sorted(((n, tema) for tema, n in cuenta.items() if n >= MINIMO_OFERTAS), key=lambda x: (-x[0], x[1]))
    return {"temas": [{"tema": tema, "ofertas": n} for n, tema in repetidos[:MAX_TEMAS]], "total": len(ofertas)}
