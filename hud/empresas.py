"""Bonos de empresas argentinas (obligaciones negociables) y la ficha de cualquier bono que cotiza en Buenos Aires.

  - Precios: data912. Cada bono cotiza con una letra final: O en pesos, D en dólares, C en dólares en el exterior.
  - Condiciones: fichas técnicas de BYMA, guardadas en bonos_empresas.json. Las de un bono nuevo se piden al verlo por primera vez.
  - Historia de precios: el gráfico de BYMA.

BYMA escribe el interés y las cuotas en texto libre («FIJO DE 8,75%», «EN TRES CUOTAS»). El rendimiento se calcula solo si el interés es
fijo y todo el capital se devuelve al final: en los que devuelven en cuotas, BYMA no dice en qué fechas ni cuánto falta.
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import bonos
import fichas as yahoo

GUARDADO = json.loads((bonos.AQUI / "bonos_empresas.json").read_text(encoding="utf-8"))
fichas, NOMBRES = dict(GUARDADO["fichas"]), GUARDADO["nombres"]
GRAFICO = "https://open.bymadata.com.ar/vanoms-be-core/rest/api/bymadata/free/chart/historical-series/history"
RANGOS = {"1mo": 31, "6mo": 183, "1y": 366, "2y": 731}  # BYMA no da más de dos años
CLASES = {"dolar": "bono-dolar", "cer": "bono-cer", "fija": "bono-fija", "linked": "bono-linked", "tamar": "bono-variable", "dual": "bono-variable", "pbi": "bono-pbi", "euro": "bono"}


def texto(t):
    return re.sub(r"\s+", " ", re.split(r"(?i)la totalidad de las|constan? en el", t or "")[0]).strip()


def byma(s):
    """Las condiciones de un bono, como las escribe BYMA."""
    d = bonos.sesion.post(bonos.BYMA, json={"symbol": s, "Content-Type": "application/json"}, timeout=12).json()["data"]
    if not d:
        raise LookupError(f"BYMA no tiene las condiciones de {s}")
    x = d[0]
    return {"emisor": x["emisor"].strip(), "titulo": texto(x["denominacion"]), "moneda": x["moneda"], "ley": x.get("ley") or "", "emision": (x["fechaEmision"] or "")[:10], "vence": (x["fechaVencimiento"] or "")[:10],
            "interes": texto(x.get("interes")), "amortiza": texto(x.get("formaAmortizacion")), "minimo": x.get("denominacionMinima"), "nominal": x.get("montoNominal"), "isin": x.get("codigoIsin"), "garantia": x.get("tipoGarantia") or ""}


sin_ficha = {}


def buscar_ficha(r, simbolo):
    if r in fichas or time.time() - sin_ficha.get(r, 0) < 12 * bonos.HORA:
        return
    sin_ficha[r] = time.time()
    try:
        fichas[r] = byma(simbolo)
    except Exception:
        pass  # sale sin condiciones y se vuelve a probar más tarde


def quien(emisor):
    return next((c for p, c in NOMBRES.items() if emisor.startswith(p)), None) or re.sub(r",? (S\.? ?A\.?.*|S\.R\.L\.?|SOCIEDAD ANONIMA)$", "", emisor).strip().title()


def nombre(f):
    t = f["titulo"]
    if len(t) > 23 and (m := re.search(r"(?i)\bclase \S+", t)):  # «Trigésima Cuarta Serie Clase L»
        t = m[0]
    t = t if len(t) < 34 else t[:32].rsplit(" ", 1)[0] + "…"
    t = re.sub(r"\b(CLASE|SERIE|GARANTIZADAS)\b", lambda m: m[0].capitalize(), t)
    return f"{quien(f['emisor'])}, {t[0].lower() + t[1:]}"


def tasa(f):
    """(interés anual, cada cuántos meses paga, ¿lo dice BYMA?) o el motivo por el que no se puede calcular."""
    i, a = f["interes"], f["amortiza"]
    if f["moneda"] == "Pesos" or re.search(r"(?i)tamar|badlar|referencia|margen", i):
        return "El interés es variable: depende de tasas que todavía no se conocen."
    if f["moneda"] == "UVA":
        return "Se ajusta por inflación (UVA) y lo que va a pagar depende de la inflación que venga."
    if re.search(r"(?i)\bcero\b", i):
        return "No paga intereses. Suele ser de los que se cobran en pesos, al dólar oficial."
    if not re.fullmatch(r"(?i)(en )?(una? )?(solo |sola |único |unico )?(pago |cuota )?(al )?ven\w*imiento\.?", a):
        return "Devuelve el capital en cuotas y BYMA no dice en qué fechas ni cuánto falta devolver." if a else "BYMA no dice cómo devuelve el capital."
    n = re.findall(r"(\d+(?:[.,]+\d+)?)\s*%", i)  # una dice «7.,25%»
    if len(n) != 1 or re.search(r"(?i)escalon|condiciones", i):
        return "BYMA no dice cuánto interés paga." if not n else "El interés cambia con el tiempo y BYMA no da todos los detalles."
    n = float(re.sub(r"[.,]+", ".", n[0]))
    if n < 3:
        return "Paga un interés casi nulo. Suele ser de los que se cobran en pesos, al dólar oficial."
    cada = next((m for p, m in (("trimestr", 3), ("mensual", 1), ("semestr", 6), ("pagos anual", 12)) if p in i.lower()), None)
    return n, cada or 6, cada is not None


def raiz(s):
    return s[:-1]


def leer():
    """{raíz: {letra: cotización}} con los precios de ahora."""
    d = {}
    for x in bonos.pedir("https://data912.com/live/arg_corp", timeout=15).json():
        if x.get("c"):
            d.setdefault(raiz(x["symbol"]), {})[x["symbol"][-1]] = x
    if len(d) < 50:
        raise RuntimeError("data912 devolvió los bonos de empresas incompletos")
    nuevos = [r for r in d if r not in fichas]
    with ThreadPoolExecutor(3) as t:
        list(t.map(lambda r: buscar_ficha(r, next(iter(d[r].values()))["symbol"]), nuevos[:12]))
    return d


def mep():
    return next((x["p"] for x in (bonos.detalle.get("AL30") or {}).get("precios", []) if x["m"] == "ARS"), 0) / next((x["p"] for x in (bonos.detalle.get("AL30") or {}).get("precios", []) if x["m"] == "USD"), 1) or None


def fila(r, xs, hoy, liquida, cambio, abierto):
    f = fichas.get(r)
    pesos, usd = xs.get("O") or xs.get("P") or xs.get("L"), xs.get("D")
    if not f or f["vence"] and f["vence"] <= hoy.isoformat():
        return None
    x, p, m = (usd, usd["c"], "USD") if usd else (pesos, pesos and pesos["c"], "ARS")
    if usd and pesos and cambio and not usd.get("v") and pesos.get("v"):  # hoy solo se operó en pesos
        x, p = pesos, pesos["c"] / cambio
    if not x:
        x, p, m = xs["C"], xs["C"]["c"], "USD"
    vence = f["vence"] if f["vence"][:4] < "2100" else ""  # hay una cargada con el año 2202
    y = {"n": nombre(f), "s": r, "titulo": f["titulo"], "emisor": quien(f["emisor"]), "ley": "", "vence": vence, "p": p, "m": m, "pct": x.get("pct_change"), "quieto": not x.get("v"), "tipo": ""}
    t, motivo, pagos = tasa(f), "", []
    if isinstance(t, str):
        motivo = t
    elif not vence or not f["emision"]:
        motivo = "BYMA no informa bien sus fechas."
    elif not usd:
        motivo = "Solo cotiza en pesos y BYMA no aclara si paga en dólares o en pesos al dólar oficial."
    elif y["quieto"] and abierto:
        motivo = "Hoy no se operó, y con un precio viejo el rendimiento daría mal."
    elif (date.fromisoformat(vence) - hoy).days < 90:
        motivo = "Vence en menos de tres meses: a tan poco plazo, unos centavos de diferencia en el precio cambian mucho el número."
    else:
        pagos, _ = bonos.flujo({"cada": t[1], "cup": [["1900-01-01", t[0]]], "am": None}, date.fromisoformat(f["emision"]), date.fromisoformat(vence), liquida)
        rinde, dur = bonos.tir(pagos, p, liquida)
        if rinde is None or not -10 < rinde < 50:
            motivo = "El último precio no es confiable: hace tiempo que no se opera."
            pagos = []
        else:
            y |= {"rinde": round(rinde, 2), "dur": round(dur, 2)}
    d = {"pagos": [[f.isoformat(), round(q, 4)] for f, q in pagos], "factor": 1, "queda": 100, "motivo": motivo, "supone": not isinstance(t, str) and not t[2] and bool(pagos), "tasa": None if isinstance(t, str) else t[0],
         "precios": [{"s": q["symbol"], "p": q["c"], "m": "ARS" if k in "OPL" else "USD", "afuera": k == "C", "pct": q.get("pct_change"), "v": q.get("v")} for k, q in sorted(xs.items(), key=lambda z: "ODCPL".index(z[0]) if z[0] in "ODCPL" else 9)]}
    return y, d


def todas():
    """{raíz: (fila, detalle)} de los que siguen vigentes."""
    def hacer():
        bonos.poner_al_dia(6, ("ar_diario",))
        hoy = datetime.now(timezone(timedelta(hours=-3))).date()
        liquida, d = bonos.correr(hoy, 1), leer()
        try:
            cambio = mep()
        except Exception:
            cambio = None
        salida, abierto = {}, any(x.get("v") for xs in d.values() for x in xs.values())  # antes de abrir, nadie operó todavía
        for r, xs in d.items():
            try:
                if y := fila(r, xs, hoy, liquida, cambio, abierto):
                    salida[r] = y
            except Exception as e:
                print("Bonos de empresas:", r, repr(e)[:120], flush=True)
        return salida
    return yahoo.recordar("bonos-empresas", 45, hacer)


def grupo():
    """Para la sección Bonos: uno más de los grupos de la Argentina."""
    filas = sorted((x[0] for x in todas().values()), key=lambda x: (x["quieto"], x["n"].lower()))
    return {"titulo": "Empresas (obligaciones negociables)", "sub": False, "empresa": True, "filas": filas,
            "nota": "Préstamos a empresas. Primero, los que se operaron hoy. Los que no llevan rendimiento devuelven el capital en cuotas, pagan un interés variable o les faltan datos: el motivo está en su ficha."}


def historia(s, rango):
    def hacer():
        ahora = int(time.time())
        for plazo in ("24HS", "CI"):
            d = bonos.pedir(GRAFICO, params={"symbol": f"{s} {plazo}", "resolution": "D", "from": ahora - RANGOS[rango] * 86400, "to": ahora}, timeout=20).json()
            if d.get("t"):
                return [[f"{datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d}", c] for t, c in zip(d["t"], d["c"]) if c]
        return []
    return yahoo.recordar(("bono-historia", s, rango), 1800, hacer)


def ver(s):
    """Todo lo que se sabe de un bono argentino, del Estado o de una empresa."""
    s = pedido = s.upper()
    empresas = todas()
    bonos.poner_al_dia(6, ("ar_diario",))
    publicos = {x["s"]: (x, g) for g in bonos.memoria.get("ar", (0, {"grupos": []}))[1]["grupos"] for x in g["filas"]}
    if s not in publicos and s not in empresas:  # AL30D o YMCXO: el mismo bono, con la letra de la moneda
        s = next((k for k, d in bonos.detalle.items() if any(p["s"] == s for p in d["precios"])), raiz(s))
    if s in publicos:
        x, g = publicos[s]
        d = bonos.detalle.get(s) or {}
        clave, sub, vivo = CLASES.get(d.get("clase"), "bono"), g["sub"], bonos.fichas[s]
        try:
            f = yahoo.recordar(("bono-condiciones", s), 86400, lambda: byma(s))
        except Exception:
            f = {**vivo, "interes": "", "amortiza": "", "minimo": None, "nominal": None, "garantia": ""}
    elif s in empresas:
        x, d = empresas[s]
        f, clave, sub = fichas[s], "bono-empresa", False
    else:
        raise LookupError(f"No encontré un bono argentino vigente con el símbolo {pedido}")
    return {**x, **d, "nombre": x["n"], "titulo": f["titulo"], "deuda": f["emisor"], "clave": clave, "sub": sub, "empresa": s in empresas and s not in publicos, "isin": f["isin"], "emision": f["emision"], "moneda": f["moneda"],
            "accion": next((s for p, s in GUARDADO["acciones"].items() if f["emisor"].startswith(p)), None),
            "interes": f["interes"], "amortiza": f["amortiza"], "minimo": f["minimo"], "nominal": f["nominal"], "garantia": f["garantia"]}
