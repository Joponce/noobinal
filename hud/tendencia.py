"""La solapa Tendencia de cada ficha: hacia dónde viene el precio, con las tres herramientas más usadas.

  1. Los promedios de 50 y 200 ruedas, y cuál está arriba.
  2. El RSI de 14 ruedas (Wilder): qué tan rápido subió o bajó en los últimos días.
  3. El MACD: promedios exponenciales de 12 y 26 ruedas y su señal de 9.

Solo describe el precio que ya pasó. No da señales de compra ni de venta.
"""
import vale

MINIMO = 60  # ruedas; con menos no hay promedio de 50 ni valores estables


def rsi(c, n=14):
    d = c.diff()
    sube = d.clip(lower=0).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    baja = (-d.clip(upper=0)).ewm(alpha=1 / n, min_periods=n, adjust=False).mean()
    junto = sube + baja
    return (100 * sube / junto).where(junto > 0)


def desde(arriba):
    """Desde cuándo está del mismo lado: (hora del cruce, o None si es de antes de lo que se mira)."""
    ultimo, i = arriba.iloc[-1], len(arriba) - 1
    while i > 0 and arriba.iloc[i - 1] == ultimo:
        i -= 1
    return int(arriba.index[i].timestamp()) if i else None


def ver(s):
    c = vale.serie(s)
    if len(c) < MINIMO:
        raise LookupError("Cotiza hace muy poco para ver su tendencia")
    m50, m200 = c.rolling(50).mean(), c.rolling(200).mean()
    media = lambda x, n: x.ewm(span=n, adjust=False).mean()
    macd = media(c, 12) - media(c, 26)
    senal = media(macd, 9)
    r = rsi(c)
    # los primeros valores todavía dependen de dónde empieza la serie
    macd[:35], senal[:35], r[:30] = None, None, None
    n = lambda v, d=4: None if v != v else round(float(v), d)
    chico = 6 if c.iloc[-1] < 5 else 4
    filas = [[int(i.timestamp()), n(p, chico), n(a, chico), n(b, chico), n(x, 1), n(y, 6), n(z, 6)] for i, p, a, b, x, y, z in zip(c.index, c, m50, m200, r, macd, senal)]
    ambos = m200.dropna().index
    return {"filas": filas[-vale.RUEDAS:],
            "promedios": {"arriba": bool(m50.iloc[-1] > m200.iloc[-1]), "desde": desde((m50 > m200)[ambos])} if len(ambos) else None,
            "macd": {"arriba": bool(macd.iloc[-1] > senal.iloc[-1]), "desde": desde((macd > senal)[macd.dropna().index])}}
