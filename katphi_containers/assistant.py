"""
Containers desde el asistente y el control por voz:
«abre gmail.com en el contenedor Trabajo», «pasa esta pestaña a Personal»,
«¿en qué contenedor estoy?», «abre una pestaña temporal».

Nada de borrar contenedores ni datos por voz: eso se hace en el panel.
"""
from __future__ import annotations

import unicodedata

try:
    from containers_i18n import tr
except ImportError:  # pragma: no cover
    def tr(text, **kw):
        return text.format(**kw) if kw else text

PROMPT = """Containers plugin (tabs with their own cookies and sessions, e.g. two accounts of the same site):
- <container>list</container> lists the containers.
- <container>open NAME</container> opens a new tab in that container; <container>open NAME | https://...</container> opens that address in it.
- <container>move NAME</container> reopens the current tab in that container (<container>move none</container> without container).
- <container>temp</container> opens a temporary container tab that is deleted when closed (<container>temp | URL</container>).
- <container>which</container> tells which container the current tab is in."""

_CONT = r"(?:el |mi )?contenedor"
DIRECT = [
    (r"(?:que|cuales) contenedores (?:hay|tengo)|(?:lista|dime)(?: los| mis)? contenedores", "list"),
    (rf"(?:abre|abreme) (\S+\.\S+) en {_CONT} (.+)", "open {2} | {1}"),
    (rf"(?:abre|abreme)(?: una)?(?: pestana)?(?: nueva)? en {_CONT} (.+)", "open {}"),
    (rf"(?:pasa|mueve|lleva|reabre)(?: esta| la)? pestana (?:a|al|en) {_CONT} (.+)", "move {}"),
    (r"(?:pasa|mueve|saca)(?: esta| la)? pestana (?:fuera del contenedor|sin contenedor)", "move none"),
    (r"(?:abre|abreme)(?: una)? pestana temporal|contenedor temporal", "temp"),
    (rf"(?:en que|que) contenedor (?:estoy|es este|es esta pestana)", "which"),
]


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn").strip(" .,:;!?¿¡\"'«»")


class ContainerTools:
    def __init__(self, plugin):
        self.plugin = plugin

    def spec(self) -> dict:
        return {"tag": "container", "name": "Containers", "prompt": PROMPT, "run": self.run,
                "direct": DIRECT, "direct_llm": False}

    def _find(self, name: str):
        wanted = _plain(name)
        if wanted.startswith(("el ", "la ")):
            wanted = wanted[3:]
        items = self.plugin.store.list()
        for c in items:
            if _plain(c.name) == wanted:
                return c
        for c in items:
            if _plain(c.name).startswith(wanted) or wanted in _plain(c.name):
                return c
        return None

    def _names(self) -> str:
        return ", ".join(c.name for c in self.plugin.store.list())

    def run(self, arg: str, done) -> None:
        verb, _, rest = (arg or "").strip().partition(" ")
        verb, rest = verb.lower(), rest.strip()
        ctl = self.plugin.controller
        if ctl is None or self.plugin.store is None:
            done(False, tr("Los contenedores no están disponibles."), "")
            return
        name, _, url = rest.partition("|")
        name, url = name.strip(), url.strip()
        if url and "://" not in url:
            url = "https://" + url
        if verb == "list":
            done(True, tr("Tus contenedores: {names}.", names=self._names()),
                 "[Containers] " + self._names())
        elif verb == "open":
            c = self._find(name)
            if c is None:
                done(False, tr("No existe el contenedor «{name}». Tienes: {names}.", name=name, names=self._names()), "")
                return
            ctl.open_tab(c.id, url or None)
            done(True, tr("Pestaña nueva en el contenedor {name}.", name=c.name)
                 if not url else tr("Abriendo {url} en el contenedor {name}.", url=url, name=c.name), "")
        elif verb == "move":
            view = ctl.current_view()
            if view is None:
                done(False, tr("No hay ninguna pestaña."), "")
                return
            if _plain(name) in ("none", "ninguno", "sin contenedor"):
                ctl.reopen_in(view, None)
                done(True, tr("Pestaña reabierta sin contenedor."), "")
                return
            if _plain(name) in ("temp", "temporal"):
                ctl.reopen_in(view, "temp")
                done(True, tr("Pestaña reabierta en un contenedor temporal."), "")
                return
            c = self._find(name)
            if c is None:
                done(False, tr("No existe el contenedor «{name}». Tienes: {names}.", name=name, names=self._names()), "")
                return
            ctl.reopen_in(view, c.id)
            done(True, tr("Pestaña reabierta en el contenedor {name}.", name=c.name), "")
        elif verb == "temp":
            ctl.open_temp_tab(url or (name if "." in name else None))
            done(True, tr("Pestaña temporal abierta: se borra todo al cerrarla."), "")
        elif verb == "which":
            view = ctl.current_view()
            cid, tid = ctl.container_of(view) if view is not None else (None, None)
            if tid:
                done(True, tr("Esta pestaña está en un contenedor temporal."), "")
            elif cid and self.plugin.store.get(cid) is not None:
                done(True, tr("Esta pestaña está en el contenedor {name}.", name=self.plugin.store.get(cid).name), "")
            else:
                done(True, tr("Esta pestaña no está en ningún contenedor."), "")
        else:
            done(False, tr("Orden no válida para los contenedores: {arg}", arg=arg),
                 "[Browser] Unknown <container> command.")
