"""Con qué acción de Nueva York se mira, con su bolsa cerrada, lo que cotiza en otro país.

Buenos Aires no opera fuera de hora, y Yahoo solo informa esos precios para Nueva York. Entonces, a las argentinas con acción en
Nueva York (YPF, Galicia), a los CEDEAR y a las extranjeras que también cotizan allá se les muestra lo que hace la de Nueva York.
Es el precio de esa acción, en dólares: no es un precio de la bolsa de cada una, y la pantalla lo tiene que decir.
Corea no pasa por acá: tiene sus propios precios de antes y después de la rueda, que da Naver (servidor.leer_nextrade).
"""
import fichas
import sec
import seguidas

# sec.json dice dónde presenta papeles cada empresa; para el precio importa además que sea la misma clase de acción
CLASE = {"PETR4.SA": "PBR-A", "ANDINA-B.SN": "AKO-B", "BBDC3.SA": "BBDO", "CMIG3.SA": "CIG-C"}
SIN = {"CIBEST.CL", "ITUB3.SA"}  # en Nueva York cotiza solo la otra clase


def en_nueva_york(s):
    """El símbolo de Nueva York, o None si no tiene o si ya es de allá."""
    if s.endswith(".BA"):
        base = s[:-3]
        if base not in fichas.OFICIALES and base[-1:] in ("B", "C", "D") and base[:-1] in fichas.OFICIALES:
            base = base[:-1]  # el mismo CEDEAR, en dólares
        if base in fichas.OFICIALES:
            s = seguidas.original(base + ".BA", True)
            if "." not in s:
                return s
    if "." not in s or s.endswith((".KS", ".KQ")) or s in SIN:
        return None
    return CLASE.get(s) or sec.EN_EEUU.get(s)
