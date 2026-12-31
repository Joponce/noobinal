// Fondos por dentro (interior.py): qué tiene un ETF, cuánto pesa cada cosa y cuánto cobra. Es la solapa «Por dentro» de la ficha de un fondo o de su CEDEAR.
const hojaInterior = (() => {
const p = (t, c = "") => crear("p", c, t), fuerte = t => crear("strong", "", t), pc = (n, d = 1) => num(n * 100, d, d) + "%";
const SECTORES_F = {technology: "Tecnología", financial_services: "Servicios financieros", healthcare: "Salud", consumer_cyclical: "Consumo cíclico", consumer_defensive: "Consumo básico", communication_services: "Comunicaciones", energy: "Energía", industrials: "Industria", basic_materials: "Materiales básicos", utilities: "Servicios públicos", realestate: "Inmobiliario"};
const COSAS = {acciones: "acciones", bonos: "bonos", efectivo: "efectivo", preferidas: "acciones preferidas", convertibles: "bonos convertibles", otros: "otras cosas"};
const CALIDAD = {aaa: "AAA, la más alta", aa: "AA", a: "A", bbb: "BBB", bb: "BB, de más riesgo", b: "B, de más riesgo", below_b: "Menos de B, la de más riesgo", other: "Sin calificación"};
let guardada = null;

async function pintar(h, s, vive) {
  if (guardada?.s === s) { armar(h, guardada); return; }
  h.replaceChildren(p("Buscando qué hay adentro…", "cargando")); let d, falla = "";
  try { const r = await fetch("/api/interior?s=" + encodeURIComponent(s)); d = await r.json(); if (!r.ok) { falla = r.status === 404 ? d.error + "." : "Yahoo no respondió. Probá de nuevo en un rato."; d = null; } } catch { falla = SIN_HUD + "."; }
  if (!vive()) return; if (d) { guardada = d; armar(h, d); return; }
  const b = crear("button", "principal", "Reintentar"); b.onclick = () => pintar(h, s, vive); h.replaceChildren(p(falla, "cargando"), b);
}
const barra = (v, tope) => { const c = crear("span", "peso-f"), i = crear("i"); i.style.width = Math.max(1, v / tope * 100) + "%"; c.append(i); return c; };
function barras(titulo, clave, l) {
  const s = crear("section"), ul = crear("ul", "barras-f"), tope = l[0][1]; s.append(conTermino("h3", "", titulo, clave));
  for (const [n, v] of l) { const li = crear("li"); li.append(crear("span", "", n), crear("b", "", pc(v)), barra(v, tope)); ul.append(li); } s.append(ul); return s;
}
function armar(h, d) {
  const i = p("", "frase-dividendo"), dos = crear("div", "dos interior"), izq = crear("div"), der = crear("div"), M = (MONEDA[d.moneda] || d.moneda) + "\u00a0", otros = d.tiene.find(x => x[0] === "otros")?.[1] || 0, partes = d.tiene.filter(x => x[1] >= .005).sort((a, b) => b[1] - a[1]);
  if (d.que) i.append(d.que, " ");
  if (otros > .5 && d.que) {} else if (otros > .5) i.append("Este fondo no tiene acciones ni bonos comunes. Tiene ", fuerte("otra cosa"), ", según el caso: oro, criptomonedas, materias primas o contratos. El nombre del fondo suele decir cuál.");
  else if (partes.length) { i.append("Con una sola compra tenés una parte de todo lo que hay adentro: "); partes.forEach(([k, v], n) => i.append(n ? n === partes.length - 1 ? " y " : ", " : "", fuerte(pc(v, v > .995 ? 1 : 0)), " en " + COSAS[k])); i.append("."); }
  else i.append("Yahoo no informa en qué invierte este fondo.");
  if (d.lista.length) {
    const suma = d.lista.reduce((a, x) => a + x.p, 0), una = d.lista[0], s = crear("section", "comparacion");
    s.append(conTermino("h3", "", "Lo que más pesa", "peso-fondo"), DIV.tabla([["Qué tiene"], ["Cuánto pesa", "peso-fondo"], ["Hoy", "variacion"]], d.lista.map(x => {
      let n = crear("span", "", x.n); if (x.ficha) { n = crear("a", "", conocidas.get(x.s)?.[0] || nombreCorto(x.n)); n.href = "#" + encodeURIComponent(x.s); }
      const c = crear("span", "con-peso"); c.append(barra(x.p, una.p), pc(x.p)); return [n, c, x.pct == null ? "—" : crear("span", x.pct > 0 ? "sube" : x.pct < 0 ? "baja" : "", signo(x.pct))];
    })), p(`${d.lista.length === 10 ? "Las diez juntas son" : "Juntas son"} el ${pc(suma, 0)} del fondo. Si ${una.ficha ? conocidas.get(una.s)?.[0] || nombreCorto(una.n) : una.n} bajara 10% y lo demás quedara igual, el fondo bajaría cerca de ${num(una.p * 10, 1, 1)}%.`, "aviso"));
    izq.append(s);
  }
  if (d.calidad.length) (d.lista.length ? der : izq).append(barras("Qué tan seguros son sus bonos", "calidad-bonos", d.calidad.map(([k, v]) => [CALIDAD[k] || k.toUpperCase(), v])));
  if (d.sectores.length) der.append(barras("En qué sectores", "sector", d.sectores.map(([k, v]) => [SECTORES_F[k] || k, v])));
  if (d.gano.length) {
    const PLAZO = {0.08: "Un mes", 1: "Un año", 3: "Tres años", 5: "Cinco años", 10: "Diez años"}, color = v => crear("span", v > 0 ? "sube" : v < 0 ? "baja" : "", signo(v)), g = crear("section", "comparacion");
    g.append(conTermino("h3", "", "Cuánto ganó", "gano-etf"), DIV.tabla([["Plazo"], ["En total"], ["Por año", "por-anio"]], d.gano.map(([a, t, u]) => [PLAZO[a], color(t), u == null ? "—" : color(u)])), p(`En ${d.moneda === "USD" ? "dólares" : d.moneda}, usando los dividendos para comprar más. Lo que ganó antes no dice lo que va a ganar.`, "aviso")); izq.append(g);
  }
  const s = crear("section"); s.append(conTermino("h3", "", "Cuánto cobra", "costo-fondo"));
  if (d.costo) {
    const t = p(""); t.append(fuerte(num(d.costo * 100, 2, 4) + "% por año"), `: ${M}${num(d.costo * 1000, 2, 2)} por cada ${M}1.000. No lo pagás aparte: ya está descontado del precio.`);
    if (d.costo_grupo) t.append(` Los fondos parecidos cobran ${num(d.costo_grupo * 100, 2, 2)}% en promedio.`); s.append(t);
  } else s.append(p("Yahoo no informa cuánto cobra este fondo. Lo dice la página de quien lo administra" + (d.familia ? `, ${d.familia}` : "") + "."));
  if (d.tamano) s.append(p(`Entre todos los que invirtieron tiene ${plataGrande(d.tamano, d.moneda)}${d.familia ? ` y lo administra ${d.familia}` : ""}.`, "chico"));
  (izq.childNodes.length ? der : izq).append(s);
  const dl = crear("dl", "datos una"), dato = (n, v, k) => { if (!v) return; const x = crear("div"); x.append(k ? conTermino("dt", "", n, k) : crear("dt", "", n), crear("dd", "", v)); dl.append(x); };
  dato("Paga de dividendo por año", d.rinde ? num(d.rinde * 100, 2, 2) + "%" : null, "rinde-dividendo"); dato("P/E de sus empresas", d.pe ? num(d.pe, 1, 1) : null, "pe");
  dato("Existe desde", d.nacio ? new Date(d.nacio + "T12:00Z").toLocaleDateString("es-AR", {timeZone: "UTC", month: "long", year: "numeric"}) : null);
  if (dl.childNodes.length) { const e = crear("section"); e.append(crear("h3", "", "El fondo"), dl); der.append(e); }
  if (d.descripcion) { const e = crear("details", "condiciones"); e.append(crear("summary", "", "Cómo se describe el fondo (en inglés)"), p(d.descripcion)); der.append(e); }
 dos.append(izq, der); if (!der.childNodes.length) dos.classList.remove("dos");
  h.replaceChildren(i, ...(d.original !== d.s ? [p(`Es el CEDEAR de un fondo de Estados Unidos: se muestra lo que tiene el original, ${d.original}.`, "chico")] : []), dos,
    p((d.lista.length ? "Yahoo muestra solo las diez cosas que más pesan y no las actualiza todos los días. " : "Yahoo no da el detalle de lo que tiene este fondo. ") + "Es informativo, no una recomendación de compra o venta.", "aviso"));
}
return {pintar};
})();
