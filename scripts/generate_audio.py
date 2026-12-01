#!/usr/bin/env python3
"""Genera el audiolibro del curso con ElevenLabs.

Lee index.html (el propio libro), extrae el texto de cada sección de los capítulos 1 a 5
(<template id="u-...">) y guarda un MP3 por sección en audio/.

- Solo regenera lo que cambió: guarda un hash del texto en audio/manifest.json.
- Modo dry_run (por defecto en el flujo): solo cuenta caracteres, no gasta créditos.
- La clave viene de la variable de entorno ELEVENLABS_API_KEY (secreto de GitHub).
"""
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "index.html"
OUT = ROOT / "audio"
MANIFEST = OUT / "manifest.json"

VOICE_ID = os.environ.get("ELEVENLABS_VOICE_ID", "hpp4J3VqNfWAUOO0d1Us")  # Bella (premade, disponible en plan gratuito)
MODEL_ID = os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
OUTPUT_FORMAT = "mp3_44100_128"
MAX_CHUNK = 4500  # caracteres por petición (límite seguro de la API)
DRY_RUN = os.environ.get("DRY_RUN", "true").lower() == "true"
ONLY = [s for s in os.environ.get("ONLY", "").split(",") if s.strip()]


class TextOnly(HTMLParser):
    """Convierte HTML en texto legible, con pausas entre bloques."""
    BLOCK = {"p", "h1", "h2", "h3", "h4", "li", "tr", "div", "section", "article", "blockquote", "figcaption"}
    SKIP = {"script", "style", "sup", "button", "textarea", "input", "label"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def to_text(fragment: str) -> str:
    p = TextOnly()
    p.feed(fragment)
    raw = "".join(p.parts)
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw.split("\n")]
    return "\n".join(line for line in lines if line)


def load_book():
    src = BOOK.read_text(encoding="utf-8")
    units = {}
    for m in re.finditer(r'<template id="u-([^"]+)">(.*?)</template>', src, re.S):
        units[m.group(1)] = to_text(m.group(2))
    ch_line = re.search(r"^const CH=(\[.*\]);\s*$", src, re.M)
    chapters = json.loads(ch_line.group(1)) if ch_line else []
    return units, chapters


def exercise_text(ch):
    parts = [f"Ejercicios del capítulo {ch['n']}. {ch['title']}."]
    for e in ch.get("ex", []):
        parts.append(f"{e['tag']} {e['id']}. {e['title']}. {e['desc']}")
    return "\n".join(parts)


def chunks(text):
    """Divide el texto en trozos <= MAX_CHUNK, cortando en saltos de línea."""
    out, buf = [], ""
    for para in text.split("\n"):
        while len(para) > MAX_CHUNK:
            cut = para.rfind(" ", 0, MAX_CHUNK)
            cut = cut if cut > 0 else MAX_CHUNK
            if buf:
                out.append(buf)
                buf = ""
            out.append(para[:cut])
            para = para[cut:].lstrip()
        if len(buf) + len(para) + 1 > MAX_CHUNK:
            out.append(buf)
            buf = para
        else:
            buf = f"{buf}\n{para}" if buf else para
    if buf:
        out.append(buf)
    return out


def synth(text: str, api_key: str) -> bytes:
    url = (f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}"
           f"?output_format={OUTPUT_FORMAT}")
    body = json.dumps({
        "text": text,
        "model_id": MODEL_ID,
        "voice_settings": {"stability": 0.55, "similarity_boost": 0.75,
                           "style": 0.0, "use_speaker_boost": True},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    })
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as err:
            if err.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"ElevenLabs respondió {err.code}: {err.read()[:300]!r}") from err


def main():
    units, chapters = load_book()
    # Alcance: solo secciones de los capítulos 1 a 5 (sin introducción, prefacio,
    # apéndices, capstone ni ejercicios) para caber en el plan gratuito.
    AUDIO_CHAPTERS = {1, 2, 3, 4, 5}
    jobs = {}  # nombre de archivo -> texto
    for ch in chapters:
        if ch["n"] not in AUDIO_CHAPTERS:
            continue
        for unit in ch["units"]:
            if unit["id"] in units:
                jobs[f"u-{unit['id']}"] = units[unit["id"]]
    if ONLY:
        jobs = {k: v for k, v in jobs.items() if k in ONLY}

    total_chars = sum(len(t) for t in jobs.values())
    print(f"Archivos: {len(jobs)} · caracteres totales: {total_chars}")
    voice_tag = f"{VOICE_ID}|{MODEL_ID}|{OUTPUT_FORMAT}"

    OUT.mkdir(exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}

    pending = []
    for name, text in jobs.items():
        digest = hashlib.sha256((voice_tag + "\n" + text).encode("utf-8")).hexdigest()
        mp3 = OUT / f"{name}.mp3"
        if manifest.get(name, {}).get("hash") == digest and mp3.exists():
            continue
        pending.append((name, text, digest))

    pending_chars = sum(len(t) for _, t, _ in pending)
    print(f"Pendientes de generar: {len(pending)} · caracteres: {pending_chars}")
    if DRY_RUN:
        print("DRY_RUN=true: no se llamó a la API ni se gastaron créditos.")
        return 0

    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        print("Falta ELEVENLABS_API_KEY (secreto del repositorio).", file=sys.stderr)
        return 1

    for name, text, digest in pending:
        pieces = chunks(text)
        print(f"Generando {name} ({len(text)} caracteres, {len(pieces)} parte/s)...")
        audio = b"".join(synth(piece, api_key) for piece in pieces)
        (OUT / f"{name}.mp3").write_bytes(audio)
        manifest[name] = {"hash": digest, "chars": len(text)}
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    # Quita audios de secciones que ya no existen en el libro
    for stale in list(manifest):
        if stale not in jobs:
            (OUT / f"{stale}.mp3").unlink(missing_ok=True)
            del manifest[stale]
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Listo: {len(pending)} archivo/s generados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
