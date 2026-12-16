"""
Conecta los contenedores con las pestañas del navegador a través de
tab_manager.extensions (tabs.TabExtensions):

- profile_resolver   pestañas restauradas, duplicadas o reabiertas vuelven a
                     su contenedor ("profile_key": "container:<id>").
- tab_setup_hook     User-Agent propio del contenedor, si tiene.
- navigation_filter  reglas «abrir siempre este sitio en el contenedor X».
- tab_decorator      color, símbolo y tooltip de la pestaña.
- menús              «Reabrir en contenedor», «Abrir enlace en contenedor».
"""
from __future__ import annotations

from containers_i18n import tr
import logging
from typing import Optional, Tuple

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QAction
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile

from .profiles import ProfileRegistry
from .store import TEMP_COLOR, TEMP_ICON, ContainerStore, new_id, normalize_host

logger = logging.getLogger(__name__)

KEY_PREFIX = "container:"
TEMP_PREFIX = "container-temp:"

# Navegaciones que pueden saltar a otro contenedor. Las redirecciones del
# servidor y los envíos de formulario no: romperían inicios de sesión OAuth.
_REDIRECT_NAV_TYPES = {
    QWebEnginePage.NavigationType.NavigationTypeTyped,
    QWebEnginePage.NavigationType.NavigationTypeLinkClicked,
    QWebEnginePage.NavigationType.NavigationTypeOther,
}


_NO_TARGET = object()


def container_key(container_id: str) -> str:
    return KEY_PREFIX + container_id


def temp_key(temp_id: str) -> str:
    return TEMP_PREFIX + temp_id


def parse_key(key: str) -> Tuple[Optional[str], Optional[str]]:
    """(container_id, temp_id) de un profile_key; (None, None) si no es nuestro."""
    key = key or ""
    if key.startswith(TEMP_PREFIX):
        return None, key[len(TEMP_PREFIX):] or None
    if key.startswith(KEY_PREFIX):
        return key[len(KEY_PREFIX):] or None, None
    return None, None


class ContainersController(QObject):
    """Estado de pestañas y contenedores; el panel lo observa por señales."""

    tabs_changed = Signal()

    def __init__(self, browser, store: ContainerStore, registry: ProfileRegistry,
                 open_manager=None):
        super().__init__()
        self.browser = browser
        self.store = store
        self.registry = registry
        self.open_manager = open_manager    # callable: mostrar el panel
        self._attached = False
        self._watched_tabs = set()

    # ── Ciclo de vida ────────────────────────────────────────────────────

    @property
    def tab_manager(self):
        return getattr(self.browser, "tab_manager", None)

    @property
    def extensions(self):
        tm = self.tab_manager
        return getattr(tm, "extensions", None) if tm is not None else None

    def attach(self) -> bool:
        ext = self.extensions
        if ext is None:
            logger.error(tr("[Containers] El navegador no tiene tab_manager.extensions "
                         "(se necesita Katphi Browser 3.6 o superior)"))
            return False
        self.store.add_listener(self._on_store_changed)
        ext.register("tab_setup_hook", self._setup_tab)
        ext.register("navigation_filter", self._filter_navigation)
        ext.register("tab_menu_provider", self._populate_tab_menu)
        ext.register("page_menu_provider", self._populate_page_menu)
        ext.register("tab_decorator", self._decorate_tab)
        # El último: al registrarlo se abren las pestañas que esperaban perfil
        ext.register("profile_resolver", self._resolve_profile)
        tabs = self.tab_manager.tabs
        tabs.currentChanged.connect(self._emit_tabs_changed)
        self._attached = True
        for view in self.iter_views():
            self._watch_view(view)
        return True

    def detach(self) -> None:
        if not self._attached:
            return
        self._attached = False
        self.store.remove_listener(self._on_store_changed)
        ext = self.extensions
        if ext is not None:
            for kind, cb in (("profile_resolver", self._resolve_profile),
                             ("tab_setup_hook", self._setup_tab),
                             ("navigation_filter", self._filter_navigation),
                             ("tab_menu_provider", self._populate_tab_menu),
                             ("page_menu_provider", self._populate_page_menu),
                             ("tab_decorator", self._decorate_tab)):
                ext.unregister(kind, cb)
        try:
            self.tab_manager.tabs.currentChanged.disconnect(self._emit_tabs_changed)
        except (RuntimeError, TypeError, AttributeError):
            pass

    def _on_store_changed(self) -> None:
        tm = self.tab_manager
        if tm is not None and hasattr(tm, "refresh_all_tab_appearances"):
            tm.refresh_all_tab_appearances()
        self.tabs_changed.emit()

    def _emit_tabs_changed(self, *_args) -> None:
        self.tabs_changed.emit()

    # ── Pestañas ─────────────────────────────────────────────────────────

    def iter_views(self):
        tm = self.tab_manager
        if tm is None:
            return
        for i in range(tm.tabs.count()):
            view = tm.tabs.widget(i)
            if view is not None:
                yield view

    @staticmethod
    def tab_key(view) -> str:
        return (getattr(view, "tab_extra", None) or {}).get("profile_key", "")

    def container_of(self, view) -> Tuple[Optional[str], Optional[str]]:
        return parse_key(self.tab_key(view))

    def tab_count(self, container_id: str) -> int:
        key = container_key(container_id)
        return sum(1 for v in self.iter_views() if self.tab_key(v) == key)

    def _watch_view(self, view) -> None:
        """Al destruirse una pestaña: actualizar recuentos y soltar perfiles temporales."""
        key = id(view)
        if key in self._watched_tabs:
            return
        self._watched_tabs.add(key)
        view.destroyed.connect(lambda *_a, k=key: self._on_view_destroyed(k))

    def _on_view_destroyed(self, key) -> None:
        self._watched_tabs.discard(key)
        # Diferido: la página y la vista terminan de destruirse antes de
        # liberar el perfil temporal (Qt exige que el perfil viva más)
        QTimer.singleShot(0, self._release_unused_temp)
        QTimer.singleShot(0, self._emit_tabs_changed)

    def _release_unused_temp(self) -> None:
        in_use = set()
        for view in self.iter_views():
            _cid, tid = self.container_of(view)
            if tid:
                in_use.add(tid)
        for tid in self.registry.temp_ids():
            if tid not in in_use:
                self.registry.release_temp(tid)
                logger.info(tr("[Containers] Contenedor temporal %s destruido"), tid)

    def open_tab(self, container_id: Optional[str], url: Optional[str] = None,
                 focus: bool = True):
        """Nueva pestaña en un contenedor (None = sin contenedor)."""
        tm = self.tab_manager
        if tm is None:
            return None
        if container_id is None:
            view = tm.add_new_tab(url, focus=focus)
        else:
            if self.store.get(container_id) is None:
                return None
            view = tm.add_new_tab(url, focus=focus,
                                  profile=self.registry.profile_for(container_id),
                                  extra={"profile_key": container_key(container_id)})
        if view is not None:
            self._watch_view(view)
        self.tabs_changed.emit()
        return view

    def open_temp_tab(self, url: Optional[str] = None, focus: bool = True):
        tm = self.tab_manager
        if tm is None:
            return None
        tid = new_id()
        view = tm.add_new_tab(url, focus=focus, profile=self.registry.temp_profile(tid),
                              extra={"profile_key": temp_key(tid)})
        if view is not None:
            self._watch_view(view)
        self.tabs_changed.emit()
        return view

    def reopen_in(self, view, target: Optional[str]) -> None:
        """Reabre la pestaña en otro contenedor (target: id, None o "temp") y
        cierra la original. Las cookies del sitio no pasan de uno a otro."""
        tm = self.tab_manager
        index = tm.tabs.indexOf(view)
        if index < 0:
            return
        url = tm.tab_url(view) if hasattr(tm, "tab_url") else view.url().toString()
        focus = tm.tabs.currentWidget() is view
        new_view = self.open_temp_tab(url, focus) if target == "temp" else \
            self.open_tab(target, url, focus)
        if new_view is None:
            return
        self._move_after(new_view, view)
        tm.close_tab(tm.tabs.indexOf(view))

    def _move_after(self, new_view, anchor) -> None:
        tm = self.tab_manager
        anchor_index = tm.tabs.indexOf(anchor)
        new_index = tm.tabs.indexOf(new_view)
        if anchor_index < 0 or new_index < 0 or new_index == anchor_index + 1:
            return
        target = anchor_index + 1 if new_index > anchor_index else anchor_index
        tm.tabs.tabBar().moveTab(new_index, target)

    def close_container_tabs(self, container_id: str) -> int:
        tm = self.tab_manager
        key = container_key(container_id)
        views = [v for v in self.iter_views() if self.tab_key(v) == key]
        for view in views:
            if tm.tabs.count() == 1:
                # close_tab nunca cierra la última pestaña
                tm.add_new_tab()
            tm.close_tab(tm.tabs.indexOf(view))
        return len(views)

    # ── Datos ────────────────────────────────────────────────────────────

    def clear_container_data(self, container_id: str) -> None:
        """Cookies y caché ya; almacenamiento local en el próximo arranque."""
        if self.registry.has_profile(container_id):
            ProfileRegistry.clear_live_data(self.registry.profile_for(container_id))
            self.store.mark_for_wipe(container_id)
        else:
            self.registry.wipe_storage(container_id)

    def delete_container(self, container_id: str) -> None:
        self.close_container_tabs(container_id)
        if self.registry.has_profile(container_id):
            ProfileRegistry.clear_live_data(self.registry.profile_for(container_id))
        self.store.delete(container_id)
        if not self.registry.has_profile(container_id):
            self.registry.wipe_storage(container_id)
            if container_id in self.store.pending_wipe:
                self.store.pending_wipe.remove(container_id)
                self.store.save()

    # ── TabExtensions ────────────────────────────────────────────────────

    def _resolve_profile(self, extra) -> Optional[QWebEngineProfile]:
        cid, tid = parse_key(extra.get("profile_key", ""))
        if tid:
            # Un contenedor temporal no sobrevive al reinicio: la pestaña
            # restaurada empieza en uno nuevo y vacío
            return self.registry.temp_profile(tid)
        if cid and self.store.get(cid) is not None:
            return self.registry.profile_for(cid)
        return None

    def _setup_tab(self, view, profile) -> None:
        cid = ProfileRegistry.container_id_of(profile)
        if cid or ProfileRegistry.temp_id_of(profile):
            self._watch_view(view)
        container = self.store.get(cid)
        if container is not None and container.user_agent:
            profile.setHttpUserAgent(container.user_agent)
            try:
                # Un UA a medida no cuadra con los Client Hints de Chromium
                profile.clientHints().setAllClientHintsEnabled(False)
            except Exception:
                pass

    def target_for_navigation(self, view, url: QUrl, nav_type) -> Optional[str]:
        """Contenedor al que debe saltar una navegación, o None si se queda."""
        if not self.store.site_rules_enabled:
            return None
        if url.scheme() not in ("http", "https") or nav_type not in _REDIRECT_NAV_TYPES:
            return None
        container = self.store.container_for_host(url.host())
        if container is None:
            return None
        current, temp = self.container_of(view)
        if temp or current == container.id:
            return None
        return container.id

    def _filter_navigation(self, view, url: QUrl, nav_type) -> bool:
        target = self.target_for_navigation(view, url, nav_type)
        if target is None:
            return False
        target_url = url.toString()
        # Diferido: estamos dentro de acceptNavigationRequest de esa página
        QTimer.singleShot(0, lambda: self._redirect(view, target_url, target))
        return True

    def _redirect(self, view, url: str, container_id: str) -> None:
        tm = self.tab_manager
        try:
            index = tm.tabs.indexOf(view)
        except RuntimeError:
            index = -1
        focus = index >= 0 and tm.tabs.currentWidget() is view
        new_view = self.open_tab(container_id, url, focus=focus or index < 0)
        if new_view is None or index < 0:
            return
        self._move_after(new_view, view)
        # Una pestaña recién abierta que solo iba a ese sitio no se queda vacía
        if self._is_blank(view):
            tm.close_tab(tm.tabs.indexOf(view))

    @staticmethod
    def _is_blank(view) -> bool:
        try:
            return (view.url().scheme() in ("", "about", "data")
                    and view.history().count() <= 1)
        except RuntimeError:
            return False

    def _decorate_tab(self, index, view):
        cid, tid = self.container_of(view)
        if tid:
            return {"prefix": TEMP_ICON, "color": TEMP_COLOR,
                    "tooltip": tr("Contenedor temporal: sus datos se borran al cerrarlo")}
        container = self.store.get(cid)
        if container is None:
            return None
        return {"prefix": container.symbol, "color": container.color,
                "tooltip": tr("Contenedor: {name}", name=container.name)}

    # ── Menús ────────────────────────────────────────────────────────────

    def _fill_target_menu(self, submenu, callback, disabled=_NO_TARGET) -> None:
        """Destinos: sin contenedor, cada contenedor y uno temporal. disabled es
        el destino en el que ya está la pestaña (None = sin contenedor)."""
        act = submenu.addAction(tr("Sin contenedor"))
        act.setEnabled(disabled is not None)
        act.triggered.connect(lambda _c=False: callback(None))
        for c in self.store.list():
            act = submenu.addAction(f"{c.symbol}  {c.name}")
            act.setEnabled(c.id != disabled)
            act.triggered.connect(lambda _c=False, cid=c.id: callback(cid))
        submenu.addSeparator()
        act = submenu.addAction(tr("{TEMP_ICON}  Contenedor temporal", TEMP_ICON=TEMP_ICON))
        act.triggered.connect(lambda _c=False: callback("temp"))

    def _populate_tab_menu(self, menu, index, view) -> None:
        if view is None:
            return
        menu.addSeparator()
        current, temp = self.container_of(view)
        reopen = menu.addMenu(tr("Reabrir en contenedor"))
        self._fill_target_menu(reopen, lambda target: self.reopen_in(view, target),
                               disabled=_NO_TARGET if temp else current)
        host = normalize_host(view.url().host())
        container = self.store.get(current)
        if host and container is not None:
            assigned = self.store.container_for_host(host)
            act = QAction(tr("Abrir siempre {host} en «{name}»", host=host, name=container.name), menu)
            act.setCheckable(True)
            act.setChecked(assigned is not None and assigned.id == container.id)
            act.triggered.connect(
                lambda checked, h=host, cid=container.id: self.toggle_rule(h, cid, checked))
            menu.addAction(act)
        if self.open_manager is not None:
            menu.addAction(tr("Gestionar contenedores…")).triggered.connect(
                lambda _c=False: self.open_manager())

    def _populate_page_menu(self, menu, view, link_url: QUrl) -> None:
        if link_url is None or not link_url.isValid() or \
                link_url.scheme() not in ("http", "https"):
            return
        menu.addSeparator()
        sub = menu.addMenu(tr("Abrir enlace en contenedor"))
        url = link_url.toString()

        def open_link(target):
            if target == "temp":
                self.open_temp_tab(url)
            else:
                self.open_tab(target, url)
        self._fill_target_menu(sub, open_link)

    def toggle_rule(self, host: str, container_id: str, enabled: bool) -> None:
        if enabled:
            self.store.assign(host, container_id)
        else:
            self.store.unassign(host)

    def current_view(self):
        tm = self.tab_manager
        return tm.tabs.currentWidget() if tm is not None else None
