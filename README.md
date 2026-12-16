# Containers

Plugin premium para el navegador [Katphi](https://katphi.com).

| | |
|---|---|
| Identificador | `containers` |
| Versión | 1.0.2 |
| Tipo | Premium (7 días de prueba) |
| Navegador mínimo | 3.6.0 (puntos de extensión de pestañas, `tab_manager.extensions`) |

Identidades aisladas: cada contenedor es un perfil propio de Qt WebEngine, con sus
cookies, almacenamiento local, IndexedDB, caché y permisos separados del navegador y de
los demás contenedores. Sirve para tener varias cuentas del mismo sitio abiertas a la vez,
separar trabajo y ocio o aislar la banca del resto de la navegación.

## Funciones

- **Contenedores** con nombre, color y símbolo. El primer arranque crea Personal,
  Trabajo, Banca y Compras.
- **Pestañas marcadas**: el nombre de la pestaña lleva el símbolo de su contenedor (y su
  color, si el tema no fija el color del texto de las pestañas), y el tooltip dice cuál es.
- **Abrir siempre un sitio en su contenedor**: un sitio asignado (y sus subdominios) se
  abre en su contenedor tanto si se escribe en la barra como si se hace clic en un enlace.
  Las redirecciones del servidor y los formularios no saltan de contenedor, para no romper
  inicios de sesión OAuth.
- **Contenedores temporales**: perfil en memoria que se destruye al cerrar su última
  pestaña (incluidas las ventanas emergentes que abrió).
- **User-Agent propio** por contenedor (desactiva los Client Hints, que lo contradirían).
- **Menús**: clic derecho en una pestaña → «Reabrir en contenedor» y «Abrir siempre
  `sitio` en este contenedor»; clic derecho en un enlace → «Abrir enlace en contenedor».
- **Sesión**: las pestañas restauradas, duplicadas o reabiertas (Ctrl+Mayús+T) vuelven a
  su contenedor; las ventanas emergentes heredan el de la pestaña que las abre.
- **Borrar datos** de un contenedor: cookies y caché al momento; el almacenamiento local
  se termina de borrar al reiniciar (Qt no permite borrarlo con el perfil en uso).
- **Katphi Sync** sincroniza los contenedores y los sitios asignados (nunca sus cookies).

La ventana privada no usa contenedores: todas sus pestañas van a su perfil
off-the-record.

## Dónde se guardan los datos

En la carpeta del perfil de usuario del navegador, subcarpeta `containers/`:

```
containers/
  containers.json        contenedores, sitios asignados y ajustes
  profiles/<id>/         datos de WebEngine de cada contenedor (cookies, caché...)
```

## Estructura

```
plugin.py                     entrada del plugin (PluginBase) y panel lateral
plugin_info.json
assets/containers.svg
katphi_containers/
  store.py                    contenedores y reglas (JSON, sin Qt)
  profiles.py                 un QWebEngineProfile por contenedor y temporales
  controller.py               integración con las pestañas (TabExtensions)
  ui.py                       panel y diálogo de edición
tests/                        pytest (núcleo e integración con el TabManager real)
tools/package.py              genera dist/containers-<versión>.zip
```

## Desarrollo

Los tests usan el código del navegador de `../katphi-browser` (o `KATPHI_BROWSER_DIR`)
y Qt sin pantalla:

```bash
pip install "PySide6>=6.8.0" pytest
python3 -m pytest -q
```

Para probarlo en el navegador sin licencia, desde el código fuente: copiar la carpeta en
`plugins/containers/` y arrancar con `KATPHI_DEV=1 python3 main.py`.

## Instalación

Desde la tienda de plugins del navegador, con una cuenta de [katphi.com](https://katphi.com)
y licencia del plugin.

## Licencia

Código abierto con licencia [MIT](LICENSE). Forma parte de
[Katphi Browser](https://github.com/Viktoriusw/katphi-browser): el navegador y todos sus plugins
son de código abierto.
