#!/usr/bin/env python3
"""
Containers — identidades aisladas para Katphi Browser.

Cada contenedor es un perfil de Qt WebEngine propio (cookies, almacenamiento
local, IndexedDB, caché y permisos separados): permite tener varias cuentas
del mismo sitio abiertas a la vez, separar trabajo y ocio o aislar la banca.
Las pestañas llevan el color y el símbolo de su contenedor, vuelven a él al
restaurar la sesión y los sitios asignados se abren siempre en el suyo.

Necesita los puntos de extensión de pestañas del navegador
(tab_manager.extensions, Katphi Browser 3.6).
"""
from __future__ import annotations

try:
    from containers_i18n import tr
except ImportError:  # carpeta del plugin aún fuera de sys.path
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from containers_i18n import tr
import logging
import os
import sys

_PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
if _PLUGIN_DIR not in sys.path:     # katphi_containers va dentro del plugin
    sys.path.insert(0, _PLUGIN_DIR)

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QAction, QIcon  # noqa: E402

from plugins.plugin_base import PluginBase, PluginMetadata  # noqa: E402

logger = logging.getLogger(__name__)

PLUGIN_ID = "containers"
PLUGIN_NAME = "Containers"
PLUGIN_VERSION = "1.0.2"
ICON_PATH = os.path.join(_PLUGIN_DIR, "assets", "containers.svg")


def _is_private_mode() -> bool:
    try:
        from constants import is_private_mode
        return is_private_mode()
    except Exception:
        return "--private" in sys.argv


def data_dir(browser) -> str:
    """Carpeta de datos del perfil de usuario activo del navegador."""
    pm = getattr(browser, "profile_manager", None)
    if pm is not None and hasattr(pm, "get_profile_path"):
        try:
            return pm.get_profile_path(subdirectory="containers")
        except Exception as e:
            logger.warning(tr("[Containers] profile_manager sin ruta: %s"), e)
    try:
        from plugin_paths import _user_data_dir
        return str(_user_data_dir() / "containers")
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".katphi", "containers")


class ContainersPlugin(PluginBase):

    def __init__(self):
        super().__init__()
        self.browser = None
        self.store = None
        self.registry = None
        self.controller = None
        self.panel = None
        self.sidebar_action = None

    def get_metadata(self) -> PluginMetadata:
        return PluginMetadata(
            id=PLUGIN_ID,
            name=PLUGIN_NAME,
            version=PLUGIN_VERSION,
            author="Katphi Team",
            description=tr("Pestañas con cookies y sesiones propias: varias cuentas del mismo "
                        "sitio a la vez."),
            min_browser_version="3.6.0",
            permissions=["ui_modification", "tab_management", "file_system"],
            icon="assets/containers.svg",
            tags=["containers", "privacy", "cookies", "accounts"],
        )

    def initialize(self, browser_instance) -> bool:
        try:
            from katphi_containers.controller import ContainersController
            from katphi_containers.profiles import ProfileRegistry
            from katphi_containers.store import ContainerStore
            from katphi_containers.ui import ContainersPanel

            self.browser = browser_instance
            if _is_private_mode():
                # La ventana privada usa siempre su perfil off-the-record
                logger.info(tr("[Containers] Ventana privada: contenedores desactivados"))
                return False
            base = data_dir(browser_instance)
            self.store = ContainerStore(os.path.join(base, "containers.json"))
            self.store.ensure_defaults()
            self.registry = ProfileRegistry(os.path.join(base, "profiles"))
            # Datos borrados con el perfil en uso: se terminan de borrar ahora,
            # antes de crear ningún perfil
            for container_id in self.store.take_pending_wipe():
                self.registry.wipe_storage(container_id)

            self.controller = ContainersController(browser_instance, self.store, self.registry,
                                                   open_manager=self.show_panel)
            if not self.controller.attach():
                return False
            self.panel = ContainersPanel(self.controller)
            self.sidebar_action = self._make_action()
            logger.info(tr("[Containers] Inicializado con %d contenedores"), len(self.store.list()))
            return True
        except Exception as e:
            logger.exception(tr("[Containers] Error al inicializar: %s"), e)
            return False

    def _make_action(self) -> QAction:
        size, color = QSize(16, 16), "#A0A0A0"
        strip = getattr(self.browser, "side_strip", None)
        if strip is not None:
            size = strip.iconSize()
        getter = getattr(self.browser, "_get_nav_icon_color", None)
        if callable(getter):
            color = getter()
        try:
            from ui.core.strip_icons import build_strip_icon
            icon = build_strip_icon(ICON_PATH, color, size)
        except Exception:
            icon = QIcon(ICON_PATH)
        action = QAction(icon, PLUGIN_NAME, self.browser)
        action.setToolTip(tr("Containers: identidades aisladas"))
        # El navegador re-tiñe los iconos del sidebar con el tema usando esta ruta
        action.setProperty("strip_icon_path", ICON_PATH)
        action.triggered.connect(lambda _c=False: self.toggle_panel())
        return action

    def get_panel(self):
        return self.panel

    def get_sidebar_action(self):
        return self.sidebar_action

    def show_panel(self):
        if self.panel is not None and hasattr(self.browser, "show_advanced_panel"):
            self.browser.show_advanced_panel(self.panel)

    def toggle_panel(self):
        stack = getattr(self.browser, "advanced_panel_stack", None)
        if stack is None:
            return
        if stack.currentWidget() is self.panel and stack.isVisible():
            self.browser.hide_advanced_panel()
        else:
            self.show_panel()

    # API para otros plugins (Katphi Sync)
    def get_store(self):
        return self.store

    def get_assistant_tools(self):
        """Contenedores por voz o desde el chat del asistente (katphi_containers/assistant.py)."""
        if self.controller is None or self.store is None:
            return []
        from katphi_containers.assistant import ContainerTools
        return [ContainerTools(self).spec()]

    def shutdown(self) -> bool:
        try:
            if self.controller is not None:
                self.controller.detach()
            if self.panel is not None:
                self.panel.cleanup()
                stack = getattr(self.browser, "advanced_panel_stack", None)
                if stack is not None and stack.currentWidget() is self.panel:
                    self.browser.hide_advanced_panel()
                if stack is not None:
                    stack.removeWidget(self.panel)
                self.panel.deleteLater()
            if self.sidebar_action is not None and hasattr(self.browser, "side_strip"):
                self.browser.side_strip.removeAction(self.sidebar_action)
            # Las pestañas abiertas conservan su perfil (hijo de la QApplication)
            self.panel = self.sidebar_action = self.controller = None
            return True
        except Exception as e:
            logger.error(tr("[Containers] Error al cerrar: %s"), e)
            return False


# ─── Interfaz del módulo (UnifiedPluginManager) ──────────────────────────────

_plugin_instance = None


def initialize_plugin() -> bool:
    global _plugin_instance
    try:
        if _plugin_instance is None:
            _plugin_instance = ContainersPlugin()
        return True
    except Exception as e:
        logger.error("[containers] initialize_plugin: %s", e)
        return False


def get_plugin_instance():
    return _plugin_instance


def get_plugin_info() -> dict:
    return {
        "id": PLUGIN_ID,
        "name": PLUGIN_NAME,
        "version": PLUGIN_VERSION,
        "premium": True,
        "available": _plugin_instance is not None,
    }


def shutdown_plugin() -> bool:
    global _plugin_instance
    if _plugin_instance is not None:
        result = _plugin_instance.shutdown()
        _plugin_instance = None
        return result
    return True


# El gestor de plugins de versiones anteriores busca `shutdown` en el módulo
shutdown = shutdown_plugin
