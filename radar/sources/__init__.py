"""Fuentes de ofertas. Cada módulo expone una clase con search() y, si hace falta, fetch_detail()."""

from .alertas_mail import AlertasMail
from .computrabajo import Computrabajo
from .empleosit import EmpleosIT
from .empresas import Empresas
from .getonbrd import GetOnBoard
from .linkedin import LinkedIn
from .navent import Bumeran, Zonajobs
from .talent import Talent

ALL_SOURCES = {
    cls.name: cls
    for cls in (GetOnBoard, Bumeran, Zonajobs, Computrabajo, LinkedIn, EmpleosIT, Talent, Empresas, AlertasMail)
}
