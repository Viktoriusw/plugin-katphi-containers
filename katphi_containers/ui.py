"""Panel lateral de Containers y diálogo para crear o editar un contenedor."""
from __future__ import annotations

from containers_i18n import tr
from typing import Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPushButton,
                               QToolButton, QVBoxLayout, QWidget)

from base_panel import BasePanel

from .store import COLORS, ICONS, TEMP_ICON, Container, normalize_host

# Nombres visibles de los colores e iconos (las claves de store.py no se traducen)
_COLOR_LABELS = {"azul": tr("Azul"), "turquesa": tr("Turquesa"), "verde": tr("Verde"),
                 "amarillo": tr("Amarillo"), "naranja": tr("Naranja"), "rojo": tr("Rojo"),
                 "rosa": tr("Rosa"), "morado": tr("Morado"), "gris": tr("Gris")}
_ICON_LABELS = {"persona": tr("Persona"), "trabajo": tr("Trabajo"), "banca": tr("Banca"),
                "compras": tr("Compras"), "casa": tr("Casa"), "viaje": tr("Viaje"), "ocio": tr("Ocio"),
                "estudio": tr("Estudio"), "candado": tr("Candado"), "huella": tr("Huella"),
                "circulo": tr("Círculo")}


def _swatch(color: str, size: int = 12) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(color))
    return QIcon(pixmap)


class ContainerDialog(QDialog):
    """Nombre, color, icono y User-Agent opcional de un contenedor."""

    def __init__(self, container: Optional[Container] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Editar contenedor") if container else tr("Nuevo contenedor"))
        self.setMinimumWidth(380)
        form = QFormLayout()

        self.name_edit = QLineEdit(container.name if container else "")
        self.name_edit.setPlaceholderText(tr("Trabajo, Clientes, Pruebas…"))
        self.name_edit.setMaxLength(40)
        form.addRow(tr("Nombre"), self.name_edit)

        self.color_combo = QComboBox()
        for name, value in COLORS.items():
            self.color_combo.addItem(_swatch(value), _COLOR_LABELS.get(name, name.capitalize()), value)
        if container:
            index = self.color_combo.findData(container.color)
            if index < 0:
                self.color_combo.addItem(_swatch(container.color), container.color,
                                         container.color)
                index = self.color_combo.count() - 1
            self.color_combo.setCurrentIndex(index)
        form.addRow(tr("Color"), self.color_combo)

        self.icon_combo = QComboBox()
        for icon_id, symbol in ICONS.items():
            self.icon_combo.addItem(f"{symbol}  {_ICON_LABELS.get(icon_id, icon_id.capitalize())}", icon_id)
        if container:
            self.icon_combo.setCurrentIndex(max(0, self.icon_combo.findData(container.icon)))
        form.addRow(tr("Icono"), self.icon_combo)

        self.ua_edit = QLineEdit(container.user_agent if container else "")
        self.ua_edit.setPlaceholderText(tr("Vacío: el del navegador"))
        self.ua_edit.setToolTip(tr("User-Agent propio para las pestañas de este contenedor"))
        form.addRow("User-Agent", self.ua_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _accept(self):
        if not self.name_edit.text().strip():
            self.name_edit.setFocus()
            return
        self.accept()

    def values(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "color": self.color_combo.currentData(),
            "icon": self.icon_combo.currentData(),
            "user_agent": self.ua_edit.text().strip(),
        }


class _ContainerRow(QWidget):
    """Fila de un contenedor: color, nombre, pestañas abiertas y acciones."""

    def __init__(self, panel: "ContainersPanel", container: Container, tabs: int):
        super().__init__()
        self.container_id = container.id
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 4, 4)
        layout.setSpacing(6)

        dot = QLabel(container.symbol)
        dot.setFixedWidth(22)
        dot.setAlignment(Qt.AlignCenter)
        dot.setStyleSheet(f"color: {container.color}; font-size: 15px; background: transparent;")
        layout.addWidget(dot)

        text = QVBoxLayout()
        text.setSpacing(0)
        name = QLabel(container.name)
        name.setStyleSheet(f"color: {container.color}; font-weight: 600; background: transparent;")
        text.addWidget(name)
        detail = QLabel(self._detail(tabs, len(panel.store.rules_for(container.id)),
                                     bool(container.user_agent)))
        detail.setStyleSheet("font-size: 10px; color: #888; background: transparent;")
        text.addWidget(detail)
        layout.addLayout(text, 1)

        open_btn = panel.create_icon_button(
            "newtab", tr("Nueva pestaña en «{name}»", name=container.name),
            lambda: panel.controller.open_tab(container.id), size=26, icon_size=14)
        layout.addWidget(open_btn)

        more = QToolButton()
        more.setText("⋯")
        more.setToolTip(tr("Más acciones"))
        more.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(more)
        menu.addAction(tr("Editar…")).triggered.connect(lambda: panel.edit_container(container.id))
        menu.addAction(tr("Borrar cookies y datos…")).triggered.connect(
            lambda: panel.clear_container(container.id))
        menu.addAction(tr("Cerrar sus pestañas")).triggered.connect(
            lambda: panel.controller.close_container_tabs(container.id))
        menu.addSeparator()
        menu.addAction(tr("Eliminar contenedor…")).triggered.connect(
            lambda: panel.delete_container(container.id))
        more.setMenu(menu)
        layout.addWidget(more)

    @staticmethod
    def _detail(tabs: int, sites: int, custom_ua: bool) -> str:
        parts = [tr("1 pestaña") if tabs == 1 else tr("{tabs} pestañas", tabs=tabs)]
        if sites:
            parts.append(tr("1 sitio") if sites == 1 else tr("{sites} sitios", sites=sites))
        if custom_ua:
            parts.append(tr("UA propio"))
        return " · ".join(parts)


class ContainersPanel(BasePanel):

    def __init__(self, controller, parent=None):
        self.controller = controller
        self.store = controller.store
        super().__init__(parent)
        self.store.add_listener(self.refresh)
        controller.tabs_changed.connect(self.refresh)
        self.refresh()

    # ── Construcción ─────────────────────────────────────────────────────

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        title = QLabel(tr("CONTENEDORES"))
        title.setStyleSheet("font-size: 11px; font-weight: 600; letter-spacing: 0.8px; "
                            "background: transparent;")
        # Alto fijo: el botón de cerrar del panel (arriba a la derecha) no tapa el texto
        title.setFixedHeight(32)
        title.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addWidget(title)
        intro = QLabel(tr("Cada contenedor tiene sus propias cookies y sesiones: puedes tener "
                       "varias cuentas del mismo sitio abiertas a la vez."))
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #888; background: transparent;")
        layout.addWidget(intro)

        buttons = QHBoxLayout()
        new_btn = QPushButton(tr("＋ Nuevo contenedor"))
        new_btn.clicked.connect(self.new_container)
        buttons.addWidget(new_btn)
        temp_btn = QPushButton(tr("{TEMP_ICON} Pestaña temporal", TEMP_ICON=TEMP_ICON))
        temp_btn.setToolTip(tr("Contenedor desechable: sus datos se borran al cerrar la pestaña"))
        temp_btn.clicked.connect(lambda: self.controller.open_temp_tab())
        buttons.addWidget(temp_btn)
        layout.addLayout(buttons)

        self.list = QListWidget()
        self.list.setSpacing(2)
        self.list.currentItemChanged.connect(lambda *_: self._refresh_sites())
        self.list.itemDoubleClicked.connect(
            lambda item: self.controller.open_tab(item.data(Qt.UserRole)))
        layout.addWidget(self.list, 2)

        self.sites_title = QLabel()
        self.sites_title.setStyleSheet("font-size: 10px; font-weight: 600; "
                                       "letter-spacing: 0.8px; background: transparent;")
        layout.addWidget(self.sites_title)
        self.sites = QListWidget()
        self.sites.setContextMenuPolicy(Qt.CustomContextMenu)
        self.sites.customContextMenuRequested.connect(self._sites_menu)
        layout.addWidget(self.sites, 1)

        add_row = QHBoxLayout()
        self.site_edit = QLineEdit()
        self.site_edit.setPlaceholderText(tr("dominio.com"))
        self.site_edit.returnPressed.connect(self._add_site)
        add_row.addWidget(self.site_edit, 1)
        add_btn = QPushButton(tr("Asignar"))
        add_btn.clicked.connect(self._add_site)
        add_row.addWidget(add_btn)
        current_btn = QPushButton(tr("Sitio actual"))
        current_btn.setToolTip(tr("Asignar el sitio de la pestaña actual a este contenedor"))
        current_btn.clicked.connect(self._add_current_site)
        add_row.addWidget(current_btn)
        layout.addLayout(add_row)

        self.rules_check = QCheckBox(tr("Aplicar los sitios asignados"))
        self.rules_check.setToolTip(tr("Los sitios asignados se abren siempre en su contenedor, "
                                    "también al escribirlos o seguir un enlace"))
        self.rules_check.toggled.connect(lambda on: self.store.set_setting("site_rules", on))
        layout.addWidget(self.rules_check)

        hint = QLabel(tr("Clic derecho en una pestaña → «Reabrir en contenedor». Clic derecho "
                      "en un enlace → «Abrir enlace en contenedor»."))
        hint.setWordWrap(True)
        hint.setStyleSheet("font-size: 10px; color: #888; background: transparent;")
        layout.addWidget(hint)

    # ── Estado ───────────────────────────────────────────────────────────

    def selected_id(self) -> Optional[str]:
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item is not None else None

    def refresh(self):
        selected = self.selected_id()
        self.list.blockSignals(True)
        self.list.clear()
        for container in self.store.list():
            item = QListWidgetItem()
            item.setData(Qt.UserRole, container.id)
            row = _ContainerRow(self, container, self.controller.tab_count(container.id))
            item.setSizeHint(QSize(0, max(row.sizeHint().height(), 44)))
            self.list.addItem(item)
            self.list.setItemWidget(item, row)
            if container.id == selected:
                self.list.setCurrentItem(item)
        if self.list.currentItem() is None and self.list.count():
            self.list.setCurrentRow(0)
        self.list.blockSignals(False)
        self.rules_check.blockSignals(True)
        self.rules_check.setChecked(self.store.site_rules_enabled)
        self.rules_check.blockSignals(False)
        self._refresh_sites()

    def _refresh_sites(self):
        container = self.store.get(self.selected_id())
        self.sites.clear()
        enabled = container is not None
        self.site_edit.setEnabled(enabled)
        if not enabled:
            self.sites_title.setText(tr("SITIOS"))
            return
        self.sites_title.setText(tr("SITIOS QUE SE ABREN EN «{value}»", value=container.name.upper()))
        for host in self.store.rules_for(container.id):
            item = QListWidgetItem(host)
            item.setToolTip(tr("Clic derecho para quitarlo"))
            self.sites.addItem(item)
        if not self.sites.count():
            item = QListWidgetItem(tr("Ninguno todavía"))
            item.setFlags(Qt.NoItemFlags)
            self.sites.addItem(item)

    # ── Acciones ─────────────────────────────────────────────────────────

    def new_container(self):
        dialog = ContainerDialog(parent=self)
        if dialog.exec() == QDialog.Accepted:
            c = self.store.create(**dialog.values())
            self._select(c.id)

    def edit_container(self, container_id: str):
        container = self.store.get(container_id)
        if container is None:
            return
        dialog = ContainerDialog(container, parent=self)
        if dialog.exec() == QDialog.Accepted:
            values = dialog.values()
            ua_changed = values["user_agent"] != container.user_agent
            self.store.update(container_id, **values)
            if ua_changed and self.controller.tab_count(container_id):
                QMessageBox.information(
                    self, tr("Contenedores"),
                    tr("El nuevo User-Agent se aplica a las pestañas que abras a partir de ahora."))

    def clear_container(self, container_id: str):
        container = self.store.get(container_id)
        if container is None:
            return
        answer = QMessageBox.question(
            self, tr("Borrar datos del contenedor"),
            tr("¿Borrar cookies, caché y datos de sitios de «{name}»?\n\nSe cerrará la sesión en los sitios abiertos en él. El almacenamiento local de los sitios se termina de borrar al reiniciar el navegador.", name=container.name))
        if answer == QMessageBox.Yes:
            self.controller.clear_container_data(container_id)

    def delete_container(self, container_id: str):
        container = self.store.get(container_id)
        if container is None:
            return
        tabs = self.controller.tab_count(container_id)
        extra = tr("\n\nSe cerrarán sus {tabs} pestañas abiertas.", tabs=tabs) if tabs else ""
        answer = QMessageBox.question(
            self, tr("Eliminar contenedor"),
            tr("¿Eliminar «{name}» y todos sus datos (cookies, sesiones, sitios asignados)?{extra}", name=container.name, extra=extra))
        if answer == QMessageBox.Yes:
            self.controller.delete_container(container_id)

    def _select(self, container_id: str):
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == container_id:
                self.list.setCurrentRow(i)
                return

    def _add_site(self):
        cid = self.selected_id()
        host = normalize_host(self.site_edit.text())
        if not cid or not host:
            return
        self._assign(host, cid)
        self.site_edit.clear()

    def _add_current_site(self):
        cid = self.selected_id()
        view = self.controller.current_view()
        if not cid or view is None:
            return
        host = normalize_host(view.url().host())
        if host:
            self._assign(host, cid)

    def _assign(self, host: str, cid: str):
        previous = self.store.container_for_host(host)
        if previous is not None and previous.id != cid and self.store.rule_host_for(host) == host:
            answer = QMessageBox.question(
                self, tr("Contenedores"),
                tr("{host} se abre ahora en «{name}». ¿Cambiarlo a este contenedor?", host=host, name=previous.name))
            if answer != QMessageBox.Yes:
                return
        self.store.assign(host, cid)

    def _sites_menu(self, pos):
        item = self.sites.itemAt(pos)
        if item is None or not (item.flags() & Qt.ItemIsEnabled):
            return
        menu = QMenu(self)
        remove = menu.addAction(tr("Quitar {value}", value=item.text()))
        if menu.exec(self.sites.mapToGlobal(pos)) is remove:
            self.store.unassign(item.text())

    def cleanup(self):
        self.store.remove_listener(self.refresh)
        try:
            self.controller.tabs_changed.disconnect(self.refresh)
        except (RuntimeError, TypeError):
            pass
