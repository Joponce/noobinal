// Ficha de un bono argentino, del Estado o de una empresa (empresas.py): cuánto rinde, qué paga y cuándo, su precio y sus condiciones. Dirección: #bono/AL30
const hojaBono = (() => {
const p = (t, c = "") => crear("p", c, t), fuerte = t => crear("strong", "", t), tasa = n => num(n, 2, 2).replace("-", "−") + "%", M = m => (MONEDA[m] || m) + "\u00a0";
const plata = (n, m) => M(m) + num(n, ...(m === "ARS" && Math.abs(n) >= 1000 ? [0, 0] : [2, 2])), dia = (t, op = {day: "numeric", month: "long", year: "numeric"}) => new Date(t + "T12:00Z").toLocaleDateString("es-AR", {timeZone: "UTC", ...op});
const RANGOS = [["1mo", "1 mes"], ["6mo", "6 meses"], ["1y", "1 año"], ["2y", "2 años"]];
// en qué se gana según la clase: [cómo se dice, qué quiere decir cada pago]
const EN = {"bono-dolar": ["en dólares", ""], "bono-empresa": ["en dólares", ""], "bono-fija": ["en pesos", "En pesos, sin descontar la inflación que haya hasta entonces."], "bono-cer": ["por encima de la inflación", "En pesos de hoy: cada pago se va a ajustar por la inflación que haya hasta esa fecha."], "bono-linked": ["por encima de lo que suba el dólar oficial", "En pesos, al dólar oficial de hoy: si sube, cobrás más pesos."]};
const QUE = {"bono-dolar": "en dólares", "bono-cer": "en pesos ajustados por inflación", "bono-fija": "en pesos a tasa fija", "bono-linked": "atado al dólar oficial", "bono-variable": "en pesos a tasa variable", "bono-pbi": "atado al crecimiento del país"};
let d = null, rango = "1y", monto = null, reloj = 0, todos = false;

async function pedir(url) {
  let r, x; try { r = await fetch(url); x = await r.json(); } catch { throw new Error(SIN_HUD); }
  if (!r.ok) throw Object.assign(new Error(x.error), {no: r.status === 404}); return x;
}
async function pintar(cont, s, vive, volver) {
  clearTimeout(reloj); d = null; todos = false; const cab = crear("div", "titular"); cab.append(volver); cont.replaceChildren(cab, p(`Buscando el bono ${s}…`, "cargando"));
  try { const x = await pedir("/api/bono?s=" + encodeURIComponent(s)); if (!vive()) return; d = x; }
  catch (e) {
    if (!vive()) return; const b = crear("button", "principal", e.no ? "Ver los bonos argentinos" : "Reintentar"); b.onclick = () => e.no ? elegirPaisBonos("ar") : pintar(cont, s, vive, volver);
    cont.replaceChildren(cab, p(e.message + ".", "cargando"), b); return;
  }
  monto = d.m === "ARS" ? 100000 : 1000; armar(cont, cab, vive);
  const seguir = async () => { // el precio se renueva solo; el resto de la ficha no cambia durante el día
    if (!vive()) return; try { const x = await pedir("/api/bono?s=" + encodeURIComponent(d.s)); if (!vive()) return; d = x; actualizar(cont); } catch {} reloj = setTimeout(seguir, 45000);
  };
  reloj = setTimeout(seguir, 45000);
}
function vivo(v) {
  const c = crear("div", "cambio"), g = crear("div", "grande"); v.className = "vivo " + (d.pct > 0 ? "sube" : d.pct < 0 ? "baja" : ""); g.append(crear("i", "", MONEDA[d.m] || d.m), num(d.p));
  if (d.pct != null && !d.quieto) c.append(crear("b", "", d.pct > 0 ? "▲ " : d.pct < 0 ? "▼ " : ""), crear("strong", "", signo(d.pct)), " ", termino("hoy", "variacion"), ", "); else c.append("sin operaciones hoy, ");
  c.append(termino("por cada 100 de deuda", "precio-bono")); v.replaceChildren(g, c);
}
function frase(f) {
  f.replaceChildren();
  if (d.rinde == null) { f.append(fuerte("Sin rendimiento calculado. "), d.motivo); return; }
  const [en] = EN[d.clave] || ["", ""];
  if (d.rinde < 0) f.append("Al precio de hoy, quien lo compra y espera hasta el final ", fuerte(`pierde ${tasa(-d.rinde)} por año`), ` ${en}: se paga más de lo que falta cobrar.`);
  else f.append("Si lo comprás hoy, lo guardás hasta el final y pagan todo, ganás ", fuerte(`${tasa(d.rinde)} por año`), ` ${en}.`);
  f.append(" ", duda("rendimiento"));
}
function pagos(s) {
  const c = s.querySelector(".lo-que-paga"); if (!c) return; if (!d.pagos.length || !monto) { c.replaceChildren(p("Escribí un monto para hacer la cuenta.", "aviso")); return; }
  const por = monto / d.p * d.factor, l = d.pagos.map(([f, q]) => [f, q * por]), total = l.reduce((a, x) => a + x[1], 0), corta = !todos && l.length > 9, ver = corta ? l.slice(0, 8) : l;
  const t = DIV.tabla([["Fecha"], ["Cobrarías"]], ver.map(([f, q]) => [dia(f), plata(q, d.m)])); t.querySelector("table")?.setAttribute("data-hoja", "Pagos");
  const r = p("", "suma-pagos"); r.append("En total, ", fuerte(plata(total, d.m)), ` hasta ${dia(l.at(-1)[0], {month: "long", year: "numeric"})}, `, fuerte(plata(Math.abs(total - monto), d.m)), total >= monto ? " más de lo que pusiste." : " menos de lo que pusiste.");
  c.replaceChildren(r, t);
  if (corta) { const b = crear("button", "enlace", `Ver los ${l.length} pagos`); b.onclick = () => { todos = true; pagos(s); }; c.append(b); }
  const n = [EN[d.clave]?.[1], d.supone ? "BYMA no aclara cada cuánto paga intereses: se supone que cada seis meses, que es lo más común." : "", "No incluye comisiones ni impuestos."].filter(Boolean).join(" "); c.append(p(n, "aviso"));
}
// al bajar a Excel van todos los pagos, aunque en pantalla se vean los primeros
function completas() {
  const h = document.querySelector("#ficha .bono .lo-que-paga"); if (!h || todos || !d) return null; const s = h.closest("section");
  todos = true; pagos(s); const l = [...document.querySelectorAll("#ficha table")]; todos = false; pagos(s); return l; // la tabla larga ya no está en pantalla, pero se puede leer
}
function actualizar(cont) {
  const v = cont.querySelector(".vivo"); if (!v || explica.apretado()) return; vivo(v); frase(cont.querySelector(".frase-dividendo"));
  if (!cont.querySelector(".monto-bono:focus")) pagos(cont); monedas(cont.querySelector(".en-que-moneda"));
}
function monedas(c) {
  if (!c) return; const COMO = x => x.m === "ARS" ? "Pesos" : x.afuera ? "Dólares de afuera" : "Dólares";
  c.replaceChildren(DIV.tabla([["Símbolo"], ["Se compra con"], ["Precio", "precio-bono"], ["Hoy", "variacion"]], d.precios.map(x => [x.s, COMO(x), plata(x.p, x.m), x.pct == null || !x.v ? "sin operar" : crear("span", x.pct > 0 ? "sube" : x.pct < 0 ? "baja" : "", signo(x.pct))])));
}
async function grafico(l, vive) {
  const mio = l.dataset.turno = Math.random(), x = d.precios.find(q => q.m === d.m && !q.afuera) || d.precios[0]; if (!l.querySelector("svg")) l.replaceChildren(p("Buscando los precios…", "cargando"));
  let f = []; try { f = await pedir(`/api/bono?s=${encodeURIComponent(x.s)}&r=${rango}`); } catch { if (vive() && l.dataset.turno == mio) l.replaceChildren(p("BYMA no responde y sin ella no hay gráfico. Probá de nuevo en un rato.", "cargando")); return; }
  if (!vive() || l.dataset.turno != mio) return; if (f.length < 3) { l.replaceChildren(p("BYMA todavía no tiene la historia de precios de este bono.", "cargando")); return; }
  l.filas = f; dibujar(l);
}
function dibujar(l) { const f = l.filas; if (f) graficoLineas(l, {filas: f, series: [["Precio", 1, "var(--serie1)"]], fecha: q => dia(q), corta: q => dia(q, rango === "1mo" ? {day: "numeric", month: "short"} : {month: "short", year: "2-digit"}), alto: innerWidth < 700 ? 200 : 260, descripcion: `Precio de ${d.nombre} del ${dia(f[0][0])} al ${dia(f.at(-1)[0])}`}); }
addEventListener("resize", () => { const l = document.querySelector("#ficha .bono .lienzo"); if (l?.filas) dibujar(l); });

function lista(pares) {
  const dl = crear("dl", "datos una"); for (const [n, v, k] of pares) if (v) { const x = crear("div"); x.append(k ? conTermino("dt", "", n, k) : crear("dt", "", n), crear("dd", "", v)); dl.append(x); } return dl;
}
function armar(cont, cab, vive) {
  tablasCompletas.ficha = completas;
  const n = crear("div"), acc = crear("div", "acciones-ficha"), accion = (t, href) => { const a = crear("a", "enlace", t); a.href = href; acc.append(a); return a; };
  n.append(crear("h2", "", d.nombre), crear("div", "donde", `${d.s}, ${d.empresa ? "bono de empresa (obligación negociable)" : `bono ${d.emisor === "Nación" ? "de la Nación" : d.emisor === "Banco Central" ? "del Banco Central" : "de " + d.emisor} ${QUE[d.clave] || ""}`}`));
  const mio = d.precios.find(q => q.m === d.m && !q.afuera) || d.precios[0], ms = d.precios.map(q => ["BONO:" + q.s, q.m, !!q.afuera]).sort((a, b) => a[2] - b[2] || (b[0] === "BONO:" + mio.s) - (a[0] === "BONO:" + mio.s));
  if (mio) { const s = "BONO:" + mio.s; acc.append(watchList.boton(s, d.nombre, {texto: true, exacto: true})); accion("Agregar a mi portafolio", "#portafolio").addEventListener("click", () => cargarCompra({s, nombre: d.nombre, moneda: mio.m, monedas: ms})); }
  if (d.accion) accion("Ver la empresa en la bolsa", "#" + d.accion);
  accion("Ver todos los bonos argentinos", "#bonos").onclick = e => { e.preventDefault(); elegirPaisBonos("ar"); }; n.append(acc);
  const v = crear("div", "vivo"); cab.append(n, v);
  const h = crear("div", "hoja bono"), f = p("", "frase-dividendo"), dos = crear("div", "dos"), izq = crear("div"), der = crear("div");
  // precio
  const op = crear("div", "barraop"), g = crear("div", "grupo"), l = crear("div", "lienzo"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Período del gráfico");
  for (const [k, t] of RANGOS) { const b = crear("button", "", t); b.setAttribute("aria-pressed", k === rango); b.onclick = () => { rango = k; g.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); grafico(l, vive); }; g.append(b); }
  op.append(conTermino("h3", "", "Precio " + (d.m === "USD" ? "en dólares" : "en pesos"), "precio-bono"), g); izq.append(op, l, p("BYMA les descuenta a los precios viejos lo que el bono pagó después. Por eso la línea no cae cuando paga, y marca menos de lo que costaba ese día.", "aviso"));
  // pagos
  const s = crear("section", "comparacion"); s.append(conTermino("h3", "", "Qué te va a pagar", "pagos-bono"));
  if (d.pagos.length && d.rinde != null) {
    const c = crear("label", "campo-monto"), i = crear("input", "monto-bono"); i.inputMode = "decimal"; i.value = num(monto, 0, 0); i.setAttribute("aria-label", `Cuánto invertirías, en ${d.m === "ARS" ? "pesos" : "dólares"}`);
    i.oninput = () => { const q = parseFloat(i.value.replace(/[^\d,]/g, "").replace(",", ".")); monto = q > 0 && q < 1e13 ? q : null; pagos(s); };
    c.append("Si hoy ponés", crear("span", "", MONEDA[d.m] || d.m), i); s.append(c, crear("div", "lo-que-paga"));
  } else s.append(p(d.motivo || "No hay datos para calcular los pagos.")); izq.append(s);
  // datos
  const cond = crear("section"), t = x => x ? x[0].toUpperCase() + x.slice(1) : x;
  cond.append(conTermino("h3", "", "El bono", GLOSARIO[d.clave] ? d.clave : "bono"), lista([["Quién debe", d.deuda === "Gobierno Nacional" ? "Gobierno nacional" : d.empresa ? d.emisor : d.deuda], ["Vence", d.vence ? dia(d.vence) : "BYMA no lo informa bien", "vence"], ["Interés", d.tasa == null ? null : num(d.tasa, 0, 3) + "% por año", "interes-bono"], ["Duración", d.dur == null ? null : num(d.dur, 1, 1) + (d.dur === 1 ? " año" : " años"), "duracion"],
    ["Falta devolver", d.queda < 99.99 ? num(d.queda, 0, 1) + " de cada 100" : null, "queda-bono"], ["Moneda de la deuda", d.moneda], ["Ley", d.ley ? t(d.ley) : null, "ley"], ["Se emitió", d.emision ? dia(d.emision) : null], ["Deuda total", d.nominal ? num(d.nominal / 1e6, 0, 0) + " millones" : null], ["Compra mínima", d.minimo ? num(d.minimo, 0, 0) + " de deuda" : null, "minimo-bono"], ["Garantía", d.garantia ? t(d.garantia.replace(/^Con garantía /i, "")) : null], ["Código internacional", d.isin, "isin"]]));
  der.append(cond); const e = crear("section"); e.append(conTermino("h3", "", "En qué moneda se compra", "letras-bono"), crear("div", "en-que-moneda")); der.append(e);
  if (d.interes || d.amortiza) { const q = crear("details", "condiciones"); q.append(crear("summary", "", "Condiciones, como las publica BYMA")); if (d.interes) q.append(crear("h4", "", "Intereses"), p(d.interes)); if (d.amortiza) q.append(crear("h4", "", "Devolución del capital"), p(d.amortiza)); der.append(q); }
  dos.append(izq, der); h.append(f, dos, p((d.empresa ? "Una empresa puede dejar de pagar: mirá sus balances antes de prestarle. " : "") + "Precios de data912, condiciones e historia de BYMA; el rendimiento y los pagos los calcula Noobinal. Es informativo, no una recomendación de compra o venta.", "aviso"));
  cont.replaceChildren(cab, h); document.title = d.nombre + " | Noobinal"; vivo(v); frase(f); pagos(s); monedas(h.querySelector(".en-que-moneda")); grafico(l, vive);
}
return {pintar};
})();
