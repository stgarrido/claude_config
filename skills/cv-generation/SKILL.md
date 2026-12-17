---
name: cv-generation
description: Genera un CV adaptado a una oferta de trabajo específica a partir de data/cv_master.md. Usar cuando el usuario ejecuta /cv-generation --url=<url> o /cv-generation --file=<ruta>, comparte el link, el archivo o el texto de una oferta (LinkedIn, Indeed, Get on Board, Chiletrabajos, etc.) y pide un CV o currículum para postular.
argument-hint: "--url=<url-de-la-oferta> | --file=<ruta-archivo-o-directorio>"
---

# Generación de CV por oferta

Genera un CV (.docx y PDF) adaptado a una oferta, usando solo el contenido de `data/cv_master.md`
y rellenando la plantilla `assets/cv_template_ats.docx`.

## Reglas que aplican siempre

1. **Fuerte pero honesto.** Puedes reformular, resumir y usar las palabras de la oferta, pero nunca
   agregar hechos, cifras, tecnologías o responsabilidades que no estén en el maestro. El usuario
   debe poder defender cada línea en una entrevista.
2. **No modifiques nada en `data/`.** Es solo lectura. Si ves un error en el maestro, avísale al usuario.
3. **El formato es el de la plantilla.** `assets/cv_template_ats.docx` está diseñada para pasar los
   filtros ATS; tu trabajo es solo el contenido. Nunca modifiques la plantilla ni generes el .docx
   de otra forma que no sea `scripts/build_cv.py`.
4. **Idioma:** el CV va en el idioma de la oferta (español o inglés).
5. **Carpeta de salida:** una por postulación, `output/<AAAA-MM-DD>_<empresa>_<cargo>/`, en
   minúsculas, sin tildes y con `-` en lugar de espacios (ej.:
   `2026-12-17_metrica-chile_desarrollador-php-laravel`). Contiene `oferta.md` (copia de la
   oferta), `contenido.json` (contenido del CV) y el CV en .docx y PDF. Todo lo generado va ahí.
6. **Rutas:** `data/`, `output/`, `scripts/` y `assets/` son relativas al directorio base de la
   skill (el que indica Claude Code al cargarla), no al directorio de trabajo. Solo la ruta de
   `--file` se resuelve desde el directorio de trabajo.
7. **Si `data/cv_master.md` no existe**, detente y explica al usuario que debe crearlo a partir de
   `assets/cv_master_template.md`. No generes un CV sin el maestro ni lo inventes.

## Flujo

1. **Obtener la oferta.** Lee los argumentos ($ARGUMENTS):
   - `--url=<url>`: ejecuta `python3 scripts/extract_job.py "<url>"`. El script copia el texto
     de la oferta tal cual en `output/<AAAA-MM-DD>_<empresa>_<cargo>/oferta.md` e imprime la
     carpeta creada, que es la carpeta de salida; después lee ese `oferta.md`. No uses WebFetch ni
     reescribas la oferta: resumirla puede omitir palabras clave. Si la carpeta se llama
     `<AAAA-MM-DD>_oferta` (sin empresa ni cargo), renómbrala con `mv` después del paso 2.
     Si termina con código 2 (la página pide iniciar sesión, la bloquea o no trae la oferta; pasa
     a menudo con LinkedIn e Indeed), pide al usuario que guarde la oferta en un archivo a partir
     de `assets/oferta_template.md` y vuelva a ejecutar con `--file`.
   - `--file=<ruta>`: si es un archivo, léelo; si es un directorio, busca dentro un archivo `.md`
     o `.txt` (si hay varios, pregunta cuál usar). Las rutas relativas se resuelven desde el
     directorio de trabajo actual. Si el archivo ya está dentro de `output/`, usa su carpeta como
     carpeta de salida. Si no, después del paso 2 (cuando conozcas empresa y cargo) crea la
     carpeta de salida y copia ahí el archivo como `oferta.md` con `cp` (no lo reescribas).
   - Sin argumentos o con un formato distinto: muestra el uso
     (`/cv-generation --url=<url>` o `/cv-generation --file=<ruta>`) y pide uno de los dos.

2. **Analizar la oferta.** Identifica el cargo, la empresa, el idioma, los requisitos excluyentes,
   los deseables y las palabras clave tal como aparecen escritas (si dice "CI/CD", es "CI/CD").

3. **Seleccionar del maestro.** Lee `data/cv_master.md` y elige:
   - Bullets por trabajo: los 2 más recientes, 4–5; el anterior, 3–4; prácticas, 0–2 o se omiten.
     Prioriza los que responden a requisitos excluyentes y los más diferenciadores.
   - Cursos de educación, habilidades y cursos/certificaciones relevantes para el cargo; omite lo
     que no aporta (por ejemplo, hardware en una oferta de backend).
   - Actividades: inclúyelas siempre, aunque no se relacionen con la oferta. Exposiciones,
     publicaciones, representación estudiantil o voluntariado muestran habilidades blandas
     (comunicación, liderazgo, trabajo en equipo) que suman en cualquier postulación.

4. **Pedir aprobación.** Muestra la selección en una tabla (sección | qué incluyes | por qué) y las
   palabras clave de la oferta que el maestro no respalda. **No generes nada hasta que el
   usuario apruebe o ajuste la selección.**

5. **Redactar.**
   - **Perfil profesional** de 3–4 líneas, reescrito para esta oferta: cargo, años de experiencia,
     tecnologías que pide la oferta y el usuario tiene, y un diferenciador.
   - **Bullets** con esta estructura: **verbo en pasado + qué hizo + con qué tecnologías + impacto
     o resultado** (qué mejoró, resolvió, automatizó o permitió). El impacto es obligatorio cuando
     el maestro lo menciona. Usa solo resultados y cifras que estén en el maestro; si el bullet no
     tiene un resultado, no lo inventes. Usa los términos exactos de la oferta cuando sean
     equivalentes a lo que dice el maestro. Nunca cambies el verbo de rol ("Contribuí" no pasa a
     "Lideré").
     Ejemplo: "Diseñé y desarrollé desde cero la conciliación consolidada por cliente en Node.js,
     permitiendo conciliar todos los documentos y movimientos de un cliente en conjunto."
   - **Habilidades:** máximo ~6 líneas `Categoría: item, item`. Puedes crear, renombrar, fusionar u
     omitir categorías según la oferta, pero solo con habilidades del maestro y conservando su
     nivel (ej.: "AWS (nivel básico)"). Primero lo que pide la oferta, escrito como en la oferta.
     "Idiomas" siempre va al final. No uses "Otros" ni "Varios".
   - **Fechas** en formato `AAAA-MM` (o `AAAA`) en `contenido.json`; `null` en el fin significa
     trabajo actual. El script las escribe en el CV como "Dic 2024 – Presente" o "Dec 2024 – Present".
   - **URLs:** si un ítem del maestro incluye una URL (por ejemplo, la de un paper o un proyecto),
     cópiala completa y sin modificar, con `https://`. Nunca la acortes ni la elimines al resumir el ítem.
   - No incluyas campos vacíos.

6. **Generar el CV.** Escribe el contenido seleccionado y redactado en `contenido.json` dentro de
   la carpeta de salida (formato: `python3 scripts/build_cv.py --help`) y ejecuta
   `python3 scripts/build_cv.py <carpeta>/contenido.json`. El script rellena la plantilla sin
   alterar su formato (fuente, estilos, márgenes, estructura) y genera el .docx y el PDF.

7. **Verificar.**
   - **Distribución:** el CV tiene exactamente 2 páginas.
     - Página 1: solo perfil profesional y experiencia laboral. La experiencia no puede pasar a la
       página 2. Si no cabe, recorta en este orden: bullets del trabajo más antiguo (u omite la
       práctica), bullets menos relevantes de los demás trabajos, y acorta el perfil.
     - Página 2: educación, habilidades, cursos, actividades y referencias. Si no cabe, recorta en
       este orden: referencias → "Referencias disponibles a solicitud", cursos menos relevantes,
       y acorta la redacción de las actividades (sin eliminarlas ni quitar sus URLs).
     - `build_cv.py` imprime `paginas` y `distribucion_ok`. Si `distribucion_ok` es `false`,
       recorta según lo anterior y vuelve al paso 6 (si la página 2 no comienza con Educación, es
       la experiencia la que no cabe en la página 1).
   - **Contenido ATS:** palabras clave de la oferta escritas tal como aparecen en ella (y sigla +
     término completo una vez, ej.: "Integración y Entrega Continua (CI/CD)"), sin relleno de
     palabras clave ni texto oculto.

8. **Reportar al usuario.**
   - Rutas del .docx y del PDF generados.
   - Palabras clave de la oferta que el CV cubre y las que el maestro no cubre (no se agregan, pero
     sirven para preparar la entrevista).
   - Recordatorios: avisar a las referencias y confirmar que los cursos incluidos estén completados.
