"""Descarga agrupada de resoluciones desde la seccion de datos abiertos de la AEPD.

Uso: python3 scrapers/aepd_abiertos.py             revisa la pagina oficial y, si hay zip de resoluciones, lo procesa
     python3 scrapers/aepd_abiertos.py --zip X.zip  procesa un zip local

Origen de los datos: Agencia Española de Protección de Datos.
Deja candidatos en data/candidatos_aepd.json (sin nombres). Las fichas se escriben despues de leer cada resolucion.
No pide los PDF sueltos de www.aepd.es, que robots.txt excluye.
"""
import argparse, json, re, subprocess, sys, zipfile
from pathlib import Path
from comun import RAIZ, pedir, cargar

PAGINA = "https://www.aepd.es/la-agencia/datos-abiertos"
CACHE = RAIZ / "data" / "cache" / "aepd"
SALIDA = RAIZ / "data" / "candidatos_aepd.json"
MILLON = 1_000_000

def enlaces_resoluciones():
    html = pedir(PAGINA, "text/html").decode("utf-8", "replace")
    links = re.findall(r'href="(https://datos-abiertos\.aepd\.es/[^"]+\.zip)"', html)
    if not links:  # si ni los informes aparecen, la pagina cambio y hay que mirarla
        sys.exit("ERROR: la pagina no muestra ningun zip. Revisar si cambio de formato.")
    return [u for u in links if "resoluc" in u.lower()]

def multa(texto):
    """Suma las multas de la parte resolutiva. None si no se reconoce ninguna."""
    partes = re.split(r"\b(?:RESUELVE|ACUERDA)\b\s*:", texto)
    if len(partes) < 2:
        return None
    montos = re.findall(r"\bmulta\b[^;]{0,80}?(\d{1,3}(?:\.\d{3})+|\d+)(?:,\d\d)?\s*(?:€|euros)", partes[-1], re.I)
    return sum(int(m.replace(".", "")) for m in montos) or None

def procesar(ruta_zip):
    CACHE.mkdir(parents=True, exist_ok=True)
    conocidos = {r.get("expediente", "").replace("/", "-").lower() for r in cargar()["resoluciones"] if not r.get("pendiente")}
    salida = {c["archivo"]: c for c in json.loads(SALIDA.read_text())} if SALIDA.exists() else {}
    with zipfile.ZipFile(ruta_zip) as z:
        for info in z.infolist():
            nombre = Path(info.filename).name.lower()  # sin carpetas del zip
            if not (nombre.startswith("ps-") and nombre.endswith(".pdf")) or nombre in salida:
                continue
            pdf = CACHE / nombre
            pdf.write_bytes(z.read(info))
            r = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True)
            monto = multa(" ".join(r.stdout.split())) if r.returncode == 0 else None
            tramo = "por revisar" if monto is None else "sobre 1 millon" if monto > MILLON else "hasta 1 millon"
            salida[nombre] = {"archivo": nombre, "multa_eur": monto, "tramo": tramo,
                              "ya_en_base": any(e and nombre.startswith(e) for e in conocidos)}
    SALIDA.write_text(json.dumps(list(salida.values()), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tramos = [c["tramo"] for c in salida.values()]
    print(f"{len(tramos)} procedimientos sancionadores:", {t: tramos.count(t) for t in set(tramos)})

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--zip", type=Path)
    ruta = p.parse_args().zip
    if ruta:
        return procesar(ruta)
    links = enlaces_resoluciones()
    if not links:
        print("Descarga de resoluciones aun no disponible en", PAGINA)
        return
    for url in links:
        CACHE.mkdir(parents=True, exist_ok=True)
        destino = CACHE / url.rsplit("/", 1)[1]
        destino.write_bytes(pedir(url))
        procesar(destino)

if __name__ == "__main__":
    main()
