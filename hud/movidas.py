"""Qué se mueve y por qué: las acciones que se movieron más de lo habitual y qué pasó al mismo tiempo.

Primero van las empresas del usuario; después, las que más se movieron del resto (S&P 500 y las listas de Noobinal).
Para cada una se junta lo que haya pasado entre el cierre anterior y el de la rueda: balance, cambio de recomendación,
aviso a la SEC, noticia que la nombra, corte de dividendo, y si se movieron igual su sector o su mercado.
Son hechos que coinciden en el tiempo con el movimiento; Noobinal no puede saber si son la causa, y la pantalla lo aclara.
Si no hay ninguno se dice «sin motivo claro»: no se inventa uno.

La parte «Volumen inusual» usa lo mismo para las que se operan mucho más que de costumbre (volumen.py).

Fuentes: Yahoo Finance (precios, analistas, noticias por empresa), la SEC (sec.py), la Agenda y las Noticias de Noobinal.
"""
import csv
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from statistics import median
from textwrap import shorten

import yfinance as yf
from yfinance.data import YfData

import agenda
import fichas
import noticias
import sec
import seguidas
import volumen

vivos = {}  # los precios de Noobinal, que servidor.py mantiene al día: valen más que los de Yahoo
RESTO, TOPE_MIAS = 15, 80

INDICES = {"us": ("^GSPC", "el S&P 500"), "ar": ("^MERV", "el Merval"), "br": ("^BVSP", "el Bovespa"), "mx": ("^MXX", "el IPC de México"), "ca": ("^GSPTSE", "el TSX de Canadá"),
           "eu": ("^STOXX50E", "el Euro Stoxx 50"), "de": ("^GDAXI", "el DAX"), "fr": ("^FCHI", "el CAC 40"), "es": ("^IBEX", "el IBEX 35"), "it": ("FTSEMIB.MI", "el FTSE MIB"),
           "gb": ("^FTSE", "el FTSE 100"), "nl": ("^AEX", "el AEX"), "ch": ("^SSMI", "el SMI"), "se": ("^OMXS30", "el OMX 30"), "dk": ("^OMXC25", "el OMX 25"), "jp": ("^N225", "el Nikkei 225"),
           "kr": ("^KS11", "el KOSPI"), "tw": ("^TWII", "el Taiex"), "in": ("^NSEI", "el Nifty 50"), "au": ("^AXJO", "el ASX 200")}
SECTORES = {"Technology": "tecnología", "Industrials": "industria", "Financial Services": "servicios financieros", "Healthcare": "salud", "Consumer Cyclical": "consumo cíclico",
            "Consumer Defensive": "consumo básico", "Real Estate": "inmobiliario", "Utilities": "servicios públicos", "Communication Services": "comunicaciones", "Energy": "energía", "Basic Materials": "materiales básicos"}
RUBROS = {  # industrias con cinco empresas o más en el S&P 500; de las otras se compara con el sector
    "Utilities - Regulated Electric": "distribución eléctrica", "Specialty Industrial Machinery": "maquinaria industrial", "Software - Infrastructure": "software de infraestructura",
    "Software - Application": "software de aplicaciones", "Semiconductors": "semiconductores", "Asset Management": "administración de inversiones", "Aerospace & Defense": "aeroespacial y defensa",
    "Diagnostics & Research": "diagnóstico e investigación médica", "Medical Devices": "equipos médicos", "Drug Manufacturers - General": "laboratorios", "Information Technology Services": "servicios informáticos",
    "Specialty Chemicals": "químicas", "Oil & Gas E&P": "extracción de petróleo y gas", "Financial Data & Stock Exchanges": "bolsas y datos financieros", "Banks - Regional": "bancos regionales",
    "Entertainment": "entretenimiento", "Medical Instruments & Supplies": "insumos médicos", "Insurance - Property & Casualty": "seguros patrimoniales", "Computer Hardware": "equipos de computación",
    "Travel Services": "viajes", "Packaging & Containers": "envases", "Credit Services": "tarjetas y crédito", "Insurance Brokers": "corredores de seguros", "Telecom Services": "telecomunicaciones",
    "Integrated Freight & Logistics": "transporte y logística", "Healthcare Plans": "seguros de salud", "Restaurants": "restaurantes", "Household & Personal Products": "productos para el hogar",
    "Communication Equipment": "equipos de comunicación", "Scientific & Technical Instruments": "instrumentos de medición", "Electronic Components": "componentes electrónicos",
    "Semiconductor Equipment & Materials": "equipos para fabricar chips", "Banks - Diversified": "grandes bancos", "Specialty Retail": "comercios especializados", "Building Products & Equipment": "materiales de construcción",
    "Capital Markets": "bancos de inversión", "Discount Stores": "tiendas de descuento", "REIT - Retail": "inmobiliarias de locales", "REIT - Residential": "inmobiliarias de viviendas", "REIT - Specialty": "inmobiliarias especializadas",
    "Packaged Foods": "alimentos envasados"}
NOTAS = [("comprar", re.compile(r"^(strong |conviction |speculative )?buy$|outperform|overweight|accumulate|^add$|^positive$|top pick", re.I)),
         ("mantener", re.compile(r"hold|neutral|equal|market perform|sector perform|sector weight|peer perform|in-?line|perform$|mixed", re.I)),
         ("vender", re.compile(r"sell|underweight|underperform|reduce|negative", re.I))]

candado = threading.Lock()
memoria = {}  # lo que tarda en cambiar, con su propio vencimiento


def recordar(clave, vale, hacer):
    g = memoria.get(clave)
    if g and time.time() - g[0] < vale:
        return g[1]
    dato = hacer()
    memoria[clave] = (time.time(), dato)
    if len(memoria) > 4000:
        for k in sorted(memoria, key=lambda k: memoria[k][0])[:1000]:
            memoria.pop(k, None)
    return dato


def numero(v, dec=2):
    return f"{abs(v):,.{dec}f}".translate(str.maketrans(",.", ".,"))


def con_signo(v, dec=1):
    return ("+" if v > 0 else "−" if v < 0 else "") + numero(v, dec) + "%"


def plata(v, moneda):
    return ("−" if v < 0 else "") + {"USD": "US$", "ARS": "$", "EUR": "€", "GBP": "£", "BRL": "R$"}.get(moneda, moneda) + " " + numero(v)


def cuando(dia):
    a, m, d = dia.split("-")
    return f"{int(d)}/{int(m)}"


# ---------- precios ----------

def sectores():
    """{símbolo: (sector, industria)} de las empresas del S&P 500."""
    def leer():
        try:
            with agenda.SP500.open(encoding="utf-8") as f:
                return {x["ticker"]: (x["sector"], x["industry"]) for x in csv.DictReader(f) if x["sector"]}
        except (OSError, KeyError):
            return {}
    return recordar(("sectores",), 86400, leer)


def cotizar():
    """La cotización de Yahoo de todas las empresas conocidas y de los índices de sus países."""
    def traer():
        pedir, r = [*agenda.conocidas(), *(s for s, _ in INDICES.values() if s != "^MERV")], {}

        def tanda(l):
            return YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(l)})["quoteResponse"]["result"]
        with ThreadPoolExecutor(3) as p:
            for l in p.map(tanda, [pedir[i:i + 200] for i in range(0, len(pedir), 200)]):
                r |= {x["symbol"]: x for x in l if x.get("regularMarketPrice") is not None}
        if len(r) < len(pedir) / 2:
            raise RuntimeError("Yahoo devolvió pocas cotizaciones")
        return r
    with candado_precios:
        return recordar(("cotizaciones",), 60, traer)


candado_precios = threading.Lock()


def rueda(q):
    """El día de la última rueda, en la hora de esa bolsa, y si sigue abierta."""
    huso = timezone(timedelta(milliseconds=q.get("gmtOffSetMilliseconds") or 0))
    return datetime.fromtimestamp(q.get("regularMarketTime") or 0, huso), q.get("marketState") == "REGULAR"


def historias(simbolos):
    """Cierres diarios de tres meses: cuánto se mueve cada acción un día común y cuál fue la rueda anterior."""
    faltan = [s for s in simbolos if time.time() - memoria.get(("cierres", s), (0,))[0] > 6 * 3600]

    def tanda(l):
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/spark", params={"symbols": ",".join(l), "range": "3mo", "interval": "1d"})
        for x in r["spark"]["result"]:
            d = x["response"][0]
            precios = [(t, c) for t, c in zip(d.get("timestamp") or [], d["indicators"]["quote"][0].get("close") or []) if c]
            memoria["cierres", x["symbol"]] = (time.time(), (precios, d["meta"].get("gmtoffset") or 0))
    with ThreadPoolExecutor(3) as p:
        for f in [p.submit(tanda, faltan[i:i + 20]) for i in range(0, len(faltan), 20)]:
            try:
                f.result()
            except Exception as e:  # sin esto falta el «lo habitual», nada más
                print("Movidas: sin historia de precios:", repr(e)[:120], flush=True)


def habitual(s, dia):
    """(movimiento típico de un día en %, día de la rueda anterior)"""
    precios, huso = memoria.get(("cierres", s), (0, ([], 0)))[1]
    dias = [((datetime.fromtimestamp(t, timezone.utc) + timedelta(seconds=huso)).date().isoformat(), c) for t, c in precios]
    antes = [x for x in dias if x[0] < dia]
    cambios = [abs(b[1] / a[1] - 1) * 100 for a, b in zip(antes, antes[1:])]
    previo = antes[-1][0] if antes else (datetime.fromisoformat(dia) - timedelta(days=1)).date().isoformat()
    return (median(cambios) if len(cambios) >= 20 else None), previo


# ---------- lo que pasó ----------

def analistas(s):
    """Estimaciones, recomendaciones y balances contra lo esperado, según Yahoo. Lo usa también vale.py."""
    def traer():
        r = YfData().get_raw_json("https://query2.finance.yahoo.com/v10/finance/quoteSummary/" + s,
                                  params={"modules": "earningsTrend,earningsHistory,upgradeDowngradeHistory,calendarEvents,defaultKeyStatistics,financialData"})
        return (r["quoteSummary"]["result"] or [{}])[0]
    return recordar(("analistas", s), 3600, traer)


def crudo(d, *camino):
    for c in camino:
        d = (d or {}).get(c)
    return d.get("raw") if isinstance(d, dict) else d


def nota(t):
    return next((n for n, p in NOTAS if p.search(t or "")), None)


def de_balance(s, nombre, dia, previo, abierta):
    with agenda.candado:
        filas = [x for l in (agenda.balances.get(s), ) if l for x in l]
    for x in filas:
        if previo <= x["dia"] <= dia and not (x["dia"] == previo and x["momento"] == "antes" and previo != dia):
            tras = x["dia"] == dia and x["momento"] == "despues"  # todavía no pudo mover el precio de la rueda
            if not x["pasada"]:
                if x["dia"] == dia and x["firme"]:
                    return {"tipo": "Balance", "texto": "Presenta su balance hoy" + {"antes": " antes de la apertura", "despues": " después del cierre"}.get(x["momento"], ""), "tras": tras}
                continue
            t = f"Presentó su balance el {cuando(x['dia'])}" + {"antes": " antes de la apertura", "despues": " después del cierre"}.get(x["momento"], "")
            if x["gano"] is not None and x["espera"] is not None and x["moneda"]:
                verbo = "ganó" if x["gano"] >= 0 else "perdió"
                t += f": {verbo} {plata(abs(x['gano']), x['moneda'])} por acción y se esperaba " + ("ganar " if x["espera"] >= 0 else "perder ") + plata(abs(x["espera"]), x["moneda"])
            return {"tipo": "Balance", "texto": t, "tras": tras}


def de_analistas(d, desde, hasta):
    """Cambios de recomendación de la rueda; si no hubo, varios cambios de precio objetivo para el mismo lado."""
    salida, metas = [], {}
    for x in (d.get("upgradeDowngradeHistory") or {}).get("history") or []:
        t = x.get("epochGradeDate") or 0
        if t < desde:
            break  # vienen de la más nueva a la más vieja
        tras = t > hasta
        if x.get("action") in ("up", "down"):
            a, b = nota(x.get("fromGrade")), nota(x.get("toGrade"))
            t = f"{x['firm']} {'subió' if x['action'] == 'up' else 'bajó'} su recomendación" + (f" de {a} a {b}" if a and b and a != b else "")
            salida.append({"tipo": "Analistas", "texto": t, "tras": tras, "lado": 1 if x["action"] == "up" else -1})
        elif x.get("priceTargetAction") in ("Raises", "Lowers"):
            metas.setdefault((x["priceTargetAction"], tras), []).append(x)
    if not salida:
        for (que, tras), l in metas.items():
            if len(l) >= 2:
                salida.append({"tipo": "Analistas", "texto": f"{len(l)} firmas {'subieron' if que == 'Raises' else 'bajaron'} su precio objetivo", "tras": tras, "lado": 1 if que == "Raises" else -1})
    if len(salida) > 2:  # muchas a la vez, por ejemplo después de un balance
        n = {k: sum(x["lado"] == k and not x["tras"] for x in salida) for k in (1, -1)}
        partes = [f"{c} {'firmas' if c > 1 else 'firma'} {('subieron' if c > 1 else 'subió') if k > 0 else ('bajaron' if c > 1 else 'bajó')} su recomendación" for k, c in n.items() if c]
        if partes:
            salida = [{"tipo": "Analistas", "texto": " y ".join(partes), "tras": False, "lado": 1 if n[1] > n[-1] else -1}]
    return salida[:2]


def de_estimaciones(d):
    for x in (d.get("earningsTrend") or {}).get("trend") or []:
        if x.get("period") == "0y":
            hoy, antes = crudo(x, "epsTrend", "current"), crudo(x, "epsTrend", "7daysAgo")
            if hoy and antes and antes > 0 and abs(hoy / antes - 1) >= .03 and x.get("endDate"):
                c = (hoy / antes - 1) * 100
                que = f"la ganancia por acción que esperan para el ejercicio que cierra en {MESES[int(x['endDate'][5:7]) - 1]} de {x['endDate'][:4]}"
                if hoy < 0:
                    return {"tipo": "Estimaciones", "texto": f"En la última semana los analistas pasaron de esperar una ganancia a esperar una pérdida para el ejercicio que cierra en {MESES[int(x['endDate'][5:7]) - 1]} de {x['endDate'][:4]}"}
                return {"tipo": "Estimaciones", "texto": f"En la última semana los analistas {'subieron' if c > 0 else 'bajaron'} {numero(c, 0)}% {que}"}


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def de_dividendo(d, dia, precio):
    t, monto = crudo(d, "calendarEvents", "exDividendDate"), crudo(d, "defaultKeyStatistics", "lastDividendValue")
    if t and monto and precio and datetime.fromtimestamp(t, timezone.utc).date().isoformat() == dia and .004 <= monto / precio < .3:
        return {"tipo": "Dividendo", "texto": f"Desde el {cuando(dia)} se negocia sin el derecho a cobrar el último dividendo, que equivale al {numero(monto / precio * 100, 1)}% del precio", "lado": -1}


def de_sec(s, dia, previo):
    """Avisos de la rueda, y compras o ventas de directivos de la última semana que no estaban programadas."""
    u = sec.simbolo(s)
    if not u:
        return []
    docs = sec.guardados(s)[1]["docs"]
    semana = (datetime.fromisoformat(dia) - timedelta(days=7)).date().isoformat()
    avisos = [x for x in docs if x["grupo"] == "avisos" and previo <= x["fecha"]][:3]
    dirigen = [x for x in docs if x["tipo"] == "4" and semana <= x["fecha"]][:6]
    salida, temas = [], sec.motivos(s, [x["id"] for x in avisos + dirigen]) if avisos or dirigen else {}
    for x in avisos:
        t = sec._temas.get(x["id"]) or temas.get(x["id"]) or {}
        motivo = [m for m in t.get("temas") or [] if m not in ("información para inversores", "otras novedades")]
        titulo = shorten(", ".join(motivo) or re.sub(r"\W+$", "", t.get("titulo") or ""), 150, placeholder="…")
        # sin saber de qué se trata, no explica nada; y dos avisos de lo mismo van una sola vez
        if titulo and not re.match(r"CVM N", titulo) and all(titulo not in h["texto"] for h in salida):
            salida.append({"tipo": "Aviso oficial", "texto": f"Informó a la SEC el {cuando(x['fecha'])}: {titulo}", "url": x["anexo"] or t.get("anexo") or x["url"], "tras": x["fecha"] > dia, "ingles": True})
    for x in dirigen:
        t = sec._temas.get(x["id"]) or temas.get(x["id"]) or {}
        frase = (t.get("temas") or [""])[0]
        if re.match("compró|vendió", frase) and not t.get("nota") and not t.get("ajeno"):
            salida.append({"tipo": "Directivos", "texto": f"{(t.get('quien') or 'Un directivo') + (',' if ',' in (t.get('quien') or '') else '')} {frase}. Se informó el {cuando(x['fecha'])}", "url": x["url"], "ingles": True})
            break
    return salida


ORDEN = {"alta": 0, "media": 1, "baja": 2}
FLOJAS = re.compile(r"\b(to buy|best stocks?|top \d+|\d+ (\w+ ){0,3}stocks|millionaire|if you('d| had)? invested|should you|is it (a good )?time|price prediction|prediction:|better buy|retire|\d+ reasons|vs\.?)\b|where will", re.I)


# sitios que publican notas de relleno todos los días sobre cada acción: no cuentan qué pasó
RELLENO = {"Zacks", "Simply Wall St.", "Motley Fool", "The Motley Fool", "24/7 Wall St.", "Insider Monkey", "StockStory", "TipRanks", "Trefis"}
SUBE = re.compile(r"\b(jump|soar|surg|rall(y|ie)|ris(e|es|ing)\b|climb|gain|best day|spik|pops?\b|higher|sube|subi[oó]|trep|salt[aó]|dispar|avanz|lider|al alza|gana)\w*", re.I)
BAJA = re.compile(r"\b(fall|fell|drop|plung|slump|sink|sank|tumbl|slid|declin|worst day|lower|crash|cae|cayo|cay[oó]|baj[aoó]|hund|desplom|retroced|a la baja|pierde)\w*", re.I)
PESO = re.compile(r"\b(acqui(re|si)|merger|takeover|guidance|outlook|earnings|results|revenue|profit|FDA|approv|lawsuit|sues|probe|investigat|recall|contract|deal|layoffs?|downgrad|upgrad|tariff|bankrupt|resign|steps down"
                  r"|adqui(er|si)|fusi[oó]n|resultados|balance|ganancia|p[eé]rdida|ventas|demanda|juicio|investiga|contrato|acuerdo|despid|renunci|arancel|quiebra|OPA)", re.I)


def de_noticias(s, nombre, desde, hasta, otros, pct):
    """Los titulares de la rueda que nombran a la empresa: los de Noticias de Noobinal y los que Yahoo le asigna.

    «peso» marca los que hablan del movimiento para el mismo lado, o de algo que suele mover una acción."""
    base = sec.simbolo(s) if s.endswith(".BA") else None
    f = seguidas.forma(s, nombre, otros)
    if not f:
        return []
    with noticias.candado:
        propias = [{"t": n["t"], "titulo": n["titulo"], "url": n["url"], "medio": n["medio"], "nivel": n["nivel"], "medios": 1 + len(n["otros"]), "idioma": n["idioma"]} for n in noticias.notas.values() if n["t"] >= desde]
    halladas = [n for n in propias if f.search(seguidas.sin_tildes(n["titulo"]))]
    try:
        for n in recordar(("yahoo", s), 900, lambda: fichas.armar_noticias(yf.Ticker(base or s))):
            t = datetime.fromisoformat(n["fecha"].replace("Z", "+00:00")).timestamp() if n["fecha"] else 0
            if t >= desde and f.search(seguidas.sin_tildes(n["titulo"])) and not FLOJAS.search(n["titulo"]) and n["medio"] not in RELLENO:
                halladas.append({"t": t, "titulo": n["titulo"], "url": n["url"], "medio": n["medio"], "nivel": "media", "medios": 1, "idioma": "en"})
    except Exception as e:
        print("Movidas: sin noticias de Yahoo de", s, repr(e)[:100], flush=True)
    for n in halladas:
        igual, otro = (SUBE, BAJA) if pct > 0 else (BAJA, SUBE)
        cuenta = bool(igual.search(n["titulo"])) and not otro.search(n["titulo"])
        n["tras"] = n["t"] > hasta and not (cuenta and n["t"] < hasta + 18 * 3600)  # la crónica de la rueda sale después del cierre
        n["peso"] = cuenta or bool(PESO.search(n["titulo"]))
    halladas.sort(key=lambda n: (n["tras"], not n["peso"], ORDEN[n["nivel"]], n["idioma"] != "es", -n["medios"], -n["t"]))
    vistas, salida = [], []
    for n in halladas:
        r = noticias.raices(n["titulo"])
        if any(noticias.misma(r, v) for v in vistas):
            continue
        vistas.append(r)
        salida.append({"tipo": "Noticia", "texto": n["titulo"], "url": n["url"], "medio": n["medio"], "tras": n["tras"], "peso": n["peso"], "nivel": n["nivel"], "ingles": n["idioma"] == "en"})
    return salida[:2]


def del_entorno(s, q, pais, dia, cotiza):
    """Si su sector o su mercado se movieron para el mismo lado, y bastante."""
    pct, salida = q["pct"], []
    if abs(pct) < 1:
        return []

    def acompana(v, piso):
        return v is not None and v * pct > 0 and abs(v) >= max(piso, abs(pct) * .4)
    mapa = sectores()
    if s in mapa:
        for k, nombres in ((1, RUBROS), (0, SECTORES)):
            grupo = [cotiza[o]["regularMarketChangePercent"] for o, x in mapa.items() if o != s and x[k] == mapa[s][k] and o in cotiza
                     and cotiza[o].get("regularMarketChangePercent") is not None and rueda(cotiza[o])[0].date().isoformat() == dia]
            if mapa[s][k] in nombres and len(grupo) >= 4:
                m = median(grupo)
                if acompana(m, 1):
                    salida.append({"tipo": "Sector", "texto": f"También {'subió' if m > 0 else 'bajó'} el resto de su sector, {nombres[mapa[s][k]]}: {con_signo(m)} en el medio de {len(grupo)} empresas"})
                    break
    indice, nombre = INDICES.get(pais, (None, None))
    i = {"regularMarketChangePercent": vivos.get(indice, {}).get("pct")} if indice == "^MERV" and vivos.get(indice, {}).get("dia") == dia else cotiza.get(indice) or {}
    if indice == "^MERV" and vivos.get(indice, {}).get("est"):
        nombre = "el Merval estimado, porque BYMA no publica el oficial"
    v = i.get("regularMarketChangePercent")
    if acompana(v, .8) and (indice == "^MERV" or rueda(i)[0].date().isoformat() == dia):
        salida.append({"tipo": "Mercado", "texto": f"También {'subió' if v > 0 else 'bajó'} {nombre}: {con_signo(v)}"})
    return salida


def hechos(s, nombre, dia, previo, abierta, cierre, huso, precio, pct, otros):
    """Todo lo que se puede averiguar de una empresa, menos lo que depende de los demás precios."""
    # desde el cierre anterior, que en casi todas las bolsas es a media tarde
    desde = datetime.fromisoformat(previo + "T16:00").replace(tzinfo=huso).timestamp()
    hasta = time.time() if abierta else cierre + 900
    salida, fallas = [], 0

    def sumar(hacer):
        nonlocal fallas
        try:
            r = hacer()
            salida.extend(r if isinstance(r, list) else [r] if r else [])
        except Exception as e:
            fallas += 1
            print("Movidas:", s, repr(e)[:120], flush=True)
    sumar(lambda: de_balance(s, nombre, dia, previo, abierta))
    a = {}
    try:
        a = analistas((sec.simbolo(s) if s.endswith(".BA") else None) or s)  # las argentinas, por su acción en Nueva York
    except Exception:
        fallas += 1  # Yahoo no tiene analistas de todas
    sumar(lambda: de_analistas(a, desde, hasta))
    sumar(lambda: de_sec(s, dia, previo))
    sumar(lambda: de_noticias(s, nombre, desde, hasta, otros, pct))
    sumar(lambda: de_dividendo(a, dia, precio))
    sumar(lambda: de_estimaciones(a))
    return salida


# ---------- la lista ----------

PRIMERO = {t: i for i, t in enumerate(("Balance", "Analistas", "Aviso oficial", "Noticia", "Dividendo", "Sector", "Mercado", "Estimaciones", "Directivos"))}
EXPLICAN = {"Balance", "Analistas", "Aviso oficial", "Noticia", "Dividendo", "Sector", "Mercado"}  # los otros dos son de toda la semana


def precio_de(s, cotiza):
    """La cotización, con el precio de Noobinal si es de la misma rueda y más nuevo."""
    q = cotiza.get(s)
    if not q or q.get("regularMarketChangePercent") is None:
        return None
    k = .01 if q.get("currency") in fichas.ENTERA else 1
    r = {"p": q["regularMarketPrice"] * k, "pct": round(q["regularMarketChangePercent"], 2) + 0., "moneda": fichas.ENTERA.get(q.get("currency"), q.get("currency"))}
    v = vivos.get(s) or {}
    if v.get("p") and v.get("pct") is not None and (v.get("t") or 0) >= (q.get("regularMarketTime") or 0) or s.endswith(".BA") and v.get("via") == "data912":
        r |= {"p": v["p"], "pct": round(v["pct"], 2) + 0.}
    return r


def armar(pais, por_volumen, avisar):
    cotiza, conocidas = cotizar(), agenda.conocidas()
    cuanto = volumen.partes(cotiza) if por_volumen else {}
    otros = seguidas.nombres_conocidos()
    mias = [x for x in seguidas.lista() if x["s"] in cotiza and cotiza[x["s"]].get("quoteType") == "EQUITY"]
    propias = {x["s"] for x in mias}

    def fila(s, nombre, p):
        q = precio_de(s, cotiza)
        if not q:
            return None
        cuando_, abierta = rueda(cotiza[s])
        dia = cuando_.date().isoformat()
        if por_volumen:
            v = volumen.comparar(cotiza[s], cuanto)
            if not v or v["veces"] < volumen.INUSUAL:
                return None
            q["volumen"] = v
        return {"s": s, "nombre": nombre or seguidas.pelado(cotiza[s].get("longName") or cotiza[s].get("shortName") or s), "pais": p, **q, "dia": dia, "abierta": abierta,
                "_huso": cuando_.tzinfo, "_cierre": cotiza[s].get("regularMarketTime") or 0}
    de_mias = [f for x in mias if (f := fila(x["s"], x["nombre"], conocidas.get(x["s"], (0, None))[1]))]
    # del resto, las que más se movieron en una rueda reciente; una sola vez por empresa
    resto, vistos, reciente = [], set(), time.time() - 4 * 86400
    for s, (nombre, p) in conocidas.items():
        if s not in propias and (not pais or p == pais) and cotiza.get(s, {}).get("quoteType") == "EQUITY" and (cotiza[s].get("regularMarketTime") or 0) > reciente:
            f = fila(s, nombre, p)
            if f and (por_volumen or 1.5 <= abs(f["pct"]) < 60):
                resto.append(f)
    nombres_mios, resto = {f["nombre"].lower() for f in de_mias}, sorted(resto, key=lambda f: -(f["volumen"]["veces"] if por_volumen else abs(f["pct"])))
    resto = [f for f in resto if f["nombre"].lower() not in nombres_mios and not (f["nombre"].lower() in vistos or vistos.add(f["nombre"].lower()))][:RESTO]
    historias([f["s"] for f in de_mias + resto])
    for f in de_mias + resto:
        f["habitual"], f["_previo"] = habitual(f["s"], f["dia"])
        f["movida"] = abs(f["pct"]) >= max(1.5, 2 * (f["habitual"] or 1.5))
        f["entorno"] = [] if por_volumen else del_entorno(f["s"], f, f["pais"], f["dia"], cotiza)  # que baje todo el sector no explica el volumen
        f["buscando"] = True
    de_mias.sort(key=lambda f: -(f["volumen"]["veces"] if por_volumen else abs(f["pct"]) / max(.5, f["habitual"] or 1.5)))
    # cuánto se opera hoy en general: en vísperas de fiesta casi nada llega a su volumen común
    general = [v["veces"] for s, (_, p) in conocidas.items() if p == (pais or "us") and (v := volumen.comparar(cotiza.get(s) or {}, cuanto))] if por_volumen else []
    ambiente = {"pais": pais or "us", "veces": median(general)} if len(general) >= 10 else None

    def completar(f, propia):
        clave = ("hechos", f["s"], f["dia"])
        g = recordar(clave, 600, lambda: hechos(f["s"], f["nombre"], f["dia"], f["_previo"], f["abierta"], f["_cierre"], f["_huso"], f["p"], f["pct"], otros))
        todo = sorted(g + f["entorno"], key=lambda h: (bool(h.get("tras")), not h.get("peso", True), PRIMERO[h["tipo"]]))
        if propia and not f["movida"] and not por_volumen:  # si se movió como siempre, solo se la nombra cuando pasó algo de peso
            todo = [h for h in todo if h["tipo"] in ("Balance", "Analistas", "Aviso oficial", "Estimaciones", "Directivos") or h["tipo"] == "Noticia" and h["nivel"] == "alta"]
        f["hechos"], f["buscando"] = todo[:4], False
        f["claro"] = any(h["tipo"] in EXPLICAN and not h.get("tras") and h.get("peso", True) for h in todo)

    def publicar(listo):
        limpia = lambda f: {k: v for k, v in f.items() if k[0] != "_" and k != "entorno"}
        # mientras se busca se muestran las que se movieron; las tranquilas esperan a saber si tienen novedades
        avisar({"mias": [limpia(f) for f in de_mias if por_volumen or f["movida"] or f.get("hechos")],
                "quietas": [limpia(f) for f in de_mias if not por_volumen and not f["movida"] and not f.get("hechos")], "ambiente": ambiente,
                "resto": [limpia(f) for f in resto], "listo": listo})
    publicar(False)
    with ThreadPoolExecutor(8) as p:
        tareas = [p.submit(completar, f, propia) for l, propia in ((de_mias[:TOPE_MIAS], True), (resto, False)) for f in l]
        ultima = time.time()
        for t in tareas:
            t.result()
            if time.time() - ultima > 1.5:
                ultima = time.time()
                publicar(False)
    for f in de_mias[TOPE_MIAS:]:
        f["buscando"] = False
    publicar(True)


# ---------- pedidos de la página ----------

estados = {}  # (país, lista de empresas, si es por volumen) -> lo último armado


def renovar(clave):
    e = estados[clave]
    try:
        def avisar(d):
            # la primera vez se muestra a medida que llega; después, lo anterior queda hasta tener lo nuevo completo
            if d["listo"] or not e.get("completo"):
                e["dato"] = d
        armar(clave[0], clave[2], avisar)
        e.update(completo=True, t=time.time(), error="")
    except Exception as x:
        print("Movidas:", repr(x)[:200], flush=True)
        e.update(error="Yahoo no respondió. Se vuelve a intentar solo.", falla=time.time())
    finally:
        e["corre"] = False


def pedido(pais, por_volumen=False):
    pais = pais if pais in agenda.PAISES else ""
    clave = (pais, tuple(sorted(x["s"] for x in seguidas.lista())), por_volumen)
    agenda.pedida.set()  # los balances salen de la Agenda
    noticias.mirada = time.time()  # y las noticias, de su sección
    with candado:
        if len(estados) > 30:
            for k in [k for k, e in estados.items() if not e["corre"] and k != clave]:
                estados.pop(k)
        e = estados.setdefault(clave, {"t": 0, "corre": False, "dato": None, "error": "", "falla": 0})
        abiertas = any(f["abierta"] for l in ("mias", "quietas", "resto") for f in (e["dato"] or {}).get(l, []))
        # recién abierto Noobinal todavía no están los balances ni las noticias: se rehace apenas llegan
        base = bool(agenda.estado["balances"]["ok"]) and len(noticias.notas) > 50
        vence = 90 if abiertas or not e.get("base") else 600
        if not e["corre"] and time.time() - e["t"] > vence and time.time() - e["falla"] > 20:
            if base and not e.get("base"):
                for k in [k for k in memoria if k[0] == "hechos"]:
                    memoria.pop(k, None)
            e.update(corre=True, base=base)
            threading.Thread(target=renovar, args=(clave,), daemon=True).start()
    d = e["dato"] or {"mias": [], "quietas": [], "resto": [], "listo": False}
    return {**d, "error": e["error"], "hace": round(time.time() - e["t"]) if e["t"] else None, "seguidas": len(clave[1]),
            "paises": {k: p["nombre"] for k, p in agenda.PAISES.items()}, "hoy": datetime.now(agenda.BAIRES).date().isoformat()}
