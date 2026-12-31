// Análisis de la cartera (analisis.py): contra el S&P 500, por sector, en los peores momentos y qué se mueve junto. Describe lo que pasó: sin puntajes ni recomendaciones.
const verAnalisis = (() => {
const cont = $("#analisis"), SVG = "http://www.w3.org/2000/svg";
const svg = (tag, attrs, texto) => { const e = document.createElementNS(SVG, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (texto != null) e.textContent = texto; return e; };
const usd = n => "US$ " + num(n, 0, 0), pc = (n, d = 0) => num(Math.abs(n), d, d) + "%", parrafo = (t, c = "") => crear("p", c, t);
const dia = (f, op = {day: "numeric", month: "numeric", year: "numeric"}) => new Date(f + "T12:00:00Z").toLocaleDateString("es-AR", {timeZone: "UTC", ...op});
const mes = f => dia(f, {month: "long", year: "numeric"}), mayus = t => t[0].toUpperCase() + t.slice(1);
const juntar = l => l.length < 2 ? l[0] : l.slice(0, -1).join(", ") + (/^h?i[^ae]/i.test(l.at(-1)) ? " e " : " y ") + l.at(-1);
const fuerte = t => crear("strong", "", t);
let d = null, turno = 0;

async function ver(si) {
  cont.hidden = !si; if (!si) { turno++; return; }
  const mio = ++turno; if (!d) armar(parrafo("Juntando años de precios de tus empresas. Puede tardar unos segundos…", "cargando"));
  let r; try { const x = await fetch("/api/analisis"); r = await x.json(); if (!x.ok) throw new Error(); } catch { r = null; }
  if (mio !== turno) return;
  if (r) { d = r; pintar(); return; }
  if (d) return; // queda el anterior
  const b = crear("button", "principal", "Reintentar"); b.onclick = () => ver(true);
  armar(parrafo("No se pudieron traer los precios para el análisis. Probá de nuevo en un rato.", "cargando"), b);
}
function armar(...partes) {
  const cab = crear("div", "cab-cartera"); cab.append(partesCartera("#analisis"), conTermino("h2", "", "Análisis de tu cartera", "analisis-cartera")); cont.replaceChildren(cab, ...partes);
}
function pintar() {
  const aparte = d.aparte.length ? `Los bonos y los fondos argentinos no entran en este análisis: ${juntar(d.aparte)}.` : "";
  if (d.vacia && !d.sin_cantidad.length && aparte) { armar(parrafo(aparte + " Se arma con acciones, CEDEAR, ETF y criptos.", "vacia")); return; }
  if (d.vacia) {
    const p = parrafo(d.sin_cantidad.length ? "Para analizar tu cartera falta saber cuánto tenés de cada empresa. Agregá la cantidad en " : "Todavía no hay nada para analizar. Primero cargá lo que tenés en ", "vacia"), a = crear("a", "", "Mis compras"); a.href = "#portafolio"; p.append(a, "."); armar(p); return;
  }
  const arriba = crear("div", "dos"), abajo = crear("div", "mitades"), i = parrafo("Tenés ", "que-es-analisis");
  i.append(fuerte(usd(d.total)), ", contando los pesos al ", termino("dólar CCL", "dolar-contadoconliqui"), ". Todo lo que sigue está en dólares, con los cierres hasta el " + dia(d.hasta) + ".");
  arriba.append(indice(), reparto()); abajo.append(peores(), juntas());
  const faltan = [d.sin_cantidad.length && `No se cuenta lo que no tiene cantidad: ${juntar(d.sin_cantidad)}.`, d.sin_precio.length && `No llegaron los precios de ${juntar(d.sin_precio)}.`, aparte].filter(Boolean).join(" ");
  armar(i, ...(faltan ? [parrafo(faltan, "faltan")] : []), arriba, abajo,
    parrafo("Solo mira lo que cargaste en Mis compras, no tu cuenta de IOL. No cuenta dividendos, comisiones ni impuestos. Muestra lo que ya pasó, que puede no repetirse: es informativo, no una recomendación de compra o venta.", "aviso"));
  const l = cont.querySelector(".lienzo"); if (l) lineas(l, d.indice.marcha); // recién ahora tiene ancho
}
const bloque = (titulo, clave) => { const b = crear("section", "comparacion"); b.append(conTermino("h3", "", titulo, clave)); return b; };

// ---------- contra el S&P 500 ----------
function indice() {
  const b = bloque("Contra el S&P 500", "contra-sp500"), x = d.indice;
  if (!x.puesto) { b.append(parrafo("Para compararte hace falta saber cuándo compraste. Editá tus compras y poné la fecha.")); return b; }
  const g = (x.hoy / x.puesto - 1) * 100, s = (x.sp / x.puesto - 1) * 100, dif = g - s, p = parrafo("Pusiste "), una = x.compras === 1;
  p.append(fuerte(usd(x.puesto)), " y hoy ", una ? "vale " : "valen ", fuerte(usd(x.hoy)), ` (${signo(g)}). Con la misma plata puesta los mismos días en el S&P 500 tendrías `, fuerte(usd(x.sp)), ` (${signo(s)}). `,
    Math.abs(dif) < 1 ? "Te fue casi igual que al índice." : `Te fue ${dif > 0 ? "mejor" : "peor"} que al índice, por ${usd(Math.abs(x.hoy - x.sp))}.`);
  b.append(p); if (x.marcha.length > 2) b.append(crear("div", "lienzo"));
  b.append(parrafo("Cada vez que compraste, la línea de lo que pusiste sube un escalón. Lo que ya vendiste y quitaste de la lista no se cuenta." + (x.afuera.length ? ` Tampoco lo que no tiene fecha de compra: ${juntar(x.afuera)}.` : ""), "aviso")); return b;
}
function lineas(l, m) {
  const W = Math.max(300, l.clientWidth), H = 260, der = 70, w = W - der, alto = H + 24, series = [["Tu cartera", 2, "var(--serie1)"], ["Si fuera el S&P 500", 3, "var(--serie2)"], ["Lo que pusiste", 1, "var(--bajo)"]];
  const vs = m.flatMap(q => q.slice(1)), max = Math.max(...vs), min = Math.min(...vs), aire = (max - min) * .06 || max * .05 || 1, a = Math.max(0, min - aire), z = max + aire;
  const t = m.map(q => Date.parse(q[0])), x = k => (t[k] - t[0]) / (t.at(-1) - t[0]) * w, y = v => H - (v - a) / (z - a) * H, bruto = (z - a) / 5, mag = 10 ** Math.floor(Math.log10(bruto)), paso = [1, 2, 2.5, 5, 10].find(k => k * mag >= bruto) * mag;
  const u = m.at(-1), g = svg("svg", {viewBox: `0 0 ${W} ${alto}`, height: alto, role: "img", "aria-label": `Desde el ${dia(m[0][0])}: tu cartera llegó a ${usd(u[2])}, el S&P 500 a ${usd(u[3])} y pusiste ${usd(u[1])}`});
  for (let v = Math.ceil(a / paso) * paso; v <= z; v += paso) g.append(svg("line", {x1: 0, x2: w, y1: y(v), y2: y(v), class: "guia"}), svg("text", {x: w + 8, y: y(v) + 4}, num(v, 0, paso < 1 ? 1 : 0)));
  const marcas = Math.min(4, Math.floor(W / 130)), corto = t.at(-1) - t[0] < 200 * 864e5; let previa = "";
  for (let k = 0; k <= marcas; k++) { const h = t[0] + (t.at(-1) - t[0]) * k / marcas, s = dia(new Date(h).toISOString().slice(0, 10), corto ? {day: "numeric", month: "short"} : {month: "short", year: "2-digit"}); if (s === previa) continue; previa = s; g.append(svg("text", {x: k / marcas * w, y: alto - 2, "text-anchor": k === 0 ? "start" : k === marcas ? "end" : "middle"}, s)); }
  for (const [, k, c] of [...series].reverse()) g.append(svg("path", {d: "M" + m.map((q, i) => (k === 1 && i ? `${x(i).toFixed(1)},${y(m[i - 1][1]).toFixed(1)}L` : "") + `${x(i).toFixed(1)},${y(q[k]).toFixed(1)}`).join("L"), fill: "none", stroke: c, "stroke-width": k === 1 ? 1.5 : 2, "stroke-linejoin": "round", ...(k === 1 ? {"stroke-dasharray": "5 4"} : {})}));
  const cruz = svg("line", {y1: 0, y2: H, class: "cruz"}), globo = crear("div", "globo"), ley = crear("div", "leyenda"); g.append(cruz);
  for (const [n, , c] of series) { const e = crear("span"), i = crear("i"); i.style.background = c; e.append(i, n); ley.append(e); }
  const mostrar = e => {
    const r = g.getBoundingClientRect(), h = t[0] + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width * W / w)) * (t.at(-1) - t[0]); let k = t.findIndex(v => v >= h); if (k < 0) k = t.length - 1; if (k && h - t[k - 1] < t[k] - h) k--;
    cruz.setAttribute("x1", x(k)); cruz.setAttribute("x2", x(k)); globo.replaceChildren(crear("strong", "", dia(m[k][0])), ...series.map(([n, j]) => crear("div", "", `${n}: ${usd(m[k][j])}`)));
    globo.style.left = Math.max(0, Math.min(W - globo.offsetWidth, x(k) + (x(k) > w / 2 ? -globo.offsetWidth - 14 : 14))) + "px"; cruz.style.visibility = globo.style.visibility = "visible";
  };
  g.addEventListener("pointermove", mostrar); g.addEventListener("pointerdown", mostrar); g.addEventListener("pointerleave", () => { cruz.style.visibility = globo.style.visibility = "hidden"; });
  l.replaceChildren(ley, g, globo);
}

// ---------- cómo está repartida ----------
function reparto() {
  const b = bloque("Cómo está repartida", "reparto"), [n, w] = d.empresas[0], una = d.empresas.length === 1, s = d.sectores[0], l = crear("ul", "reparto");
  const p = parrafo(una ? "Todo está en " : "Lo que más pesa es "); p.append(fuerte(n), una ? ": si le va mal, no hay otra que compense." : `, con el ${pc(w)} de tu plata.` + (d.sectores.length > 1 ? ` Por sector, el ${pc(s.pct)} está en ${s.n}.` : ` Todo está en el mismo sector: ${s.n}.`)); b.append(p);
  for (const x of d.sectores) {
    const f = crear("li"), r = crear("span", "riel"), i = crear("i"); i.style.width = x.pct + "%"; r.append(i);
    f.append(crear("span", "", mayus(x.n)), crear("b", "", pc(x.pct)), r, crear("small", "", x.de.map(([a, v]) => x.de.length > 1 ? `${a} ${pc(v)}` : a).join(", "))); l.append(f);
  }
  b.append(l); if (d.fondos) b.append(parrafo("Un fondo ya reparte la plata entre muchas empresas, y puede incluir algunas de las que tenés aparte.", "aviso")); return b;
}

// ---------- en los peores momentos ----------
function peores() {
  const b = bloque("En los peores momentos", "peor-caida"), x = d.peores;
  const nuevas = x.nuevas.length ? `${juntar(x.nuevas)} ${x.nuevas.length > 1 ? "cotizan" : "cotiza"} hace menos de un año y no ${x.nuevas.length > 1 ? "entran" : "entra"} en la cuenta.` : "";
  if (!x.cartera) { b.append(parrafo("La mayor parte de lo que tenés cotiza hace muy poco para hacer esta cuenta. " + nuevas)); return b; }
  const c = x.cartera, s = x.sp, q = -c.caida.pct, p = parrafo(`Con el reparto que tenés hoy, la peor caída desde ${mes(x.desde)} habría sido del `);
  p.append(fuerte(pc(q)), `: de cada US$ 1.000 te habrían quedado ${usd(Math.round(100 - q) * 10)}. ` + (c.caida.vuelta ? `Tardó hasta ${mes(c.caida.vuelta)} en recuperarse.` : "Todavía no se recuperó."));
  const t = crear("table"), h = crear("tr"), cuerpo = crear("tbody"), cab = crear("thead");
  for (const z of ["", "Tu cartera", "S&P 500"]) { const th = crear("th", "", z); if (z) th.scope = "col"; h.append(th); } cab.append(h);
  const celda = (v, chico) => { const e = crear("td", "", v); if (chico) e.append(crear("small", "", chico)); return e; }, fila = (n, clave, ...cs) => { const tr = crear("tr"), th = conTermino("th", "", n, clave); th.scope = "row"; tr.append(th, ...cs); cuerpo.append(tr); };
  fila("Semana común", "semana-comun", ...[c, s].map(v => celda("±" + pc(v.comun, 1))));
  fila("Peor semana", "peor-semana", ...[c, s].map(v => celda("−" + pc(v.peor, 1), "la del " + dia(v.peor_dia))));
  fila("Peor caída", "peor-caida", ...[c, s].map(v => celda("−" + pc(v.caida.pct, 1), `${dia(v.caida.desde, {month: "short", year: "2-digit"})} a ${dia(v.caida.hasta, {month: "short", year: "2-digit"})}`)));
  t.append(cab, cuerpo); const caja = crear("div", "tabla"); caja.append(t);
  b.append(p, caja, parrafo((x.corta ? `Empieza ahí porque antes ${x.corta} no cotizaba. ` : "") + nuevas + " No es lo que te pasó a vos: es lo que habría pasado con esta mezcla. Las próximas caídas pueden ser peores.", "aviso")); return b;
}

// ---------- qué se mueve junto ----------
const parecido = v => v >= .7 ? "Casi igual" : v >= .4 ? "Bastante parecido" : v > -.2 ? "Poco que ver" : "Al revés";
function juntas() {
  const b = bloque("¿Se mueven juntas?", "se-mueven-juntas"), x = d.juntas, l = x.pares;
  if (!l.length) { b.append(parrafo(d.empresas.length < 2 ? "Hace falta tener al menos dos empresas distintas." : "Lo que tenés cotiza hace muy poco para comparar cómo se mueve.")); return b; }
  const iguales = l.filter(p => p.v >= .7).length, p = parrafo(l.length === 1 ? { "Casi igual": "Las dos suben y bajan casi al mismo tiempo.", "Bastante parecido": "Las dos suelen moverse para el mismo lado, pero no siempre.", "Poco que ver": "Cada una se mueve por su lado.", "Al revés": "Cuando una sube, la otra suele bajar." }[parecido(l[0].v)]
    : iguales ? `De ${l.length} pares posibles, ${iguales} se ${iguales > 1 ? "mueven" : "mueve"} casi igual: cuando uno cae, el otro suele caer también.` : "Ningún par se mueve casi igual: las caídas de unas no arrastran siempre a las otras.");
  if (x.riesgo) p.append(` La que más mueve tu cartera es ${x.riesgo.nombre}: pesa el ${pc(x.riesgo.peso)} y explica el ${pc(x.riesgo.aporta)} de sus `, termino("vaivenes", "vaivenes"), ".");
  const corta = l.length > 8, t = crear("table", "pares"), cuerpo = crear("tbody"), cab = crear("thead"), h = crear("tr");
  for (const [n, k] of [["Par"], ["Cómo se mueven"], ["De −1 a 1", "se-mueven-juntas"]]) { const th = k ? conTermino("th", "", n, k) : crear("th", "", n); th.scope = "col"; h.append(th); } cab.append(h);
  const poner = lista => { for (const q of lista) { const tr = crear("tr"), th = crear("th", "", juntar([q.a, q.b])); th.scope = "row"; tr.append(th, crear("td", "", parecido(q.v)), crear("td", "", (q.v < 0 ? "−" : "") + num(Math.abs(q.v)))); cuerpo.append(tr); } };
  poner(corta ? l.slice(0, 6) : l); t.append(cab, cuerpo); const caja = crear("div", "tabla"); caja.append(t); b.append(p, caja);
  if (corta) { const m = crear("button", "enlace", `Ver los ${l.length} pares`); m.onclick = () => { m.remove(); poner(l.slice(6)); }; b.append(m); }
  b.append(parrafo(`Compara cómo cambiaron cada semana en los últimos tres años.${x.comparadas < x.total ? ` Se comparan ${x.comparadas} de tus ${x.total}.` : ""} En las grandes crisis casi todo cae a la vez, aunque acá diga «Poco que ver».`, "aviso")); return b;
}
let ancho = 0; new ResizeObserver(() => { const l = cont.querySelector(".lienzo"); if (l && d?.indice?.marcha && l.clientWidth && Math.abs(l.clientWidth - ancho) > 4) { ancho = l.clientWidth; lineas(l, d.indice.marcha); } }).observe(cont);
return ver;
})();
