"""
Contenedores y reglas de sitio, guardados en un JSON en la carpeta de datos
del perfil de usuario. Sin Qt: lo usan el controlador, el panel y el plugin
Katphi Sync (que sincroniza la configuración, nunca las cookies).

Formato (containers.json):

    {"version": 1,
     "containers": [{"id", "name", "color", "icon", "user_agent", "modified"}],
     "rules": {"github.com": {"container": "<id>", "modified": 1700000000.0}},
     "settings": {"site_rules": true},
     "pending_wipe": ["<id>"]}

pending_wipe son contenedores cuyos datos (cookies, almacenamiento local,
caché) se borran del disco en el próximo arranque, antes de crear su perfil:
Qt WebEngine no permite borrar el almacenamiento de un perfil en uso.
"""
from __future__ import annotations

from containers_i18n import tr
import json
import logging
import os
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

FORMAT_VERSION = 1

# Paleta (nombre visible -> color)
COLORS: Dict[str, str] = {
    "azul": "#37ADFF",
    "turquesa": "#00C79A",
    "verde": "#51CD00",
    "amarillo": "#FFCB00",
    "naranja": "#FF9F00",
    "rojo": "#FF613D",
    "rosa": "#FF4BDA",
    "morado": "#AF51F5",
    "gris": "#8F8F9D",
}

# Iconos (id -> símbolo que se muestra delante del nombre de la pestaña).
# Formas geométricas monocromas (sin emoji): toman el color del contenedor.
ICONS: Dict[str, str] = {
    "persona": "◉",
    "trabajo": "■",
    "banca": "◆",
    "compras": "▲",
    "casa": "▣",
    "viaje": "▼",
    "ocio": "◈",
    "estudio": "◐",
    "candado": "□",
    "huella": "△",
    "circulo": "●",
}

TEMP_ICON = "◌"
TEMP_COLOR = "#8F8F9D"

DEFAULT_CONTAINERS = (
    (tr("Personal"), "azul", "persona"),
    (tr("Trabajo"), "naranja", "trabajo"),
    (tr("Banca"), "verde", "banca"),
    (tr("Compras"), "rosa", "compras"),
)

MAX_NAME_LEN = 40


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def normalize_host(value: str) -> str:
    """Dominio de una URL o de un texto escrito por el usuario ("www.GitHub.com/x"
    -> "github.com"). Cadena vacía si no hay dominio."""
    text = (value or "").strip().lower()
    if not text:
        return ""
    if "://" in text:
        text = text.split("://", 1)[1]
    text = text.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    text = text.rsplit("@", 1)[-1]
    if text.startswith("["):  # IPv6 literal
        return text.split("]", 1)[0] + "]"
    text = text.split(":", 1)[0].strip(".")
    if text.startswith("www."):
        text = text[4:]
    try:
        text = text.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    return text


def _clean_name(name: str) -> str:
    name = " ".join((name or "").split())
    return name[:MAX_NAME_LEN] or tr("Contenedor")


def _clean_color(color: str) -> str:
    color = (color or "").strip()
    if color.lower() in COLORS:
        return COLORS[color.lower()]
    if len(color) == 7 and color.startswith("#"):
        try:
            int(color[1:], 16)
            return color.upper()
        except ValueError:
            pass
    return COLORS["azul"]


def _clean_icon(icon: str) -> str:
    return icon if icon in ICONS else "circulo"


@dataclass
class Container:
    id: str
    name: str
    color: str
    icon: str = "circulo"
    user_agent: str = ""
    modified: float = field(default_factory=time.time)

    @property
    def symbol(self) -> str:
        return ICONS.get(self.icon, ICONS["circulo"])

    @classmethod
    def from_dict(cls, data: dict) -> "Container":
        return cls(
            id=str(data.get("id") or new_id()),
            name=_clean_name(data.get("name", "")),
            color=_clean_color(data.get("color", "")),
            icon=_clean_icon(data.get("icon", "")),
            user_agent=str(data.get("user_agent") or "").strip(),
            modified=float(data.get("modified") or time.time()),
        )

    def to_dict(self) -> dict:
        return asdict(self)


class ContainerStore:
    """Contenedores, reglas «abrir siempre este sitio en» y ajustes."""

    def __init__(self, path: str):
        self.path = path
        self._containers: Dict[str, Container] = {}
        self._rules: Dict[str, dict] = {}
        self.settings: Dict[str, object] = {"site_rules": True}
        self.pending_wipe: List[str] = []
        self._listeners: List[Callable[[], None]] = []
        self._first_run = not os.path.exists(path)
        self._load()

    # ── Persistencia ─────────────────────────────────────────────────────

    def _load(self) -> None:
        if self._first_run:
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            # Fichero dañado: se aparta y se empieza de cero (sin perder el original)
            logger.error(tr("[Containers] No se pudo leer %s: %s"), self.path, e)
            try:
                os.replace(self.path, f"{self.path}.{int(time.time())}.corrupt")
            except OSError:
                pass
            self._first_run = True
            return
        for item in data.get("containers", []):
            if isinstance(item, dict):
                c = Container.from_dict(item)
                self._containers[c.id] = c
        for host, rule in (data.get("rules") or {}).items():
            host = normalize_host(host)
            if host and isinstance(rule, dict) and rule.get("container") in self._containers:
                self._rules[host] = {"container": rule["container"],
                                     "modified": float(rule.get("modified") or time.time())}
        if isinstance(data.get("settings"), dict):
            self.settings.update(data["settings"])
        self.pending_wipe = [str(x) for x in data.get("pending_wipe", []) if x]

    def save(self) -> None:
        data = {
            "version": FORMAT_VERSION,
            "containers": [c.to_dict() for c in self._containers.values()],
            "rules": self._rules,
            "settings": self.settings,
            "pending_wipe": self.pending_wipe,
        }
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def ensure_defaults(self) -> None:
        """Primer arranque: los contenedores de ejemplo."""
        if self._first_run and not self._containers:
            for name, color, icon in DEFAULT_CONTAINERS:
                c = Container(new_id(), name, COLORS[color], icon)
                self._containers[c.id] = c
            self._first_run = False
            self._changed()

    # ── Avisos ───────────────────────────────────────────────────────────

    def add_listener(self, callback: Callable[[], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _changed(self) -> None:
        try:
            self.save()
        except OSError as e:
            logger.error(tr("[Containers] No se pudo guardar %s: %s"), self.path, e)
        for callback in list(self._listeners):
            try:
                callback()
            except Exception as e:
                logger.error(tr("[Containers] Error en un aviso de cambios: %s"), e)

    # ── Contenedores ─────────────────────────────────────────────────────

    def list(self) -> List[Container]:
        return list(self._containers.values())

    def get(self, container_id: Optional[str]) -> Optional[Container]:
        return self._containers.get(container_id) if container_id else None

    def create(self, name: str, color: str = "azul", icon: str = "circulo",
               user_agent: str = "") -> Container:
        c = Container(new_id(), _clean_name(name), _clean_color(color), _clean_icon(icon),
                      (user_agent or "").strip())
        self._containers[c.id] = c
        self._changed()
        return c

    def update(self, container_id: str, **fields) -> Optional[Container]:
        c = self._containers.get(container_id)
        if c is None:
            return None
        if "name" in fields:
            c.name = _clean_name(fields["name"])
        if "color" in fields:
            c.color = _clean_color(fields["color"])
        if "icon" in fields:
            c.icon = _clean_icon(fields["icon"])
        if "user_agent" in fields:
            c.user_agent = (fields["user_agent"] or "").strip()
        c.modified = time.time()
        self._changed()
        return c

    def upsert(self, data: dict) -> Container:
        """Crea o reemplaza un contenedor conservando su id (lo usa Katphi Sync)."""
        c = Container.from_dict(data)
        self._containers[c.id] = c
        self._changed()
        return c

    def delete(self, container_id: str) -> bool:
        if container_id not in self._containers:
            return False
        del self._containers[container_id]
        self._rules = {h: r for h, r in self._rules.items() if r["container"] != container_id}
        if container_id not in self.pending_wipe:
            self.pending_wipe.append(container_id)
        self._changed()
        return True

    def mark_for_wipe(self, container_id: str) -> None:
        if container_id not in self.pending_wipe:
            self.pending_wipe.append(container_id)
            self._changed()

    def take_pending_wipe(self) -> List[str]:
        """Contenedores a vaciar en este arranque (y los olvida)."""
        ids, self.pending_wipe = self.pending_wipe, []
        if ids:
            try:
                self.save()
            except OSError as e:
                logger.error(tr("[Containers] No se pudo guardar %s: %s"), self.path, e)
        return ids

    # ── Reglas de sitio ──────────────────────────────────────────────────

    def assign(self, host_or_url: str, container_id: str) -> str:
        host = normalize_host(host_or_url)
        if not host or container_id not in self._containers:
            return ""
        self._rules[host] = {"container": container_id, "modified": time.time()}
        self._changed()
        return host

    def unassign(self, host_or_url: str) -> bool:
        host = normalize_host(host_or_url)
        if self._rules.pop(host, None) is None:
            return False
        self._changed()
        return True

    def rule_host_for(self, host_or_url: str) -> str:
        """Regla que se aplica a un dominio: la suya o la del dominio padre más
        cercano ("mail.google.com" usa la de "google.com")."""
        host = normalize_host(host_or_url)
        while host:
            if host in self._rules:
                return host
            if "." not in host:
                return ""
            host = host.split(".", 1)[1]
        return ""

    def container_for_host(self, host_or_url: str) -> Optional[Container]:
        rule_host = self.rule_host_for(host_or_url)
        if not rule_host:
            return None
        return self._containers.get(self._rules[rule_host]["container"])

    def rules(self) -> Dict[str, str]:
        return {h: r["container"] for h, r in sorted(self._rules.items())}

    def rules_for(self, container_id: str) -> List[str]:
        return sorted(h for h, r in self._rules.items() if r["container"] == container_id)

    def rule_records(self) -> Dict[str, dict]:
        return {h: dict(r) for h, r in self._rules.items()}

    def set_rule_record(self, host: str, container_id: str, modified: float) -> None:
        """Regla con su fecha original (Katphi Sync)."""
        host = normalize_host(host)
        if host and container_id in self._containers:
            self._rules[host] = {"container": container_id, "modified": float(modified)}
            self._changed()

    # ── Ajustes ──────────────────────────────────────────────────────────

    def set_setting(self, key: str, value) -> None:
        self.settings[key] = value
        self._changed()

    @property
    def site_rules_enabled(self) -> bool:
        return bool(self.settings.get("site_rules", True))
