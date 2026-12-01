# Curso AI Product Manager · Libro interactivo

Libro interactivo digital del curso AI Product Manager (versión 1.2). Incluye:

- Tablero con los seis capítulos. Cada capítulo abre su contenido completo en una pestaña nueva.
- Cada sección (1.1, 1.2, …) se abre en su propia pestaña, con notas y casilla de lectura.
- Ejercicios y espacios de trabajo, con avance guardado en el navegador.

## Abrir

Visita la página de GitHub Pages de este repositorio.

## Instalar como app en el celular

- **iPhone (Safari):** abre la página, toca el botón Compartir y elige «Agregar a pantalla de inicio».
- **Android (Chrome):** abre la página, toca el menú ⋮ y elige «Instalar app» o «Agregar a la pantalla de inicio».

Funciona sin conexión después de la primera visita. El avance se guarda en cada navegador o dispositivo.

## Audiolibro (ElevenLabs)

- La clave de ElevenLabs se guarda como secreto del repositorio: Settings → Secrets and variables → Actions → `ELEVENLABS_API_KEY`.
- Para generar los audios: Actions → **Generar audiolibro** → Run workflow.
  - Primero deja activada la casilla **dry_run**: solo cuenta caracteres y no gasta créditos.
  - Después desactívala para generar. Solo regenera las secciones que cambiaron.
- Alcance actual: solo las secciones de los capítulos 1 a 5 (sin introducción, prefacio, apéndices, capstone ni ejercicios), para caber en el plan gratuito. Los audios quedan en `audio/`, una pista `u-*.mp3` por sección.
- El reproductor muestra un botón «Escuchar» en cada sección con audio y una barra de reproducción abajo que sigue sonando con la pantalla bloqueada.
