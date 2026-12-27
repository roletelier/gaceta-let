"""Reglas de consulta comunes: user agent identificado y pausa de 3 s."""
import json, time, urllib.request, urllib.error
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "data" / "resoluciones.json"
UA = "observatorio-datos-iberoamerica/0.1 (investigacion; consulta semanal)"
PAUSA = 3
_ultima = 0.0

def pedir(url, accept="*/*"):
    global _ultima
    time.sleep(max(0, PAUSA - (time.time() - _ultima)))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    finally:
        _ultima = time.time()

def cargar():
    return json.loads(BASE.read_text(encoding="utf-8")) if BASE.exists() else {"actualizado": None, "resoluciones": []}

def guardar(base):
    hoy = time.strftime("%Y-%m-%d")
    for r in base["resoluciones"]:
        if "agregada" not in r:  # fecha en que el caso entro a la base; la pagina la usa para marcar "Nuevo"
            r["agregada"] = base["actualizado"] = hoy
    texto = json.dumps(base, ensure_ascii=False, indent=2) + "\n"
    BASE.write_text(texto, encoding="utf-8")
    # la pagina solo recibe fichas cuya resolucion oficial se leyo completa (sin "pendiente")
    publicas = [{k: v for k, v in r.items() if k != "revisar"} for r in base["resoluciones"] if not r.get("pendiente")]  # las notas internas no se publican
    (RAIZ / "docs" / "resoluciones.json").write_text(json.dumps({**base, "resoluciones": publicas}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
