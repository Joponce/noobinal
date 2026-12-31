"""Bonos soberanos y subsoberanos: junta las fuentes y calcula los rendimientos de los argentinos.

  - Argentina: precios de data912; condiciones de cada bono, de las fichas técnicas de BYMA (bonos_ar.json);
               CER y dólar oficial del BCRA; pago final de las letras, de argentinadatos
  - Curvas diarias: Tesoro de EE. UU., BCE, Bundesbank, Banco de España, Riksbank, Norges Bank, Bank of England,
               Bank of Canada, Ministerio de Finanzas de Japón, Reserve Bank de Sudáfrica, BCRP (Perú) y Tesouro (Brasil)
  - El resto del mundo: promedio mensual del BCE, la OCDE o el FMI, el más reciente de los tres
  - Estados y provincias de EE. UU. y Canadá: fondos que siguen esos bonos, por Yahoo

Cada fuente se pide solo si alguien mira la sección, y se recuerda lo que dura su publicación.
"""
import csv
import io
import json
import re
import tempfile
import threading
import time
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from yfinance.data import YfData

AQUI = Path(__file__).resolve().parent
AR = json.loads((AQUI / "bonos_ar.json").read_text(encoding="utf-8"))
RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-bonos.json"
BYMA = "https://open.bymadata.com.ar/vanoms-be-core/rest/api/bymadata/free/bnown/fichatecnica/especies/general"
HORA = 3600

# código -> [nombre, región, zona horaria]
PAISES = {c: [n, r, z] for r, l in {
    "América": "ar|Argentina|America/Argentina/Buenos_Aires us|Estados Unidos|America/New_York br|Brasil|America/Sao_Paulo ca|Canadá|America/Toronto "
               "mx|México|America/Mexico_City cl|Chile|America/Santiago co|Colombia|America/Bogota pe|Perú|America/Lima cr|Costa Rica|America/Costa_Rica",
    "Europa": "eu|Zona euro|Europe/Paris de|Alemania|Europe/Berlin fr|Francia|Europe/Paris it|Italia|Europe/Rome es|España|Europe/Madrid gb|Reino Unido|Europe/London "
              "ch|Suiza|Europe/Zurich nl|Países Bajos|Europe/Amsterdam be|Bélgica|Europe/Brussels pt|Portugal|Europe/Lisbon gr|Grecia|Europe/Athens ie|Irlanda|Europe/Dublin "
              "at|Austria|Europe/Vienna fi|Finlandia|Europe/Helsinki se|Suecia|Europe/Stockholm no|Noruega|Europe/Oslo dk|Dinamarca|Europe/Copenhagen is|Islandia|Atlantic/Reykjavik "
              "pl|Polonia|Europe/Warsaw cz|República Checa|Europe/Prague hu|Hungría|Europe/Budapest ro|Rumania|Europe/Bucharest bg|Bulgaria|Europe/Sofia hr|Croacia|Europe/Zagreb "
              "sk|Eslovaquia|Europe/Bratislava si|Eslovenia|Europe/Ljubljana ee|Estonia|Europe/Tallinn lv|Letonia|Europe/Riga lt|Lituania|Europe/Vilnius lu|Luxemburgo|Europe/Luxembourg "
              "cy|Chipre|Asia/Nicosia mt|Malta|Europe/Malta md|Moldavia|Europe/Chisinau",
    "Asia y Oceanía": "jp|Japón|Asia/Tokyo cn|China|Asia/Shanghai in|India|Asia/Kolkata kr|Corea del Sur|Asia/Seoul au|Australia|Australia/Sydney nz|Nueva Zelanda|Pacific/Auckland "
                      "il|Israel|Asia/Jerusalem my|Malasia|Asia/Kuala_Lumpur th|Tailandia|Asia/Bangkok bd|Bangladesh|Asia/Dhaka np|Nepal|Asia/Kathmandu am|Armenia|Asia/Yerevan "
                      "mv|Maldivas|Indian/Maldives vu|Vanuatu|Pacific/Efate",
    "África": "za|Sudáfrica|Africa/Johannesburg gh|Ghana|Africa/Accra ao|Angola|Africa/Luanda mu|Mauricio|Indian/Mauritius sc|Seychelles|Indian/Mahe",
}.items() for c, n, z in re.findall(r"(\w\w)\|([^|]+)\|(\S+)", l)}
ISO3 = dict(zip("""ARM AGO BGD CHE GHA ISL MDA MDV MYS MUS NPL SYC THA VUT NZL KOR MEX ZAF NOR AUS AUT BEL BGR CAN CHL CHN COL CRI CZE DEU DNK ESP EST FIN FRA GBR
GRC HRV HUN IND IRL ISR ITA JPN LTU LUX LVA NLD POL PRT ROU SVK SVN SWE USA""".split(), """am ao bd ch gh is md mv my mu np sc th vu nz kr mx za no au at be bg ca cl cn co cr cz de dk es
ee fi fr gb gr hr hu in ie il it jp lt lu lv nl pl pt ro sk si se us""".split()))

sesion = requests.Session()
sesion.headers["User-Agent"] = "hud-mercado/1.0"


def pedir(url, **k):
    r = sesion.get(url, timeout=k.pop("timeout", 25), **k)
    r.raise_for_status()
    return r


def filas_csv(texto, sep=","):
    return list(csv.reader(io.StringIO(texto.lstrip("﻿")), delimiter=sep))


def numero(t):
    try:
        return float(str(t).replace(",", "."))
    except ValueError:
        return None


def curva(nombre, fuente, puntos, fecha, frec="diario", **k):
    """puntos: [(años, tasa, tasa anterior o None)]"""
    puntos = sorted([a, round(v, 4), None if p is None else round(p, 4)] for a, v, p in puntos if v is not None)
    if not puntos:
        raise RuntimeError(f"{fuente} no devolvió datos")
    return {"nombre": nombre, "fuente": fuente, "puntos": puntos, "fecha": fecha, "frec": frec, **k}


# ---------- curvas del mundo: cada función devuelve {país: [curvas]} ----------

def dias_tesoro(tipo, campo, mes):
    """[(día, {años: tasa})] de un mes, en orden."""
    t = pedir("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml",
              params={"data": tipo, "field_tdr_date_value_month": f"{mes:%Y%m}"}).text
    return sorted(((re.search(r"NEW_DATE[^>]*>([\d\-]{10})", e)[1],
                    {int(n) / (12 if u == "MONTH" else 1): float(x) for n, u, x in
                     re.findall(rf"<d:{campo}_(\d+)(MONTH|YEAR)[^>]*>([\d.\-]+)<", e)})
                   for e in re.findall(r"<m:properties>(.*?)</m:properties>", t, re.S)), key=lambda x: x[0])


def tesoro():
    hoy, salida = date.today(), []
    for tipo, nombre, campo in (("daily_treasury_yield_curve", "Bonos del Tesoro", "BC"),
                                ("daily_treasury_real_yield_curve", "Bonos ajustados por inflación (TIPS)", "TC")):
        dias = []
        for mes in (hoy, hoy.replace(day=1) - timedelta(days=1)):  # a principio de mes todavía no hay dos datos
            dias = dias_tesoro(tipo, campo, mes) + dias
            if len(dias) > 1:
                break
        f, v = dias[-1]
        antes = dias[-2][1] if len(dias) > 1 else {}
        salida.append(curva(nombre, "Tesoro de EE. UU.", [(a, x, antes.get(a)) for a, x in v.items()], f))
        if campo == "BC":
            salida[0]["pasado"] = [x for n, atras in (("Hace un mes", 1), ("Hace un año", 12)) if (x := tesoro_antes(n, tipo, campo, date.fromisoformat(f), atras))]
    return {"us": salida}


def tesoro_antes(nombre, tipo, campo, hoy, atras):
    """La curva del último día hábil hasta la misma fecha, uno o doce meses antes."""
    m = hoy.year * 12 + hoy.month - 1 - atras
    limite = date(m // 12, m % 12 + 1, min(hoy.day, monthrange(m // 12, m % 12 + 1)[1]))
    try:
        for mes in (limite, limite.replace(day=1) - timedelta(days=1)):
            dias = [x for x in dias_tesoro(tipo, campo, mes) if x[0] <= limite.isoformat()]
            if dias:
                return curva(nombre, "Tesoro de EE. UU.", [(a, x, None) for a, x in dias[-1][1].items()], dias[-1][0])
    except Exception as e:  # sin la comparación, la curva de hoy sirve igual
        print(f"Bonos: no pude traer la curva de {nombre.lower()}: {e!r}", flush=True)


def bce_curvas():
    plazos = "+".join(f"SR_{a}Y" for a in (1, 2, 3, 5, 7, 10, 15, 20, 30))
    t = pedir(f"https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.{plazos}"
              "?lastNObservations=2&format=csvdata&detail=dataonly").text
    d = {}
    for x in csv.DictReader(io.StringIO(t)):
        d.setdefault(x["INSTRUMENT_FM"], {}).setdefault(int(x["DATA_TYPE_FM"][3:-1]), []).append((x["TIME_PERIOD"], float(x["OBS_VALUE"])))
    salida = []
    for k, n in (("G_N_C", "Todos los países de la zona euro"), ("G_N_A", "Solo los de calificación AAA")):
        s = {a: sorted(v) for a, v in d[k].items()}
        salida.append(curva(n, "Banco Central Europeo", [(a, v[-1][1], v[0][1] if len(v) > 1 else None) for a, v in s.items()],
                            max(v[-1][0] for v in s.values())))
    return {"eu": salida}


def bundesbank():
    base = "https://api.statistiken.bundesbank.de/rest/data/BBSIS/"
    f = filas_csv(pedir(base + "D.I.ZST.ZI.EUR.S1311.B.A604..R.A.A._Z._Z.A?format=csv&lastNObservations=2").content.decode("utf-8-sig"), ";")
    datos = sorted(x for x in f if x and re.match(r"\d{4}-\d\d-\d\d$", x[0]))
    puntos = []
    for i, c in enumerate(f[0]):
        m = re.search(r"\.R(\d\d)([X\d])X\.R\.A\.A\._Z\._Z\.A$", c)
        if m:
            años = int(m[1]) + (0 if m[2] == "X" else int(m[2]) / 10)
            v = [numero(x[i]) for x in datos]
            puntos.append((años, v[-1], v[0] if len(v) > 1 else None))
    salida = [curva("Bonos federales", "Bundesbank", puntos, datos[-1][0])]
    f = filas_csv(pedir(base + "D.I.UMR.RD.EUR.S1312.B.A.A.R.A.A._Z._Z.A?format=csv&lastNObservations=2").content.decode("utf-8-sig"), ";")
    v = sorted((x[0], numero(x[1])) for x in f if x and re.match(r"\d{4}-\d\d-\d\d$", x[0]))
    salida.append({"nombre": "Bonos de los estados federados (Länder)", "fuente": "Bundesbank", "fecha": v[-1][0], "frec": "diario", "sub": True,
                   "puntos": [], "promedio": [v[-1][1], v[0][1] if len(v) > 1 else None]})
    return {"de": salida}


MES = dict(zip("ENE FEB MAR ABR MAY JUN JUL AGO SEP OCT NOV DIC".split(), range(1, 13)))


def espana():
    f = filas_csv(pedir("https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/ti_1_3.csv", timeout=40).content.decode("latin-1"))
    series, puntos, fecha = {"D_DTES00U7": 1, "D_G0B1F0ZN": 3, "D_G0B1F0ZO": 5, "D_G0B1F0ZP": 10, "D_G0B1F0ZQ": 15, "D_G0B1F0ZR": 30}, [], ""
    for i, s in enumerate(f[0]):
        if s in series:
            v = []
            for x in reversed(f):
                m = re.match(r"(\d\d) (\w{3}) (\d{4})$", x[0])
                if m and len(x) > i and numero(x[i]) is not None:
                    v.append((f"{m[3]}-{MES[m[2]]:02}-{m[1]}", float(x[i])))
                    if len(v) == 2:
                        break
            if v and v[0][0] > f"{date.today() - timedelta(days=20)}":
                puntos.append((series[s], v[0][1], v[1][1]))
                fecha = max(fecha, v[0][0])
    return {"es": [curva("Bonos y obligaciones del Estado", "Banco de España", puntos, fecha)]}


def riksbank():
    desde, hasta = date.today() - timedelta(days=12), date.today()
    api = "https://api.riksbank.se/swea/v1/Observations/"
    propias = {"SETB3MBENCH": .25, "SETB6MBENCH": .5, "SEGVB2YC": 2, "SEGVB5YC": 5, "SEGVB7YC": 7, "SEGVB10YC": 10}
    d = {}
    for g in (99, 100, 6, 7):  # bonos públicos de otros países a 5 y a 10 años; letras y bonos suecos
        for x in pedir(f"{api}ByGroup/{g}/{desde}/{hasta}").json():
            if g > 90 or x["seriesId"] in propias:
                d.setdefault(x["seriesId"], []).append((x["date"], x["value"]))
    paises = {}
    for s, v in d.items():
        v.sort()
        m = re.match(r"(FR|NL|DK|FI)GVB(5|10)Y$", s)
        p, a = (m[1].lower(), int(m[2])) if m else ("se", propias.get(s))
        if a:
            paises.setdefault(p, []).append((a, v[-1][1], v[-2][1] if len(v) > 1 else None, v[-1][0]))
    return {p: [curva("Bonos del Estado", "Riksbank (Suecia)", [x[:3] for x in l], max(x[3] for x in l))] for p, l in paises.items()}


def norges():
    d = {}
    for x in csv.DictReader(io.StringIO(pedir("https://data.norges-bank.no/api/data/GOVT_GENERIC_RATES/B..?lastNObservations=2&format=csv").content.decode("utf-8-sig")), delimiter=";"):
        t = x["TENOR"]
        d.setdefault(int(t[:-1]) / (12 if t[-1] == "M" else 1), []).append((x["TIME_PERIOD"], float(x["OBS_VALUE"])))
    s = {a: sorted(v) for a, v in d.items()}
    return {"no": [curva("Bonos y letras del Estado", "Norges Bank", [(a, v[-1][1], v[0][1] if len(v) > 1 else None) for a, v in s.items()], max(v[-1][0] for v in s.values()))]}


def inglaterra():
    f = filas_csv(pedir("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp", params={
        "csv.x": "yes", "Datefrom": f"{date.today() - timedelta(days=15):%d/%b/%Y}", "Dateto": "now",
        "SeriesCodes": "IUDSNPY,IUDMNPY,IUDLNPY", "CSVF": "TN", "UsingCodes": "Y", "VPD": "Y", "VFD": "N"}).text)
    plazo = {"IUDSNPY": 5, "IUDMNPY": 10, "IUDLNPY": 20}
    v = [x for x in f[1:] if len(x) == 4 and numero(x[1])]
    return {"gb": [curva("Bonos del Estado (gilts)", "Bank of England", [(plazo[s], numero(v[-1][i]), numero(v[-2][i])) for i, s in enumerate(f[0]) if s in plazo],
                         f"{datetime.strptime(v[-1][0], '%d %b %Y'):%Y-%m-%d}")]}


def canada():
    o = pedir("https://www.bankofcanada.ca/valet/observations/group/bond_yields_benchmark/json?recent=2").json()["observations"]
    o.sort(key=lambda x: x["d"])
    plazo = {"2YR": 2, "3YR": 3, "5YR": 5, "7YR": 7, "10YR": 10, "LONG": 30}
    v = lambda x, k: numero(x.get(f"BD.CDN.{k}.DQ.YLD", {}).get("v"))
    return {"ca": [curva("Bonos del Gobierno de Canadá", "Bank of Canada", [(a, v(o[-1], k), v(o[0], k) if len(o) > 1 else None) for k, a in plazo.items()], o[-1]["d"])]}


def japon():
    f = filas_csv(pedir("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv").content.decode("utf-8", "replace"))
    v = [x for x in f if x and re.match(r"\d{4}/\d+/\d+$", x[0])]
    antes = v[-2] if len(v) > 1 else None
    return {"jp": [curva("Bonos del Estado (JGB)", "Ministerio de Finanzas de Japón", [(int(n[:-1]), numero(v[-1][i]), antes and numero(antes[i])) for i, n in enumerate(f[1]) if i],
                         "-".join(x.zfill(2) for x in v[-1][0].split("/")))]}


def sudafrica():
    puntos, fecha = [], ""
    for x in pedir("https://custom.resbank.co.za/SarbWebApi/WebIndicators/CurrentMarketRates").json():
        m, l = re.search(r"([\d.]+)% (\d{4}) \((R\d+)\) \(closing", x["Name"]), re.search(r"Treasury bills - (\d+) day", x["Name"])
        if m or l:
            puntos.append((int(m[2]) - date.today().year if m else round(int(l[1]) / 365, 2), x["Value"], None))
            fecha = max(fecha, x["Date"][:10])
    return {"za": [curva("Bonos y letras del Estado", "Reserve Bank de Sudáfrica", puntos, fecha)]}


def peru():
    hoy = date.today()
    d = pedir(f"https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PD31893DD-PD31894DD/json/{hoy - timedelta(days=25)}/{hoy}/esp").json()
    salida = []
    for i, n in enumerate(("Bono en soles", "Bono en dólares")):
        v = [(x["name"], float(x["values"][i])) for x in d["periods"] if numero(x["values"][i]) is not None]
        dd, mm, aa = v[-1][0].split(".")
        salida.append(curva(n, "Banco Central de Reserva del Perú", [(10, v[-1][1], v[-2][1] if len(v) > 1 else None)], f"20{aa}-{MES[mm.upper().replace('SET', 'SEP')]:02}-{dd}"))
    return {"pe": salida}


def israel():
    d = {}
    for x in csv.DictReader(io.StringIO(pedir("https://edge.boi.gov.il/FusionEdgeServer/sdmx/v2/data/dataflow/BOI.STATISTICS/ZCM/1.0/?lastNObservations=2&format=csv").text)):
        m = re.match(r"ZC_TSB_Z([NR])D_(\d\d)Y_MA$", x["SERIES_CODE"])
        if m and numero(x["OBS_VALUE"]) is not None:
            d.setdefault(m[1], {}).setdefault(int(m[2]), []).append((x["TIME_PERIOD"], float(x["OBS_VALUE"])))
    salida = []
    for k, n in (("N", "Bonos en shekels"), ("R", "Bonos ajustados por inflación")):
        s = {a: sorted(v) for a, v in d[k].items()}
        salida.append(curva(n, "Banco de Israel", [(a, v[-1][1], v[0][1] if len(v) > 1 else None) for a, v in s.items()], max(v[-1][0] for v in s.values()), "mensual"))
    return {"il": salida}


TESOURO = "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv"


def brasil():
    dias, limite = {}, date.today() - timedelta(days=12)
    with sesion.get(TESOURO, timeout=60, stream=True) as r:  # trae toda la historia: se lee al vuelo y queda lo último
        r.raise_for_status()
        for linea in r.iter_lines():
            c = linea.decode("latin-1").split(";")
            if len(c) < 7 or c[2][6:] not in (str(limite.year), str(date.today().year)):
                continue
            f = date(int(c[2][6:]), int(c[2][3:5]), int(c[2][:2]))
            if f >= limite:
                dias.setdefault(f, {})[c[0], c[1]] = (numero(c[3]), numero(c[4]), numero(c[6]))
    f, *resto = sorted(dias, reverse=True)
    antes = dias[resto[0]] if resto else {}
    grupos = {"Prefixado": ("Tasa fija en reales (Prefixado)", ""), "IPCA": ("Ajustados por inflación (IPCA+)", "El rendimiento es por encima de la inflación."),
              "IGPM": ("Ajustados por inflación (IPCA+)", ""), "Selic": ("Atados a la tasa del Banco Central (Selic)", "El rendimiento es lo que se suma a la tasa Selic."),
              "Renda": ("Para la jubilación y la educación (Renda+ y Educa+)", "El rendimiento es por encima de la inflación."), "Educa": ("Para la jubilación y la educación (Renda+ y Educa+)", "")}
    salida, fija = {}, []
    for (tipo, vence), (compra, venta, precio) in dias[f].items():
        titulo, nota = next(v for k, v in grupos.items() if k in tipo)
        iso = f"{vence[6:]}-{vence[3:5]}-{vence[:2]}"
        años = (date.fromisoformat(iso) - f).days / 365.25
        prev = antes.get((tipo, vence))
        nombre = re.sub(r"^Tesouro ", "", tipo).replace("com Juros Semestrais", "con cupón").replace(" Aposentadoria Extra", "")
        g = salida.setdefault(titulo, {"titulo": titulo, "nota": nota, "filas": []})
        g["filas"].append({"n": f"{nombre} {vence[6:]}", "rinde": venta, "antes": prev and prev[1], "vence": iso, "p": precio, "m": "BRL"})
        if (tipo == "Tesouro Prefixado com Juros Semestrais" or (tipo == "Tesouro Prefixado" and años < 9)) and años > .25:
            fija.append((round(años, 1), venta, prev and prev[1]))
    for g in salida.values():
        g["filas"].sort(key=lambda x: x["vence"])
    orden = list(dict.fromkeys(v[0] for v in grupos.values()))
    return {"br": [curva("Bonos a tasa fija en reales", "Tesouro Nacional", {x[0]: x for x in fija}.values(), str(f),
                         grupos=sorted(salida.values(), key=lambda g: orden.index(g["titulo"])))]}


def mensuales():
    """{país: curva de un punto} con el dato más nuevo entre el BCE, la OCDE y el FMI."""
    d = {}

    def sumar(p, periodo, valor, fuente, nota=""):
        if p in PAISES:
            d.setdefault((p, fuente, nota), {})[periodo.replace("-M", "-")] = float(valor)

    def bce():
        for x in csv.DictReader(io.StringIO(pedir("https://data-api.ecb.europa.eu/service/data/IRS/M..L.L40.CI.0000..N.Z?lastNObservations=2&format=csvdata").text)):
            if x["REF_AREA"] != "BG" or x["CURRENCY_TRANS"]:
                sumar({"GR": "gr"}.get(x["REF_AREA"], x["REF_AREA"].lower()), x["TIME_PERIOD"], x["OBS_VALUE"], "Banco Central Europeo")

    def ocde():
        for x in csv.DictReader(io.StringIO(pedir("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/.M.IRLT.PA.....?lastNObservations=2&dimensionAtObservation=AllDimensions&format=csvfile").text)):
            if x["REF_AREA"] in ISO3 and x["OBS_VALUE"]:
                sumar(ISO3[x["REF_AREA"]], x["TIME_PERIOD"], x["OBS_VALUE"], "OCDE")

    def fmi():
        t = pedir("https://api.imf.org/external/sdmx/2.1/data/IMF.STA,MFS_IR/.S13BOND_RT_PT_A_PT.M?lastNObservations=2").text
        for atr, cuerpo in re.findall(r"<Series ([^>]*)>(.*?)</Series>", t, re.S):
            p = re.search(r'COUNTRY="(\w+)"', atr)[1]
            for o in re.findall(r"<Obs ([^>]*)/?>", cuerpo):
                v, per = re.search(r'OBS_VALUE="([^"]+)"', o), re.search(r'TIME_PERIOD="([^"]+)"', o)
                if v and p in ISO3:
                    sumar(ISO3[p], per[1], v[1], "FMI", "plazo sin especificar")

    fallas = []
    with ThreadPoolExecutor(3) as t:
        for f in [t.submit(x) for x in (bce, ocde, fmi)]:
            if f.exception():
                fallas.append(f.exception())
    if len(fallas) == 3:
        raise fallas[0]
    limite, salida = f"{date.today() - timedelta(days=330):%Y-%m}", {}
    for (p, fuente, nota), v in d.items():
        f, *resto = sorted(v, reverse=True)
        mejor = salida.get(p)
        # a igual mes manda el BCE y después la OCDE; el FMI, solo para los que no tienen otro
        if f >= limite and (not mejor or (fuente != "FMI", f) > (mejor["fuente"] != "FMI", mejor["fecha"])):
            salida[p] = curva("Bono de largo plazo" if nota else "Bono a 10 años", fuente, [(10, v[f], v[resto[0]] if resto else None)], f, "mensual", **({"nota": nota} if nota else {}))
    return {p: [c] for p, c in salida.items()}


FONDOS = {"us": [("MUB", "Estados y municipios de todo el país"), ("CMF", "California"), ("NYF", "Nueva York"), ("HYD", "Municipales de alto rendimiento")],
          "ca": [("ZPS.TO", "Provincias, corto plazo"), ("ZMP.TO", "Provincias, mediano plazo"), ("ZPL.TO", "Provincias, largo plazo")]}
EN_VIVO = {"^IRX": .25, "^FVX": 5, "^TNX": 10, "^TYX": 30}


def yahoo():
    pedido = list(EN_VIVO) + [s for l in FONDOS.values() for s, _ in l]
    q = {x["symbol"]: x for x in YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(pedido)})["quoteResponse"]["result"]}
    vivo = [(a, q[s]["regularMarketPrice"], q[s].get("regularMarketPreviousClose")) for s, a in EN_VIVO.items() if q.get(s, {}).get("regularMarketPrice")]
    fondos = {p: [{"n": n, "s": s, "p": q[s]["regularMarketPrice"], "pct": q[s].get("regularMarketChangePercent"), "m": q[s]["currency"], "div": q[s].get("dividendYield")}
                  for s, n in l if q.get(s, {}).get("regularMarketPrice")] for p, l in FONDOS.items()}
    return {"us": [curva("Tasas en el mercado, ahora", "Yahoo Finance", vivo, max(q[s].get("regularMarketTime", 0) for s in EN_VIVO if s in q), "en vivo")], "fondos": fondos}


# ---------- Argentina ----------

def dias360(a, b):
    return (b.year - a.year) * 360 + (b.month - a.month) * 30 + min(b.day, 30) - min(a.day, 30)


def mover(f, meses, dia, fin=False):
    m = f.year * 12 + f.month - 1 + meses
    a, m = divmod(m, 12)
    ultimo = (date(a + m // 11, (m + 1) % 12 + 1, 1) - timedelta(days=1)).day
    return date(a, m + 1, ultimo if fin else min(dia, ultimo))


def flujo(t, emision, vence, desde):
    """Pagos posteriores a `desde`, cada 100 de valor nominal original: [(fecha, monto)] y el capital que queda."""
    if t.get("par"):  # pagan 31/3 y 30/9, salvo el último, el 31/12/2038
        fechas = [date(a, m, d) for a in range(2004, 2039) for m, d in ((3, 31), (9, 30))] + [vence]
        amort = {f: 5.0 for f in fechas if f >= date(2029, 9, 30)}
    else:
        fechas, f, k = [], vence, 0
        while f > emision:
            fechas.append(f)
            k += 1
            f = mover(vence, -k * t["cada"], vence.day, t.get("fin_de_mes"))
        fechas.reverse()
        amort = {} if t["am"] else {vence: 100}
        for primera, veces, parte, paso in t["am"] or []:
            p = date.fromisoformat(primera)
            for i in range(veces):
                amort[mover(p, i * paso, p.day, t.get("fin_de_mes"))] = parte
        if abs(sum(amort.values()) - 100) > 0.05 or not set(amort) <= set(fechas):
            raise ValueError("Las cuotas de capital no cierran")
    capital, antes, pagos, queda = 100.0, emision, [], 100.0
    for f in fechas:
        tasa = next(x for d, x in reversed(t["cup"]) if d <= antes.isoformat()) if t["cup"][0][0] <= antes.isoformat() else t["cup"][0][1]
        monto = capital * tasa / 100 * dias360(antes, f) / 360 + amort.get(f, 0)
        capital -= amort.get(f, 0)
        if f > desde:
            pagos.append((f, monto * t.get("capital", 1)))
        else:
            queda = capital
        antes = f
    return pagos, queda


def tir(pagos, precio, desde):
    """Tasa efectiva anual y duración modificada, en años."""
    if not pagos or not precio or precio <= 0:
        return None, None
    pagos = [((f - desde).days / 365, m) for f, m in pagos]
    valor = lambda r: sum(m / (1 + r) ** a for a, m in pagos)
    a, b = -0.95, 20.0
    if not valor(b) < precio < valor(a):
        return None, None
    for _ in range(80):
        r = (a + b) / 2
        a, b = (r, b) if valor(r) > precio else (a, r)
    return r * 100, sum(x * m / (1 + r) ** x for x, m in pagos) / precio / (1 + r)


feriados = {}  # año -> días


def habil(f):
    a = str(f.year)
    if a not in feriados:
        try:
            r = sesion.get(f"https://api.argentinadatos.com/v1/feriados/{a}", timeout=12)
            feriados[a] = [x["fecha"] for x in r.json()] if r.ok else []
        except Exception:
            return f.weekday() < 5  # sin feriados, el CER puede correrse un día: cambia centésimas
    return f.weekday() < 5 and f.isoformat() not in feriados[a]


def correr(f, n):
    paso = timedelta(days=1 if n > 0 else -1)
    while n:
        f += paso
        n -= paso.days if habil(f) else 0
    return f


_cer = {}


def cer(f):
    """CER de un día. El BCRA lo publica hasta el 15 del mes siguiente."""
    if f not in _cer:
        r = pedir("https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/30", params={"desde": f - timedelta(days=20), "hasta": f + timedelta(days=20), "limit": 100}).json()
        for x in r["results"][0]["detalle"]:
            _cer[date.fromisoformat(x["fecha"])] = x["valor"]
    return _cer[f]


def argentinas_diarias():
    """Dólar oficial, pago final de las letras y riesgo país."""
    oficial = pedir("https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/5", params={"desde": date.today() - timedelta(days=15), "limit": 20}).json()["results"][0]["detalle"]
    finales = {}
    for x in pedir("https://api.argentinadatos.com/v1/finanzas/letras").json()["letras"]:
        finales[x["ticker"]] = x["precioArs"] * (1 + x["teaPorcentaje"] / 100) ** (x["diasAlVencimiento"] / 365)
    riesgo = pedir("https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais/ultimo").json()
    return {"oficial": max(oficial, key=lambda x: x["fecha"])["valor"], "finales": finales, "riesgo": riesgo}


fichas = dict(AR["fichas"])
sin_ficha = {}


def buscar_ficha(s):
    """Condiciones de un bono nuevo, que no está en bonos_ar.json."""
    if s in fichas or time.time() - sin_ficha.get(s, 0) < 12 * HORA:
        return
    sin_ficha[s] = time.time()
    try:
        r = sesion.post(BYMA, json={"symbol": s, "Content-Type": "application/json"}, timeout=12)
        d = r.json()["data"][0]
        fichas[s] = {"isin": d["codigoIsin"], "titulo": re.sub(r"\s+", " ", d["denominacion"]).strip(), "emisor": d["emisor"], "moneda": d["moneda"],
                     "ley": d["ley"], "emision": d["fechaEmision"][:10], "vence": d["fechaVencimiento"][:10]}
    except Exception:
        pass  # se muestra más tarde, cuando BYMA la publique


def clase(f, t):
    if t.get("clase"):
        return t["clase"]
    n = f["titulo"].upper()
    return ("dual" if "DUAL" in n else "linked" if "VINCULAD" in n and "PBI" not in n else "pbi" if "PBI" in n else "cer" if re.search(r"\bCER\b|DISCOUNT EN PESOS|PAR EN PESOS|PAR DENOM|CUASIPAR", n)
            else "tamar" if re.search("TAMAR|BADLAR|VARIABLE", n) else "dolar" if f["moneda"] == "Dólares" else "euro" if f["moneda"] == "Euro"
            else "fija" if re.search("CAPITALIZABLE|TASA FIJA", n) else "cer" if "A LA PAR EN PESOS" in n else "otro")


MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()


def nombre_corto(f, t, c):
    if t.get("nombre"):
        return t["nombre"]
    letra = f["titulo"].upper().startswith("LETRA")
    base = {"fija": "Lecap" if letra else "Boncap", "cer": "Lecer" if letra else "Boncer", "linked": "Lelink" if letra else "Bono dólar linked", "dual": "Dual CER y TAMAR", "tamar": "Letra TAMAR" if letra else "Bono TAMAR"}.get(c)
    return f"{base} {int(f['vence'][8:])} {MESES[int(f['vence'][5:7]) - 1]} {f['vence'][:4]}" if base else f["titulo"].capitalize()[:60]


EMISORES = {"Gobierno Nacional": "Nación", "Banco Central de la República Argentina": "Banco Central"}
GRUPOS_AR = [  # (clase, ¿subsoberano?, título, explicación)
    ("dolar", False, "Nación y Banco Central, en dólares", "Quien tiene un Bopreal 1A, 1B o 1C puede rescatarlo antes, en pesos; acá el rendimiento supone cobrarlo en dólares en las fechas previstas."),
    ("cer", False, "Nación, en pesos ajustados por inflación (CER)", "El rendimiento es por encima de la inflación."),
    ("fija", False, "Nación, en pesos a tasa fija", "El rendimiento es en pesos, sin descontar la inflación."),
    ("linked", False, "Nación, atados al dólar oficial", "El rendimiento es por encima de lo que suba el dólar oficial."),
    ("tamar", False, "Nación, en pesos a tasa variable y duales", "No llevan rendimiento: depende de tasas que todavía no se conocen."),
    ("pbi", False, "Cupones atados al PBI", "Pagan solo si la economía crece por encima de una base, así que no tienen un rendimiento calculable."),
    ("dolar", True, "Provincias y ciudades, en dólares", ""),
    ("pesos", True, "Provincias y ciudades, en pesos", "Los ajustados por CER llevan el rendimiento por encima de la inflación. Los de tasa variable no llevan, porque depende de tasas futuras.")]


detalle = {}  # símbolo -> lo que muestra la ficha de cada bono y no entra en la tabla


def argentina(diario):
    datos = {}
    for lista in ("arg_bonds", "arg_notes"):
        datos |= {x["symbol"]: x for x in pedir("https://data912.com/live/" + lista, timeout=15).json() if x.get("c")}
    if "AL30" not in datos or "AL30D" not in datos:
        raise RuntimeError("data912 devolvió los bonos incompletos")
    raiz = lambda s: s[:-1] if s[-1] in "CD" and s[:-1] in datos else s
    nuevos = [s for s in {raiz(s) for s in datos} if s not in fichas]
    with ThreadPoolExecutor(3) as t:
        list(t.map(buscar_ficha, nuevos[:12]))
    grupos = {}
    for s in datos:
        if raiz(s) in fichas:
            grupos.setdefault(fichas[raiz(s)]["isin"] or s, []).append(s)
    mep = datos["AL30"]["c"] / datos["AL30D"]["c"]
    hoy = datetime.now(timezone(timedelta(hours=-3))).date()
    liquida = correr(hoy, 1)
    salida = {(c, sub): {"titulo": n, "nota": nota, "sub": sub, "filas": []} for c, sub, n, nota in GRUPOS_AR}
    for ss in grupos.values():
        pesos = max(ss, key=lambda s: datos[s]["c"])
        en_usd = next((s for s in ss if s != pesos and s.endswith("D") and datos[s]["c"] * 100 < datos[pesos]["c"]), None)
        s = pesos if pesos in fichas else raiz(pesos)
        f, t = fichas[s], AR["terminos"].get(s, {})
        c = clase(f, t)
        emision, vence = date.fromisoformat(f["emision"]), date.fromisoformat(f["vence"])
        if vence <= hoy:
            continue
        x, precio, moneda = datos[pesos], datos[pesos]["c"], "ARS"
        if c in ("dolar", "pbi") and en_usd and (datos[en_usd].get("v") or not x.get("v")):
            x, precio, moneda = datos[en_usd], datos[en_usd]["c"], "USD"
        elif c == "dolar":
            precio, moneda = precio / mep, "USD"
        fila = {"n": nombre_corto(f, t, c), "s": s, "titulo": f["titulo"], "emisor": EMISORES.get(f["emisor"], re.sub(r"^(Provincia|Municipalidad) (de la |del |de )", "", f["emisor"]).replace("Ciudad Autónoma de", "Ciudad de")),
                "ley": {"Extranjera": "extranjera", "Nacional": "argentina"}.get(f["ley"], ""), "vence": f["vence"], "p": precio, "m": moneda,
                "pct": x.get("pct_change"), "quieto": not x.get("v"), "tipo": {"cer": "CER", "tamar": "tasa variable", "fija": "tasa fija"}.get(c, "")}
        try:
            r = d = None
            pagos, factor, queda = [], 1, 100
            if c == "dolar" and t:
                pagos, queda = flujo(t, emision, vence, liquida)
                r, d = tir(pagos, precio, liquida)
            elif c == "cer" and (t or re.search("CERO CUP|A DESCUENTO", f["titulo"].upper()) or f["titulo"].upper().startswith("LETRA")):
                ajuste = cer(correr(liquida, -10)) / (AR["cer"].get(s) or cer(correr(emision, -10)))
                pagos, queda = flujo(t, emision, vence, liquida) if t else ([(vence, 100)], 100)
                factor = ajuste
                r, d = tir(pagos, precio / ajuste, liquida)
            elif c == "linked":
                pagos, factor = [(vence, 100)], diario["oficial"]
                r, d = tir(pagos, precio / factor, liquida)
            elif c == "fija" and t:
                pagos, queda = flujo(t, emision, vence, liquida)
                r, d = tir(pagos, precio, liquida)
            elif c == "fija" and s in diario["finales"]:
                pagos = [(vence, diario["finales"][s])]
                r, d = tir(pagos, precio, liquida)
            if r is not None and not (fila["quieto"] and c != "dolar"):  # en pesos, un precio viejo da un rendimiento falso
                fila |= {"rinde": round(r, 2), "dur": round(d, 2)}
        except Exception as e:
            fila["error"] = repr(e)[:100]
        vivos = sorted(ss, key=lambda q: (q != pesos, q != en_usd))
        detalle[s] = {"clase": c, "pagos": [[f.isoformat(), round(q, 4)] for f, q in pagos], "factor": factor, "queda": round(queda, 2), "supone": False, "tasa": None,
                      "precios": [{"s": q, "p": datos[q]["c"], "m": "ARS" if datos[q]["c"] * 100 > datos[pesos]["c"] else "USD", "afuera": q.endswith("C") and q[:-1] in datos, "pct": datos[q].get("pct_change"), "v": datos[q].get("v")} for q in vivos],
                      "motivo": "" if fila.get("rinde") is not None else "Paga solo si la economía crece por encima de una base." if c == "pbi" else "El interés es variable: depende de tasas que todavía no se conocen." if c in ("tamar", "dual") else
                      "Hoy no se operó, y con un precio viejo el rendimiento daría mal." if fila["quieto"] else "Faltan datos de sus condiciones para calcularlo."}
        sub = f["emisor"] not in EMISORES
        clave = ("dolar" if c in ("dolar", "euro") else "pesos", True) if sub else ({"dual": "tamar", "otro": "tamar", "euro": "dolar"}.get(c, c), False)
        salida[clave]["filas"].append(fila)
    for g in salida.values():
        g["filas"].sort(key=lambda x: x["vence"])
    return {"grupos": [g for g in salida.values() if g["filas"]], "riesgo": diario["riesgo"], "hora": time.time()}


# ---------- memoria y armado ----------

# nombre: [cada cuánto renovar, tarea]
FUENTES = {"yahoo": [60, yahoo], "ar_diario": [3 * HORA, argentinas_diarias], "ar": [45, None], "tesoro": [3 * HORA, tesoro], "bce": [6 * HORA, bce_curvas],
           "bundesbank": [4 * HORA, bundesbank], "espana": [8 * HORA, espana], "riksbank": [6 * HORA, riksbank], "norges": [6 * HORA, norges],
           "inglaterra": [6 * HORA, inglaterra], "canada": [6 * HORA, canada], "japon": [6 * HORA, japon], "sudafrica": [6 * HORA, sudafrica],
           "peru": [6 * HORA, peru], "israel": [12 * HORA, israel], "brasil": [12 * HORA, brasil], "mensuales": [24 * HORA, mensuales]}
memoria, errores, ocupadas = {}, {}, {}
candado, obreros = threading.Lock(), ThreadPoolExecutor(8)


def cargar_recuerdo():
    """Lo diario y lo mensual sobrevive al cierre de Noobinal, para no volver a descargarlo."""
    try:
        for k, (t, d) in json.loads(RECUERDO.read_text(encoding="utf-8")).items():
            if k in FUENTES and FUENTES[k][0] >= HORA and (k != "tesoro" or "pasado" in d["us"][0]):  # lo guardado por una versión anterior no la trae
                memoria[k] = (t, d)
    except Exception:
        memoria.clear()


cargar_recuerdo()


def renovar(k):
    try:
        dato = argentina(memoria["ar_diario"][1]) if k == "ar" else FUENTES[k][1]()
        with candado:
            memoria[k] = (time.time(), dato)
            errores.pop(k, None)
            guardar = {n: v for n, v in memoria.items() if FUENTES[n][0] >= HORA} if FUENTES[k][0] >= HORA else None
            if guardar:
                temporal = RECUERDO.with_suffix(".tmp")
                temporal.write_text(json.dumps(guardar), encoding="utf-8")
                temporal.replace(RECUERDO)
    except Exception as e:
        errores[k] = (time.time(), repr(e)[:200])
    finally:
        with candado:
            ocupadas.pop(k, None)


def poner_al_dia(espera=6, solo=None):
    """Pide lo vencido, o solo las fuentes de `solo`. Vuelve cuando está todo o a los `espera` segundos; lo que falte sigue de fondo."""
    def lanzar(nombres):
        ahora, tareas = time.time(), []
        with candado:
            for k in nombres:
                vieja = ahora - memoria.get(k, (0,))[0] > FUENTES[k][0]
                castigo = ahora - errores.get(k, (0,))[0] < min(300, FUENTES[k][0])  # si falló, no insistir enseguida
                if vieja and not castigo and k not in ocupadas:
                    ocupadas[k] = obreros.submit(renovar, k)
                if k in ocupadas:
                    tareas.append(ocupadas[k])
        return tareas
    fin = time.time() + espera
    primeras = lanzar(solo or [k for k in FUENTES if k != "ar"])
    diario = ocupadas.get("ar_diario")
    if diario and "ar_diario" not in memoria:
        wait([diario], timeout=espera)
    if "ar_diario" in memoria:
        primeras += lanzar(["ar"])
    wait(primeras, timeout=max(0, fin - time.time()))


def curvas_de(p):
    propias = [c for k in FUENTES if k not in ("ar", "ar_diario", "mensuales") for c in memoria.get(k, (0, {}))[1].get(p, [])]
    if not any(8 <= x[0] <= 12 for c in propias for x in c["puntos"]):  # sin un plazo cercano a 10 años no se puede comparar con el resto
        propias = memoria.get("mensuales", (0, {}))[1].get(p, []) + propias
    return propias


def referencia(p):
    """El rendimiento que representa al país en la lista: el más cercano a 10 años de su primera curva."""
    if p == "ar":
        filas = {x["s"]: x for g in memoria.get("ar", (0, {"grupos": []}))[1]["grupos"] for x in g["filas"]}
        x = filas.get("GD35")
        return x and x.get("rinde") and {"v": x["rinde"], "plazo": "Global 2035, en dólares", "frec": "en vivo"}
    cs = [c for c in curvas_de(p) if c["puntos"] and not c.get("sub")]
    if not cs:
        return None
    c = cs[0]
    a, v, antes = min(c["puntos"], key=lambda x: abs(x[0] - 10))
    return {"v": v, "antes": antes, "plazo": c.get("nota") or (f"{a:g}".replace(".", ",") + " años"), "fecha": c["fecha"], "frec": c["frec"]}


def resumen():
    poner_al_dia()
    fondos = memoria.get("yahoo", (0, {}))[1].get("fondos", {})
    salida = []
    for p, (n, region, zona) in PAISES.items():
        r = referencia(p)
        if r:
            salida.append({"id": p, "n": n, "region": region, "zona": zona, "sub": p in ("ar", "de") or bool(fondos.get(p)), **r})
    return {"paises": salida, "faltan": sorted(ocupadas), "errores": {k: e for k, (_, e) in errores.items()}}


def pais(p):
    if p not in PAISES:
        raise LookupError("No hay datos de bonos de ese país")
    poner_al_dia()
    n, region, zona = PAISES[p]
    cs = curvas_de(p)
    d = {"id": p, "n": n, "region": region, "zona": zona, "ref": referencia(p), "curvas": cs,
         "grupos": [g for c in cs for g in c.get("grupos", [])], "fondos": memoria.get("yahoo", (0, {}))[1].get("fondos", {}).get(p, []), "faltan": sorted(ocupadas)}
    if p == "ar":
        x = memoria.get("ar")
        if not x:
            raise RuntimeError(errores.get("ar", errores.get("ar_diario", (0, "todavía sin datos")))[1])
        d |= {"grupos": x[1]["grupos"], "riesgo": x[1]["riesgo"], "hora": x[1]["hora"]}
    return d
