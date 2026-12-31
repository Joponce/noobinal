"""Economía por país: inflación, crecimiento, desempleo, deuda y tamaño, con historia y proyección. Para la Argentina, además, reservas, tasas y riesgo país.

Fuentes (gratuitas y con permiso de uso citándolas):
  - Fondo Monetario Internacional, World Economic Outlook: un dato por año, con proyecciones. Sale en abril y octubre; acá se pide una vez
    por semana, en una sola consulta, porque no permite bajar toda la base.
  - Eurostat (Europa) y OCDE (el resto): el último dato mensual de inflación y desempleo.
  - BCRA y argentinadatos (riesgo país): los datos argentinos.
Si una falla queda lo último que se guardó en la carpeta temporal. Las proyecciones son del FMI: Noobinal no pronostica nada.
"""
import csv
import io
import json
import re
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import bonos
import fichas

RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-economia.json"
VERSION, SEMANA, DIA = 1, 7 * 86400, 86400
DESDE = 2005
# la inflación es de diciembre a diciembre, que es como se la nombra en la Argentina, y no el promedio del año
QUE = {"PCPIEPCH": "inflacion", "NGDP_RPCH": "crecimiento", "LUR": "desempleo", "GGXWDG_NGDP": "deuda", "NGDPDPC": "persona", "NGDPD": "pbi", "LP": "gente"}
ISO3 = {c: i for i, c in bonos.ISO3.items()} | {"ar": "ARG", "br": "BRA", "pe": "PER", "eu": "G163", "cy": "CYP", "mt": "MLT"}
DE3 = {i: c for c, i in ISO3.items()}
EUROSTAT = {"eu": "EA", "gr": "EL"} | {c: c.upper() for c in "de fr it es ch nl be pt ie at fi se no dk is pl cz hu ro bg hr sk si ee lv lt lu cy mt".split()}
VIEJO = 200  # días: un dato mensual más viejo que esto ya no dice cómo está el país
BCRA = {"mes": 27, "esperada": 29, "reservas": 1, "plazo": 12}
_candado = threading.Lock()


def fmi():
    """{"publicado": día, "paises": {id: {dato: {año: valor}}}}"""
    t = bonos.pedir("https://api.imf.org/external/sdmx/2.1/data/IMF.RES,WEO/" + "+".join(ISO3.values()) + "." + "+".join(QUE) + ".A",
                    params={"startPeriod": DESDE}, timeout=60).text
    paises = {}
    for atr, cuerpo in re.findall(r"<Series ([^>]*)>(.*?)</Series>", t, re.S):
        p, q = DE3.get(re.search(r'COUNTRY="(\w+)"', atr)[1]), QUE.get(re.search(r'INDICATOR="(\w+)"', atr)[1])
        if p and q:
            paises.setdefault(p, {})[q] = {a: round(float(v), 3) for a, v in re.findall(r'TIME_PERIOD="(\d{4})" OBS_VALUE="(-?[\d.]+(?:E-?\d+)?)"', cuerpo)}
    if len(paises) < 40:
        raise RuntimeError(f"el FMI devolvió {len(paises)} países")
    for d in paises.values():  # el tamaño de la zona euro llega sin la cantidad de gente
        if d.get("pbi") and d.get("gente") and not d.get("persona"):
            d["persona"] = {a: round(v / d["gente"][a], 1) for a, v in d["pbi"].items() if d["gente"].get(a)}
    return {"publicado": re.search(r'PUBLICATION_DATE="([\d-]{10})', t)[1], "paises": paises}


def eurostat():
    r = bonos.pedir("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr",
                    params=[("format", "JSON"), ("lang", "EN"), ("unit", "RCH_A"), ("coicop18", "TOTAL"), ("lastTimePeriod", 3), *(("geo", g) for g in EUROSTAT.values())]).json()
    lugar = {k: r["dimension"][k]["category"]["index"] for k in ("geo", "time")}
    n, de, salida = len(lugar["time"]), {g: c for c, g in EUROSTAT.items()}, {}
    for g, i in lugar["geo"].items():
        for mes, j in sorted(lugar["time"].items()):  # queda el último mes que tenga dato
            v = r["value"].get(str(i * n + j))
            if v is not None:
                salida[de[g]] = {"v": v, "mes": mes, "fuente": "Eurostat"}
    return salida


def ocde(clave):
    t = bonos.pedir("https://sdmx.oecd.org/public/rest/data/" + clave, params={"lastNObservations": 1, "dimensionAtObservation": "AllDimensions", "format": "csvfile"}, timeout=60).text
    otras, salida = {"EA20": "eu", "EA": "eu"}, {}
    for x in csv.DictReader(io.StringIO(t)):
        p = DE3.get(x["REF_AREA"]) or otras.get(x["REF_AREA"])
        if p and x["OBS_VALUE"]:
            salida[p] = {"v": round(float(x["OBS_VALUE"]), 2), "mes": x["TIME_PERIOD"], "fuente": "OCDE"}
    return salida


def precios_del_mes():
    return {**ocde("OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/.M.N.CPI.PA._T.N.GY"), **eurostat()}


def desempleo_del_mes():
    return ocde("OECD.SDD.TPS,DSD_LFS@DF_IALFS_UNE_M,1.0/..._Z.Y._T.Y_GE15..M")


def argentina():
    desde = date.today() - timedelta(days=5 * 366)

    def bcra(n):
        r = bonos.pedir(f"https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{n}", params={"desde": desde, "limit": 3000}).json()
        return sorted([x["fecha"], x["valor"]] for x in r["results"][0]["detalle"])

    def riesgo():
        return sorted([x["fecha"], x["valor"]] for x in bonos.pedir("https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais").json() if x["fecha"] >= desde.isoformat())
    salida, fallas = {}, []
    with ThreadPoolExecutor(3) as t:
        for k, f in {**{k: t.submit(bcra, n) for k, n in BCRA.items()}, "riesgo": t.submit(riesgo)}.items():
            try:
                salida[k] = f.result()
            except Exception as e:
                fallas.append(f"{k}: {e!r}"[:120])
    if fallas:
        print("Economía:", "; ".join(fallas), flush=True)
    if not salida:
        raise RuntimeError("no llegaron los datos argentinos")
    return salida


PARTES = {"fmi": (SEMANA, fmi), "precios": (DIA, precios_del_mes), "trabajo": (DIA, desempleo_del_mes), "argentina": (6 * 3600, argentina)}


def leer():
    try:
        d = json.loads(RECUERDO.read_text(encoding="utf-8"))
        return d if d.get("version") == VERSION else {}
    except (OSError, ValueError):
        return {}


def traer(k):
    """El dato guardado si está fresco; si no, uno nuevo, y si la fuente falla, el guardado aunque sea viejo."""
    vale, hacer = PARTES[k]

    def pedir():
        with _candado:
            g = leer().get(k)
        if g and time.time() - g["t"] < vale:
            return g["d"]
        try:
            d = hacer()
        except Exception as e:
            print("Economía:", k, repr(e)[:160], flush=True)
            if g:
                return g["d"]
            raise
        if k == "argentina" and g:
            d = {**g["d"], **d}  # si faltó una sola, queda la anterior
        with _candado:
            RECUERDO.write_text(json.dumps({**leer(), "version": VERSION, k: {"t": time.time(), "d": d}}, ensure_ascii=False), encoding="utf-8")
        return d
    return fichas.recordar(("economia", k), 1800, pedir)


def todo():
    with ThreadPoolExecutor(4) as t:
        partes = {k: t.submit(traer, k) for k in ("fmi", "precios", "trabajo")}
        base = partes["fmi"].result()
        otros = {}
        for k in ("precios", "trabajo"):
            try:
                otros[k] = partes[k].result()
            except Exception:
                otros[k] = {}
    corte = (date.today() - timedelta(days=VIEJO)).isoformat()[:7]
    return base, {k: {p: x for p, x in d.items() if x["mes"] >= corte} for k, d in otros.items()}


def anio(base):
    """El año en curso para el FMI: desde ahí, todo es estimado."""
    return base["publicado"][:4]


def ver():
    base, _ = todo()
    a = anio(base)
    return {"anio": int(a), "publicado": base["publicado"],
            "paises": [{"id": p, "n": n, "region": r, **{k: base["paises"][p].get(k, {}).get(a) for k in ("inflacion", "crecimiento", "desempleo")}}
                       for p, (n, r, _) in bonos.PAISES.items() if p in base["paises"]]}


def por_semana(filas):
    """El último dato de cada semana: para dibujar cinco años alcanza."""
    ultimo = {}
    for f, v in filas:
        ultimo[date.fromisoformat(f).isocalendar()[:2]] = [f, v]
    return list(ultimo.values())


def pais(p):
    if p not in bonos.PAISES:
        raise LookupError("No conozco ese país")
    base, mes = todo()
    d = base["paises"].get(p)
    if not d:
        raise LookupError("El FMI no publica datos de este país")
    salida = {"id": p, "n": bonos.PAISES[p][0], "zona": bonos.PAISES[p][2], "anio": int(anio(base)), "publicado": base["publicado"], "datos": d,
              "mes": {"inflacion": mes["precios"].get(p), "desempleo": mes["trabajo"].get(p)}}
    if p == "ar":
        try:
            salida["argentina"] = {k: x if k in ("mes", "esperada") else por_semana(x) for k, x in traer("argentina").items()}
        except Exception as e:
            print("Economía:", repr(e)[:120], flush=True)
    return salida
