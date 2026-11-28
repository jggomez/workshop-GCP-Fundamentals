"""Divide los playbooks del curso (teoria.md) en fragmentos por sección para la base de conocimiento del RAG.

Cada fragmento lleva el módulo y la ruta de títulos ("Módulo 09 > 3. Particionamiento") para que el modelo
pueda citar la fuente. Salida: fragmentos.jsonl, listo para `bq load`.
"""
import glob
import json
import re
import sys

MAX_CARACTERES = 2500  # Fragmentos más largos se cortan por párrafos

repo = sys.argv[1] if len(sys.argv) > 1 else "workshop-GCP-Fundamentals"
fragmentos = []
for ruta in sorted(glob.glob(f"{repo}/[0-9][0-9]-*/teoria.md")):
    carpeta = ruta.split("/")[-2]
    modulo = carpeta[:2]
    titulo_modulo, seccion, subseccion, lineas = "", "", "", []

    def guardar():
        texto = "\n".join(lineas).strip()
        if len(texto) < 80:  # Ignorar encabezados sin contenido
            return
        partes, actual = [], ""
        for parrafo in texto.split("\n\n"):
            if len(actual) + len(parrafo) > MAX_CARACTERES and actual:
                partes.append(actual)
                actual = ""
            actual += parrafo + "\n\n"
        partes.append(actual)
        for parte in partes:
            fragmentos.append({
                "id": f"{modulo}-{len(fragmentos):04d}",
                "modulo": modulo,
                "titulo": " > ".join(t for t in (f"Módulo {modulo}", seccion, subseccion) if t),
                "contenido": parte.strip(),
            })

    for linea in open(ruta, encoding="utf-8"):
        linea = linea.rstrip("\n")
        if linea.startswith("# "):
            titulo_modulo = linea[2:].strip()
        elif linea.startswith("## ") or linea.startswith("### "):
            guardar()
            lineas = []
            if linea.startswith("## "):
                seccion, subseccion = linea[3:].strip(), ""
            else:
                subseccion = linea[4:].strip()
        else:
            lineas.append(linea)
    guardar()

with open("fragmentos.jsonl", "w", encoding="utf-8") as salida:
    for f in fragmentos:
        salida.write(json.dumps(f, ensure_ascii=False) + "\n")

por_modulo = {}
for f in fragmentos:
    por_modulo[f["modulo"]] = por_modulo.get(f["modulo"], 0) + 1
print(f"{len(fragmentos)} fragmentos escritos en fragmentos.jsonl")
print("Por módulo:", dict(sorted(por_modulo.items())))
