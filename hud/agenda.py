"""Agenda: balances de las empresas, reuniones de la Reserva Federal y los datos económicos que más mueven el mercado.

Fuentes:
  - Balances:       calendario de Yahoo Finance (gratuito, no oficial). Muchas fechas son estimadas hasta que la empresa
                    las confirma, y pueden cambiar.
  - Reserva Federal: su página oficial, https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
  - Inflación, empleo y PBI de Estados Unidos y la Argentina: calendario económico de Yahoo, que llega a unas tres semanas;
                    de los ya publicados conserva solo los más nuevos.
Todo va con el día y la hora de Buenos Aires.
"""
import csv
import json
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from lxml import html
from yfinance.calendars import _CALENDAR_URL_, PREDEFINED_CALENDARS, CalendarQuery
from yfinance.data import YfData

import fichas
import seguidas

AQUI = Path(__file__).resolve().parent
PAISES = json.loads((AQUI / "empresas.json").read_text(encoding="utf-8"))
SP500 = AQUI.parent / "datos" / "sp500_fundamentales.csv"  # si no está, quedan las empresas de las listas de Noobinal
FED = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
CADA = {"fed": 24 * 3600, "datos": 6 * 3600, "balances": 6 * 3600}
BAIRES, WASHINGTON = timezone(timedelta(hours=-3)), ZoneInfo("America/New_York")

# cuando Yahoo no tiene la fecha en la bolsa principal se toma la de otra bolsa donde cotiza la misma empresa
OTRA_BOLSA = {"CEPU.BA": "CEPU", "BBDC4.SA": "BBD", "SANB11.SA": "BSBR", "SQM-B.SN": "SQM", "KOFUBL.MX": "KOF", "600941.SS": "0941.HK",
              "600938.SS": "0883.HK", "600036.SS": "3968.HK", "601318.SS": "2318.HK", "601628.SS": "2628.HK", "300750.SZ": "3750.HK"}

candado = threading.Lock()
balances = {}   # símbolo -> lista de presentaciones
sin_fecha = set()
fed, datos = [], []
estado = {k: {"ok": 0, "error": ""} for k in CADA}
pedida = threading.Event()  # alguien abrió la Agenda


def conocidas():
    """{símbolo: (nombre, país)}: las listas de Noobinal, el S&P 500 y las que sigue el usuario."""
    r = {}
    for c, p in PAISES.items():
        for s, n in p["empresas"]:
            if c != "eu":  # las europeas van con su país, no con el bloque
                r[s] = (n, c)
    for s, n in PAISES["eu"]["empresas"]:
        r.setdefault(s, (n, "eu"))
    try:
        with SP500.open(encoding="utf-8") as f:
            for x in csv.DictReader(f):
                r.setdefault(x["ticker"], ("", "us"))  # el nombre completo viene con el calendario
    except (OSError, KeyError):
        pass
    for x in seguidas.lista():
        r.setdefault(x["s"], (x["nombre"], None))
    return r


def en_baires(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(BAIRES)


def calendario(tipo, condiciones, orden="startdatetime"):
    """Todas las filas del calendario de Yahoo que cumplen las condiciones."""
    filas = []
    for desde in range(0, 2000, 100):
        cuerpo = {"sortType": "ASC", "entityIdType": tipo, "sortField": orden, "includeFields": PREDEFINED_CALENDARS[tipo]["includeFields"],
                  "size": 100, "offset": desde, "query": CalendarQuery("and", condiciones).to_dict()}
        r = YfData().post(_CALENDAR_URL_, params={"lang": "en-US", "region": "US"}, body=cuerpo).json()["finance"]
        if r.get("error"):
            raise RuntimeError(str(r["error"])[:120])
        nuevas = r["result"][0]["documents"][0]["rows"]
        filas += nuevas
        if len(nuevas) < 100:
            break
    return filas


def entre(desde, hasta):
    return [CalendarQuery("gte", ["startdatetime", desde.isoformat()]), CalendarQuery("lte", ["startdatetime", hasta.isoformat()])]


def inicio():
    """Primer día del mes, dos meses atrás."""
    h = datetime.now(BAIRES).date()
    m = h.year * 12 + h.month - 1 - 2
    return date(m // 12, m % 12 + 1, 1)


# ---------- balances ----------

def leer_balances(simbolos):
    nombres, hoy = conocidas(), datetime.now(BAIRES).date()
    de = {OTRA_BOLSA.get(s, s): s for s in simbolos}  # símbolo que se consulta -> el nuestro
    pedir, filas, cotiza = list(de), [], {}
    for i in range(0, len(pedir), 50):
        filas += calendario("sp_earnings", [CalendarQuery("or", [CalendarQuery("eq", ["ticker", s]) for s in pedir[i:i + 50]])]
                            + entre(inicio(), hoy + timedelta(days=150)))
    for i in range(0, len(pedir), 200):
        r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(pedir[i:i + 200])})
        cotiza |= {x["symbol"]: x for x in r["quoteResponse"]["result"]}
    cambios = {f"{m}USD=X": m for m in {fichas.ENTERA.get(x.get("currency"), x.get("currency")) for x in cotiza.values()} if m}
    r = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(cambios)})
    en_usd = {cambios[x["symbol"]]: x.get("regularMarketPrice") for x in r["quoteResponse"]["result"]} | {"USD": 1}

    def tamano(q, cap=None):  # en dólares, solo para ordenar
        m = q.get("currency")
        cap = q.get("marketCap") or (cap or 0) / (100 if m in fichas.ENTERA else 1)
        return round(cap * (en_usd.get(fichas.ENTERA.get(m, m)) or 0))
    if len(simbolos) > 50 and len(filas) < 50:
        raise RuntimeError("Yahoo devolvió el calendario de balances casi vacío")
    nuevos = {s: {} for s in simbolos}
    for ticker, largo, cap, _, cuando, momento, espera, gano, sorpresa in filas:
        s = de.get(ticker)
        if not s:
            continue
        q, d = cotiza.get(ticker, {}), en_baires(cuando)
        ts = q.get("earningsTimestampStart")
        misma = ts and datetime.fromtimestamp(ts, BAIRES).date() == d.date()
        # la ganancia por acción se muestra solo si no hay dudas de en qué moneda está
        moneda = q.get("currency") if q.get("currency") == q.get("financialCurrency") and ticker == s else None
        pasada = d.date() < hoy or gano is not None
        nuevos[s][d.date().isoformat()] = {
            "s": s, "nombre": nombres[s][0] or seguidas.pelado(largo), "pais": nombres.get(s, (0, None))[1], "dia": d.date().isoformat(),
            "momento": {"BMO": "antes", "AMC": "despues"}.get(momento, ""), "pasada": pasada,
            "firme": pasada or bool(misma and q.get("isEarningsDateEstimate") is False),
            "cap": tamano(q, cap), "moneda": moneda, "espera": espera if moneda else None, "gano": gano if moneda else None}
    for t, s in de.items():  # las que no están en el calendario pero sí tienen fecha en la cotización
        ts = cotiza.get(t, {}).get("earningsTimestampStart")
        if not nuevos[s] and ts and ts > time.time():
            d = datetime.fromtimestamp(ts, BAIRES).date().isoformat()
            nuevos[s][d] = {"s": s, "nombre": nombres[s][0] or seguidas.pelado(cotiza[t].get("shortName") or s), "pais": nombres[s][1], "dia": d, "momento": "", "pasada": False, "firme": False,
                            "cap": tamano(cotiza[t]), "moneda": None, "espera": None, "gano": None}
    fondos = {de[t] for t, x in cotiza.items() if t in de and x.get("quoteType") != "EQUITY"}  # fondos y criptomonedas no presentan balances
    with candado:
        balances.update({s: list(x.values()) for s, x in nuevos.items()})
        for s in simbolos:
            sin_fecha.discard(s)
            if s not in fondos and all(x["pasada"] for x in nuevos[s].values()):
                sin_fecha.add(s)


# ---------- Reserva Federal ----------

MESES = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def leer_fed(pagina=None):
    global fed
    if pagina is None:
        r = requests.get(FED, headers={"User-Agent": "hud-mercado/1.0"}, timeout=20)
        r.raise_for_status()
        pagina = r.content
    salida = []
    for panel in html.fromstring(pagina).xpath('//div[contains(@class,"panel-default")]'):
        anio = re.search(r"(20\d\d) FOMC", panel.xpath("string(.//h4)"))
        if not anio or int(anio[1]) < inicio().year:
            continue
        for x in panel.xpath('.//div[contains(concat(" ",@class," ")," row ") and contains(@class,"fomc-meeting")]'):
            mes = x.xpath('string(.//div[contains(@class,"fomc-meeting__month")])').strip()
            dias = x.xpath('string(.//div[contains(@class,"fomc-meeting__date")])').strip()
            m = re.match(r"(\d+)(?:-(\d+))?(\*)?", dias)
            if not m or "unscheduled" in dias.lower() or "notation" in dias.lower():
                continue
            meses = [MESES[p[:3]] for p in mes.split("/")]
            fin = date(int(anio[1]), meses[-1], int(m[2] or m[1]))
            todo = " ".join(x.text_content().split())
            estrategia = "Strategy Meeting" in todo
            enlace = x.xpath('.//a[contains(@href,"/pressreleases/monetary") and normalize-space()="HTML"]/@href')
            salida.append({"dia": fin.isoformat(), "desde": date(fin.year, meses[0], int(m[1])).isoformat(), "tipo": "estrategia" if estrategia else "decision",
                           "hora": None if estrategia else de_washington(fin), "proyecciones": bool(m[3]),
                           "enlace": "https://www.federalreserve.gov" + enlace[0] if enlace else None})
            if not estrategia:  # las actas salen tres semanas después de la decisión
                p = re.search(r"Released (\w+ \d+, \d{4})", todo)
                sale = datetime.strptime(p[1], "%B %d, %Y").date() if p else fin + timedelta(days=21)
                salida.append({"dia": sale.isoformat(), "tipo": "actas", "hora": de_washington(sale), "reunion": fin.isoformat(), "enlace": None})
    if sum(x["tipo"] == "decision" for x in salida) < 6:
        raise RuntimeError("La página de la Reserva Federal cambió y no se pudieron leer las reuniones")
    fed = sorted((x for x in salida if x["dia"] >= inicio().isoformat()), key=lambda x: x["dia"])


def de_washington(d):
    """Las 14 de Washington, en Buenos Aires: 15 o 16 según la época del año."""
    return f"{datetime(d.year, d.month, d.day, 14, tzinfo=WASHINGTON).astimezone(BAIRES):%H:%M}"


# ---------- datos económicos ----------

# (país, nombre en Yahoo, título, unidad). El segundo de cada par completa al primero.
MIRAR = [("us", r"CPI YY, NSA", "Inflación de EE.UU.", "% en un año"), ("us", r"Non-Farm Payrolls", "Empleo de EE.UU.", "mil puestos"),
         ("us", r"GDP (Adv|Prelim|Final|2nd|1st)\w*( Est.*)?", "PBI de EE.UU.", "% anualizado"),
         ("ar", r"CPI MM", "Inflación de la Argentina", "% en el mes"), ("ar", r"GDP YY", "PBI de la Argentina", "% en un año"),
         ("ar", r"Economic Activity YY", "Actividad económica de la Argentina", "% en un año")]


def leer_datos():
    global datos
    hoy, salida = datetime.now(BAIRES).date(), {}
    for pais in ("us", "ar"):
        for nombre, _, cuando, periodo, real, espera, anterior, _ in calendario(
                "economic_event", [CalendarQuery("eq", ["country_code", pais.upper()])] + entre(inicio(), hoy + timedelta(days=120))):
            for p, patron, titulo, unidad in MIRAR:
                if p == pais and re.fullmatch(patron, nombre.rstrip("* ").strip()):
                    # sin hora, Yahoo manda la medianoche de Greenwich: vale el día, no la hora
                    solo_dia, d = cuando[11:16] == "00:00", en_baires(cuando)
                    dia = cuando[:10] if solo_dia else d.date().isoformat()
                    salida[titulo, dia] = {"dia": dia, "hora": None if solo_dia else f"{d:%H:%M}", "pais": pais, "titulo": titulo, "unidad": unidad,
                                               "periodo": periodo or "", "real": real, "espera": espera, "anterior": anterior}
    if not salida:
        raise RuntimeError("Yahoo no devolvió datos económicos")
    datos = sorted(salida.values(), key=lambda x: x["dia"])


# ---------- actualización ----------

def una(que):
    try:
        {"balances": lambda: leer_balances(list(conocidas())), "fed": leer_fed, "datos": leer_datos}[que]()
        estado[que] = {"ok": time.time(), "error": ""}
        return CADA[que]
    except Exception as e:
        estado[que]["error"] = repr(e)[:160]
        return 120


def seguir():
    """Trae todo a los 20 segundos de abrir, o antes si alguien entra a la Agenda, y después lo renueva."""
    pedida.wait(20)
    proxima = dict.fromkeys(CADA, 0)
    while True:
        for que in CADA:
            if time.time() >= proxima[que]:
                proxima[que] = time.time() + una(que)
        try:
            completar()
        except Exception:
            time.sleep(60)
        time.sleep(5)


def completar():
    """Trae ahora mismo las empresas del usuario que todavía no se consultaron."""
    if estado["balances"]["ok"]:
        faltan = [x["s"] for x in seguidas.lista() if x["s"] not in balances]
        if faltan:
            leer_balances(faltan)


def completar_ya():
    """Después de cambiar la watch list, sin esperar la próxima vuelta."""
    try:
        completar()
    except Exception:
        pass  # la lista ya quedó guardada: seguir() vuelve a intentar


def ver():
    pedida.set()
    mias = seguidas.lista()
    propias = {x["s"] for x in mias}
    with candado:
        filas = [x for l in balances.values() for x in l]
        faltan = [x["nombre"] for x in mias if x["s"] in sin_fecha]
    # una empresa con dos clases de acciones, o en dos bolsas, va una sola vez
    unicas = {}
    for x in sorted(filas, key=lambda x: (x["s"] not in propias, "." in x["s"] and x["pais"] != "ar", x["s"])):
        clave = (re.sub(r"\s*\(.*\)", "", x["nombre"]).lower(), x["dia"])
        unicas.setdefault(clave, x)
    ahora = time.time()
    return {"balances": sorted(unicas.values(), key=lambda x: (x["dia"], -x["cap"])), "fed": fed, "datos": datos, "mias": mias, "sin_fecha": faltan,
            "desde": inicio().isoformat(), "hoy": datetime.now(BAIRES).date().isoformat(), "paises": {k: p["nombre"] for k, p in PAISES.items()},
            "estado": {k: {"hace": round(ahora - e["ok"]) if e["ok"] else None, "error": bool(e["error"])} for k, e in estado.items()}}
