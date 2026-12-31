"""Compras de acciones de los propios directivos, en las empresas de Noobinal que presentan documentos ante la SEC.

Cada vez que un directivo, un director o un accionista con más del 10% compra o vende, tiene dos días hábiles para informarlo
en un formulario 4. La SEC publica todas las noches el índice de lo presentado; de ahí se toman los de las empresas de Noobinal
y se lee uno por uno, sin pasar de cuatro por segundo para no demorar al resto. Lo leído queda en la carpeta temporal.
Solo cuentan las compras en la bolsa con plata propia: no los premios, las opciones ni los planes para empleados.
Las ventas no se muestran, porque se hacen por muchos motivos (impuestos, una casa, repartir los ahorros).
"""
import json
import re
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import requests
from lxml import etree
from yfinance.data import YfData

import agenda
import movidas
import sec
import seguidas

RECUERDO = Path(tempfile.gettempdir()) / "hud-mercado-directivos.json"
DIAS = 30        # de cuántos días se muestran
DESDE = 10000    # US$; menos que esto suele ser la reinversión de dividendos
candado = threading.Lock()
estado = {"dias": {}, "faltan": 0, "total": 0, "corre": False, "error": "", "t": 0}  # dias: {"2026-12-28": [compras]}


def recuperar():
    try:
        d = json.loads(RECUERDO.read_text(encoding="utf-8"))
        if d.get("version") == 2:
            estado["dias"] = d["dias"]
    except (OSError, ValueError, KeyError):
        pass


recuperar()


def empresas():
    """{número en la SEC: símbolo en EE.UU.} de las de Noobinal."""
    def armar():
        n = movidas.recordar(("sec-numeros",), 86400, sec.numeros)
        return {n[u]: u for s in agenda.conocidas() if (u := sec.simbolo(s)) and u in n}
    return movidas.recordar(("empresas-sec",), 3600, armar)


def leer(ruta):
    """Las compras de un formulario 4: una lista, casi siempre vacía."""
    crudo = sec.traer("https://www.sec.gov/Archives/" + ruta).content
    a, b = crudo.find(b"<ownershipDocument"), crudo.find(b"</ownershipDocument>")
    if a < 0 or b < 0:
        return []
    e = etree.fromstring(crudo[a:b + 20], etree.XMLParser(resolve_entities=False, no_network=True, recover=True))
    lee = lambda k, en=e: next((" ".join("".join(x.itertext()).split()) for x in en.iter(k)), "")
    si = lambda k: lee(k).lower() in ("1", "true")
    if lee("documentType") != "4" or re.search(r"purchase plan|\bESPP\b|dividend reinvest", " ".join(" ".join(x.itertext()) for x in e.iter("footnote")), re.I):
        return []
    duenio = [" ".join("".join(x.itertext()).split()) for x in e.iter("rptOwnerName")]
    titulo = lee("officerTitle")
    if re.search("remark", titulo, re.I):
        titulo = lee("remarks")[:80]
    puesto = next((n for p, n in sec.PUESTOS if p.search(titulo)), None)
    puesto = puesto or ("directivo" if si("isOfficer") else "director" if si("isDirector") else "accionista con más del 10%" if si("isTenPercentOwner") else "")
    n = pago = 0
    fechas, titulos = [], set()
    for x in e.iter("nonDerivativeTransaction"):
        if lee("transactionCode", x) != "P" or lee("transactionAcquiredDisposedCode", x) != "A":
            continue
        try:
            q, precio = (float(lee(k, x).replace(",", "")) for k in ("transactionShares", "transactionPricePerShare"))
        except ValueError:
            continue
        n, pago = n + q, pago + q * precio
        fechas.append(lee("transactionDate", x)[:10])
        titulos.add(lee("securityTitle", x))
    if not n or pago < DESDE:
        return []
    partes = ruta.split("/")
    num = partes[-1].removesuffix(".txt")
    return [{"cik": int(lee("issuerCik") or 0), "quien": duenio[0] if duenio else "", "varios": len(duenio) > 1, "puesto": puesto, "grande": not (si("isOfficer") or si("isDirector")),
             "n": n, "pago": round(pago), "papel": ", ".join(sorted(titulos))[:80], "del": min(fechas), "al": max(fechas), "url": f"https://www.sec.gov/Archives/edgar/data/{partes[2]}/{num.replace('-', '')}/{num}-index.htm"}]


def publicados():
    """Los índices diarios que ya publicó la SEC en los últimos treinta días: {día: dirección}."""
    hoy, r = date.today(), {}
    desde = hoy - timedelta(days=DIAS)
    for a, t in {(d.year, (d.month + 2) // 3) for d in (desde, hoy)}:
        base = f"https://www.sec.gov/Archives/edgar/daily-index/{a}/QTR{t}/"
        try:
            pagina = sec.traer(base).text
        except requests.HTTPError:  # el primer día del trimestre la carpeta todavía no existe
            continue
        for x in set(re.findall(r"form\.(\d{8})\.idx", pagina)):
            d = f"{x[:4]}-{x[4:6]}-{x[6:]}"
            if d >= desde.isoformat():
                r[d] = f"{base}form.{x}.idx"
    return r


def actualizar():
    try:
        propias, dias = empresas(), publicados()
        with candado:
            estado["dias"] = {d: v for d, v in estado["dias"].items() if d >= (date.today() - timedelta(days=DIAS)).isoformat()}
            faltan = sorted((d for d in dias if d not in estado["dias"]), reverse=True)
            estado.update(total=len(dias), faltan=len(faltan), error="")
        for d in faltan:
            rutas = {}
            for l in sec.traer(dias[d]).text.splitlines():
                if re.match(r"4 {2,}", l):
                    ruta = l.split()[-1]
                    if re.fullmatch(r"edgar/data/\d+/[\d-]+\.txt", ruta) and int(ruta.split("/")[2]) in propias:
                        rutas[ruta.split("/")[-1]] = ruta

            def una(ruta):
                t = time.time()
                try:
                    return leer(ruta)
                except (requests.HTTPError, etree.XMLSyntaxError) as e:  # un documento roto no frena al resto
                    print("Directivos:", ruta, repr(e)[:120], flush=True)
                    return []
                finally:
                    time.sleep(max(0, .5 - (time.time() - t)))
            with ThreadPoolExecutor(2) as p:
                compras = [c for l in p.map(una, rutas.values()) for c in l]
            with candado:
                estado["dias"][d] = compras
                estado["faltan"] -= 1
                texto = json.dumps({"version": 2, "dias": estado["dias"]}, ensure_ascii=False)
            RECUERDO.write_text(texto, encoding="utf-8")
        estado["t"] = time.time()
    except Exception as e:
        print("Directivos:", repr(e)[:200], flush=True)
        estado.update(error="La SEC no respondió. Se vuelve a intentar solo.", falla=time.time())
    finally:
        estado["corre"] = False


def nombre_propio(t):
    """«KUMAR DEVINDER» -> «Kumar Devinder». La SEC pone primero el apellido."""
    return " ".join(p if re.fullmatch(r"(LLC|LP|L\.P\.|II+|IV|AG|SA|PLC|N\.V\.)[,.]?", p) else p.capitalize() if p.isupper() and len(p) > 1 else p for p in t.split())


def nombres():
    """{símbolo en EE.UU.: (símbolo en Noobinal, nombre)}: TSM es la 2330.TW de las listas, con su nombre corto."""
    r = {}
    for s, (nombre, _) in agenda.conocidas().items():
        if (u := sec.simbolo(s)) and (u not in r or s == u):
            r[u] = (s, nombre or r.get(u, ("", ""))[1])
    return r


def juntar():
    """[{empresa, total, compras}] de los últimos treinta días, de mayor a menor."""
    propias, cotiza = empresas(), dict(movidas.cotizar())
    with candado:
        todas = [c for d in estado["dias"].values() for c in d]
    # las argentinas están en las listas con su acción de Buenos Aires: acá hace falta la de Nueva York
    if otros := sorted({u for c in todas if (u := propias.get(c["cik"])) and u not in cotiza}):
        cotiza |= movidas.recordar(("directivos-precios", tuple(otros)), 600, lambda: {q["symbol"]: q for q in YfData().get_raw_json(
            "https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(otros)})["quoteResponse"]["result"]})
    de_simbolo = nombres()
    vistas, r = set(), {}
    for c in sorted(todas, key=lambda c: c["al"], reverse=True):
        u = propias.get(c["cik"])
        # la misma compra se informa dos veces si la comparten un matrimonio o dos fondos
        clave = (c["cik"], c["del"], c["al"], c["n"], c["pago"])
        if not u or clave in vistas or c["al"] < (date.today() - timedelta(days=DIAS + 10)).isoformat():
            continue
        vistas.add(clave)
        s, nombre = de_simbolo.get(u, (u, ""))
        precio, q = c["pago"] / c["n"], cotiza.get(u) or {}
        local = False
        if not q.get("regularMarketPrice") or not .4 < precio / q["regularMarketPrice"] < 2.5:
            # puede ser la acción de su país, que vale menos que el papel de Nueva York porque ese junta varias (YPF); si no, es un error de quien lo cargó
            local = s != u and precio < (q.get("regularMarketPrice") or 0) and not re.search(r"depositary|\bAD[SR]", c.get("papel", ""), re.I)
            if not local:
                continue
        x = r.setdefault(u, {"s": s, "nombre": nombre or seguidas.pelado(q.get("longName") or q.get("shortName") or u), "total": 0, "compras": []})
        x["total"] += c["pago"]
        x["compras"].append({"quien": nombre_propio(c["quien"]) + (" y otros" if c["varios"] else ""), "puesto": c["puesto"], "grande": c["grande"], "n": c["n"], "pago": c["pago"],
                             "precio": round(precio, 2), "local": local, "del": c["del"], "al": c["al"], "url": c["url"]})
    return sorted(r.values(), key=lambda x: -x["total"])


def ver():
    if not sec.correo():
        return {"sin_correo": True, "lista": []}
    with candado:
        if not estado["corre"] and time.time() - estado["t"] > 3 * 3600 and time.time() - estado.get("falla", 0) > 60:
            estado["corre"] = True
            threading.Thread(target=actualizar, daemon=True).start()
    return {"lista": juntar() if estado["dias"] else [], "leidos": len(estado["dias"]), "total": estado["total"], "faltan": estado["faltan"], "buscando": estado["corre"], "error": estado["error"],
            "hasta": max(estado["dias"], default=None), "empresas": len(empresas()) if estado["dias"] else None}
