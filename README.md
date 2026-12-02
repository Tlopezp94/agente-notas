# Agente de notas

Un agente de IA pequeño que **responde preguntas usando tus propias notas** (archivos `.md`).
Está pensado para entender cómo funciona un agente: un bucle donde el modelo decide qué herramienta usar, el programa la ejecuta y le devuelve el resultado.

## Cómo funciona

```
Pregunta ─▶ Modelo ─▶ ¿necesita una herramienta? ─ sí ─▶ buscar_en_notas / leer_nota ─┐
              ▲                    │ no                                                │
              └────────────────────┘◀──────────────────────────────────────────────────┘
                                   ▼
                     Respuesta final + nota usada como fuente
```

Herramientas que puede usar el agente:

- `buscar_en_notas(consulta)`: devuelve las notas que mejor coinciden.
- `leer_nota(nombre)`: devuelve el texto de una nota. Solo lee archivos `.md` dentro de la carpeta de notas.

## Probarlo (sin clave, sin internet)

Necesitas Python 3.9 o superior. Desde esta carpeta:

```bash
python3 agente.py "¿Cómo creo una rama en git?"
```

Respuesta esperada:

```
Para trabajar sin tocar la rama principal, crea una rama con `git switch -c mi-rama`.
(Fuente: git-basico.md)
```

Por defecto usa el **modo simulado**: unas reglas sencillas hacen de «modelo». No entiende lenguaje de verdad, pero sirve para ver el bucle y para probarlo sin gastar nada.

## Usarlo con un modelo de lenguaje real

```bash
pip install -r requirements.txt
export OPENAI_API_KEY="tu_clave"       # nunca la pegues en el código
python3 agente.py "¿Cómo creo una rama en git?" --modo openai
```

El modelo se puede cambiar con la variable `OPENAI_MODEL` (por defecto `gpt-4o-mini`).

> **Estado:** el modo `openai` está escrito pero **todavía no lo he probado contra la API real**. El bucle, las herramientas y el modo simulado sí están probados.

## Tus propias notas

Pon archivos `.md` en `notas/` o indica otra carpeta: `--notas ruta/a/tus/notas`.
Las tres notas incluidas son solo ejemplos.

## Pruebas

```bash
python3 -m unittest discover -s tests -v
```

Comprueban la búsqueda (con tildes y mayúsculas), que no se pueda leer fuera de la carpeta de notas, que el agente cite la fuente, que diga «no lo sé» cuando no hay nada y que se detenga al llegar al máximo de pasos.

## Límites

- La búsqueda es por palabras sueltas (no usa embeddings), así que es sencilla a propósito.
- Las notas se leen enteras: no está pensado para carpetas enormes.

## Autora

Hecho por [Tamara López](https://tamaralopezperez.com): webs, posicionamiento y automatizaciones para autónomos y pequeños negocios.
