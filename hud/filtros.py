"""El buscador con filtros: los datos de cada empresa del S&P 500 con los que se filtra. El filtro lo hace la página (filtros.js).

Precio, tamaño, promedio y máximo salen de las cotizaciones de Yahoo, que se renuevan cada minuto. Ventas, margen, deuda, P/E y
dividendo son los mismos ratios de las fichas (ratios.py), que se calculan para todo el índice y se guardan tres días; los que
dependen del precio se corrigen con el de ahora. Las apuestas a la baja vienen de cortos.py y los CEDEAR, de data912.
Lo que falta queda en None: la página no lo cuenta como si cumpliera.
"""
import cortos
import fichas
import movidas
import ratios
import seguidas


def tiene_cedear(s, lista):
    base = s.replace("-", "")
    return base in lista or s in lista


def ver():
    cot, nombres = movidas.cotizar(), movidas.agenda.conocidas()
    como, corto = ratios.empresas(), cortos.preparar(cot)
    try:
        lista = fichas.cedears()
    except Exception as e:  # sin data912 se puede filtrar por todo lo demás
        print("Filtros: sin la lista de CEDEAR:", repr(e)[:100], flush=True)
        lista = None
    red = lambda v, d=1: None if v is None else round(v, d)
    filas = []
    for s, (sector, _) in movidas.sectores().items():
        q = cot.get(s)
        if not q or not q.get("marketCap"):
            continue
        p, g = q["regularMarketPrice"], como["v"].get(s) or {}
        r, mueve = g.get("r", {}), p / g["p"] if g.get("p") else None  # cuánto cambió el precio desde que se calcularon los ratios
        maximo, prom = q.get("fiftyTwoWeekHigh"), q.get("twoHundredDayAverageChangePercent")
        filas.append({"s": s, "n": nombres[s][0] or seguidas.pelado(q.get("longName") or q.get("shortName") or s), "sector": sector, "ced": None if lista is None else tiene_cedear(s, lista),
                      "vale": q["marketCap"], "p": p, "pct": red(q.get("regularMarketChangePercent"), 2), "anio": red(q.get("fiftyTwoWeekChangePercent")),
                      "prom": red(prom * 100 if prom is not None and q.get("twoHundredDayAverage") else None), "max": red((p / maximo - 1) * 100) if maximo else None,
                      "banco": bool(g.get("banco")), "margen": red(r.get("m_neto")), "ventas": red(r.get("c_ventas")), "deuda": red(r.get("deuda_ebitda"), 2),
                      "pe": red(r["pe"] * mueve) if mueve and r.get("pe") else None, "rinde": red(r["r_dividendo"] / mueve, 2) if mueve and r.get("r_dividendo") is not None else None,
                      "corto": (cortos.parte(s) or {}).get("de")})
    filas.sort(key=lambda f: -f["vale"])
    return {"filas": filas, "sectores": movidas.SECTORES, "ratios": {k: como[k] for k in ("listo", "corre", "van", "total", "fecha")}, "cortos": corto, "cedears": lista is not None}
