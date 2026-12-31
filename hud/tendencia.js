// La solapa Tendencia de cada ficha: promedios, RSI y MACD, con una frase que dice qué muestra cada uno. Los datos los arma tendencia.py.
const hojaTendencia = (() => {
let ultima = null; // {s, d, t}
const p = (t, c = "") => crear("p", c, t), dia = (t, o = {day: "numeric", month: "long"}) => new Date(t * 1000).toLocaleDateString("es-AR", {timeZone: "America/Argentina/Buenos_Aires", ...o});
const entero = t => dia(t, {day: "numeric", month: "short", year: "numeric"}), corta = t => dia(t, {month: "short", year: "2-digit"});
const desde = t => t ? ` desde el ${dia(t, Date.now() / 1000 - t > 300 * 86400 ? {day: "numeric", month: "long", year: "numeric"} : undefined)}` : " desde hace más de un año";
const lejos = (a, b) => { const c = (a / b - 1) * 100; return Math.abs(c) < .5 ? "casi en" : `${num(Math.abs(c), 0, 0)}% por ${c < 0 ? "debajo de" : "encima de"}`; };

function promedios(d, u) {
  const [, c, m50, m200] = u, cerca = v => Math.abs(c / v - 1) < .005;
  if (!m200) return `Está ${lejos(c, m50)} su promedio de 50 ruedas. Cotiza hace muy poco para tener el de 200.`;
  const donde = `Está ${lejos(c, m50)} su promedio de 50 ruedas y ${`${lejos(c, m200)} el`.replace("de el", "del")} de 200.`;
  const que = cerca(m50) || cerca(m200) ? "" : c > m50 && c > m200 ? " Viene en suba, tanto en los últimos meses como en el año." : c < m50 && c < m200 ? " Viene en baja, tanto en los últimos meses como en el año."
    : c > m50 ? " Se recuperó en los últimos meses, pero sigue por debajo de su nivel del año." : " Aflojó en los últimos meses, pero sigue por encima de su nivel del año.";
  return `${donde}${que} El de 50 está por ${d.promedios.arriba ? "encima" : "debajo"} del de 200${desde(d.promedios.desde)}.`;
}
const rsi = v => `Está en ${num(v, 0, 0)}. ` + (v >= 70 ? "Pasó de 70: subió mucho y muy rápido. Puede frenarse, pero también puede seguir así durante semanas."
  : v <= 30 ? "Está por debajo de 30: cayó mucho y muy rápido. Puede rebotar, pero también puede seguir cayendo." : v >= 55 ? "En las últimas semanas pesaron más las subas, sin llegar a un extremo." : v <= 45 ? "En las últimas semanas pesaron más las bajas, sin llegar a un extremo." : "Las subas y las bajas de las últimas semanas están parejas.");
const macd = m => `Está por ${m.arriba ? "encima" : "debajo"} de su señal${desde(m.desde)}: ` + (m.arriba ? "el precio viene mejor que en las semanas anteriores." : "el precio viene peor que en las semanas anteriores.");

function dibujar(h, d, moneda) {
  const f = d.filas, comun = {fecha: entero, corta}, l = h.querySelectorAll(".lienzo"), chico = innerWidth < 700;
  graficoLineas(l[0], {...comun, filas: f, alto: chico ? 220 : 290, series: [["Precio", 1, "var(--serie1)"], ["Promedio de 50 ruedas", 2, "var(--serie2)", "Promedio de 50 ruedas"], ["Promedio de 200 ruedas", 3, "var(--serie3)", "Promedio de 200 ruedas"]], descripcion: `Precio de ${ultima.s} del último año con sus promedios de 50 y 200 ruedas`});
  graficoLineas(l[1], {...comun, filas: f, alto: 150, series: [["RSI", 4, "var(--serie1)"]], rango: [0, 100], marcas: [0, 30, 50, 70, 100], lineas: [30, 70], numero: (v, k) => num(v, 0, k ? 0 : 0), descripcion: "RSI del último año, de 0 a 100"});
  graficoLineas(l[2], {...comun, filas: f, alto: 150, series: [["MACD", 5, "var(--serie1)", "macd"], ["Señal", 6, "var(--serie2)", "macd-senal"]], lineas: [0], descripcion: "MACD y su señal en el último año"});
}
function armar(h, d, moneda) {
  const s = ultima.s, u = d.filas.at(-1), bloque = (t, clave, frase, nota) => { const b = crear("section", "comparacion"); b.append(conTermino("h3", "", t, clave), p(frase), crear("div", "lienzo"), p(nota, "aviso")); return b; };
  const uno = bloque("Precio y promedios", "tendencia", promedios(d, u), "Una rueda es un día de bolsa. Cada promedio suaviza los saltos de todos los días: el de 50 ruedas muestra los últimos dos meses y medio, y el de 200, unos diez."
    + (s.endsWith(".BA") ? " El precio está en pesos, así que también lo empujan el dólar y la inflación: con el tiempo, en pesos casi todo sube." : ""));
  const dos = crear("div", "mitades"); dos.append(bloque("RSI: qué tan rápido se movió", "rsi", rsi(u[4]), "Va de 0 a 100 y compara las subas con las bajas de las últimas 14 ruedas. Las líneas marcan 30 y 70."),
    bloque("MACD: si gana o pierde fuerza", "macd", macd(d.macd), "Compara el promedio de las últimas 12 ruedas con el de las últimas 26. Cuando cruza su señal, algo cambió en el ritmo del precio."));
  h.replaceChildren(uno, dos, p("Todo esto describe lo que el precio ya hizo; nada anticipa lo que va a hacer. Los cruces se dan seguido y muchos no llevan a nada, sobre todo cuando el precio no va para ningún lado. Es informativo, no una recomendación de compra o venta. Lo calcula Noobinal con los cierres diarios de Yahoo Finance, sin contar dividendos.", "aviso"));
  dibujar(h, d, moneda);
}
async function pintar(h, s, vigente) {
  h.classList.add("tendencia");
  if (ultima?.s === s && Date.now() - ultima.t < 600000) { armar(h, ultima.d); return; }
  h.append(p("Calculando los promedios…", "cargando")); let d;
  try { const r = await fetch("/api/tendencia?s=" + encodeURIComponent(s)); d = await r.json(); if (!r.ok) throw new Error(r.status === 404 ? d.error + "." : "No se pudieron traer los precios. Probá de nuevo en un rato."); }
  catch (e) { if (vigente()) h.replaceChildren(p(e instanceof TypeError ? SIN_HUD + "." : e.message, "cargando")); return; }
  if (!vigente()) return;
  ultima = {s, d, t: Date.now()}; armar(h, d);
}
return {pintar, ajustar: h => ultima && h.querySelector(".lienzo svg") && dibujar(h, ultima.d)};
})();
