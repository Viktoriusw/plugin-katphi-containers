"""
Textos del plugin containers en el idioma del navegador (español / inglés).

Los módulos del plugin importan ``from containers_i18n import tr``. Con un
navegador con i18n (3.6.2+) se registra este catálogo y tr() traduce; con un
navegador anterior tr() devuelve el texto en español tal cual.
Catálogo generado: EN = español -> inglés, ES = inglés -> español.
"""

EN = {
    '\n\nSe cerrarán sus {tabs} pestañas abiertas.': '\n\nIts {tabs} open tabs will be closed.',
    '1 pestaña': '1 tab',
    '1 sitio': '1 site',
    'Abrir enlace en contenedor': 'Open link in container',
    'Abrir siempre {host} en «{name}»': 'Always open {host} in «{name}»',
    'Amarillo': 'Yellow',
    'Aplicar los sitios asignados': 'Apply assigned sites',
    'Asignar': 'Assign',
    'Asignar el sitio de la pestaña actual a este contenedor': "Assign the current tab's site to this container",
    'Azul': 'Blue',
    'Banca': 'Banking',
    'Borrar cookies y datos…': 'Delete cookies and data…',
    'Borrar datos del contenedor': 'Delete container data',
    'CONTENEDORES': 'CONTAINERS',
    'Cada contenedor tiene sus propias cookies y sesiones: puedes tener varias cuentas del mismo sitio abiertas a la vez.': 'Each container has its own cookies and sessions: you can have several accounts on the same site open at once.',
    'Candado': 'Padlock',
    'Casa': 'Home',
    'Cerrar sus pestañas': 'Close its tabs',
    'Clic derecho en una pestaña → «Reabrir en contenedor». Clic derecho en un enlace → «Abrir enlace en contenedor».': 'Right-click a tab → «Reopen in container». Right-click a link → «Open link in container».',
    'Clic derecho para quitarlo': 'Right-click to remove it',
    'Color': 'Colour',
    'Compras': 'Shopping',
    'Containers: identidades aisladas': 'Containers: isolated identities',
    'Contenedor': 'Container',
    'Contenedor desechable: sus datos se borran al cerrar la pestaña': 'Disposable container: its data is deleted when the tab is closed',
    'Contenedor temporal: sus datos se borran al cerrarlo': 'Temporary container: its data is deleted when it is closed',
    'Contenedor: {name}': 'Container: {name}',
    'Contenedores': 'Containers',
    'Círculo': 'Circle',
    'Editar contenedor': 'Edit container',
    'Editar…': 'Edit…',
    'El nuevo User-Agent se aplica a las pestañas que abras a partir de ahora.': 'The new User-Agent applies to the tabs you open from now on.',
    'Eliminar contenedor': 'Delete container',
    'Eliminar contenedor…': 'Delete container…',
    'Estudio': 'Study',
    'Gestionar contenedores…': 'Manage containers…',
    'Gris': 'Grey',
    'Huella': 'Fingerprint',
    'Icono': 'Icon',
    'Los sitios asignados se abren siempre en su contenedor, también al escribirlos o seguir un enlace': 'Assigned sites always open in their container, also when you type them or follow a link',
    'Morado': 'Purple',
    'Más acciones': 'More actions',
    'Naranja': 'Orange',
    'Ninguno todavía': 'None yet',
    'Nombre': 'Name',
    'Nueva pestaña en «{name}»': 'New tab in «{name}»',
    'Nuevo contenedor': 'New container',
    'Ocio': 'Leisure',
    'Persona': 'Person',
    'Pestañas con cookies y sesiones propias: varias cuentas del mismo sitio a la vez.': 'Tabs with their own cookies and sessions: several accounts on the same site at once.',
    'Quitar {value}': 'Remove {value}',
    'Reabrir en contenedor': 'Reopen in container',
    'Rojo': 'Red',
    'Rosa': 'Pink',
    'SITIOS': 'SITES',
    'SITIOS QUE SE ABREN EN «{value}»': 'SITES THAT OPEN IN «{value}»',
    'Sin contenedor': 'No container',
    'Sitio actual': 'Current site',
    'Trabajo': 'Work',
    'Trabajo, Clientes, Pruebas…': 'Work, Clients, Testing…',
    'Turquesa': 'Turquoise',
    'UA propio': 'Custom UA',
    'User-Agent propio para las pestañas de este contenedor': "Custom User-Agent for this container's tabs",
    'Vacío: el del navegador': "Empty: the browser's one",
    'Verde': 'Green',
    'Viaje': 'Travel',
    '[Containers] Contenedor temporal %s destruido': '[Containers] Temporary container %s destroyed',
    '[Containers] El navegador no tiene tab_manager.extensions (se necesita Katphi Browser 3.6 o superior)': '[Containers] The browser has no tab_manager.extensions (Katphi Browser 3.6 or later is needed)',
    '[Containers] Error al borrar datos del perfil: %s': '[Containers] Error deleting profile data: %s',
    '[Containers] Error al cerrar: %s': '[Containers] Error closing: %s',
    '[Containers] Error al inicializar: %s': '[Containers] Error initialising: %s',
    '[Containers] Error en un aviso de cambios: %s': '[Containers] Error in a change notification: %s',
    '[Containers] Inicializado con %d contenedores': '[Containers] Initialised with %d containers',
    '[Containers] No se pudo guardar %s: %s': '[Containers] Could not save %s: %s',
    '[Containers] No se pudo leer %s: %s': '[Containers] Could not read %s: %s',
    '[Containers] Perfil creado para %s en %s': '[Containers] Profile created for %s at %s',
    '[Containers] Ventana privada: contenedores desactivados': '[Containers] Private window: containers disabled',
    '[Containers] profile_manager sin ruta: %s': '[Containers] profile_manager without a path: %s',
    'dominio.com': 'domain.com',
    '{TEMP_ICON}  Contenedor temporal': '{TEMP_ICON}  Temporary container',
    '{TEMP_ICON} Pestaña temporal': '{TEMP_ICON} Temporary tab',
    '{host} se abre ahora en «{name}». ¿Cambiarlo a este contenedor?': '{host} now opens in «{name}». Change it to this container?',
    '{sites} sitios': '{sites} sites',
    '{tabs} pestañas': '{tabs} tabs',
    '¿Borrar cookies, caché y datos de sitios de «{name}»?\n\nSe cerrará la sesión en los sitios abiertos en él. El almacenamiento local de los sitios se termina de borrar al reiniciar el navegador.': "Delete cookies, cache and site data of «{name}»?\n\nYou will be signed out of the sites open in it. The sites' local storage is fully deleted when the browser restarts.",
    '¿Eliminar «{name}» y todos sus datos (cookies, sesiones, sitios asignados)?{extra}': 'Delete «{name}» and all its data (cookies, sessions, assigned sites)?{extra}',
    '＋ Nuevo contenedor': '＋ New container',
}

ES = {
}

try:
    from i18n import register_catalog as _register, tr  # noqa: F401
except ImportError:  # navegador sin i18n
    def tr(text, **kw):
        if not kw:
            return text
        try:
            return text.format(**kw)
        except (KeyError, IndexError, ValueError):
            return text
else:
    _register(EN, "en")
    _register(ES, "es")
