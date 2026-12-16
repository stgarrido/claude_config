# Planning: skill `cv-generation`

Plan para desarrollar la skill que genera un CV adaptado a una oferta de trabajo a partir de su URL, siguiendo la estructura estándar de Agent Skills.

> Este archivo es para ti, no para Claude: la guía de skills recomienda no dejar documentación para humanos (README, notas de planificación) dentro del directorio de la skill. Muévelo o bórralo al terminar (fase 9).

---

## 1. Componentes

| Componente | Rol | Dónde va (sección 3) |
|---|---|---|
| `cv_master.md` | Perfil completo; fuente única de contenido | `data/` (datos del usuario, solo lectura) |
| Reglas | Cómo elegir, redactar y dar formato | `SKILL.md` (generales) + `references/` (detalladas) |
| Plantilla `.docx` ATS | Diseño del CV final | `assets/` |
| Script que extrae la oferta | URL o texto → `job.json` | `scripts/` |
| Script que genera el CV | `cv_content.json` → `.docx` | `scripts/` |

### Piezas adicionales necesarias

1. **Un contrato de datos entre Claude y los scripts.** Claude hace la parte que requiere criterio (leer la oferta, elegir y redactar bullets) y los scripts la parte determinista (generar el `.docx`, verificar). Para que se entiendan necesitan dos archivos JSON con formato fijo:
   - `job.json`: la oferta extraída y analizada.
   - `cv_content.json`: el contenido ya seleccionado y redactado, listo para renderizar.
2. **Un script verificador (`check_ats.py`).** Revisa que el `.docx` cumpla las reglas ATS (sin tablas, sin tabulaciones, 1–2 páginas, cobertura de palabras clave) y que **cada bullet venga del maestro** (trazabilidad / honestidad).
3. **Un paso de aprobación a mitad del flujo.** Antes de generar el archivo, Claude muestra qué bullets eligió y por qué; el usuario aprueba o ajusta.
4. **Un reporte final.** Palabras clave cubiertas, palabras clave que no tienes (para preparar la entrevista) y de qué ítem del maestro sale cada bullet.
5. **Casos de prueba** (opcional, carpeta `evals/`): ofertas de ejemplo y tests de los scripts.
6. **Conversión a PDF** (opcional) con LibreOffice (`soffice`). El PDF además permite **contar páginas** con `pdfinfo`, cosa que un `.docx` no sabe por sí solo.

---

## 2. Arquitectura del flujo

```
URL de la oferta
   │
   ▼
[1] scripts/extract_job.py ──(falla/login)──► pedir al usuario que pegue el texto
   │                                                  │
   ▼                                                  ▼
job.json (título, empresa, descripción, idioma)
   │
   ▼
[2] Claude analiza: requisitos excluyentes, deseables, palabras clave exactas, seniority, idioma
   │
   ▼
[3] Claude cruza job.json con cv_master.md → propone selección (IDs de bullets + motivo)
   │
   ▼
[4] ✋ Usuario aprueba o ajusta la selección
   │
   ▼
[5] Claude redacta cv_content.json (perfil adaptado, bullets con palabras clave, traducido si aplica)
   │
   ▼
[6] scripts/build_cv.py (usa assets/cv_template_ats.docx como base de diseño) → CV.docx (+ CV.pdf)
   │
   ▼
[7] scripts/check_ats.py CV.docx job.json cv_master.md → OK / errores
   │      └── si falla: Claude corrige cv_content.json y vuelve a [6] (máx. 3 veces)
   ▼
[8] Reporte final al usuario
```

Reparto de responsabilidades (regla de oro: **lo que se puede verificar con código, lo hace un script**):

| Tarea | Quién | Por qué |
|---|---|---|
| Descargar HTML y leer datos estructurados (JSON-LD) | Script | Determinista; no resume ni pierde detalle |
| Entender la oferta y elegir qué destacar | Claude | Requiere criterio |
| Redactar y traducir | Claude | Requiere lenguaje |
| Generar el `.docx` con formato exacto | Script | El formato debe ser idéntico siempre |
| Verificar reglas ATS y trazabilidad | Script | Resultado reproducible, no "opinión" |

Sin subagentes: el flujo es secuencial, el contexto es pequeño (una oferta y un maestro) y la aprobación del usuario ocurre a mitad del camino, algo que un subagente no puede pedir.

---

## 3. Estructura de directorios (estándar Agent Skills)

### 3.1 La estructura estándar

```
nombre-skill/
├── SKILL.md        ← único archivo obligatorio
├── scripts/        ← código que Claude ejecuta
├── references/     ← documentación que Claude lee cuando la necesita
└── assets/         ← archivos que se usan en el resultado (plantillas, imágenes, fuentes)
```

Las tres carpetas son opcionales; se crean solo si hacen falta. Lo que las distingue es **cómo las usa Claude** (carga progresiva):

| Elemento | ¿Entra en el contexto de Claude? | Para qué |
|---|---|---|
| Frontmatter de `SKILL.md` (`name`, `description`) | Siempre, en todas las sesiones | Decidir si activar la skill |
| Cuerpo de `SKILL.md` | Completo, cada vez que se activa | Flujo principal y reglas que aplican siempre |
| `references/` | Solo cuando `SKILL.md` indica leer un archivo | Reglas detalladas, esquemas, ejemplos |
| `scripts/` | No: se ejecutan, no se leen | Tareas que deben salir siempre igual |
| `assets/` | No: se copian o se usan para producir el resultado | Plantillas `.docx`, logos, fuentes |

Convenciones:

- El nombre de la carpeta es igual al `name` del frontmatter: minúsculas, números y guiones, máximo 64 caracteres (`cv-generation`).
- `description`: máximo 1024 caracteres; dice **cuándo** usar la skill.
- `SKILL.md` por debajo de ~500 líneas; lo que lo haga crecer pasa a `references/`.
- Las referencias se enlazan **solo desde `SKILL.md`** (un nivel), no de una referencia a otra.
- Un archivo de `references/` de más de ~100 líneas lleva un índice al inicio.
- Se permiten carpetas adicionales (por ejemplo `evals/`), pero no documentación para humanos (`README.md`, `CHANGELOG.md`, notas de planificación).
- Los resultados generados no se guardan dentro de la skill.

### 3.2 Dónde va cada tipo de archivo

| Archivo | Carpeta | Motivo |
|---|---|---|
| Flujo de trabajo y reglas generales (honestidad, idioma, aprobación) | `SKILL.md` | Aplican en todos los pasos y son cortas |
| Reglas ATS | `references/reglas-ats.md` | Largas; solo se necesitan al redactar y verificar |
| Criterios de selección y redacción de bullets | `references/seleccion.md` | Solo se necesitan en los pasos 3 y 5 |
| Formato de `cv_master.md` | `references/esquema-master.md` | Solo se necesita para leer o validar el maestro |
| Formato de `job.json` y `cv_content.json` | `references/esquema-json.md` | Solo se necesita al escribir los JSON |
| Plantilla `.docx` | `assets/cv_template_ats.docx` | Es parte del resultado; Claude no la lee |
| Scripts de Python | `scripts/` | Se ejecutan |
| Ofertas de ejemplo y tests | `evals/` (opcional) | Casos de prueba; no forman parte del uso normal |
| `cv_master.md` | `data/` (sección 3.4, en `.gitignore`) | Son datos del usuario, no parte del procedimiento |
| CVs generados | `output/<postulación>/` (sección 3.4, en `.gitignore`) | Son resultados |

**¿Reglas en `SKILL.md` o en `references/`?** Criterio:

- Va en `SKILL.md` si aplica en todo el flujo y cabe en una o dos líneas ("no inventes nada que no esté en el maestro", "el CV va en el idioma de la oferta").
- Va en `references/` si es larga, tiene ejemplos o solo sirve en un paso. `SKILL.md` indica **cuándo** leerla: "Antes de redactar, lee `references/reglas-ats.md`".
- Cada regla vive en un solo lugar; no se duplica.

### 3.3 Estructura de `cv-generation`

```
~/.claude/skills/cv-generation/
├── SKILL.md                      ← flujo en 8 pasos + reglas generales (~100-150 líneas)
├── references/
│   ├── esquema-master.md         ← formato de cv_master.md (secciones, campos, IDs, etiquetas)
│   ├── esquema-json.md           ← contrato de job.json y cv_content.json
│   ├── seleccion.md              ← criterios para elegir y redactar bullets
│   └── reglas-ats.md             ← reglas de formato y palabras clave
├── scripts/
│   ├── extract_job.py            ← URL o texto → job.json
│   ├── build_cv.py               ← cv_content.json → .docx (+ PDF)
│   ├── check_ats.py              ← .docx + job.json + master → reporte JSON
│   └── docx_lib.py               ← (opcional) funciones XML compartidas por build y check
├── assets/
│   └── cv_template_ats.docx      ← diseño base del CV
├── data/                         ← datos personales (en .gitignore; ver 3.4)
├── output/                       ← CVs generados (en .gitignore; ver 3.4)
└── evals/                        ← opcional
    ├── casos/
    │   ├── oferta_backend_es.txt
    │   ├── oferta_backend_en.txt
    │   ├── oferta_ae_eda.txt     ← oferta de hardware (prueba el filtrado inverso)
    │   └── jobposting_jsonld.html
    ├── fixtures/
    │   ├── cv_master_ejemplo.md  ← maestro FICTICIO
    │   └── cv_content_ejemplo.json
    └── tests/
        ├── test_extract_job.py
        ├── test_build_cv.py
        └── test_check_ats.py
```

### 3.4 Datos del usuario y resultados (`data/` y `output/`)

El estándar no define carpetas para datos personales ni resultados; se usan dos carpetas propias dentro de la skill, ambas excluidas en `.gitignore`:

```
cv-generation/
├── data/                             ← SOLO LECTURA para la skill
│   ├── cv_master.md
│   ├── CV 2026.docx
│   └── certificates/
└── output/                           ← única carpeta donde la skill escribe
    └── AAAA-MM-DD_empresa_cargo/     ← una carpeta por postulación
        ├── oferta.html / oferta.txt  ← copia de la oferta (las publicaciones se borran)
        ├── job.json
        ├── cv_content.json
        ├── CV_<Nombre>_<Empresa>.docx
        ├── CV_<Nombre>_<Empresa>.pdf
        └── reporte.md                ← cobertura, brechas, temas para la entrevista
```

- **`data/` y `output/` no se unifican:** `data/` es la fuente (la escribe la persona y perderla es perder trabajo) y `output/` es regenerable (la escriben los scripts). Separarlas permite la regla "la skill nunca escribe en `data/`".
- `SKILL.md` declara la ruta por defecto (`data/cv_master.md`); si no existe, Claude pregunta dónde está.
- No se usa `assets/` para los datos (es para plantillas que no se leen) ni `references/` (es documentación de la skill).
- Al compartir la skill, `data/` y `output/` no viajan (están en `.gitignore`); cada persona crea su propio `data/cv_master.md`.

---

## 4. Contrato de datos (`references/esquema-json.md`)

Este documento es el que permite que Claude y los scripts trabajen juntos. Debe incluir un ejemplo completo de cada archivo y la descripción de cada campo.

### 4.1 `job.json` (lo escribe `extract_job.py`; Claude completa `analisis`)

```json
{
  "fuente": {
    "url": "https://www.getonbrd.com/jobs/...",
    "metodo": "json-ld",
    "fecha_extraccion": "2026-12-10"
  },
  "titulo": "Backend Developer Python",
  "empresa": "Empresa X",
  "ubicacion": "Remoto, Chile",
  "idioma": "es",
  "descripcion": "Texto completo de la oferta...",
  "analisis": {
    "seniority": "semi-senior",
    "excluyentes": ["Python", "Django", "PostgreSQL", "3+ años"],
    "deseables": ["Celery", "AWS", "CI/CD"],
    "palabras_clave": ["Python", "Django", "Django REST Framework", "PostgreSQL", "CI/CD", "pasarelas de pago"],
    "enfasis": "seguridad y pagos"
  }
}
```

- `metodo`: `json-ld` | `html` | `texto-pegado`. Sirve para saber qué tan confiable es la extracción.
- `palabras_clave`: **tal como aparecen en la oferta** (si dice "CI/CD", no "integración continua"). `check_ats.py` las busca literalmente.

### 4.2 `cv_content.json` (lo escribe Claude; lo lee `build_cv.py`)

```json
{
  "idioma": "es",
  "contacto": {
    "nombre": "Nombre Apellido",
    "titulo": "Ingeniero Civil Electrónico | Desarrollador Backend",
    "correo": "...", "telefono": "...", "ubicacion": "Ciudad, Región",
    "linkedin": null, "github": null
  },
  "perfil": "Ingeniero ... con N años de experiencia...",
  "orden_secciones": ["experiencia", "educacion", "habilidades", "cursos", "actividades", "referencias"],
  "experiencia": [
    {
      "empresa": "Empresa A",
      "ubicacion": "Remoto, Chile",
      "cargo": "Desarrollador Backend",
      "inicio": "2024-12",
      "fin": null,
      "bullets": [
        { "texto": "Desarrollé de principio a fin integraciones de pago...", "origen": "EMPA-01" }
      ]
    }
  ],
  "educacion": [ { "institucion": "...", "titulo": "...", "inicio": "2014", "fin": "2021",
                   "tesis": "...", "cursos": ["..."] } ],
  "habilidades": [ { "categoria": "Lenguajes", "items": ["Python", "SQL"] } ],
  "cursos": [ { "texto": "...", "origen": "CUR-01" } ],
  "actividades": [ { "texto": "...", "origen": "ACT-02" } ],
  "referencias": "disponibles_a_solicitud"
}
```

Decisiones clave del contrato:

- **Fechas en formato máquina (`AAAA-MM`)**; `build_cv.py` las convierte a "Dic 2024" o "Dec 2024" según `idioma`, y `null` a "Presente" / "Present". Así el formato de fechas es siempre uniforme.
- **Los títulos de sección no van en el JSON**: `build_cv.py` tiene un diccionario `{es: "Experiencia Laboral", en: "Work Experience"}`. Garantiza títulos estándar.
- **`origen` obligatorio en cada bullet**: es el ID del ítem del maestro. `check_ats.py` verifica que exista. Si Claude inventa algo, no tiene de dónde sacar un ID.
- **Campos `null` o vacíos no se imprimen.**
- `referencias`: lista de referencias o el texto `"disponibles_a_solicitud"`.

---

## 5. Formato de `cv_master.md` (`references/esquema-master.md`)

### 5.1 Esquema fijo

`esquema-master.md` documenta:

- Las secciones obligatorias: `PERSONAL INFORMATION`, `PROFESSIONAL PROFILE`, `EDUCATION`, `WORK EXPERIENCE`, `Skills & Activities`, `Professional References`.
- Los nombres exactos de cada campo (ej.: `Job Title` igual en todas las experiencias).
- Fechas en `AAAA-MM` (el script se encarga del formato final).
- El formato de ID y etiquetas (5.2).

### 5.2 ID y etiquetas por bullet

```markdown
## Work 4
- ID: EMPA
- Company: Empresa A
- Job Title: Desarrollador Backend
- Start Date: 2024-12
- End Date: 2026-11
- Location: Remoto, Chile
- Responsibilities:
    - [EMPA-01] {clave, pagos, python} Desarrollé de principio a fin integraciones de pago...
    - [EMPA-02] {ia} Contribuí a incorporar Claude Code...
    - [EMPA-03] {pagos, php, seguridad} Integré un nuevo canal de recaudación...
```

- `[EMPA-01]`: ID estable. **Nunca se renumera**; si se borra un bullet, su ID no se reutiliza.
- `{...}`: etiquetas. Así las preferencias personales quedan en los datos y no escritas en la skill:
  - `clave`: siempre se incluye si el trabajo aparece.
  - Dominio: `pagos`, `fintech`, `seguridad`, `ia`, `hardware`, `datos`...
  - Tecnología principal cuando no es obvia: `php`, `node`, `python`.
  - `pendiente`: algo aún no realizado (ej.: un curso); la skill no lo incluye o lo recuerda.
- La cantidad de bullets por trabajo es una **regla general** en `seleccion.md` (por antigüedad), no por nombre de empresa.

Lo mismo para cursos (`[CUR-01]`), actividades (`[ACT-01]`) y habilidades por categoría, para poder filtrarlas según el cargo:

```markdown
- Hardware digital {hardware}: SystemVerilog (HDL), Arduino, I2C
```

`check_ats.py` lee los IDs válidos con una expresión regular sencilla (`^\s*- \[([A-Z]+-\d+)\]`).

---

## 6. Cómo redactar cada componente

### 6.1 `SKILL.md`

**Principios:**

- **Corto.** Se carga completo cada vez que se activa la skill. Solo el flujo y las reglas que aplican en todos los pasos; lo detallado va a `references/` con una instrucción explícita de cuándo leerlo.
- **Imperativo y en pasos numerados.** "Ejecuta", "Pregunta", "No incluyas". Claude sigue mejor una lista ordenada que prosa.
- **Explica el porqué de las reglas no obvias.** "No agregues habilidades que no estén en el maestro: el usuario debe poder defender cada línea en una entrevista." Con el motivo, Claude generaliza bien a casos no previstos.
- **Rutas relativas al directorio de la skill** (`scripts/build_cv.py`, `assets/cv_template_ats.docx`). Al cargar la skill, Claude Code indica su directorio base.
- **No dupliques** reglas entre `SKILL.md` y `references/`.

**Frontmatter:** `description` es lo único que Claude ve antes de activar la skill, así que debe decir **cuándo** usarla (disparadores), no cómo funciona:

```yaml
---
name: cv-generation
description: Creates a CV tailored to a specific job posting, using the job URL passed as an argument. Use when the user runs /cv-generation <url>, shares a job posting link (LinkedIn, Indeed, Chiletrabajos, Get on Board, etc.) or pasted job description, and asks for a CV, resume or "currículum" adapted to it.
argument-hint: "[job-posting-url]"
---
```

**Borrador del cuerpo:**

```markdown
# Generación de CV por oferta

Genera un CV en .docx (y PDF) adaptado a una oferta, usando solo contenido de cv_master.md.

## Entradas
- URL de la oferta: $ARGUMENTS (si no hay, pide la URL o el texto de la oferta).
- CV maestro: data/cv_master.md (si no existe, pregunta la ruta). data/ es solo lectura.
- Carpeta de salida: output/<AAAA-MM-DD>_<empresa>_<cargo>/

## Reglas que aplican siempre
1. Fuerte pero honesto: cada bullet debe salir de un ítem del maestro (campo "origen").
   Puedes reformular y usar las palabras de la oferta, nunca agregar hechos, cifras o tecnologías.
2. Idioma del CV = idioma de la oferta.
3. No modifiques cv_master.md. Si detectas un error en él, avísale al usuario.

## Flujo
1. **Obtener la oferta.** Ejecuta `python3 scripts/extract_job.py "<url>" -o <salida>/job.json`.
   Si termina con código 2 (bloqueo o login), pide al usuario que pegue el texto, guárdalo en
   <salida>/oferta.txt y ejecuta `python3 scripts/extract_job.py --text <salida>/oferta.txt -o <salida>/job.json`.
2. **Analizar la oferta.** Completa `analisis` en job.json (formato en references/esquema-json.md).
3. **Seleccionar.** Lee references/seleccion.md y cv_master.md. Muestra al usuario una tabla:
   trabajo | IDs elegidos | motivo, más las palabras clave sin respaldo en el maestro.
4. **Esperar aprobación.** No generes nada hasta que el usuario apruebe o ajuste la selección.
5. **Redactar.** Escribe <salida>/cv_content.json según references/esquema-json.md y references/reglas-ats.md.
6. **Generar.** `python3 scripts/build_cv.py <salida>/cv_content.json -o <salida>/CV_<Nombre>_<Empresa>.docx --pdf`
7. **Verificar.** `python3 scripts/check_ats.py <docx> --job <salida>/job.json --master <ruta_master>`.
   Si hay errores, corrige cv_content.json y repite 6–7 (máximo 3 intentos; luego informa al usuario).
8. **Reportar.** Escribe <salida>/reporte.md y resume al usuario: rutas de los archivos, cobertura
   de palabras clave, palabras clave faltantes (temas para preparar la entrevista) y recordatorios
   (ítems con etiqueta {pendiente}, avisar a las referencias).
```

### 6.2 `scripts/build_cv.py` y `assets/cv_template_ats.docx`

Hay dos formas de usar la plantilla de `assets/`:

| Opción | Pros | Contras |
|---|---|---|
| **A. Generar el `.docx` por código, tomando de la plantilla solo los estilos (recomendada)** | Solo biblioteca estándar; control total del XML; repetir N bullets es trivial; el diseño (fuente, márgenes, estilos) se edita en Word dentro de la plantilla | Requiere armar el `document.xml` en código |
| B. Rellenar la plantilla con marcadores (`{{empresa}}`) | Todo el diseño se hace en Word | Word parte el texto en varios `<w:r>` y rompe los marcadores; repetir bloques es difícil; la solución cómoda (`docxtpl`/`python-docx`) requiere instalar paquetes |

Con A, `build_cv.py` abre `assets/cv_template_ats.docx` con `zipfile`, conserva `styles.xml`, `numbering.xml` y `settings.xml`, y reemplaza solo `word/document.xml` con el contenido generado. Así la plantilla sigue siendo la fuente del diseño.

**Pasos de implementación:**

1. Funciones `render(content: dict) -> str` (genera `document.xml`) y `write_docx(template, path, document_xml)`.
2. Diccionario de traducción para títulos de sección y meses (`es`/`en`), y `w:lang` (`es-CL` / `en-US`) según el idioma.
3. `fecha("2024-12", "es") -> "Dic 2024"`; `null` → "Presente" / "Present".
4. Omitir cualquier campo vacío o `null`.
5. Respetar `orden_secciones`.
6. `--pdf`: ejecutar `soffice --headless --convert-to pdf --outdir <dir> <docx>` con `subprocess` (sin `shell=True`).
7. `argparse` con `--help`, mensajes en español; código de salida 0 = OK, 1 = error de entrada (JSON inválido o campo obligatorio faltante, indicando cuál).
8. Validar el JSON al inicio (campos obligatorios y `origen` en cada bullet) antes de escribir nada.

### 6.3 `scripts/check_ats.py`

Recibe el `.docx` (y el `.pdf` si existe), `job.json` y el maestro. Imprime un **JSON en stdout** (para que Claude lo lea) y termina con código 0 si todo pasa o 1 si hay errores.

| Verificación | Cómo | Nivel |
|---|---|---|
| Sin tablas | No hay `<w:tbl>` en `document.xml` | error |
| Sin tabulaciones | No hay `<w:tab/>` | error |
| Sin imágenes ni cuadros de texto | No hay `<w:drawing>`, `<w:pict>`, `<w:txbxContent>` | error |
| Sin encabezado/pie con datos | No existen `word/header*.xml` / `footer*.xml` con texto | error |
| Sin texto oculto | No hay `<w:vanish/>`, color blanco (`FFFFFF`) ni tamaño < 16 (8 pt) | error |
| Fuente | Solo Cambria (en estilos y en cualquier `w:rFonts` del documento). Al convertir a PDF, LibreOffice la reemplaza por Caladea (mismas medidas), así que el conteo de páginas es válido | error |
| Páginas | `pdfinfo` sobre el PDF: 1 = OK, 2 = aviso, > 2 = error | error/aviso |
| Trazabilidad | Cada `origen` de `cv_content.json` existe en el maestro | error |
| Cobertura de palabras clave | % de `analisis.palabras_clave` presentes literalmente (sin distinguir mayúsculas); lista de faltantes | informativo |
| Palabras clave sin respaldo | Palabras clave que están en el CV pero **no** en el maestro (posible invención) | error |

```json
{
  "ok": false,
  "errores": ["3 páginas (máximo 2)"],
  "avisos": [],
  "paginas": 3,
  "cobertura": { "porcentaje": 83, "faltantes": ["Kubernetes"] },
  "origenes_invalidos": []
}
```

### 6.4 `scripts/extract_job.py`

**Alcance realista:** LinkedIn e Indeed suelen exigir sesión o detectar bots. El script **no** intenta saltarse esas protecciones (navegadores automatizados, captchas, etc.): si no puede leer la página, lo dice y el flujo pasa al texto pegado. Get on Board, Chiletrabajos y muchas páginas públicas de LinkedIn sí suelen funcionar.

1. Descargar el HTML con `urllib.request`, timeout de 15 s, y guardar una copia en `oferta.html` (las ofertas se despublican).
2. **Primero JSON-LD:** buscar `<script type="application/ld+json">` con `"@type": "JobPosting"` (estándar schema.org que muchos portales incluyen para Google). Trae título, empresa, ubicación, fecha y descripción ya estructurados.
3. Si no hay JSON-LD: extraer el texto visible con `html.parser` (ignorando `script`, `style`, `nav`, `footer`) y el `<title>`.
4. Detectar bloqueo: código 401/403/429/999 (LinkedIn usa 999), redirección a login o texto muy corto (< 300 caracteres) → **código de salida 2**.
5. Modo `--text archivo.txt`: arma `job.json` con `metodo: "texto-pegado"` y deja título/empresa vacíos para que Claude los complete.
6. Detección de idioma simple: contar palabras frecuentes en español vs. inglés.
7. Convertir la descripción de HTML a texto plano.

Códigos de salida: 0 = OK, 1 = error de uso, 2 = bloqueado / no se pudo leer.

> El análisis de la oferta (excluyentes, deseables, palabras clave) **no** lo hace el script: lo hace Claude en el paso 2.

### 6.5 `references/seleccion.md`

1. **Prioridad de un bullet** = etiqueta `clave` > coincide con excluyentes > coincide con deseables > coincide con `enfasis` > resto.
2. **Cantidad por trabajo** según antigüedad: los 2 más recientes 4–5 bullets; el anterior 3–4; prácticas 0–2.
3. **Filtrado de educación y habilidades** por etiquetas de dominio (ej.: `{hardware}` fuera en backend, primero en AE/EDA).
4. **Perfil profesional:** 3–4 líneas reescritas para cada oferta: cargo de la oferta + años + 2–3 tecnologías excluyentes que sí tienes + diferenciador relacionado con el `enfasis`. Quitar tecnologías que la oferta no pide si quitan foco.
5. **Reescritura permitida:** reordenar ideas, acortar, usar el término exacto de la oferta cuando es sinónimo de algo del maestro (ej.: "pipeline de GitLab CI" + oferta dice "CI/CD" → "pipeline CI/CD (GitLab CI)").
6. **Reescritura prohibida:** cambiar el verbo de rol ("Contribuí" → "Lideré"), agregar cifras, tecnologías o resultados que no estén en el maestro.
7. **Orden de secciones:** experiencia antes que educación si hay más de 2 años de experiencia; si no, al revés.
8. **Extensión:** si `check_ats.py` reporta demasiadas páginas, recortar en este orden: referencias → "disponibles a solicitud"; actividades; bullets de menor prioridad del trabajo más antiguo; cursos.
9. **Ejemplos:** 2–3 pares "bullet del maestro → bullet adaptado" (uno en inglés). Los ejemplos enseñan más que las reglas.

### 6.6 `references/reglas-ats.md`

Las reglas ATS (una columna; sin tablas, cuadros de texto, imágenes ni íconos; contacto en el cuerpo; títulos estándar; fechas uniformes; fuente estándar; texto seleccionable; separador `|` en vez de tabulaciones; nunca texto oculto; palabras clave exactas), indicando junto a cada una **quién la garantiza**:

- `build_cv.py` + `assets/cv_template_ats.docx`: una columna, sin tablas, fuente, fechas, títulos, contacto en el cuerpo, separador `|`.
- Claude al redactar: palabras clave exactas, sigla + término completo una vez ("Integración y Entrega Continua (CI/CD)"), sin relleno de palabras clave.
- `check_ats.py`: todas las que se puedan medir.

Así Claude sabe en qué enfocar su atención.

### 6.7 Estilo común de los scripts

- **Solo biblioteca estándar de Python** (`zipfile`, `xml`, `json`, `urllib`, `html.parser`, `argparse`, `subprocess`): no hay que instalar nada. Herramientas externas solo opcionales (`soffice`, `pdfinfo`); si faltan, el script avisa y sigue.
- `argparse` con `--help` y ejemplos de uso en el docstring.
- Entradas y salidas por **rutas de archivo**, nunca rutas fijas en el código. La plantilla se ubica relativa al script (`Path(__file__).parent.parent / "assets" / "cv_template_ats.docx"`).
- Resultado para Claude en **JSON por stdout**; errores en stderr, en español.
- Códigos de salida documentados en `SKILL.md`.

---

## 7. Fases de desarrollo

Cada fase deja algo que funciona y se puede probar por separado.

### Fase 0 — Estructura (≈30 min)
- [ ] Crear `references/`, `scripts/`, `assets/` y (opcional) `evals/` dentro de `~/.claude/skills/cv-generation/`.
- [x] `data/` y `output/` dentro de la skill, excluidas en `.gitignore` (`/skills/cv-generation/data/` y `/skills/cv-generation/output/`).
- [ ] Confirmar con `git status` que nada de `data/` ni `output/` aparece como versionable.
- **Criterio:** el árbol coincide con la sección 3.3 y `data/` / `output/` con la 3.4.

### Fase 1 — Esquema del maestro (≈1 h)
- [ ] Escribir `references/esquema-master.md`.
- [ ] Crear `evals/fixtures/cv_master_ejemplo.md` con una persona ficticia que siga el esquema.
- **Criterio:** todos los bullets del maestro ficticio tienen un ID único (`grep -oE '\[[A-Z]+-[0-9]+\]' evals/fixtures/cv_master_ejemplo.md | sort | uniq -d` → sin resultados).
- Fuera de alcance: llenar o adaptar `data/cv_master.md` real; lo hace la persona (o la futura skill `cv-master`).

### Fase 2 — Contrato JSON (≈1 h)
- [ ] Escribir `references/esquema-json.md` con ejemplos completos y descripción de campos.
- [ ] Crear `evals/fixtures/cv_content_ejemplo.json`.
- **Criterio:** el ejemplo cubre todos los campos, incluidos `null` y `"disponibles_a_solicitud"`.

### Fase 3 — Plantilla y `build_cv.py` (≈2–3 h)
- [ ] Dejar `assets/cv_template_ats.docx` con los estilos definitivos (fuente, márgenes, `Heading1`, `ListBullet`).
- [ ] Implementar `build_cv.py` según la sección 6.2.
- [ ] Tests: genera un `.docx` válido (abre con `zipfile`, el XML parsea), fechas en ambos idiomas, campos vacíos omitidos, falla con mensaje claro si falta `origen`.
- **Criterio:** `python3 scripts/build_cv.py evals/fixtures/cv_content_ejemplo.json -o /tmp/x.docx --pdf` produce DOCX y PDF de 1 página con el diseño de la plantilla.

### Fase 4 — `check_ats.py` (≈2 h)
- [ ] Implementar las verificaciones de la sección 6.3.
- [ ] Tests: pasa con el `.docx` de la fase 3; falla con un `.docx` con tabla, con `<w:tab/>` y con un `origen` inventado.
- **Criterio:** detecta cada caso de error con su mensaje.

### Fase 5 — `extract_job.py` (≈2 h)
- [ ] Implementar según la sección 6.4.
- [ ] Guardar 2–3 HTML reales en `evals/casos/` (uno con JSON-LD, uno sin) y testear contra ellos **sin red**.
- [ ] Probar a mano con URLs reales de Get on Board, Chiletrabajos, LinkedIn e Indeed; anotar en `SKILL.md` cuáles funcionan.
- **Criterio:** JSON-LD → `metodo: json-ld`; portal bloqueado → código 2; `--text` → `job.json` válido.

### Fase 6 — Referencias (≈1–2 h)
- [ ] `references/seleccion.md` y `references/reglas-ats.md` (secciones 6.5 y 6.6), con ejemplos.
- **Criterio:** cada regla está en un solo archivo y `SKILL.md` indica en qué paso leer cada referencia.

### Fase 7 — `SKILL.md` (≈1 h)
- [ ] Escribir el cuerpo a partir del borrador de la sección 6.1, con rutas y comandos reales.
- **Criterio:** se puede seguir de principio a fin sin abrir `planning.md`; menos de 500 líneas.

### Fase 8 — Pruebas de punta a punta e iteración (≈2 h + uso real)
- [ ] Correr `/cv-generation <url>` con 3 ofertas: backend en español, backend en inglés, AE/EDA (hardware).
- [ ] Revisar en cada una: ¿pidió aprobación antes de generar?, ¿idioma correcto?, ¿filtró habilidades según el cargo?, ¿algún bullet sin respaldo?, ¿1 página?
- [ ] Cada error de Claude → ajustar la regla correspondiente en `SKILL.md` o `references/` (no parchear el CV a mano).
- [ ] Comparar con un intento **sin** la skill: lo que la skill hace mejor confirma que las reglas sirven; lo que hace igual quizá sobra.
- **Criterio:** 3 CVs que enviarías sin editar a mano.

### Fase 9 — Limpieza
- [ ] Sacar de la skill todo lo que no sea `SKILL.md`, `references/`, `scripts/`, `assets/` y `evals/` (incluido este `planning.md`).
- [ ] Commit.

### Después (opcional)
- Skill `cv-master` (entrevista guiada para crear/refinar el maestro), en su propia carpeta `~/.claude/skills/cv-master/`.
- Carta de presentación generada con el mismo `job.json` y la misma selección.
- Respuestas sugeridas a las preguntas excluyentes del formulario de postulación (donde suele estar el descarte automático real).
- Registro de postulaciones (`postulaciones/registro.md`: fecha, empresa, cargo, estado).

---

## 8. Riesgos y cómo se mitigan

| Riesgo | Mitigación |
|---|---|
| Claude "mejora" un bullet inventando algo | `origen` obligatorio + `check_ats.py` revisa IDs y palabras clave sin respaldo + regla con motivo en `SKILL.md` |
| El portal bloquea la lectura | Código 2 → texto pegado; nunca intentar saltarse el bloqueo |
| El CV pasa de 2 páginas | `pdfinfo` en `check_ats.py` + orden de recorte en `seleccion.md` |
| Cambiar la plantilla rompe el formato ATS | `check_ats.py` corre siempre después de `build_cv.py`; tests en `evals/tests/` |
| Datos personales versionados | `data/` y `output/` en `.gitignore` (sección 3.4) |
| El maestro cambia y los IDs se desordenan | Regla "los IDs nunca se renumeran" en `esquema-master.md` |
| Incluir algo no realizado | Etiqueta `{pendiente}` + recordatorio en el reporte |
