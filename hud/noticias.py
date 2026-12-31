"""Noticias en tiempo real: consulta los canales públicos (RSS) de unos 55 medios, junta las repetidas y las etiqueta.

De cada nota se guarda el título, el enlace y las etiquetas; se lee en el sitio del medio. Cada canal se consulta cada
1 a 5 minutos, y solo se baja si cambió. Se eligieron medios que ofrecen RSS y cuyo robots.txt no prohíbe consultarlo
(revisado el 24/12/2026). Las reglas de las etiquetas están en etiquetas.py.
"""
import hashlib
import html
import json
import re
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

import etiquetas as et
import seguidas

RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-noticias.json"
GUARDAR = 72 * 3600  # cuánto queda una noticia
TOPE = 3000

ARC = "/arc/outboundfeeds/rss/"
# medio | cada cuántos segundos | idioma | país que cubre (con ~: el más probable cuando la nota no nombra ninguno) |
# sector, si es especializado, o «todo» si el canal no es solo de economía | canal
MEDIOS = [tuple(p.strip() for p in l.split("|")) for l in f"""
Ámbito | 60 | es | ar | | https://www.ambito.com/rss/pages/economia.xml
Ámbito | 60 | es | ar | | https://www.ambito.com/rss/pages/finanzas.xml
Ámbito | 180 | es | ar | | https://www.ambito.com/rss/pages/negocios.xml
Infobae | 60 | es | ar | | https://www.infobae.com{ARC}category/economia/?outputType=xml
Infobae | 120 | es | | todo | https://www.infobae.com{ARC}category/america/mundo/?outputType=xml
La Nación | 60 | es | ar | | https://www.lanacion.com.ar{ARC}category/economia/?outputType=xml
Clarín | 120 | es | ar | | https://www.clarin.com/rss/economia/
El Cronista | 90 | es | ar | todo | https://www.cronista.com{ARC}?outputType=xml
Perfil | 300 | es | ar | | https://www.perfil.com/feed/economia
TN | 120 | es | ar | | https://tn.com.ar{ARC}category/economia/?outputType=xml
Bichos de Campo | 300 | es | ar | ali | https://bichosdecampo.com/feed/
Infocampo | 300 | es | ar | ali | https://www.infocampo.com.ar/feed/
EconoJournal | 300 | es | ar | ene | https://econojournal.com.ar/feed/
Bloomberg Línea | 90 | es | |  | https://www.bloomberglinea.com{ARC}?outputType=xml
El Financiero | 120 | es | mx | todo | https://www.elfinanciero.com.mx{ARC}?outputType=xml
Expansión México | 300 | es | mx | | https://expansion.mx/rss/economia
Diario Financiero | 180 | es | cl | todo | https://www.df.cl/noticias/site/list/port/rss.xml
La Tercera | 180 | es | cl | | https://www.latercera.com{ARC}category/pulso/?outputType=xml
La República | 120 | es | co | | https://www.larepublica.co/rss/finanzas
Portafolio | 120 | es | co | | https://www.portafolio.co/rss/economia.xml
Gestión | 180 | es | pe | todo | https://gestion.pe{ARC}?outputType=xml
Primicias | 300 | es | ec | | https://www.primicias.ec/rss/economia.xml
InfoMoney | 180 | pt | br | | https://www.infomoney.com.br/feed/
G1 | 300 | pt | br | | https://g1.globo.com/rss/g1/economia/
Agência Brasil | 180 | pt | br | | https://agenciabrasil.ebc.com.br/rss/economia/feed.xml
Europa Press | 120 | es | es | | https://www.europapress.es/rss/rss.aspx?ch=00136
Expansión | 90 | es | es | fin | https://e00-expansion.uecdn.es/rss/mercados.xml
Expansión | 120 | es | es | | https://e00-expansion.uecdn.es/rss/empresas.xml
Expansión | 120 | es | es | mac | https://e00-expansion.uecdn.es/rss/economia.xml
El Mundo | 180 | es | es | | https://e00-elmundo.uecdn.es/elmundo/rss/economia.xml
La Vanguardia | 300 | es | es | | https://www.lavanguardia.com/rss/economia.xml
Euronews | 180 | es | |  | https://es.euronews.com/rss?level=vertical&name=business
El Periódico de la Energía | 300 | es | es~ | ene | https://elperiodicodelaenergia.com/feed/
Efeagro | 300 | es | es | ali | https://efeagro.com/feed/
BBC Mundo | 120 | es | | todo | https://feeds.bbci.co.uk/mundo/rss.xml
DW | 120 | es | | todo | https://rss.dw.com/rdf/rss-sp-all
France 24 | 180 | es | | todo | https://www.france24.com/es/rss
Noticias ONU | 300 | es | | todo | https://news.un.org/feed/subscribe/es/news/all/rss.xml
FXStreet | 90 | es | | fin | https://www.fxstreet.es/rss/news
Hipertextual | 300 | es | | tec | https://hipertextual.com/feed
Cointelegraph | 180 | es | | cri | https://es.cointelegraph.com/rss
CriptoNoticias | 180 | es | | cri | https://www.criptonoticias.com/feed/
InvestingLive | 60 | en | | fin | https://investinglive.com/feed/
BBC | 120 | en | gb~ | | https://feeds.bbci.co.uk/news/business/rss.xml
The Guardian | 120 | en | gb~ | | https://www.theguardian.com/uk/business/rss
New York Times | 300 | en | us | | https://rss.nytimes.com/services/xml/rss/nyt/Business.xml
Financial Times | 120 | en | gb~ | | https://www.ft.com/rss/home
Al Jazeera | 180 | en | | todo | https://www.aljazeera.com/xml/rss/all.xml
TechCrunch | 300 | en | us~ | tec | https://techcrunch.com/feed/
OilPrice | 300 | en | | ene | https://oilprice.com/rss/main
Food Dive | 600 | en | us | ali | https://www.fooddive.com/feeds/news/
Reserva Federal | 120 | en | us | fin | https://www.federalreserve.gov/feeds/press_all.xml
SEC | 300 | en | us | fin | https://www.sec.gov/news/pressreleases.rss
Banco Central Europeo | 120 | en | | fin | https://www.ecb.europa.eu/rss/press.html
Banco de Inglaterra | 300 | en | gb | fin | https://www.bankofengland.co.uk/rss/news
South China Morning Post | 180 | en | hk~ | | https://www.scmp.com/rss/92/feed
CNA | 180 | en | sg~ | | https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6936
The Straits Times | 180 | en | sg~ | | https://www.straitstimes.com/news/business/rss.xml
Yonhap | 180 | en | kr | todo | https://en.yna.co.kr/RSS/news.xml
The Economic Times | 180 | en | in | | https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms
Business Line | 300 | en | in | | https://www.thehindubusinessline.com/markets/feeder/default.rss
Gulf News | 300 | en | ae~ | todo | https://gulfnews.com/feed
Nairametrics | 300 | en | ng | | https://nairametrics.com/feed/
Africanews | 600 | en | | todo | https://www.africanews.com/feed/rss?themes=business
allAfrica | 300 | en | |  | https://allafrica.com/tools/headlines/rdf/business/headlines.rdf
RNZ | 600 | en | nz | | https://www.rnz.co.nz/rss/business.xml
Sydney Morning Herald | 300 | en | au | | https://www.smh.com.au/rss/business.xml
""".strip().split("\n")]

# algunos medios separan las notas por país o tema en la dirección
SECCIONES = {"espana": "es", "usa": "us", "estados-unidos": "us", "mexico": "mx", "colombia": "co", "peru": "pe", "uruguay": "uy", "venezuela": "ve", "chile": "cl"}
AJENAS = {"deportes", "mix", "estilo-de-vida", "food-and-drink", "podcast", "horoscopo", "espectaculos", "teleshow", "saude", "entretenimiento", "sports", "lifestyle", "style"}

sesion = requests.Session()
sesion.headers["User-Agent"] = "hud-mercado/1.0"
sesion.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=16))

candado = threading.Lock()
notas = {}      # id -> noticia
enlaces = {}    # enlace -> id de la noticia que lo contiene
version = 0     # sube con cada noticia nueva o cambiada
arranque = f"{time.time():.0f}"  # cambia al reabrir Noobinal: las versiones empiezan de nuevo
mirada = time.time()  # última vez que alguien tuvo abierta la sección
SIN_MIRAR = 600       # sin nadie mirando, cada canal se consulta cada 10 minutos
canales = {}    # canal -> {"ok", "error", "sello", "proxima", "fallas"}

VACIAS = set("""para como pero sobre desde hasta entre tras ante bajo segun contra este esta estos estas esto ese esa sus una unos unas del los las por con sin que cual quien
donde cuando mas menos muy tambien solo todo toda todos todas otro otra ser son fue sera han hay sino the and for with from that this these those into over after amid says said say will
would could its his her their has have had are was were been but not you your what when how why who than then more most new year years anos hoy ayer ante dice""".split())


def texto(e):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", "".join(e.itertext()))).split()) if e is not None else ""


def cuando(t):
    try:
        d = parsedate_to_datetime(t)
    except (ValueError, TypeError, IndexError):
        d = datetime.fromisoformat(t.strip().replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def limpiar(url):
    """El enlace sin las marcas de seguimiento, para reconocer la misma nota en dos canales."""
    p = urlsplit(url.strip())
    if p.scheme not in ("http", "https"):
        return ""
    q = [(k, v) for k, v in parse_qsl(p.query) if not re.match(r"utm_|at_|traffic_source|ref$|cmp$", k)]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ""))


def leer(contenido):
    """Las notas de un canal: título, enlace, hora y resumen con sus categorías."""
    salida = []
    for e in ET.fromstring(contenido).iter():
        if e.tag.split("}")[-1] not in ("item", "entry"):
            continue
        c, categorias = {}, []
        for h in e:
            n = h.tag.split("}")[-1]
            if n == "category":
                categorias.append(h.get("term") or h.text or "")
            elif n == "link" and h.get("href"):
                c.setdefault("link", h.get("href"))
            elif n in ("title", "link", "pubDate", "date", "published", "updated", "description", "summary"):
                c.setdefault(n, texto(h))
        fecha = c.get("pubDate") or c.get("date") or c.get("published") or c.get("updated")
        try:
            t = cuando(fecha)
        except (ValueError, TypeError, AttributeError):
            continue  # sin hora no se sabe si es de ahora
        url = limpiar(c.get("link", ""))
        if url and c.get("title"):
            salida.append((c["title"][:260], url, t, (c.get("description") or c.get("summary") or "")[:500] + " " + ", ".join(categorias)[:200]))
    return salida


PAIS_LARGO = [(re.compile(p), c) for p, c in ((r"estados unidos|ee\.? ?uu\.?|\bus\b|\bu\.s\.|\beua\b", "eeuu"), (r"union europea", "ue"), (r"reino unido|\buk\b", "gbr"), (r"banco central|\bbcra\b", "bcra"))]


def raices(titulo):
    """Las palabras con peso del título, recortadas para igualar variantes."""
    t = et.plano(titulo)
    for p, c in PAIS_LARGO:
        t = p.sub(c, t)
    return {p[:6] for p in re.findall(r"[a-z0-9]{3,}", t) if p not in VACIAS}


def etiquetar(n):
    """Pone las etiquetas. Devuelve falso si no es del tema."""
    t, r = et.plano(n["titulo"]), et.plano(n["resumen"])
    camino = urlsplit(n["url"]).path.split("/")[1:4]
    general = n["propio"] == "todo"
    s = et.sectores(t, r, "" if general else n["propio"], n["titulo"])
    if AJENAS & set(camino) or et.ajena(t, s, n["titulo"], general):
        return False
    local = next((SECCIONES[c] for c in camino if c in SECCIONES), None)
    if n["medio"] == "El Cronista" and "en" in camino:
        local = "us"  # su sección en inglés trata de Estados Unidos
    casa = n["local"][:2] if n["local"].endswith("~") else None
    paises, zonas, mundo = et.zonas(n["titulo"], n["resumen"], t, r, n["idioma"], local or ("" if casa else n["local"]), casa)
    if s[0] == "cri" and not paises and not zonas:
        mundo = True  # las criptomonedas no son de ningún país
    n["sectores"], n["paises"], n["zonas"], n["mundo"] = s, paises, zonas, mundo
    medios = {n["medio"]} | {o["medio"] for o in n["otros"]}
    n["nivel"], n["motivos"] = et.importancia(t, r, n["titulo"], n["idioma"], paises, mundo, len(medios))
    return True


def misma(a, b):
    """Si dos títulos cuentan lo mismo: comparten la mayoría de las palabras con peso."""
    comunes = len(a & b)
    return comunes >= 4 and comunes / min(len(a), len(b)) >= .6 and comunes / len(a | b) >= .4


def sumar(medio, idioma, local, propio, titulo, url, t, resumen):
    """Agrega una nota, o la suma como otro medio de una que ya estaba. Se llama con el candado tomado."""
    global version
    if url in enlaces:
        return
    ahora = time.time()
    t = min(t, ahora)
    if t < ahora - GUARDAR:
        return
    r = raices(titulo)
    for n in notas.values():
        if n["idioma"] == idioma and abs(n["t"] - t) < 24 * 3600 and misma(r, n["raices"]):
            enlaces[url] = n["id"]
            if medio != n["medio"] and all(o["medio"] != medio for o in n["otros"]):
                n["otros"].append({"medio": medio, "url": url})
                etiquetar(n)
                version += 1
                n["v"] = version
            return
    n = {"id": hashlib.md5(url.encode()).hexdigest()[:12], "t": t, "titulo": titulo, "url": url, "medio": medio, "idioma": idioma,
         "local": local, "propio": propio, "resumen": resumen, "otros": [], "raices": r}
    enlaces[url] = n["id"]
    if etiquetar(n):
        version += 1
        n["v"] = version
        notas[n["id"]] = n


def podar():
    limite = time.time() - GUARDAR
    viejas = [k for k, n in notas.items() if n["t"] < limite]
    viejas += sorted((k for k in notas if k not in viejas), key=lambda k: -notas[k]["t"])[TOPE:]
    for k in viejas:
        del notas[k]


def consultar(m):
    medio, cada, idioma, local, propio, url = m
    c = canales[url]
    try:
        cab = {}
        for origen, pedido in (("ETag", "If-None-Match"), ("Last-Modified", "If-Modified-Since")):
            if c["sello"].get(origen):
                cab[pedido] = c["sello"][origen]
        r = sesion.get(url, headers=cab, timeout=(8, 20))
        if r.status_code != 304:
            r.raise_for_status()
            leidas = leer(r.content)
            if not leidas:
                raise ValueError("vino vacío")
            with candado:
                for x in sorted(leidas, key=lambda x: x[2]):
                    sumar(medio, idioma, local, propio, *x)
            c["sello"] = {k: r.headers.get(k) for k in ("ETag", "Last-Modified")}
        pide = re.search(r"max-age=(\d+)", r.headers.get("Cache-Control", ""))  # el ritmo que pide el sitio
        c.update(ok=time.time(), error="", fallas=0)
        espera = max(int(cada), min(int(pide[1]), 600) if pide else 0)
    except Exception as e:
        c.update(error=repr(e)[:160], fallas=c["fallas"] + 1)
        espera = min(int(cada) * 2 ** c["fallas"], 1800)
    c["proxima"] = time.time() + espera


def recordar():
    with candado:
        podar()
        d = [{k: v for k, v in n.items() if k != "raices"} for n in notas.values()]
    temporal = RECUERDO.with_suffix(".tmp")
    temporal.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    temporal.replace(RECUERDO)


def cargar_recuerdo():
    """Lo de la última vez, para no arrancar vacío. Se vuelve a etiquetar por si cambiaron las reglas."""
    global version
    try:
        for n in json.loads(RECUERDO.read_text(encoding="utf-8")):
            if n["t"] < time.time() - GUARDAR:
                continue
            n["raices"] = raices(n["titulo"])
            for u in [n["url"], *(o["url"] for o in n["otros"])]:
                enlaces[u] = n["id"]
            if etiquetar(n):
                version += 1
                n["v"] = version
                notas[n["id"]] = n
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"No pude leer las noticias guardadas ({e!r}): empiezo de nuevo.")


def seguir():
    """Consulta para siempre cada canal a su ritmo."""
    for m in MEDIOS:
        canales[m[5]] = {"medio": m[0], "ok": 0, "error": "", "sello": {}, "proxima": 0, "fallas": 0}
    with candado:
        cargar_recuerdo()
    guardado = time.time()
    with ThreadPoolExecutor(12) as obreros:
        while True:
            ahora = time.time()
            for m in MEDIOS:
                c = canales[m[5]]
                if c["proxima"] <= ahora and (ahora - mirada < 300 or ahora - c["ok"] > SIN_MIRAR):
                    c["proxima"] = float("inf")  # en curso
                    obreros.submit(consultar, m)
            if ahora - guardado > 120:
                guardado = ahora
                try:
                    recordar()
                except OSError as e:
                    print(f"No pude guardar las noticias: {e!r}")
            time.sleep(1)


mias = {}        # id -> [[símbolo, nombre]]: las empresas del usuario que nombra el título
de_quien = None  # para qué lista de empresas se armó


def marcar_mias():
    """Marca las notas que nombran a una empresa del usuario. Si cambió la lista se rehace todo. Devuelve qué lista es."""
    global mias, de_quien
    lista = tuple((x["s"], x["nombre"]) for x in seguidas.lista())
    if lista != de_quien:
        mias, de_quien = {}, lista
    formas, nuevas = seguidas.formas() if lista else [], mias
    with candado:
        faltan = [(k, n["titulo"]) for k, n in notas.items() if k not in nuevas]
    for k, titulo in faltan:
        t = seguidas.sin_tildes(titulo)
        nuevas[k] = [[s, nombre] for s, nombre, f in formas if f.search(t)]
    return hashlib.md5(repr(lista).encode()).hexdigest()[:8]


PUBLICO = ("id", "v", "t", "titulo", "url", "medio", "idioma", "sectores", "paises", "zonas", "mundo", "nivel", "motivos", "otros")


def desde(v):
    """Las noticias nuevas o cambiadas después de la versión `v`, y la versión actual."""
    with candado:
        return [{k: n[k] for k in PUBLICO} | {"mias": mias.get(n["id"], [])} for n in notas.values() if n["v"] > v], version


def estado():
    ahora, por_medio = time.time(), {}
    for c in list(canales.values()):
        por_medio.setdefault(c["medio"], []).append(bool(c["ok"]) and ahora - c["ok"] < 1900)
    ultimas = [c["ok"] for c in list(canales.values()) if c["ok"]]
    return {"hace": round(ahora - max(ultimas)) if ultimas else None, "medios": len(por_medio), "bien": sum(any(x) for x in por_medio.values()),
            "caidos": sorted(k for k, x in por_medio.items() if not any(x))}


def pedido(v, de):
    """Lo que falta desde la versión `v` de la página, o todo si Noobinal se reabrió."""
    global mirada
    mirada = time.time()
    clave = f"{arranque}-{marcar_mias()}"  # si cambia la lista de empresas, la página vuelve a pedir todo
    if v and de == clave:
        lista, v = desde(v)
        return {"notas": lista, "v": v, "estado": estado()}
    lista, v = desde(0)
    return {"notas": lista, "v": v, "arranque": clave, "estado": estado(), "sectores": et.SECTORES, "continentes": et.CONTINENTES,
            "paises": {k: p[:2] for k, p in et.PAISES.items()}}
