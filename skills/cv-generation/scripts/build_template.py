"""Genera una plantilla de CV compatible con ATS (.docx) usando solo la librería estándar."""
import sys
import zipfile
from xml.sax.saxutils import escape

OUT = sys.argv[1]
FONT = "Cambria"

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def run(text, b=False, i=False, sz=None):
    props = ""
    if b:
        props += "<w:b/>"
    if i:
        props += "<w:i/>"
    if sz:
        props += f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>'
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def para(runs, style=None, align=None, before=None, after=None, keep_next=False, bullet=False):
    ppr = ""
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    if keep_next:
        ppr += "<w:keepNext/>"
    if bullet:
        ppr += '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
    if before is not None or after is not None:
        ppr += f'<w:spacing w:before="{before or 0}" w:after="{after or 0}"/>'
    if align:
        ppr += f'<w:jc w:val="{align}"/>'
    if isinstance(runs, str):
        runs = [run(runs)]
    return f"<w:p><w:pPr>{ppr}</w:pPr>{''.join(runs)}</w:p>"


def section(title):
    return para([run(title)], style="Heading1")


def entry(org, place, role, dates, first=False):
    """Encabezado de una entrada: organización | ubicación, y cargo | fechas."""
    return (
        para([run(org, b=True), run(f" | {place}")], before=0 if first else 160, after=0, keep_next=True)
        + para([run(role, i=True), run(f" | {dates}")], after=40, keep_next=True)
    )


def bullet(runs):
    return para(runs, style="ListBullet", bullet=True)


def label_line(label, value):
    return para([run(f"{label}: ", b=True), run(value)], after=20)


body = []

# Encabezado con datos de contacto en el cuerpo (no en encabezado de página).
body.append(para([run("[Nombre Completo]", sz=44)], align="center", after=0))
body.append(para([run("[Título profesional]")], align="center", after=0))
body.append(para(
    [run("[correo@ejemplo.com] | [+56 9 XXXX XXXX] | [Ciudad, Región]", sz=20)],
    align="center", after=0,
))
body.append(para(
    [run("[linkedin.com/in/usuario] | [github.com/usuario]", sz=20)],
    align="center", after=80,
))

body.append(section("PERFIL PROFESIONAL"))
body.append(para(
    "[Resumen de 3 a 4 líneas: título, años de experiencia y dominio principal; "
    "logros más relevantes y stack tecnológico; diferenciadores; enfoque profesional.]",
))

body.append(section("EXPERIENCIA LABORAL"))
body.append(entry("[Empresa]", "[Ciudad/Remoto, País]", "[Cargo]", "[Mmm AAAA] – [Mmm AAAA]", first=True))
for _ in range(2):
    body.append(bullet([run("[Verbo en pasado + qué hiciste + con qué tecnologías + resultado o impacto.]")]))
body.append(entry("[Empresa]", "[Ciudad/Remoto, País]", "[Cargo]", "[Mmm AAAA] – [Mmm AAAA]"))
for _ in range(2):
    body.append(bullet([run("[Verbo en pasado + qué hiciste + con qué tecnologías + resultado o impacto.]")]))

body.append(section("EDUCACIÓN"))
body.append(entry("[Institución]", "[Ciudad, País]", "[Título o carrera]", "[AAAA] – [AAAA]", first=True))
body.append(bullet([run("Tesis: ", b=True), run("[Título de la tesis]")]))
body.append(bullet([run("Cursos relevantes: ", b=True), run("[Curso 1, Curso 2, Curso 3]")]))

body.append(section("HABILIDADES"))
for label, value in [
    ("Lenguajes", "[Lenguaje 1, Lenguaje 2, Lenguaje 3]"),
    ("Frameworks y librerías", "[Framework 1, Framework 2, Librería 1]"),
    ("Bases de datos", "[Base de datos 1, Base de datos 2]"),
    ("DevOps e infraestructura", "[Herramienta 1, Herramienta 2, Plataforma cloud]"),
    ("Idiomas", "[Español (nativo), Inglés (nivel)]"),
    ("[Categoría según la oferta]", "[Skill 1, Skill 2, Skill 3]"),
]:
    body.append(label_line(label, value))

body.append(section("CURSOS Y CERTIFICACIONES"))
body.append(bullet([run("[Nombre del curso o certificación] ([Plataforma o institución], [AAAA])")]))

body.append(section("ACTIVIDADES"))
body.append(bullet([run("[Actividad, rol o reconocimiento] ([AAAA])")]))

body.append(section("REFERENCIAS"))
body.append(para([run("[Nombre Apellido]", b=True), run(" | [Cargo] en [Empresa]")], after=0, keep_next=True))
body.append(para("[Teléfono] | [Correo]", after=0))

sect = (
    '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
    '<w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" '
    'w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
)
document = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    f'<w:document {W}><w:body>{"".join(body)}{sect}</w:body></w:document>'
)

fonts = f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/>'
styles = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {W}>
<w:docDefaults>
<w:rPrDefault><w:rPr>{fonts}<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="es-CL"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="40" w:line="252" w:lineRule="auto"/></w:pPr></w:pPrDefault>
</w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:keepNext/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="000000"/></w:pBdr>
<w:spacing w:before="180" w:after="60"/><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr>{fonts}<w:b/><w:bCs/><w:caps/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="ListBullet"><w:name w:val="List Bullet"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:after="40"/><w:ind w:left="360" w:hanging="270"/></w:pPr></w:style>
</w:styles>'''

numbering = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:numbering {W}>
<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/>
<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>
<w:pPr><w:ind w:left="360" w:hanging="270"/></w:pPr><w:rPr>{fonts}</w:rPr></w:lvl>
</w:abstractNum>
<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>
</w:numbering>'''

settings = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:settings {W}><w:defaultTabStop w:val="720"/><w:characterSpacingControl w:val="doNotCompress"/></w:settings>'''

content_types = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>'''

rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>'''

doc_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>
</Relationships>'''

core = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<dc:title></dc:title><dc:language>es-CL</dc:language>
</cp:coreProperties>'''

app = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>Microsoft Office Word</Application></Properties>'''

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", content_types)
    z.writestr("_rels/.rels", rels)
    z.writestr("word/document.xml", document)
    z.writestr("word/styles.xml", styles)
    z.writestr("word/numbering.xml", numbering)
    z.writestr("word/settings.xml", settings)
    z.writestr("word/_rels/document.xml.rels", doc_rels)
    z.writestr("docProps/core.xml", core)
    z.writestr("docProps/app.xml", app)

print(f"OK: {OUT}")
