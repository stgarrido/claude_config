# Requisitos para el skill cv-generation

Recopilados el 2026-12-10 durante la revisión del CV maestro. Pendiente de implementar en `SKILL.md`.

## Archivos

- `data/cv_master.md`: CV maestro. Fuente única de toda la información del CV (contenido revisado y verificado).
- `data/CV 2026.docx`: versión final con formato, usada como referencia visual.
- `assets/cv_template.docx`: plantilla original del usuario (referencia de estilo).
- `assets/cv_template_ats.docx`: plantilla compatible con ATS generada el 2026-12-10 (1 página, sin tablas ni tabulaciones, solo marcadores). Corregida el 2026-12-14: Cambria definida en los estilos (no como formato directo), texto alineado a la izquierda, título del documento vacío y estilos sin uso eliminados.
- `scripts/build_template.py`: script en Python estándar (sin dependencias) que genera `cv_template_ats.docx`. Uso: `python3 scripts/build_template.py <salida.docx>`. Base para el futuro `build_cv.py`, que debe recibir el contenido seleccionado de `cv_master.md`.
- `data/certificates/`: PDFs de los 5 certificados de Udemy (incluye Cybersecurity Awareness, que no está en `cv_master.md` por baja relevancia).
- `SKILL.md`: solo tiene el encabezado (frontmatter), sin instrucciones.

### Pendiente en `cv_master.md`

- Agregar los datos de contacto (nombre, título, correo, teléfono, ubicación), que hoy solo están en `CV 2026.docx`, y LinkedIn/GitHub si existen.

## Arquitectura (acordada el 2026-12-10)

Dos skills separados, sin subagentes:

- **`cv-master`**: crea o refina `cv_master.md` mediante una entrevista guiada. Requisitos en `requisitos-skill-master.md`.
- **`cv-generation`** (este): oferta → palabras clave → match con `cv_master.md` → selección aprobada por el usuario → `.docx` → verificación ATS → reporte.

Motivos: los pasos son secuenciales y dependientes, el contexto es pequeño (una oferta y un maestro) y la selección requiere la aprobación del usuario a mitad del flujo, algo que un subagente no puede pedir. Un subagente revisor de honestidad es opcional, solo si en la práctica aparecen errores.

Estructura propuesta:

```
cv-generation/
├── SKILL.md              ← corto: el flujo en 6-8 pasos
├── references/
│   ├── reglas-ats.md     ← se lee al generar y verificar
│   └── seleccion.md      ← criterios para elegir bullets
└── scripts/
    ├── build_cv.py       ← genera el .docx (evolución de build_template.py)
    └── check_ats.py      ← verifica estructura, páginas y cobertura de palabras clave
```

Consideraciones:

1. **Lectura de la oferta:** LinkedIn e Indeed suelen bloquear la lectura automática (piden iniciar sesión o detectan bots); Get on Board y Chiletrabajos suelen ser accesibles. Intentar leer la URL y, si falla, pedir al usuario que pegue el texto de la oferta.
2. **Reglas genéricas para compartir el skill:** las reglas de esta lista que son personales (por ejemplo, el requisito 2) deben pasar a etiquetas de prioridad dentro de `cv_master.md`; el skill solo aplica reglas generales (los trabajos recientes llevan más bullets, etc.).
3. **Trazabilidad:** cada bullet del CV final debe poder rastrearse a un ítem de `cv_master.md`. El reporte final muestra esa relación y las palabras clave de la oferta que la persona no tiene (no se agregan, pero sirven para preparar la entrevista).
4. **Verificación ATS por script** (resultado determinista): tablas, tabulaciones, imágenes, número de páginas y porcentaje de cobertura de palabras clave.

## Requisitos

1. **`cv_master.md` es el CV maestro.** Nunca se envía tal cual; cada CV final es una selección de su contenido según la oferta.
2. **Selección de bullets por relevancia** (preferencias del usuario actual; ver consideración 2 de "Arquitectura"):
   - ALPS y Cuadra: 4 o 5 bullets.
   - Kimun: 3 o 4 bullets.
   - Sicom (práctica): 1 o 2 líneas, o se omite.
   - Siempre incluir los más diferenciadores, por ejemplo en Cuadra la conciliación consolidada por cliente y la responsabilidad completa del backend.
3. **Filtrar cursos de educación y habilidades según el cargo.** Ejemplo: quitar "Hardware digital" en ofertas backend y destacarlo en ofertas de AE/EDA.
4. **Idioma:** si la oferta está en inglés, el CV se genera en inglés; si está en español, en español.
5. **Perfil profesional ajustado a cada oferta.** Ejemplo: quitar PHP si la oferta pide solo Python, o poner primero la seguridad si la oferta la destaca.
6. **No mostrar campos vacíos** (por ejemplo, el correo de Rudighert Schalchi).
7. **Criterio "fuerte pero honesto":** redactar con fuerza, pero no agregar nada que no esté respaldado en `cv_master.md`.
8. **Extensión:** apuntar a 1 página, 2 como máximo. Si falta espacio, reemplazar las referencias por "Referencias disponibles a solicitud".
9. **Orden de secciones:** con casi 4 años de experiencia, la experiencia laboral va antes que la educación.
10. **Sección de habilidades adaptable a cada oferta.** Las categorías de `cv_master.md` y de la plantilla son un punto de partida, no una lista fija. En cada CV, Claude puede:
    - **Crear** una categoría cuando la oferta agrupa habilidades de una forma que el maestro no tiene (ej.: "Herramientas EDA", "Scripting", "Seguridad").
    - **Renombrar** una categoría usando los términos de la oferta (ej.: "DevOps e infraestructura" → "CI/CD y Cloud") para mejorar la coincidencia de palabras clave.
    - **Fusionar** categorías pequeñas o poco relevantes en una sola línea (ej.: "Bases de datos" + "Frameworks" → "Backend").
    - **Separar** una categoría cuando una parte es clave para la oferta (ej.: sacar Tcl, Python y Bash de "Lenguajes" a "Scripting" en una oferta de AE/EDA).
    - **Omitir** las categorías que no aportan al cargo (complementa el requisito 3).

    Reglas:
    - Solo habilidades respaldadas en `cv_master.md`: las categorías son solo una forma de agrupar y nunca justifican agregar habilidades nuevas. Conservar el nivel cuando el maestro lo indica (ej.: "AWS (nivel básico)").
    - Ordenar las categorías por relevancia para la oferta y, dentro de cada una, poner primero las habilidades que la oferta menciona, escritas tal como aparecen en ella.
    - Máximo unas 6 líneas, y cada línea debe caber en una sola línea del documento.
    - "Idiomas" siempre se incluye y va al final.
    - No usar etiquetas genéricas como "Otros" o "Varios".
    - Formato: `Categoría: habilidad 1, habilidad 2`, con la etiqueta en negrita. `build_cv.py` lo genera a partir de `"habilidades": [{"categoria": ..., "items": [...]}]` en `cv_content.json`.
11. **Completar `SKILL.md`.**

## Reglas ATS

Los riesgos reales con los ATS son la lectura incorrecta del CV y la falta de palabras clave; el descarte automático suele venir de las preguntas excluyentes del formulario, no del formato.

1. **Palabras clave exactas de la oferta:** usar los términos tal como aparecen en la publicación (si dice "CI/CD", escribir "CI/CD"), incluyendo sigla y término completo cuando aplique. Solo con contenido respaldado en `cv_master.md`.
2. **Una sola columna.**
3. **Sin tablas, cuadros de texto, imágenes, íconos ni barras de nivel.**
4. **Datos de contacto en el cuerpo**, nunca en el encabezado o pie de página.
5. **Títulos de sección estándar:** "Perfil Profesional", "Experiencia Laboral", "Educación", "Habilidades" (o sus equivalentes en inglés).
6. **Fechas en formato uniforme**, sin comas: "Dic 2024 – Nov 2026" o "12/2024 – 11/2026".
7. **Fuente:** solo Cambria, definida en los estilos de `cv_template_ats.docx` (no como formato directo). Se usa en todo el desarrollo: plantilla, `build_cv.py` y `check_ats.py`.
8. **Salida en .docx o PDF con texto seleccionable**, nunca escaneado ni como imagen.
9. **Separador visible entre institución/empresa y ubicación** (por ejemplo "Universidad de Concepción | Concepción, Chile") en lugar de alinear con tabulaciones.
10. **Nunca texto oculto** (palabras en blanco o de tamaño mínimo).

### Estado de `CV 2026.docx` (revisado 2026-12-10)

- Cumple: 0 tablas, 0 cuadros de texto, 0 imágenes, una columna, sin encabezado ni pie de página, Times New Roman, títulos estándar.
- Por mejorar: fechas con coma ("Diciembre, 2024"), "EDUCACION" sin tilde, ciudad y fechas alineadas con tabulaciones.
- En `cv_master.md` el formato de fechas es inconsistente: Sicom va sin coma y el resto con coma.
- Faltan LinkedIn y GitHub en los datos de contacto (pendiente que el usuario confirme si los tiene).

## Notas

- Los cursos de Udemy están en `cv_master.md`, pero el usuario aún no los ha realizado. Conviene incluirlos en un CV final solo si ya los hizo, o recordárselo antes de la entrevista.
