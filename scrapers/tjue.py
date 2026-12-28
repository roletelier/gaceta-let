"""Indice de fallos del Tribunal de Justicia de la UE sobre proteccion de datos (desde 2025).

Usa el servicio oficial de consulta de la Oficina de Publicaciones (SPARQL). Escribe docs/tjue.json.
No guarda nombres de las partes, solo numero de asunto, fecha, materias, articulos y enlace.
Uso: python3 scrapers/tjue.py
"""
import json, re, sys, time, urllib.parse
from comun import RAIZ, pedir

SERVICIO = "https://publications.europa.eu/webapi/rdf/sparql"
PREFIXOS = """PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""
# Dos pasos con consultas pequenas. Una sola consulta sobre todos los titulos devuelve resultados parciales sin avisar.
LISTA = PREFIXOS + """SELECT DISTINCT ?celex ?fecha WHERE {
 ?w cdm:resource_legal_id_celex ?celex ; cdm:work_date_document ?fecha .
 FILTER(?fecha >= "%s-01-01"^^xsd:date && ?fecha <= "%s-12-31"^^xsd:date)
 FILTER(REGEX(STR(?celex), "^6[0-9]{4}%s[0-9]{4}$")) }"""
TITULOS = PREFIXOS + """SELECT DISTINCT ?celex ?titulo WHERE {
 VALUES ?celex { %s }
 ?w cdm:resource_legal_id_celex ?celex .
 ?e cdm:expression_belongs_to_work ?w ; cdm:expression_title ?titulo ;
    cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/SPA> . }"""

def consultar(consulta):
    url = SERVICIO + "?" + urllib.parse.urlencode({"query": consulta, "format": "application/sparql-results+json"})
    return json.loads(pedir(url, "application/sparql-results+json"))["results"]["bindings"]

TEMA = re.compile(r"datos personales|datos de carácter personal|2016/679|2016/680|2018/1725", re.I)

def ficha(celex, fecha, titulo):
    partes = [p.strip() for p in titulo.split("#") if p.strip()]
    materias = next((p for p in partes if p.count("—") >= 2), "")
    if not TEMA.search(materias):  # solo fallos cuya materia declarada es proteccion de datos
        return None
    trozos = [t.strip(" .") for t in re.split(r"\s+—\s+", materias) if t.strip(" .")]
    articulos = list(dict.fromkeys(t for t in trozos if re.match(r"Art[íi]culos? \d", t)))
    descriptores = [t for t in trozos if not re.match(r"(Art[íi]culos? \d|Reglamento|Directiva|Procedimiento prejudicial)", t)]
    tribunal = "Tribunal General" if "TJ" in celex else "Tribunal de Justicia"
    return {"celex": celex, "asunto": f"{'T' if 'TJ' in celex else 'C'}-{int(celex[-4:])}/{celex[3:5]}",
            "tribunal": tribunal, "fecha": fecha, "materias": descriptores[:8], "articulos": articulos[:8],
            "url": f"https://publications.europa.eu/resource/celex/{celex}"}

def main():
    fechas = {}
    for anio in range(2025, int(time.strftime("%Y")) + 1):
        for tribunal in ("CJ", "TJ"):
            fechas.update({f["celex"]["value"]: f["fecha"]["value"][:10] for f in consultar(LISTA % (anio, anio, tribunal))})
    todos, fallos, con_titulo = sorted(fechas), {}, set()
    for i in range(0, len(todos), 80):
        valores = " ".join(f'"{c}"^^xsd:string' for c in todos[i:i + 80])
        for f in consultar(TITULOS % valores):
            c = f["celex"]["value"]
            con_titulo.add(c)
            r = ficha(c, fechas[c], f["titulo"]["value"])
            if r:
                fallos[c] = r
    previo = RAIZ / "docs" / "tjue.json"
    if previo.exists():  # el servicio a veces omite titulos; un fallo ya indexado no se borra
        for r in json.loads(previo.read_text(encoding="utf-8"))["fallos"]:
            fallos.setdefault(r["celex"], r)
    print(f"{len(todos)} sentencias revisadas, {len(todos) - len(con_titulo)} sin titulo en espanol")
    if not fallos:  # no pisar el indice si el servicio devuelve vacio
        sys.exit("ERROR: el servicio no devolvio fallos; se conserva el indice anterior.")
    lista = sorted(fallos.values(), key=lambda r: (r["fecha"], r["celex"]), reverse=True)
    (RAIZ / "docs" / "tjue.json").write_text(json.dumps({"actualizado": time.strftime("%Y-%m-%d"), "fallos": lista}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(lista)} fallos de proteccion de datos")

if __name__ == "__main__":
    main()
