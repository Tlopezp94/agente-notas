"""Agente de notas: responde preguntas usando tus archivos .md como fuente.

El agente funciona en bucle: el modelo decide si necesita una herramienta
(buscar en las notas o leer una nota), el programa la ejecuta y le devuelve
el resultado, hasta que el modelo da la respuesta final.

Dos modos:
  - simulado (por defecto): reglas simples, sin internet ni clave. Sirve para
    entender el bucle y para las pruebas.
  - openai: usa un modelo de lenguaje real (necesita OPENAI_API_KEY).
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

PASOS_MAX = 6

HERRAMIENTAS = [
    {
        "type": "function",
        "function": {
            "name": "buscar_en_notas",
            "description": "Busca palabras en las notas y devuelve los nombres de las notas más relevantes.",
            "parameters": {
                "type": "object",
                "properties": {"consulta": {"type": "string"}},
                "required": ["consulta"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "leer_nota",
            "description": "Devuelve el texto completo de una nota por su nombre de archivo.",
            "parameters": {
                "type": "object",
                "properties": {"nombre": {"type": "string"}},
                "required": ["nombre"],
            },
        },
    },
]


def _normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _palabras(texto):
    return {p for p in re.findall(r"[a-z0-9]+", _normalizar(texto)) if len(p) >= 4}


def buscar_en_notas(carpeta, consulta, max_resultados=3):
    """Devuelve [(nombre, puntos)] ordenado de más a menos relevante."""
    buscadas = _palabras(consulta)
    resultados = []
    for ruta in sorted(Path(carpeta).glob("*.md")):
        puntos = len(buscadas & _palabras(ruta.stem + " " + ruta.read_text(encoding="utf-8")))
        if puntos:
            resultados.append((ruta.name, puntos))
    resultados.sort(key=lambda r: (-r[1], r[0]))
    return resultados[:max_resultados]


def leer_nota(carpeta, nombre):
    """Lee una nota. Solo permite archivos .md dentro de la carpeta de notas."""
    ruta = (Path(carpeta) / nombre).resolve()
    if ruta.parent != Path(carpeta).resolve() or ruta.suffix != ".md" or not ruta.is_file():
        return "Error: esa nota no existe."
    return ruta.read_text(encoding="utf-8")


def ejecutar_herramienta(carpeta, nombre, argumentos):
    if nombre == "buscar_en_notas":
        res = buscar_en_notas(carpeta, argumentos.get("consulta", ""))
        if not res:
            return "No hay notas que coincidan."
        return "\n".join(f"{n} ({p} coincidencias)" for n, p in res)
    if nombre == "leer_nota":
        return leer_nota(carpeta, argumentos.get("nombre", ""))
    return f"Error: herramienta desconocida: {nombre}"


def modelo_simulado(mensajes, herramientas):
    """Imita a un modelo con reglas fijas: buscar, leer la mejor nota y responder."""
    pregunta = next(m["content"] for m in mensajes if m["role"] == "user")
    resultados = [m for m in mensajes if m["role"] == "tool"]
    if not resultados:
        return {"content": None, "tool_calls": [
            {"id": "s1", "name": "buscar_en_notas", "arguments": {"consulta": pregunta}}]}
    if len(resultados) == 1:
        primera = resultados[0]["content"].splitlines()[0]
        if primera.startswith("No hay"):
            return {"content": "No he encontrado nada sobre eso en tus notas.", "tool_calls": []}
        nombre = primera.split(" (")[0]
        return {"content": None, "tool_calls": [
            {"id": "s2", "name": "leer_nota", "arguments": {"nombre": nombre}}]}
    lineas = [l.strip() for l in resultados[1]["content"].splitlines() if l.strip() and not l.startswith("#")]
    buscadas = _palabras(pregunta)
    mejor = max(lineas, key=lambda l: len(buscadas & _palabras(l))) if lineas else resultados[1]["content"]
    fuente = next(t["arguments"]["nombre"] for m in reversed(mensajes)
                  for t in m.get("tool_calls", []) if t["name"] == "leer_nota")
    return {"content": f"{mejor}\n(Fuente: {fuente})", "tool_calls": []}


def modelo_openai(mensajes, herramientas):
    from openai import OpenAI  # se importa aquí para no exigirlo en modo simulado

    cliente = OpenAI()
    modelo = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    msgs = []
    for m in mensajes:
        if m["role"] == "assistant" and m.get("tool_calls"):
            msgs.append({"role": "assistant", "content": m["content"], "tool_calls": [
                {"id": t["id"], "type": "function",
                 "function": {"name": t["name"], "arguments": json.dumps(t["arguments"])}}
                for t in m["tool_calls"]]})
        elif m["role"] == "tool":
            msgs.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
        else:
            msgs.append({"role": m["role"], "content": m["content"]})
    r = cliente.chat.completions.create(model=modelo, messages=msgs, tools=herramientas)
    msg = r.choices[0].message
    llamadas = [{"id": t.id, "name": t.function.name, "arguments": json.loads(t.function.arguments)}
                for t in (msg.tool_calls or [])]
    return {"content": msg.content, "tool_calls": llamadas}


SISTEMA = ("Eres un asistente que responde solo con lo que dicen las notas del usuario. "
           "Usa las herramientas para buscar y leer. Si las notas no lo dicen, responde que no lo sabes. "
           "Termina citando el nombre de la nota que usaste.")


def ejecutar_agente(modelo, pregunta, carpeta, pasos_max=PASOS_MAX):
    mensajes = [{"role": "system", "content": SISTEMA}, {"role": "user", "content": pregunta}]
    for _ in range(pasos_max):
        resp = modelo(mensajes, HERRAMIENTAS)
        if not resp["tool_calls"]:
            return resp["content"]
        mensajes.append({"role": "assistant", "content": resp["content"], "tool_calls": resp["tool_calls"]})
        for t in resp["tool_calls"]:
            salida = ejecutar_herramienta(carpeta, t["name"], t["arguments"])
            mensajes.append({"role": "tool", "tool_call_id": t["id"], "content": salida})
    return "No he podido terminar en el número máximo de pasos."


def main(argv=None):
    p = argparse.ArgumentParser(description="Pregunta a tus notas .md")
    p.add_argument("pregunta")
    p.add_argument("--notas", default=str(Path(__file__).parent / "notas"))
    p.add_argument("--modo", choices=["simulado", "openai"], default="simulado")
    a = p.parse_args(argv)
    if a.modo == "openai" and not os.environ.get("OPENAI_API_KEY"):
        print("Falta la variable de entorno OPENAI_API_KEY.", file=sys.stderr)
        return 2
    modelo = modelo_openai if a.modo == "openai" else modelo_simulado
    print(ejecutar_agente(modelo, a.pregunta, a.notas))
    return 0


if __name__ == "__main__":
    sys.exit(main())
