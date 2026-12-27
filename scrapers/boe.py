"""Busca en el BOE (API de datos abiertos) las publicaciones de sanciones de la AEPD (art. 76.4 LOPDGDD).

Uso: python3 scrapers/boe.py --desde 2025-01-01    (sin --desde revisa los ultimos 8 dias)
Guarda las publicaciones halladas en data/publicaciones_boe.json y su texto en data/cache/.
"""
import argparse, datetime as dt, json, re, urllib.error
from comun import RAIZ, pedir

HALLAZGOS = RAIZ / "data" / "publicaciones_boe.json"

def items(nodo):
    if isinstance(nodo, dict):
        if "identificador" in nodo and "titulo" in nodo:
            yield nodo
        for v in nodo.values():
            yield from items(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from items(v)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--desde", type=dt.date.fromisoformat, default=dt.date.today() - dt.timedelta(days=8))
    dia, hoy = p.parse_args().desde, dt.date.today()
    halladas = {h["id"]: h for h in json.loads(HALLAZGOS.read_text())} if HALLAZGOS.exists() else {}
    errores = []
    while dia <= hoy:
        try:
            sumario = json.loads(pedir(f"https://www.boe.es/datosabiertos/api/boe/sumario/{dia:%Y%m%d}", "application/json"))
            for it in items(sumario):
                t = it["titulo"]
                if "Protección de Datos" in t and re.search(r"sanciones superiores", t, re.I):
                    ident = it["identificador"]
                    if ident not in halladas:
                        pdf = it["url_pdf"]
                        halladas[ident] = {"id": ident, "titulo": t, "fecha_publicacion": dia.isoformat(),
                                           "url_pdf": pdf["texto"] if isinstance(pdf, dict) else pdf,
                                           "url_html": it.get("url_html")}
                        (RAIZ / "data" / "cache" / f"{ident}.pdf").write_bytes(pedir(halladas[ident]["url_pdf"]))
                        print("HALLADA", dia, ident, flush=True)
        except urllib.error.HTTPError as e:
            if e.code != 404:  # 404 = dia sin BOE
                errores.append(f"{dia} HTTP {e.code}")
        except Exception as e:
            errores.append(f"{dia} {e}")
        dia += dt.timedelta(days=1)
    HALLAZGOS.write_text(json.dumps(sorted(halladas.values(), key=lambda h: h["fecha_publicacion"]), ensure_ascii=False, indent=2))
    print(f"{len(halladas)} publicaciones; {len(errores)} errores", errores[:10])

if __name__ == "__main__":
    main()
