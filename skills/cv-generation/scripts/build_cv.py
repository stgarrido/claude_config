"""Genera el CV rellenando assets/cv_template_ats.docx con el contenido de un JSON.

El formato (fuente, estilos, márgenes, viñetas, salto de página antes de Educación) sale
completo de la plantilla: cada párrafo del CV es una copia de un párrafo de la plantilla
en la que solo se reemplaza el texto. El script no define formato propio.

Uso:
    python3 scripts/build_cv.py <carpeta>/contenido.json [-o salida.docx] [--sin-pdf]

Formato de contenido.json (los campos marcados "opcional" pueden omitirse o ir vacíos;
los campos vacíos no se imprimen):

{
  "idioma": "es",                         // "es" o "en": títulos de sección, meses y etiquetas
  "empresa": "Empresa X",                 // empresa de la oferta (nombre del archivo)
  "contacto": {
    "nombre": "Nombre Apellido",
    "titulo": "Ingeniero ... | Desarrollador Backend",   // opcional
    "correo": "...", "telefono": "...", "ubicacion": "Ciudad, Región"  // opcionales
  },
  "perfil": "Texto de 3 a 4 líneas.",
  "experiencia": [                        // del más reciente al más antiguo
    {"empresa": "Empresa A", "ubicacion": "Remoto, Chile", "cargo": "Desarrollador Backend",
     "inicio": "2024-12", "fin": null,    // "AAAA-MM"; null = Presente / Present
     "bullets": ["Diseñé ...", "Desarrollé ..."]}
  ],
  "educacion": [                          // opcional
    {"institucion": "Universidad X", "ubicacion": "Ciudad, País", "titulo": "Ingeniería ...",
     "inicio": "2014", "fin": "2021",     // "AAAA" o "AAAA-MM"
     "tesis": "...", "cursos": "Curso 1, Curso 2"}   // opcionales
  ],
  "habilidades": [{"categoria": "Lenguajes", "items": ["Python", "SQL"]}],  // opcional
  "cursos": ["Curso (Plataforma, 2025)"],                                  // opcional
  "actividades": ["Actividad (2020)"],                                     // opcional
  "referencias": [                        // opcional; o el texto "a_solicitud"
    {"nombre": "Nombre Apellido", "cargo": "Cargo en Empresa", "telefono": "...", "correo": "..."}
  ]
}

Salida: crea el .docx (por defecto CV_<Nombre>_<Empresa>.docx junto al JSON) y, salvo
--sin-pdf, el PDF con LibreOffice. Imprime en stdout un JSON con las rutas, el número de
páginas y si la página 2 comienza con Educación.

Códigos de salida: 0 = OK, 1 = error en el contenido o en la plantilla, 2 = falló el PDF.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "cv_template_ats.docx"

# Títulos tal como están en la plantilla → clave interna.
SECTION_KEYS = {
    "PERFIL PROFESIONAL": "perfil",
    "EXPERIENCIA LABORAL": "experiencia",
    "EDUCACIÓN": "educacion",
    "HABILIDADES": "habilidades",
    "CURSOS Y CERTIFICACIONES": "cursos",
    "ACTIVIDADES": "actividades",
    "REFERENCIAS": "referencias",
}

TEXT = {
    "es": {
        "perfil": "PERFIL PROFESIONAL", "experiencia": "EXPERIENCIA LABORAL",
        "educacion": "EDUCACIÓN", "habilidades": "HABILIDADES",
        "cursos": "CURSOS Y CERTIFICACIONES", "actividades": "ACTIVIDADES",
        "referencias": "REFERENCIAS",
        "meses": ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"],
        "presente": "Presente", "tesis": "Tesis: ", "cursos_rel": "Cursos relevantes: ",
        "a_solicitud": "Referencias disponibles a solicitud",
    },
    "en": {
        "perfil": "PROFESSIONAL SUMMARY", "experiencia": "WORK EXPERIENCE",
        "educacion": "EDUCATION", "habilidades": "SKILLS",
        "cursos": "COURSES AND CERTIFICATIONS", "actividades": "ACTIVITIES",
        "referencias": "REFERENCES",
        "meses": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "presente": "Present", "tesis": "Thesis: ", "cursos_rel": "Relevant coursework: ",
        "a_solicitud": "References available upon request",
    },
}

PARA_RE = re.compile(r"<w:p(?: [^>]*)?>.*?</w:p>", re.S)
T_RE = re.compile(r"<w:t(?: [^>]*)?>[^<]*</w:t>")


class ContentError(Exception):
    pass


def fail(msg, code=1):
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(code)


# --- Plantilla -------------------------------------------------------------------------

def load_molds(document_xml):
    """Ubica en la plantilla los párrafos que sirven de molde para cada elemento del CV."""
    paras = PARA_RE.findall(document_xml)
    head, sections, current = [], {}, None
    for p in paras:
        if 'w:val="Heading1"' in p:
            title = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", p)).strip()
            if title not in SECTION_KEYS:
                raise ContentError(f"título de sección desconocido en la plantilla: {title!r}")
            current = SECTION_KEYS[title]
            sections[current] = {"titulo": p, "parrafos": []}
        elif current is None:
            head.append(p)
        else:
            sections[current]["parrafos"].append(p)

    missing = set(SECTION_KEYS.values()) - sections.keys()
    if missing or len(head) < 3:
        raise ContentError(f"la plantilla no tiene la estructura esperada (faltan: {sorted(missing)})")

    exp = sections["experiencia"]["parrafos"]
    edu = sections["educacion"]["parrafos"]
    ref = sections["referencias"]["parrafos"]
    return {
        "nombre": head[0], "titulo": head[1], "contacto": head[2],
        "seccion": {k: v["titulo"] for k, v in sections.items()},
        "perfil": sections["perfil"]["parrafos"][0],
        "entrada_primera": exp[0], "subtitulo": exp[1], "bullet": exp[2],
        "entrada_siguiente": exp[4],
        "edu_entrada": edu[0], "edu_subtitulo": edu[1], "bullet_etiqueta": edu[2],
        "habilidad": sections["habilidades"]["parrafos"][0],
        "curso": sections["cursos"]["parrafos"][0],
        "actividad": sections["actividades"]["parrafos"][0],
        "ref_nombre": ref[0], "ref_contacto": ref[1],
    }


def fill(mold, *texts):
    """Copia un párrafo molde reemplazando el texto de cada <w:t>, en orden."""
    slots = T_RE.findall(mold)
    if len(slots) != len(texts):
        raise ContentError(
            f"un párrafo de la plantilla tiene {len(slots)} textos y se esperaban {len(texts)}; "
            "¿se editó la plantilla?"
        )
    parts = iter(f'<w:t xml:space="preserve">{escape(t)}</w:t>' for t in texts)
    return T_RE.sub(lambda _: next(parts), mold)


# --- Contenido -------------------------------------------------------------------------

def clean(value):
    return str(value).strip() if value is not None else ""


def join(*parts, sep=" | "):
    return sep.join(p for p in (clean(x) for x in parts) if p)


def suffix(value):
    value = clean(value)
    return f" | {value}" if value else ""


def fmt_date(value, lang):
    value = clean(value)
    if not value:
        return TEXT[lang]["presente"]
    m = re.fullmatch(r"(\d{4})(?:-(\d{2}))?", value)
    if not m:
        raise ContentError(f"fecha inválida {value!r}: usa AAAA-MM o AAAA")
    year, month = m.groups()
    if not month:
        return year
    if not 1 <= int(month) <= 12:
        raise ContentError(f"mes inválido en {value!r}")
    return f"{TEXT[lang]['meses'][int(month) - 1]} {year}"


def period(item, lang):
    if not clean(item.get("inicio")):
        return fmt_date(item.get("fin"), lang) if clean(item.get("fin")) else ""
    return f"{fmt_date(item.get('inicio'), lang)} – {fmt_date(item.get('fin'), lang)}"


def require(obj, field, where):
    if not clean(obj.get(field)):
        raise ContentError(f"falta el campo obligatorio '{field}' en {where}")


def validate(c):
    if c.get("idioma") not in TEXT:
        raise ContentError("'idioma' debe ser \"es\" o \"en\"")
    require(c, "empresa", "la raíz")
    require(c, "perfil", "la raíz")
    require(c.get("contacto") or {}, "nombre", "'contacto'")
    if not c.get("experiencia"):
        raise ContentError("'experiencia' debe tener al menos un trabajo")
    for i, job in enumerate(c["experiencia"], 1):
        for f in ("empresa", "cargo", "inicio"):
            require(job, f, f"experiencia #{i}")
        if not [b for b in job.get("bullets", []) if clean(b)]:
            raise ContentError(f"experiencia #{i} ({job['empresa']}) no tiene bullets")
    for i, edu in enumerate(c.get("educacion") or [], 1):
        for f in ("institucion", "titulo"):
            require(edu, f, f"educacion #{i}")
    for i, h in enumerate(c.get("habilidades") or [], 1):
        require(h, "categoria", f"habilidades #{i}")
    refs = c.get("referencias")
    if refs not in (None, "a_solicitud") and not isinstance(refs, list):
        raise ContentError("'referencias' debe ser una lista o el texto \"a_solicitud\"")


def render(c, molds, prefix, suffix_xml):
    lang = c["idioma"]
    t = TEXT[lang]
    out = []

    def section(key):
        out.append(fill(molds["seccion"][key], t[key]))

    contact = c["contacto"]
    out.append(fill(molds["nombre"], clean(contact["nombre"])))
    if clean(contact.get("titulo")):
        out.append(fill(molds["titulo"], clean(contact["titulo"])))
    line = join(contact.get("correo"), contact.get("telefono"), contact.get("ubicacion"))
    if line:
        out.append(fill(molds["contacto"], line))

    section("perfil")
    out.append(fill(molds["perfil"], clean(c["perfil"])))

    section("experiencia")
    for i, job in enumerate(c["experiencia"]):
        mold = molds["entrada_primera"] if i == 0 else molds["entrada_siguiente"]
        out.append(fill(mold, clean(job["empresa"]), suffix(job.get("ubicacion"))))
        out.append(fill(molds["subtitulo"], clean(job["cargo"]), suffix(period(job, lang))))
        out.extend(fill(molds["bullet"], clean(b)) for b in job["bullets"] if clean(b))

    # El título de Educación lleva el salto de página de la plantilla: se imprime siempre
    # para que la página 2 comience con él.
    section("educacion")
    for i, edu in enumerate(c.get("educacion") or []):
        mold = molds["edu_entrada"] if i == 0 else molds["entrada_siguiente"]
        out.append(fill(mold, clean(edu["institucion"]), suffix(edu.get("ubicacion"))))
        out.append(fill(molds["edu_subtitulo"], clean(edu["titulo"]), suffix(period(edu, lang))))
        if clean(edu.get("tesis")):
            out.append(fill(molds["bullet_etiqueta"], t["tesis"], clean(edu["tesis"])))
        if clean(edu.get("cursos")):
            out.append(fill(molds["bullet_etiqueta"], t["cursos_rel"], clean(edu["cursos"])))

    skills = [h for h in c.get("habilidades") or [] if [x for x in h.get("items", []) if clean(x)]]
    if skills:
        section("habilidades")
        for h in skills:
            items = ", ".join(clean(x) for x in h["items"] if clean(x))
            out.append(fill(molds["habilidad"], f"{clean(h['categoria'])}: ", items))

    for key, mold in (("cursos", "curso"), ("actividades", "actividad")):
        items = [clean(x) for x in c.get(key) or [] if clean(x)]
        if items:
            section(key)
            out.extend(fill(molds[mold], x) for x in items)

    refs = c.get("referencias")
    if refs == "a_solicitud":
        section("referencias")
        out.append(fill(molds["ref_contacto"], t["a_solicitud"]))
    elif refs:
        section("referencias")
        for i, r in enumerate(refs):
            require(r, "nombre", f"referencias #{i + 1}")
            mold = molds["ref_nombre"] if i == 0 else molds["entrada_siguiente"]
            out.append(fill(mold, clean(r["nombre"]), suffix(r.get("cargo"))))
            line = join(r.get("telefono"), r.get("correo"))
            if line:
                out.append(fill(molds["ref_contacto"], line))

    return prefix + "".join(out) + suffix_xml


# --- Archivos --------------------------------------------------------------------------

def safe_name(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")


def write_docx(template, out_path, document_xml):
    """Copia la plantilla tal cual y reemplaza solo word/document.xml."""
    with zipfile.ZipFile(template) as zin, zipfile.ZipFile(out_path, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "word/document.xml":
                data = document_xml.encode("utf-8")
            zout.writestr(info, data)


def to_pdf(docx_path):
    if not shutil.which("soffice"):
        raise RuntimeError("no se encontró 'soffice' (LibreOffice)")
    with tempfile.TemporaryDirectory() as profile:
        result = subprocess.run(
            ["soffice", f"-env:UserInstallation=file://{profile}", "--headless",
             "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
            capture_output=True, text=True, timeout=120,
        )
    pdf = docx_path.with_suffix(".pdf")
    if result.returncode != 0 or not pdf.exists():
        raise RuntimeError(f"LibreOffice no generó el PDF: {result.stderr.strip()}")
    return pdf


def check_pdf(pdf, education_title):
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    pages = int(re.search(r"^Pages:\s+(\d+)", info, re.M).group(1))
    page2 = subprocess.run(["pdftotext", "-f", "2", "-l", "2", str(pdf), "-"],
                           capture_output=True, text=True).stdout
    first = next((l.strip() for l in page2.splitlines() if l.strip()), "")
    return pages, first.upper() == education_title.upper()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("contenido", type=Path, help="ruta a contenido.json")
    ap.add_argument("-o", "--salida", type=Path, help="ruta del .docx (por defecto, junto al JSON)")
    ap.add_argument("--sin-pdf", action="store_true", help="no generar el PDF")
    args = ap.parse_args()

    try:
        content = json.loads(args.contenido.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        fail(f"no se pudo leer {args.contenido}: {e}")

    try:
        validate(content)
        with zipfile.ZipFile(TEMPLATE) as z:
            template_xml = z.read("word/document.xml").decode("utf-8")
        molds = load_molds(template_xml)
        paras = PARA_RE.findall(template_xml)
        prefix = template_xml[: template_xml.index(paras[0])]
        tail = template_xml[template_xml.rindex(paras[-1]) + len(paras[-1]):]
        document_xml = render(content, molds, prefix, tail)
    except ContentError as e:
        fail(str(e))

    out = args.salida or args.contenido.parent / (
        f"CV_{safe_name(content['contacto']['nombre'])}_{safe_name(content['empresa'])}.docx"
    )
    write_docx(TEMPLATE, out, document_xml)
    report = {"docx": str(out)}

    if not args.sin_pdf:
        try:
            pdf = to_pdf(out)
            pages, ok = check_pdf(pdf, TEXT[content["idioma"]]["educacion"])
        except (RuntimeError, subprocess.SubprocessError, AttributeError) as e:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            fail(f"no se pudo generar o revisar el PDF: {e}", code=2)
        report.update({
            "pdf": str(pdf),
            "paginas": pages,
            "pagina2_comienza_con_educacion": ok,
            "distribucion_ok": pages == 2 and ok,
        })

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
