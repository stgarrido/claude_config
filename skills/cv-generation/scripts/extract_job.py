"""Copia el texto de una oferta de trabajo desde su URL, tal cual, a oferta.md.

No resume ni reescribe: convierte el HTML a texto plano conservando cada palabra, el orden,
los saltos de línea y las viñetas.

1. Si la página trae JSON-LD `JobPosting` (schema.org), usa su descripción, empresa y cargo.
   Si la descripción viene recortada ("..." o "…") o es muy corta, usa el texto visible.
2. Si no, usa todo el texto visible de la página (sin scripts, estilos, menú ni pie de página).
3. Si la página pide iniciar sesión, responde con error o el texto es muy corto, termina con
   código 2 sin guardar nada.

Uso:
    python3 scripts/extract_job.py "<url>" [--output-base <dir>]

Crea <output-base>/<AAAA-MM-DD>_<empresa>_<cargo>/oferta.md (por defecto, output/ de la skill;
si no se conocen empresa y cargo, la carpeta se llama <AAAA-MM-DD>_oferta) e imprime en stdout
un JSON con la carpeta, el archivo, el método usado, la empresa y el cargo.

Códigos de salida: 0 = OK, 1 = error de uso o de archivo, 2 = no se pudo leer la oferta.
"""
import argparse
import datetime
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

OUTPUT_BASE = Path(__file__).resolve().parent.parent / "output"
MIN_CHARS = 300
BLOCKED_STATUS = {401, 403, 429, 999}  # 999: respuesta de LinkedIn a clientes automáticos
LOGIN_URL_RE = re.compile(r"login|signin|sign-in|authwall|checkpoint", re.I)

SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "iframe", "nav", "footer"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
             "source", "track", "wbr"}
BLOCK_TAGS = {"p", "div", "section", "article", "main", "header", "aside", "ul", "ol", "li",
              "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table", "blockquote", "pre", "dl",
              "dt", "dd", "br", "hr"}

# Campos de JobPosting que algunos portales publican fuera de "description".
EXTRA_FIELDS = [
    ("responsibilities", "Responsabilidades"),
    ("qualifications", "Requisitos"),
    ("experienceRequirements", "Experiencia"),
    ("educationRequirements", "Educación"),
    ("skills", "Habilidades"),
]


class Blocked(Exception):
    pass


# --- HTML a texto ----------------------------------------------------------------------

class TextExtractor(HTMLParser):
    """Texto visible de un HTML, con saltos de línea en los bloques y '- ' en las viñetas.

    También recoge los bloques JSON-LD y el <title>.
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        # Zona omitida: etiqueta que la abrió y cuántas de esas mismas etiquetas siguen abiertas.
        # Contar solo esa etiqueta evita que un <p> o <li> sin cerrar descuadre el conteo.
        self.skip_tag = None
        self.skip_depth = 0
        self.jsonld = []
        self._in_jsonld = False
        self._in_title = False
        self.title = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and (attrs.get("type") or "").lower() == "application/ld+json":
            self._in_jsonld = True
            self.jsonld.append("")
            return
        if tag == "title":
            self._in_title = True
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth += 1
            return
        hidden = (tag in SKIP_TAGS or "hidden" in attrs or attrs.get("aria-hidden") == "true"
                  or re.search(r"display\s*:\s*none", attrs.get("style") or ""))
        if hidden:
            if tag not in VOID_TAGS:
                self.skip_tag, self.skip_depth = tag, 1
            return
        if tag in BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")

    def handle_startendtag(self, tag, attrs):
        if not self.skip_tag and tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            return
        if tag == "title":
            self._in_title = False
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth == 0:
                    self.skip_tag = None
            return
        if tag in BLOCK_TAGS and tag != "li":  # el siguiente <li> ya abre su propia línea
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_jsonld:
            self.jsonld[-1] += data
        elif self._in_title:
            self.title += data
        elif not self.skip_tag:
            self.parts.append(data)

    def text(self):
        return normalize("".join(self.parts))


def normalize(text):
    """Une espacios dentro de cada línea y deja como máximo una línea en blanco seguida."""
    lines = [re.sub(r"[ \t\r\f\v ]+", " ", line).strip() for line in text.split("\n")]
    out = []
    for line in lines:
        if line in ("", "-") and (not out or out[-1] == ""):
            continue
        out.append("" if line == "-" else line)
    return "\n".join(out).strip()


def html_to_text(fragment):
    parser = TextExtractor()
    parser.feed(fragment)
    parser.close()
    return parser.text()


# --- JSON-LD ---------------------------------------------------------------------------

def find_job_posting(blocks):
    def walk(node):
        if isinstance(node, list):
            for item in node:
                yield from walk(item)
        elif isinstance(node, dict):
            types = node.get("@type")
            types = types if isinstance(types, list) else [types]
            if "JobPosting" in types:
                yield node
            yield from walk(node.get("@graph", []))

    for block in blocks:
        try:
            data = json.loads(block, strict=False)
        except json.JSONDecodeError:
            continue
        for posting in walk(data):
            return posting
    return None


def as_text(value):
    if isinstance(value, list):
        return "\n".join(as_text(v) for v in value if v)
    if isinstance(value, dict):
        return as_text(value.get("name") or value.get("description") or "")
    return html_to_text(str(value)) if value else ""


def from_job_posting(posting):
    """Texto de la oferta desde JSON-LD, o None si la descripción está recortada o es corta."""
    description = as_text(posting.get("description"))
    if len(description) < MIN_CHARS or description.rstrip().endswith(("...", "…")):
        return None
    sections = [description]
    for field, label in EXTRA_FIELDS:
        extra = as_text(posting.get(field))
        if extra and extra not in description:
            sections.append(f"{label}:\n{extra}")
    return "\n\n".join(sections)


def posting_company(posting):
    org = posting.get("hiringOrganization")
    return as_text(org.get("name") if isinstance(org, dict) else org)


# --- Descarga --------------------------------------------------------------------------

def fetch(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; cv-generation-skill/1.0)",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "es,en;q=0.8",
    })
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            final_url = response.geturl()
            charset = response.headers.get_content_charset() or "utf-8"
            body = response.read()
    except urllib.error.HTTPError as e:
        if e.code in BLOCKED_STATUS:
            raise Blocked(f"el portal respondió {e.code} (bloqueo o inicio de sesión)")
        raise Blocked(f"el portal respondió {e.code}")
    except (urllib.error.URLError, TimeoutError) as e:
        raise Blocked(f"no se pudo conectar: {getattr(e, 'reason', e)}")
    if final_url != url and LOGIN_URL_RE.search(final_url):
        raise Blocked(f"el portal redirigió a una página de inicio de sesión ({final_url})")
    return body.decode(charset, errors="replace")


def extract(html):
    """Devuelve (texto, metodo, empresa, cargo)."""
    page = TextExtractor()
    page.feed(html)
    page.close()

    posting = find_job_posting(page.jsonld)
    if posting:
        company = posting_company(posting)
        title = as_text(posting.get("title"))
        text = from_job_posting(posting)
        if text:
            return text, "json-ld", company, title
        return page.text(), "texto-visible", company, title
    return page.text(), "texto-visible", "", normalize(page.title)


# --- Salida ----------------------------------------------------------------------------

def slug(text, limit=40):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:limit].strip("-")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="URL de la oferta")
    ap.add_argument("--output-base", type=Path, default=OUTPUT_BASE,
                    help="carpeta donde crear la carpeta de la postulación (por defecto, output/ de la skill)")
    args = ap.parse_args()

    try:
        text, method, company, title = extract(fetch(args.url))
        if len(text) < MIN_CHARS:
            raise Blocked(f"la página trae muy poco texto ({len(text)} caracteres); "
                          "probablemente pide iniciar sesión o carga la oferta con JavaScript")
    except Blocked as e:
        print(f"Error: {e}. Guarda la oferta en un archivo y usa --file.", file=sys.stderr)
        sys.exit(2)

    today = datetime.date.today().isoformat()
    name = "_".join(p for p in (today, slug(company), slug(title)) if p)
    if name == today:
        name = f"{today}_oferta"
    folder = args.output_base / name
    offer = folder / "oferta.md"
    if offer.exists():
        print(f"Error: ya existe {offer}; no se sobrescribe. Usa --file con ese archivo.", file=sys.stderr)
        sys.exit(1)

    folder.mkdir(parents=True, exist_ok=True)
    offer.write_text(
        f"URL: {args.url}\nEmpresa: {company}\nCargo: {title}\n\n---\n\n"
        f"<!-- Extraído con extract_job.py ({method}) el {today}. -->\n\n{text}\n",
        encoding="utf-8",
    )
    print(json.dumps({"carpeta": str(folder), "oferta": str(offer), "metodo": method,
                      "empresa": company, "cargo": title}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
