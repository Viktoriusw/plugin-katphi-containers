"""
Un QWebEngineProfile por contenedor: cookies, almacenamiento local, IndexedDB,
caché y permisos separados del perfil del navegador y de los demás
contenedores. Los contenedores temporales usan perfiles off-the-record que se
destruyen al cerrar su última pestaña.

Los perfiles son hijos de la QApplication: siguen vivos aunque el plugin se
descargue con pestañas abiertas (Qt WebEngine exige que el perfil viva más
que sus páginas).
"""
from __future__ import annotations

from containers_i18n import tr
import logging
import os
import shutil
from typing import Dict, Optional

from PySide6.QtWebEngineCore import QWebEngineProfile
from PySide6.QtWidgets import QApplication

logger = logging.getLogger(__name__)


class ProfileRegistry:

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self._profiles: Dict[str, QWebEngineProfile] = {}
        self._temp: Dict[str, QWebEngineProfile] = {}

    def storage_dir(self, container_id: str) -> str:
        return os.path.join(self.base_dir, container_id)

    # ── Perfiles persistentes ────────────────────────────────────────────

    def profile_for(self, container_id: str) -> QWebEngineProfile:
        profile = self._profiles.get(container_id)
        if profile is not None:
            return profile
        storage = self.storage_dir(container_id)
        os.makedirs(storage, exist_ok=True)
        profile = QWebEngineProfile(f"katphi-container-{container_id}", QApplication.instance())
        # Rutas antes de crear ninguna página (Qt no admite cambiarlas después)
        profile.setPersistentStoragePath(storage)
        profile.setCachePath(os.path.join(storage, "cache"))
        profile.setPersistentCookiesPolicy(QWebEngineProfile.AllowPersistentCookies)
        profile.setHttpCacheType(QWebEngineProfile.DiskHttpCache)
        profile.setProperty("katphi_container_id", container_id)
        self._profiles[container_id] = profile
        logger.info(tr("[Containers] Perfil creado para %s en %s"), container_id, storage)
        return profile

    def has_profile(self, container_id: str) -> bool:
        return container_id in self._profiles

    def wipe_storage(self, container_id: str) -> bool:
        """Borra del disco los datos de un contenedor cuyo perfil aún no existe."""
        if container_id in self._profiles:
            return False
        path = self.storage_dir(container_id)
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        return not os.path.exists(path)

    # ── Perfiles temporales ──────────────────────────────────────────────

    def temp_profile(self, temp_id: str) -> QWebEngineProfile:
        profile = self._temp.get(temp_id)
        if profile is None:
            # Sin storageName: off-the-record, nada llega al disco
            profile = QWebEngineProfile(QApplication.instance())
            profile.setProperty("katphi_container_temp", temp_id)
            self._temp[temp_id] = profile
        return profile

    def release_temp(self, temp_id: str) -> None:
        profile = self._temp.pop(temp_id, None)
        if profile is not None:
            profile.deleteLater()

    def temp_ids(self):
        return list(self._temp)

    # ── Identificación ───────────────────────────────────────────────────

    @staticmethod
    def container_id_of(profile) -> Optional[str]:
        if profile is None:
            return None
        value = profile.property("katphi_container_id")
        return str(value) if value else None

    @staticmethod
    def temp_id_of(profile) -> Optional[str]:
        if profile is None:
            return None
        value = profile.property("katphi_container_temp")
        return str(value) if value else None

    # ── Datos ────────────────────────────────────────────────────────────

    @staticmethod
    def clear_live_data(profile: QWebEngineProfile) -> None:
        """Lo que Qt deja borrar con el perfil en uso: cookies, caché HTTP y
        enlaces visitados. El almacenamiento local se borra en el próximo
        arranque (ContainerStore.pending_wipe)."""
        try:
            profile.cookieStore().deleteAllCookies()
            profile.clearHttpCache()
            profile.clearAllVisitedLinks()
        except Exception as e:
            logger.error(tr("[Containers] Error al borrar datos del perfil: %s"), e)
