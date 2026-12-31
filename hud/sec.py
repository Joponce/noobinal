"""Documentos que las empresas presentan ante la SEC, el organismo que controla la bolsa en EE.UU.

La lista sale de la SEC, que pide que cada programa mande un correo de contacto: es el de mi_correo_sec.json, lo eligió
el usuario y solo viaja a sec.gov. La SEC admite hasta 10 consultas por segundo; acá se hacen 8. La copia para leer el
motivo de cada aviso sale de Yahoo cuando la tiene, que es más rápido. Sin correo, o si la SEC no responde, la lista
entera sale de Yahoo, a la que le faltan documentos y las operaciones de los directivos.
sec.json dice con qué símbolo cotiza en EE.UU. cada acción de otra bolsa. Está revisado a mano: buscar por
nombre confunde empresas (CSL con Carlisle, EQT de Suecia con EQT de Pensilvania).
"""
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests
import yfinance as yf
from lxml import etree, html

import fichas
import seguidas

EN_EEUU = json.loads((fichas.AQUI / "sec.json").read_text(encoding="utf-8"))
CORREO = fichas.AQUI / "mi_correo_sec.json"
CORREO_BIEN = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", re.A)
TOPE = 150000  # bytes que se leen de cada documento: el motivo está al principio
CDN = re.compile(r"^https://cdn\.yahoofinance\.com/prod/sec-filings/(\d{10})/(\d{18})/([\w.\-]+)$")

EMISIONES = ("424B2", "424B3", "424B4", "424B5", "424B7", "424B8", "FWP")
# formulario -> (nombre, grupo). Lo que no está acá se muestra como «Otro documento»
TIPOS = {
    "10-K": ("Informe anual", "informes"), "20-F": ("Informe anual", "informes"), "40-F": ("Informe anual", "informes"),
    "10-Q": ("Informe trimestral", "informes"), "10-KT": ("Informe anual", "informes"), "ARS": ("Memoria anual para accionistas", "informes"),
    "NT 10-K": ("Demora en presentar el informe anual", "informes"), "NT 10-Q": ("Demora en presentar el informe trimestral", "informes"),
    "NT 20-F": ("Demora en presentar el informe anual", "informes"), "10-K405": ("Informe anual", "informes"),
    "3": ("Tenencia inicial de un directivo", "directivos"), "4": ("Operación de un directivo", "directivos"),
    "5": ("Operaciones de un directivo en el año", "directivos"), "144": ("Aviso de venta de un directivo", "directivos"),
    "8-K": ("Hecho importante", "avisos"), "6-K": ("Aviso a los inversores", "avisos"),
    "DEF 14A": ("Convocatoria a la asamblea", "otros"), "PRE 14A": ("Borrador de la convocatoria a la asamblea", "otros"),
    "DEFA14A": ("Material para la asamblea", "otros"), "DFAN14A": ("Material de un accionista para la asamblea", "otros"),
    "PX14A6G": ("Carta de un accionista sobre la votación", "otros"), "PX14A6N": ("Carta de un accionista sobre la votación", "otros"),
    "SC 13G": ("Se informó una participación de más del 5%", "otros"), "SCHEDULE 13G": ("Se informó una participación de más del 5%", "otros"),
    "SC 13D": ("Se informó una participación de más del 5%, con sus planes", "otros"), "SCHEDULE 13D": ("Se informó una participación de más del 5%, con sus planes", "otros"),
    "SC TO-T": ("Oferta para comprar acciones", "otros"), "SC TO-I": ("Oferta para recomprar acciones propias", "otros"),
    "SC TO-C": ("Anuncio de una oferta de compra", "otros"), "SC 14D9": ("Respuesta a una oferta de compra", "otros"),
    "425": ("Comunicación sobre una fusión", "otros"), "S-4": ("Canje de acciones por una fusión", "otros"), "F-4": ("Canje de acciones por una fusión", "otros"),
    "S-8": ("Acciones para empleados", "otros"), "S-8 POS": ("Acciones para empleados, cambio", "otros"), "11-K": ("Plan de ahorro de los empleados", "otros"),
    **{t: ("Permiso para emitir acciones o deuda", "otros") for t in ("S-1", "S-3", "S-3ASR", "F-1", "F-3", "F-3ASR", "POSASR", "POS AM")},
    **{t: ("Condiciones de una emisión", "otros") for t in EMISIONES},
    "SD": ("Informe sobre el origen de sus minerales", "otros"), "CORRESP": ("Respuesta a una consulta de la SEC", "otros"), "UPLOAD": ("Carta de la SEC a la empresa", "otros"),
    "EFFECT": ("Entró en vigencia un permiso de emisión", "otros"), "13F-HR": ("Qué acciones tiene de otras empresas", "otros"),
    "DEFM14A": ("Convocatoria para votar una fusión", "otros"), "PREM14A": ("Borrador de la convocatoria para votar una fusión", "otros"),
    "25-NSE": ("La bolsa dio de baja un título", "otros"), "25": ("Baja de un título de la bolsa", "otros"),
    "15-12G": ("Deja de informar por un título", "otros"), "15-12B": ("Deja de informar por un título", "otros"), "15F-12B": ("Deja de informar a la SEC", "otros"),
    "8-A12B": ("Alta de un título en la bolsa", "otros"), "N-PX": ("Cómo votó en otras empresas", "otros"),
    "CERT": ("La bolsa aprobó un título para cotizar", "otros"), "IRANNOTICE": ("Declaración sobre negocios con Irán", "otros"), "CB": ("Oferta a accionistas de otro país", "otros"),
    "F-6": ("Registro de sus certificados en EE.UU.", "otros"), "F-6EF": ("Registro de sus certificados en EE.UU.", "otros"), "F-6 POS": ("Cambio en sus certificados en EE.UU.", "otros"),
}
# motivos que cada empresa de EE.UU. marca con un número en el 8-K; 9.01 son los adjuntos y no se muestra
PUNTOS = {
    "1.01": "firmó un contrato importante", "1.02": "terminó un contrato importante", "1.03": "quiebra o concurso", "1.05": "ataque informático",
    "2.01": "completó una compra o venta", "2.02": "resultados del período", "2.03": "tomó deuda", "2.04": "le pueden reclamar una deuda antes de tiempo",
    "2.05": "cierres o despidos", "2.06": "un activo perdió valor", "3.01": "aviso de la bolsa sobre su cotización", "3.02": "emitió acciones",
    "3.03": "cambiaron los derechos de los accionistas", "4.01": "cambio de auditor", "4.02": "un balance anterior ya no es confiable",
    "5.01": "cambió quién controla la empresa", "5.02": "cambios de directivos", "5.03": "cambio de estatuto", "5.07": "resultado de la asamblea",
    "7.01": "información para inversores", "8.01": "otras novedades",
}
# el 6-K de las empresas extranjeras no lleva número: se busca de qué habla el título. Va primero lo más específico
MOTIVOS = [(n, re.compile(p, re.I)) for n, p in (
    ("cambios de directivos", r"\bresign"),
    ("resultado de la asamblea", r"(results?|resolutions?|minutes) of (the |its )?(\w+ ){0,4}(general |shareholders.? ?|stockholders.? ?)meeting|voting results"),
    ("cambio de auditor", r"(external|independent) auditors?\b(?!.{0,3} (review )?report)"),
    ("asamblea", r"(?<!by the )\b(general|shareholder.?s?.?|stockholder.?s?.?) meeting|notice of meeting|\bAGM\b|call notice"),
    ("movimientos de acciones de los directivos", r"director/PDMR|persons? discharging managerial|^transactions? by persons?|\bPDMR"),
    ("deuda o bonos", r"(repurchase|redemption|purchase) of [\w ,.%-]*notes?\b"),
    ("recompra de acciones", r"buy-?back|repurchase|acquired (its|their|its own|common|own)( own)?( [\w-]+){0,3} shares|^purchase of (own )?shares|transactions? in own shares|treasury shares|own shares"),
    ("dividendos", r"dividend|interest on (own )?capital|\bJCP\b"),
    ("cantidad de acciones y votos", r"total voting rights|voting rights and capital|issued share capital"),
    ("ventas del mes", r"(monthly|january|february|march|april|may|june|july|august|september|october|november|december)( \d{4})? (net )?(revenue|sales|traffic|passenger)|(revenue|sales) (report )?for (the month of )?(january|february|march|april|may|june|july|august|september|october|november|december)"),
    ("resultados del período", r"(financial|quarter(ly)?|annual|half[- ]year(ly)?|interim|consolidated|earnings|operating)[\w ,'’()-]{0,30} (results?|statements?|release|report)\b|results (for|of) the|\b[1-4]Q ?\d{2}|\bQ[1-4]\b|earnings (release|call)|(first|second|third|fourth)[- ]quarter"),
    ("juicio o investigación", r"lawsuit|class action|litigation|arbitra|court|legal proceeding|settlement agreement|investigation"),
    ("deuda o bonos", r"\bnotes?\b (due|issu|offer|class)|(senior|class \w+|subordinated|additional) notes?|notes offering|\bbonds?\b|debentures?|redemption|tender offer|\bloan\b|credit facility|negotiable obligations"),
    ("cambios de directivos", r"appoint|resign|new (ceo|cfo|chief)|chief executive officer (transition|succession)|board (change|composition)|changes? (in|to) (the |its )?board|steps? down"),
    ("compra o venta de una empresa", r"acqui(re|sition)|divest|merger|sale of|joint venture|stake in|spin-?off|business combination"),
)]

_temas = {}  # número de documento -> motivos y título (no cambian nunca)
sesion = requests.Session()
sesion.headers["User-Agent"] = "hud-mercado/1.0"
sesion_sec = requests.Session()  # aparte, para que el correo no salga hacia ningún otro sitio
_turno, _proximo = threading.Lock(), [0.0]


def correo():
    try:
        c = json.loads(CORREO.read_text(encoding="utf-8"))["correo"].strip()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return c if CORREO_BIEN.fullmatch(c) else None


def guardar_correo(d):
    """El que carga la persona en la solapa Documentos, si todavía no hay ninguno."""
    c = str(d.get("correo", "")).strip()
    if len(c) > 120 or not CORREO_BIEN.fullmatch(c):
        raise ValueError("Esa dirección de correo no está bien escrita. Tiene que llevar una arroba y, después, un punto")
    if correo():
        raise ValueError("Ya hay un correo cargado")
    temporal = CORREO.with_suffix(".tmp")
    temporal.write_text(json.dumps({"correo": c}), encoding="utf-8")
    temporal.replace(CORREO)


def traer(url, **k):
    """Una consulta a la SEC, con el correo y sin pasar de 8 por segundo."""
    c = correo()
    if not c or not re.match(r"https://(www|data)\.sec\.gov/", url):
        raise ValueError("sin correo de contacto, o la dirección no es de la SEC")
    with _turno:
        ahora = time.time()
        turno = _proximo[0] = max(ahora, _proximo[0] + 0.125)
    time.sleep(turno - ahora)
    r = sesion_sec.get(url, headers={"User-Agent": f"hud-mercado/1.0 {c}"}, timeout=20, allow_redirects=False, **k)
    r.raise_for_status()
    if r.status_code != 200:
        raise requests.HTTPError(f"la SEC respondió {r.status_code}")
    return r


def simbolo(s):
    """El símbolo con el que cotiza en EE.UU., o None si no está ahí o no se sabe."""
    s = seguidas.original(s)
    return EN_EEUU.get(s) or (None if "." in s else s)


def original(url):
    """De la copia de Yahoo al mismo archivo en sec.gov."""
    m = CDN.match(url or "")
    return f"https://www.sec.gov/Archives/edgar/data/{int(m[1])}/{m[2]}/{m[3]}" if m else None


def nombrar(tipo):
    base = re.sub(r"/A$", "", tipo)
    nombre, grupo = TIPOS.get(base, ("Otro documento", "otros"))
    return {"tipo": tipo, "nombre": nombre + ("" if base == tipo else ", actualización" if " 13" in base else ", corregido"), "grupo": grupo}


def armar(f):
    tipo = f["type"].strip()
    base = re.sub(r"/A$", "", tipo)
    archivos = f.get("exhibits") or {}
    propio = archivos.get(tipo) or archivos.get(base)
    anexo = next((archivos[k] for k in sorted(archivos) if re.match(r"EX-(99(\.0?1)?|1)$", k)), None)
    url = original(propio) or original(anexo)
    if not url:
        return None
    return {"id": url.split("/")[-2], "fecha": str(f["date"])[:10], **nombrar(tipo),
            "url": url, "anexo": original(anexo) if propio and base in ("8-K", "6-K") else None, "_copia": [propio, anexo]}


def leer_yahoo(u):
    vistos = {}
    for f in yf.Ticker(u).sec_filings or []:
        d = armar(f)
        if d:
            vistos.setdefault(d["id"], d)
    return sorted(vistos.values(), key=lambda d: d["fecha"], reverse=True)


def numeros():
    n = {}
    for x in traer("https://www.sec.gov/files/company_tickers.json").json().values():
        n.setdefault(x["ticker"], x["cik_str"])
    return n


def leer_sec(cik):
    """La lista de la SEC: por lo menos el último año, o los últimos 1.000 documentos."""
    f = traer(f"https://data.sec.gov/submissions/CIK{cik:010d}.json").json()["filings"]
    r, docs = f["recent"], []
    # los bancos presentan miles de notas para inversores y taparían todo lo demás
    muchas = sum(t in EMISIONES for t in r["form"]) > 100
    for num, fecha, tipo, archivo, puntos in zip(r["accessionNumber"], r["filingDate"], r["form"], r["primaryDocument"], r["items"]):
        if muchas and tipo in EMISIONES:
            continue
        carpeta = f"https://www.sec.gov/Archives/edgar/data/{cik}/{num.replace('-', '')}"
        url = f"{carpeta}/{archivo or num + '-index.htm'}"
        d = {"id": num.replace("-", ""), "fecha": fecha, **nombrar(tipo), "url": url, "anexo": None, "_copia": [url, None], "_cik": cik, "_indice": f"{carpeta}/{num}-index.htm"}
        if tipo.startswith("8-K"):
            d["temas"] = de_puntos(puntos.split(","))
        docs.append(d)
    return {"docs": docs, "desde": r["filingDate"][-1] if f["files"] and docs else None, "sin_emisiones": muchas}


def guardados(s):
    """El símbolo en EE.UU. y su lista, de la SEC si se puede y si no de Yahoo."""
    u = simbolo(s)
    if not u:
        return None, {"docs": []}
    with ThreadPoolExecutor(1) as p:
        yahoo = p.submit(fichas.recordar, ("sec-yahoo", u), 1800, lambda: leer_yahoo(u))
        lista = None
        if correo():
            try:
                cik = fichas.recordar(("sec-numeros",), 86400, numeros).get(u)
                if not cik:  # a la lista de símbolos de la SEC le faltan algunas (Axia, Copel) y las que se fueron
                    cik = next((int(d["url"].split("/data/")[1].split("/")[0]) for d in yahoo.result()), None)
                lista = cik and fichas.recordar(("sec", cik), 600, lambda: leer_sec(cik))
            except Exception as e:
                print("SEC: no respondió, se usa la lista de Yahoo:", repr(e)[:160], flush=True)
        if not lista:
            return u, {"docs": yahoo.result(), "de_yahoo": True}
        try:
            copias = {d["id"]: d for d in yahoo.result()}
        except Exception:
            copias = {}
    return u, {**lista, "docs": [{**d, "anexo": copias[d["id"]]["anexo"], "_copia": copias[d["id"]]["_copia"], "_indice": None} if d["id"] in copias else d for d in lista["docs"]]}


def falta(d):
    """Si hay que abrir el documento para saber de qué se trata."""
    return d["id"] not in _temas and (d["grupo"] == "directivos" or d["grupo"] == "avisos" and ("temas" not in d or bool(d.get("_indice"))))


def ver(s):
    u, lista = guardados(s)
    docs = lista["docs"]
    tipos = {d["tipo"] for d in docs}
    anual = next((d["tipo"] for d in docs if d["tipo"] in ("10-K", "20-F", "40-F")), "20-F" if "6-K" in tipos and "8-K" not in tipos else "10-K")
    listas = [["Informes anuales", anual]] + ([["Informes trimestrales", "10-Q"]] if tipos & {"10-Q", "8-K"} else []) + [["Todos los documentos", ""]]
    quien = docs[0]["url"].split("/data/")[1].split("/")[0] if docs else u  # la SEC acepta el número de la empresa o el símbolo
    baja = next((d["fecha"] for d in docs[:20] if d["tipo"].startswith("15F")), None)  # la empresa extranjera avisó que deja de informar
    return {"en_eeuu": u, "baja": baja, **{k: v for k, v in lista.items() if k != "docs"},
            "sin_correo": not correo(), "listas": [[n, f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={quien}&type={t}&owner=exclude&count=40"] for n, t in listas] if u else [],
            "docs": [{**{k: v for k, v in d.items() if k[0] != "_"}, "falta": falta(d), **_temas.get(d["id"], {})} for d in docs]}


def bajar(url):
    with (traer(url, stream=True) if url.startswith("https://www.sec.gov/") else sesion.get(url, timeout=15, stream=True)) as r:
        r.raise_for_status()
        junto = b""
        for parte in r.iter_content(32768):
            junto += parte
            if len(junto) > TOPE:
                break
    if junto.startswith(b"%PDF"):
        return ""
    d = html.fromstring(junto)
    for x in d.xpath("//script|//style|//title|//*[contains(translate(@style,' ',''),'display:none')]"):
        if x.getparent() is not None:
            x.drop_tree()
    for x in d.iter("p", "div", "tr", "br", "h1", "h2", "h3", "h4", "li"):
        x.tail = " \n" + (x.tail or "")
    return "\n".join(t for t in (" ".join(l.split()) for l in d.text_content().splitlines()) if t)


MES = r"(jan(uary)?|feb(ruary)?|march|apr(il)?|may|june?|july?|aug(ust)?|sept?(ember)?|oct(ober)?|nov(ember)?|dec(ember)?)"
DIA = rf"({MES}\.? \d{{1,2}}(st|nd|rd|th)?,? ?\d{{4}}|\d{{1,2}}(st|nd|rd|th)? (of )?{MES},? \d{{4}})"
VACIO = re.compile(r"""^\W*((other|a|the|of|s\.a\.|reports?|informs?|announces?|press|news|company|material|relevant|event|fact|information|announcement|release|hecho|relevante|letter|notice|to|market)\W*)*$""", re.I)
# renglones que no dicen de qué trata el aviso: carátula, destinatarios, firmas, números sueltos
RELLENO = re.compile("|".join((
    r"form (6-k|20-f|40-f)|commission file|month filed|event and summary|^\W*(\w\) )?exhibits?\b|table of contents?|^index$|^items?\W*\d*\W*$|^\W*$|^\W*(yes|no|x|o)\W*$|(yes|no) ?\W*(x|o|☐|☒)|explanatory note",
    r"securities and exchange|exchange act|washington, d|indicate by check|pursuant to rule|report of foreign|name of (the )?registrant|translation|address of principal|attached is|^report$|^on form",
    r"material contained|incorporated by reference|registration statement|as filed (with|by)|tokyo stock exchange|^\(?registrant|file no|e-nota|^\(?(the )?[“\"]",
    r"^(to|messrs|sirs|gentlemen|dear|attn|attention|i+)\b\W*.{0,25}$|comisi[oó]n nacional|national securities comm|bolsas? (y|de)|mercado abierto|a3 mercados|securities commission|sub-department",
    r"publicly.held company|corporate taxpayer|company registry|cnpj|nire|cuit|\bisin\b|\blei\b|stock code|ticker|^www|https?:|@|^page \d|^tel|^\+? ?\d[\d .\-]*$|^ex-|\.htm|^b3:|nyse ?:|twse ?:",
    r"signature|^by\W|/s/|^name\W|^title\W|^date\W|duly (caused|authorized)|chief (executive|financial) officer|vice president|market relations|investor relations|attorney-in-fact|(faithfully|sincerely)",
    r"sequential page|^\d+ de \w+ \d+|^av(da|enida)?\b|\b(street|floor)\b|take no responsibility|attached hereto|pursuant to the requirements|documents or reports|disclaimer|kong exchanges|free of charge")), re.I)
FECHA = re.compile(rf"^([\w .áéíóúñ]{{1,40}},? ?)?({DIA}|{MES},? \d{{4}})\W*$", re.I)
# donde termina el título y empieza el texto: «Río de Janeiro, October 1, 2026 –»
CORTE = re.compile(rf"(?<=.{{20}})( — | ?[–—-]* (?:City of |Rio de |São )?[A-Z][\w.]+(?: [A-Z][\w.]+){{0,2}},(?: ?[A-Z][\w. ]{{1,20}},){{0,2}} ?[–—-]* ?(?i:{DIA})|(?: (?:[A-Z][\w.&'-]*|plc)){{1,3}},? \([^)]{{2,60}}\),? (?:announce|today|has|hereby|inform)|(?<=[a-z\d”\")])(?<!No)\. (?=[A-Z])|\.\W*99\.\d| (?i:dear sirs|ladies and gentlemen|with due consideration|of my consideration)\b|\W+(?:Item|Exhibit) \d)")
EMPRESA = re.compile(r"^(?!.*\b(in|the|to|with|by|for|on)\b)[^,.:;]{0,60}\W((?i:limited|corporation|sociedad an[oó]nima|holdings?|company|bank)|S\.? ?A\.?|plc|PLC|N\.V\.|SE|AG|A/S|Inc\.?|Ltd\.?|S\.p\.A\.)( and subsidiaries)?\W*$")


def sin_formulario(t):
    """Saca la carátula y la firma del 6-K, que son iguales en todos."""
    corte = [m.end() for m in re.finditer(r"40-F[^\n]{0,40}\n|12g3-2\(b\)[^\n]*\n|101\(b\)\(\d\)[^\n]*\n", t[:9000])]
    t = t[corte[-1]:] if corte else t
    m = re.search(r"(^|\n)\W*SIGNATURES?\b", t)
    return t if not m or m.start() < 40 else t[:m.start()]


def pulir(t, tope=170):
    """El título sin fechas de carta, comillas ni restos, o None si no dice nada."""
    t = re.sub(r"^\W*(yes[\W_]+no[\W_]*(x[\W_]+)?|\d\.\W*|99\.\d\W*|items? \d+\W+|hecho relevante\W+|index to exhibits\W+|ref\W+)+", "", " ".join((t or "").split()), flags=re.I)
    t = re.sub(rf"^\W*((english )?translation of (a |the )?)?((letter|press release|notice) )?dated {DIA},? ?(entitled|with respect to( the)?|regarding( the)?)?\W*", "", t, flags=re.I)
    t = re.sub(r"^\W*(announcement|announcements?) (with|to) the (stock exchange|hong kong)[^–—-]*[–—-]\W*", "", t, flags=re.I)
    t = re.sub(r"^\W*(((material|relevant) (event|fact|information)|hecho relevante|press release|free translation)\b\W*)+", "", t, flags=re.I)
    t = re.sub(r"\bad hoc announcement pursuant to art\. ?\d+ ?(LR)?", " — ", t, flags=re.I).removeprefix(" — ")
    t = CORTE.split(t)[0].strip(" .,;:–—-|•·“”\"'")
    t = re.sub(rf"( dated)?( \d{{1,2}} {MES}| {DIA})?$", "", t, flags=re.I) if re.search(rf"( dated| \d{{1,2}} {MES})( {DIA})?$", t, re.I) and "lawsuit" not in t else t
    if len(t) > tope:
        t = t[:tope].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    if len(t) < 12 or len(t.split()) < 2 or VACIO.match(re.sub(r"^.{0,40}?\bS\.?A\.?\b", "", t)) or EMPRESA.match(t) or RELLENO.search(t) or sum(c.isalpha() for c in t) < len(t) * .6:
        return None
    return t[0].upper() + t[1:]


def asunto(texto):
    """De qué trata el aviso, con sus palabras. Prueba, en orden: anexos, «Ref.», «informa que…» y el primer renglón con sentido."""
    texto = re.sub(rf"((?i:{MES}),? \d{{4}})(?=[A-Z][a-z])", r"\1\n", texto[:9000])  # «November, 2026Press Release»
    corrido = " ".join(texto.split())
    for p in (r"\bentitled:? ?[“\"](.{12,300}?)[”\"]", r"\b(?:exhibit )?99\.1:? ?[–—-]? ?[“\"](.{12,300}?)[”\"]", r"\bexhibit (?:99\.)?1 ?[:–—-] ?(.{12,300}?)(?= ?exhibit| \d+$|$)",
              r"\b(?:re|ref|reference|subject) ?\.? ?: ?(.{12,300}?)(?= dear | gentlemen| sirs| of (?:my|our) | our highest| with due | to whom | in compliance| ladies|$)",
              r"^.{0,900}?\bwith respect to (?:the )?(.{12,300}?)(?=\. |$)",
              r"^.{0,1500}?\b(?:hereby informs?|in order to inform|to inform|reports)(?: (?:you|the comisi[oó]n nacional de valores \([^)]*\)))?,? that,? (.{25,400}?)(?=(?<![A-Z])(?<!No)\. |: |$)",
              r"communicates the following:? (?:other relevant information)? ?(.{25,300}?)(?=\. |$)"):
        for m in list(re.finditer(p, corrido, re.I))[:2]:
            t = pulir(m[1])
            if t:
                return t
    junto = ""
    for l in texto.split("\n"):
        if RELLENO.search(l) or FECHA.match(l) or EMPRESA.match(l) or (not junto and (len(l) < 14 or len(l.split()) < 3)):
            if len(junto) >= 25:
                break
            continue
        junto = (junto + " " + l).strip()
        if len(junto) >= 60 and (len(l) > 90 or len(junto) >= 300 or l[-1] in ".:"):
            break
    return pulir(junto)


def motivo(texto):
    return next(([n] for n, p in MOTIVOS if p.search(texto or "")), [])


def de_puntos(puntos):
    r = [PUNTOS[p] for p in dict.fromkeys(puntos) if p in PUNTOS]
    return ([x for x in r if x not in (PUNTOS["7.01"], PUNTOS["8.01"])] or r)[:3]


def adjunto(indice):
    """El comunicado adjunto, buscado en el índice del documento."""
    filas = []
    for f in html.fromstring(traer(indice).content).xpath("//table[contains(@class,'tableFile')]//tr[td]"):
        tipo, a = f.xpath("string(td[4])").strip(), f.xpath("td[3]//a/@href")
        if a and re.match(r"EX-(99(\.0?1)?|1)$", tipo) and a[0].startswith("/Archives/"):
            filas.append((tipo, "https://www.sec.gov" + a[0]))
    return min(filas)[1] if filas else None


# ---------- operaciones de los directivos (formularios 3, 4, 5 y 144) ----------
# código de la operación -> (frase, orden). Los que no están acá se cuentan como «otro movimiento»
HIZO = {
    "PA": ("compró {}", 0), "SD": ("vendió {}", 1), "DD": ("devolvió {} a la empresa", 2), "UD": ("entregó {} en una oferta de compra", 2),
    "CD": ("convirtió {} a otra clase", 4), "CA": ("recibió {} al convertir otra clase", 4),
    "GD": ("donó {}", 3), "GA": ("recibió {} por una donación", 4), "WA": ("heredó {}", 4),
    "AA": ("recibió {} como parte de su pago", 5), "MA": ("recibió {} por opciones o premios", 6), "FD": ("entregó {} para pagar impuestos", 7),
}
PUESTOS = [(re.compile(p, re.I), n) for p, n in (
    # solo si no dice nada más: «CEO CCB» es quien dirige una división del banco, no la empresa
    (r"^((chairman|president|board|of the|and|&|director|co-?founder|[,.]|\s)*(CEO|chief executive( officer)?)[\s,.&]*(and )?(president|chairman|director)?)$", "director ejecutivo (CEO)"),
    (r"^((executive|senior|EVP|SVP|vice president|and|&|[,.]|\s)*(CFO|chief financial( officer)?)[\s.]*)$", "director financiero (CFO)"),
    (r"^((president|EVP|SVP|executive vice president|and|&|[,.]|\s)*(COO|chief operating( officer)?)[\s.]*)$", "director de operaciones (COO)"), (r"general counsel|chief legal", "responsable legal"),
    (r"accounting", "responsable contable"),
)]


def numero(v, dec=0):
    return f"{v:,.{dec}f}".translate(str.maketrans(",.", ".,"))


def plata(v):
    return f"US$ {numero(v / 1e6, 1)} millones" if v >= 1e6 else f"US$ {numero(v)}"


def cantidad(n, titulo):
    if re.search(r"deposit[ao]ry|\bADS|\bADR", titulo, re.I):
        return f"{numero(n)} ADR"
    return f"{numero(n)} {'acción' if n == 1 else 'acciones'}" if re.search(r"stock|share|common|ordinary|accion|^[A-Z]{4}\d{1,2}$", titulo, re.I) else f"{numero(n)} títulos"


def leer_operacion(d):
    url = re.sub(r"/xsl[^/]+/", "/", d["url"])
    if not url.endswith(".xml"):
        return {}
    e = etree.fromstring(traer(url).content, etree.XMLParser(resolve_entities=False, no_network=True, recover=True))

    def lee(nombre, en=e):
        return next((" ".join("".join(x.itertext()).split()) for x in en.iter("{*}" + nombre)), "")

    def valor(nombre, en):
        try:
            return float(lee(nombre, en).replace(",", ""))
        except ValueError:
            return None

    # la SEC también lista en cada empresa lo que ella informa como dueña de otras
    if lee("issuerCik").strip().lstrip("0") not in ("", str(d["_cik"])):
        return {"ajeno": True}
    si = lambda n: lee(n).lower() in ("1", "true")
    if d["tipo"].startswith("144"):
        n, v = valor("noOfUnitsSold", e), valor("aggregateMarketValue", e)
        puesto = {"officer": "directivo", "director": "director", "affiliate": "vinculado a la empresa", "10% stockholder": "accionista con más del 10%"}.get(lee("relationshipToIssuer").lower(), "")
        return {"quien": ", ".join(x for x in (lee("nameOfPersonForWhoseAccountTheSecuritiesAreToBeSold"), puesto) if x),
                "temas": [f"avisó que puede vender {cantidad(n, lee('securitiesClassTitle'))}" + (f", unos {plata(v)}" if v else "")] if n else []}

    titulo = lee("officerTitle")
    if re.search("remark", titulo, re.I) and 0 < len(lee("remarks")) < 80:
        titulo = lee("remarks")
    puesto = next((n for p, n in PUESTOS if p.search(titulo)), None if re.search("remark|^$", titulo, re.I) else titulo)
    puesto = puesto or ("directivo" if si("isOfficer") else "director" if si("isDirector") else "accionista con más del 10%" if si("isTenPercentOwner") else "")
    varios = len(list(e.iter("{*}reportingOwner"))) > 1
    r = {"quien": ", ".join(x for x in (lee("rptOwnerName") + (" y otros" if varios else ""), puesto) if x)}

    juntas, fechas = {}, []
    # una clase de acciones que se puede convertir en otra se informa en la tabla de las opciones
    propias = [x for x in e.iter("{*}derivativeTransaction") if lee("transactionCode", x) in ("P", "S", "G") and re.search(r"class \w+ (common|ordinary)", lee("securityTitle", x), re.I)]
    for x in [*e.iter("{*}nonDerivativeTransaction"), *propias]:
        n = valor("transactionShares", x)
        if not n:
            continue
        k = lee("transactionCode", x) + lee("transactionAcquiredDisposedCode", x)
        clase = lee("securityTitle", x)
        g = juntas.setdefault((k if k in HIZO else "", cantidad(2, clase).split()[-1]), {"n": 0, "pago": 0, "clase": clase})
        g["n"] += n
        precio = valor("transactionPricePerShare", x)
        g["pago"] = g["pago"] + n * precio if precio and g["pago"] is not None else None
        fechas.append(lee("transactionDate", x)[:10])
    frases = []
    for (k, _), g in sorted(juntas.items(), key=lambda x: HIZO.get(x[0][0], ("", 8))[1]):
        f = HIZO.get(k, ("hizo otro movimiento con {}", 8))[0].format(cantidad(g["n"], g["clase"]))
        if k in ("PA", "SD") and g["pago"]:
            f += f" por {plata(g['pago'])}, a US$ {numero(g['pago'] / g['n'], 2)} cada {'una' if 'acci' in f else 'uno'}"
        frases.append(f)
    premios = [x for x in e.iter("{*}derivativeTransaction") if lee("transactionCode", x) == "A"]
    if premios:
        frases.append("recibió opciones o premios a cobrar en acciones")
    if not frases and any(True for _ in e.iter("{*}derivativeTransaction")):
        frases.append("hizo un movimiento con opciones o premios")
    if not frases:
        tiene, premios = {}, any(True for _ in e.iter("{*}derivativeHolding"))
        for x in e.iter("{*}nonDerivativeHolding"):
            n, clase = valor("sharesOwnedFollowingTransaction", x) or 0, lee("securityTitle", x)
            unidad = cantidad(2, clase).split()[-1]
            tiene[unidad] = (tiene.get(unidad, (0,))[0] + n, clase)
        partes = [cantidad(n, clase) for n, clase in tiene.values() if n]
        if partes:
            frases.append("declaró que tiene " + " y ".join(partes))
        elif premios:
            frases.append("declaró sus opciones o premios a cobrar en acciones")
        elif d["tipo"].startswith("3"):
            frases.append("declaró que no tiene acciones")
    r["temas"] = frases[:1]
    if frases[1:]:
        r["ademas"] = ", ".join(frases[1:])
    fechas = sorted(f for f in fechas if re.fullmatch(r"\d{4}-\d\d-\d\d", f))
    if fechas:
        r["del"], r["al"] = fechas[0], fechas[-1]
    if {k for k, _ in juntas} & {"PA", "SD"}:
        if si("aff10b5One"):
            r["nota"] = "Programada de antemano"
        elif re.search(r"purchase plan|\bESPP\b", " ".join(" ".join(x.itertext()) for x in e.iter("{*}footnote")), re.I) and "PA" in {k for k, _ in juntas}:
            r["nota"] = "Por un plan de compra para empleados"
    return r


def temas(d):
    if d["id"] in _temas:
        return _temas[d["id"]]
    propio, anexo = d["_copia"]
    r = {"temas": [], "titulo": None}
    if d["grupo"] == "directivos":
        r = leer_operacion(d) if d.get("_cik") else {}
    else:
        if d.get("_indice"):
            anexo = adjunto(d["_indice"])
            if anexo:
                r["anexo"] = anexo
        if "temas" in d:
            r["temas"] = d["temas"]
        elif d["tipo"].startswith("8-K") and propio:
            r["temas"] = de_puntos(re.findall(r"\bItem\s*(\d\.\d\d)\b", bajar(propio), re.I))
        elif d["tipo"].startswith("6-K"):
            texto = bajar(propio) if propio else ""
            titulo = asunto(sin_formulario(texto)) if texto else None
            if not titulo and anexo:
                titulo = asunto(bajar(anexo))
            r.update(temas=motivo(titulo), titulo=titulo)
            if not titulo and re.search(r"EBITDA|net (income|result|profit)", texto[:4000], re.I):
                r["temas"] = ["resultados del período"]
    _temas[d["id"]] = r
    return r


def motivos(s, ids):
    """De qué se trata cada documento que se está viendo. Lo que falla queda afuera y se vuelve a pedir."""
    pedidos = [d for d in guardados(s)[1]["docs"] if d["id"] in ids and (falta(d) or d["id"] in _temas)][:25]

    def uno(d):
        try:
            return d["id"], temas(d)
        except Exception as e:
            print("SEC:", d["url"], repr(e)[:120], flush=True)
            return d["id"], None

    with ThreadPoolExecutor(6) as p:
        return {i: t for i, t in p.map(uno, pedidos) if t is not None}
