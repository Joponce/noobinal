"""Monedas del mundo: cuánto vale cada una ahora y cuánto cambió contra el dólar.

El precio de ahora es de Yahoo Finance. Los cambios de una semana, un mes y un año salen del Banco Central argentino, que publica casi todas
las monedas por día, y del Banco Central Europeo para las que faltan: la historia de Yahoo viene de otra fuente que su precio de ahora
y en algunas (el sol, el guaraní, el boliviano) daba cambios de 3% que no existieron.
Los precios son "cuántas unidades se dan por un dólar". El cambio de una moneda es lo que ganó o perdió ella contra el dólar.
"""
import csv
import io
import json
from datetime import date, timedelta
from pathlib import Path

import bonos
import fichas
import interior

LISTA = json.loads((Path(__file__).resolve().parent / "monedas.json").read_text(encoding="utf-8"))
PLAZOS = {"semana": 7, "mes": 30, "anio": 365}
SIMBOLO = {c: c + "=X" for r in LISTA.values() for c, *_ in r if c != "USD"}
DEL_BCE = ["MXN", "PLN", "HUF", "KRW", "THB", "IDR", "MYR", "PHP"]


def bcra(dia):
    """(día, {moneda: dólares que vale una}) del último día publicado hasta `dia`."""
    def hacer():
        for atras in range(8):
            r = bonos.pedir("https://api.bcra.gob.ar/estadisticascambiarias/v1.0/Cotizaciones", params={"fecha": (dia - timedelta(days=atras)).isoformat()}).json().get("results") or {}
            pesos = {x["codigoMoneda"]: x["tipoCotizacion"] for x in r.get("detalle") or [] if x.get("tipoCotizacion")}
            if pesos.get("USD"):
                return r["fecha"], {c: v / pesos["USD"] for c, v in pesos.items()} | {"ARS": 1 / pesos["USD"]}
        raise RuntimeError(f"el BCRA no publicó monedas cerca del {dia}")
    return fichas.recordar(("monedas-bcra", dia), 3 * 3600, hacer)


def bce():
    """{moneda: [(día, dólares que vale una)]}. El BCE las publica contra el euro."""
    def hacer():
        t = bonos.pedir(f"https://data-api.ecb.europa.eu/service/data/EXR/D.{'+'.join(['USD', *DEL_BCE])}.EUR.SP00.A",
                        params={"startPeriod": (date.today() - timedelta(days=380)).isoformat(), "format": "csvdata"}).text
        por = {}
        for f in csv.DictReader(io.StringIO(t)):
            if f["OBS_VALUE"]:
                por.setdefault(f["CURRENCY"], {})[f["TIME_PERIOD"]] = float(f["OBS_VALUE"])
        return {c: [(d, por["USD"][d] / v) for d, v in sorted(por[c].items()) if d in por["USD"]] for c in DEL_BCE if c in por}
    return fichas.recordar(("monedas-bce",), 3 * 3600, hacer)


def cambios():
    """{moneda: {semana, mes, anio}} y el último valor del BCRA, para contrastar."""
    hoy, r, ultimo = date.today(), {}, {}
    try:
        _, ultimo = bcra(hoy)
        for k, dias in PLAZOS.items():
            _, viejo = bcra(hoy - timedelta(days=dias))
            for c, v in ultimo.items():
                if viejo.get(c):
                    r.setdefault(c, {})[k] = (v / viejo[c] - 1) * 100
    except Exception as e:
        print("Monedas, BCRA:", repr(e)[:150], flush=True)
    try:
        for c, serie in bce().items():
            for k, dias in PLAZOS.items():
                antes = [v for d, v in serie if d <= (hoy - timedelta(days=dias)).isoformat()]
                if antes:
                    r.setdefault(c, {})[k] = (serie[-1][1] / antes[-1] - 1) * 100
    except Exception as e:
        print("Monedas, BCE:", repr(e)[:150], flush=True)
    return r, ultimo


def ver():
    def hacer():
        precios, (viejos, ultimo) = interior.cotizar(list(SIMBOLO.values())), cambios()
        salida = [{"c": "USD", "x": 1, "hoy": 0, **{k: 0 for k in PLAZOS}}]
        for c, s in SIMBOLO.items():
            q = precios.get(s) or {}
            x, previo = q.get("regularMarketPrice"), q.get("regularMarketPreviousClose")
            if not x:
                continue
            hoy = (previo / x - 1) * 100 if previo else None
            # el cierre anterior de Yahoo a veces es de otra fuente que el precio: si el BCRA lo desmiente, no se muestra
            if hoy is not None and c in ultimo and c != "VND" and abs(hoy - (1 / x / ultimo[c] - 1) * 100) > 1:
                hoy = None
            salida.append({"c": c, "x": x, "t": q.get("regularMarketTime"), "hoy": hoy, **viejos.get(c, {})})
        if len(salida) < 10:
            raise RuntimeError("Yahoo no dio las monedas")
        return {"monedas": salida, "sin_historia": not viejos, "lista": LISTA}
    return fichas.recordar(("monedas",), 45, hacer)
