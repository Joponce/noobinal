"""Quién gana y quién pierde fuerza: cómo le fue a cada sector o empresa contra el S&P 500, antes y ahora.

«Ahora» es el último mes y «antes», los tres meses anteriores a ese. Los dos plazos no se pisan, así se ve si algo cambió.
Se calcula para la última rueda y para cada una de las doce semanas anteriores. Los sectores se miden con los fondos SPDR.
Los cierres son de Yahoo Finance, sin dividendos. Describe lo que pasó: no es un puntaje ni una señal de compra.
"""
import pandas as pd

import clima
import movidas
import seguidas

SEMANAS = 12


def puntos(serie, sp, fechas):
    """[[antes, ahora], …] en puntos de diferencia con el índice; None si todavía no cotizaba."""
    salida = []
    for a, b, c in fechas:
        v, i = [serie.get(x) for x in (a, b, c)], [sp[x] for x in (a, b, c)]
        if any(x is None or pd.isna(x) for x in v):
            salida.append(None)
        else:
            cambio = lambda x, y: round((float(x) / float(y) - 1) * 100, 2)  # redondeado igual que en clima.py: los dos números están en la misma pantalla
            salida.append([round(cambio(v[1], v[2]) - cambio(i[1], i[2]), 2) + 0., round(cambio(v[0], v[1]) - cambio(i[0], i[1]), 2) + 0.])
    return salida


def ver(de):
    h, cotiza, sectores = clima.historia(), movidas.cotizar(), movidas.sectores()
    f, e = h["fondos"], h["empresas"]
    vale = lambda s: (cotiza.get(s) or {}).get("marketCap") or 0
    afuera = []
    if de in movidas.SECTORES:
        datos, vistas, quienes = e, set(), []
        for s in sorted((s for s in sectores if sectores[s][0] == de and s in e and vale(s)), key=lambda s: -vale(s)):
            clave = (cotiza[s].get("longName") or s).lower()  # Alphabet, Fox y News Corp. tienen dos acciones: va una
            if clave not in vistas:
                vistas.add(clave)
                quienes.append([*clima.empresa(s, cotiza), vale(s)])
    elif de == "mias":
        mias = seguidas.lista()
        faltan = tuple(x["s"] for x in mias if x["s"] not in e and (cotiza.get(x["s"]) or {}).get("currency") == "USD")
        otras = movidas.recordar(("cierres", faltan), 3600, lambda: clima.cierres(list(faltan))) if faltan else pd.DataFrame()
        datos = pd.concat([e, otras.reindex(e.index).ffill(limit=3)], axis=1) if len(otras) else e
        quienes = [[x["s"], x["nombre"], vale(x["s"])] for x in mias if x["s"] in datos and vale(x["s"])]
        afuera = [x["nombre"] for x in mias if not any(q[0] == x["s"] for q in quienes)]
    else:
        de, datos = "sectores", f
        quienes = [[x, movidas.SECTORES[k], sum(vale(s) for s in sectores if sectores[s][0] == k)] for x, k in clima.FONDOS.items()]

    dias, sp = f.index, f[clima.SP]
    al = pd.Timestamp(dias[-1])

    def rueda(t):
        """La última rueda hasta esa fecha."""
        return dias[dias.searchsorted(t.date().isoformat(), side="right") - 1]
    fechas = [[rueda(x) for x in (t, t - pd.DateOffset(months=1), t - pd.DateOffset(months=4))] for t in (al - pd.Timedelta(weeks=k) for k in range(SEMANAS, -1, -1))]
    filas = [{"s": s, "n": n, "vale": round(v), "puntos": puntos(datos[s], sp, fechas)} for s, n, v in quienes]
    if de == "sectores":
        for x in filas:
            x["sector"] = clima.FONDOS[x["s"]]
    afuera += [x["n"] for x in filas if not x["puntos"][-1]]
    return {"de": de, "sectores": movidas.SECTORES, "fechas": [a for a, _, _ in fechas], "filas": [x for x in filas if x["puntos"][-1]], "afuera": afuera}
