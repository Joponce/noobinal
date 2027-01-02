// La sección Derivados: futuros y opciones, explicados. Los datos y las cuentas los hace derivados.py. Acá no se opera.
const verDerivados = (() => {
const caja = $("#derivados"), SVG = "http://www.w3.org/2000/svg";
const svg = (tag, attrs, texto) => { const e = document.createElementNS(SVG, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (texto != null) e.textContent = texto; return e; };
const p = (t, clase = "") => crear("p", clase, t), frase = (...x) => { const e = crear("p"); e.append(...x); return e; };
const pedir = async url => { let r, d; try { r = await fetch(url); d = await r.json(); } catch { throw new Error(SIN_HUD); } if (!r.ok) throw new Error(d.error || "No se pudo cargar"); return d; };
const color = n => n > 0 ? "sube" : n < 0 ? "baja" : "", flecha = n => crear("b", "", n > 0 ? "▲ " : n < 0 ? "▼ " : "");
const MES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
const mesLargo = m => `${MES[m.slice(5) - 1]} de ${m.slice(0, 4)}`, mesCorto = m => `${MES[m.slice(5) - 1].slice(0, 3)} ${m.slice(2, 4)}`;
const dia = d => { const [a, m, n] = d.split("-").map(Number); return `${n} de ${MES[m - 1]}` + (a !== new Date().getFullYear() ? ` de ${a}` : ""); };
const diaCorto = d => d.split("-").reverse().map(Number).join("/");
const sim = m => MONEDA[m] || m, dec = m => SIN_CENTAVOS.includes(m) ? 0 : 2;
const plata = (n, m) => { const a = Math.abs(n), sin = a >= (SIN_CENTAVOS.includes(m) ? 100 : 1000); return (n < 0 ? "−" : "") + sim(m) + "\u00a0" + num(a, sin ? 0 : dec(m), sin ? 0 : 2); }; // montos grandes, sin centavos
const precio = (n, m) => sim(m) + "\u00a0" + num(n, dec(m), dec(m) || n < 1000 ? 2 : 0);
const precioF = (f, n) => (f.unidad === "puntos" ? "" : sim(f.moneda) + " ") + num(n, f.moneda === "ARS" ? 0 : 2, f.dec || (n < 10 ? 3 : f.moneda === "ARS" ? 1 : 2));
const fijado = (k, m) => sim(m) + "\u00a0" + num(k, 0, 2); // el precio de ejercicio, sin ceros de más
const unidad = f => f.unidad === "puntos" ? "puntos" : f.unidad;

let abierta = false, reloj = null, turno = 0, parte = leer("derivados-parte", "futuros"), nodos = null;
function armar() {
  const cab = crear("div", "cab-derivados"), g = crear("div", "grupo"), cuerpo = crear("div");
  g.setAttribute("role", "group"); g.setAttribute("aria-label", "Qué ver");
  for (const [v, t] of [["futuros", "Futuros"], ["opciones", "Opciones"]]) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = v; b.onclick = () => { parte = v; guardar("derivados-parte", v); pintar(); vuelta(); }; g.append(b); }
  const que = p("", "que-es-comparar"), riesgo = p("", "riesgo");
  cab.append(conTermino("h2", "", "Derivados", "derivados"), que, g, riesgo); caja.replaceChildren(cab, cuerpo); nodos = {g, que, riesgo, cuerpo};
}
function pintar() {
  if (!nodos) armar();
  nodos.g.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === parte));
  const f = parte === "futuros";
  nodos.que.textContent = f ? "Un futuro es un acuerdo para comprar o vender algo más adelante, a un precio que se fija hoy. Muestra a cuánto se está negociando lo que viene."
    : "Una opción es el derecho, no la obligación, de comprar o vender una acción a un precio fijo hasta una fecha. Por ese derecho se paga.";
  nodos.riesgo.replaceChildren(crear("strong", "", "Son para quien ya sabe invertir. "), f ? "Con un futuro se puede perder más plata de la que se puso, y rápido." : "Quien compra una opción puede perder todo lo que pagó, y pasa seguido. Quien la vende puede perder mucho más: por eso acá solo se muestra la compra.", " Esto es información, no una recomendación.");
  f ? pintarFuturos() : pintarOpciones();
}

// ---------- un gráfico de líneas y puntos, con su guía ----------
function lienzoVacio(alto, etiqueta, ancho) { const g = svg("svg", {viewBox: `0 0 ${ancho} ${alto}`, height: alto, role: "img", "aria-label": etiqueta}); return g; }
const pasos = (a, b, n) => { const bruto = (b - a) / n, k = 10 ** Math.floor(Math.log10(bruto)), q = [1, 2, 2.5, 5, 10].find(x => x * k >= bruto) * k, r = []; for (let v = Math.ceil(a / q) * q; v <= b + 1e-9; v += q) r.push(Math.abs(v) < q / 1e6 ? 0 : v); return r; };
function globoEn(g, globo, W, x, ...n) { globo.replaceChildren(...n); globo.style.left = Math.max(0, Math.min(W - globo.offsetWidth, x + (x > W / 2 ? -globo.offsetWidth - 14 : 14))) + "px"; globo.style.visibility = "visible"; }

// ---------- futuros ----------
let lista = null, elegido = leer("derivados-futuro", "DLR"), curva = null, errorF = "", errorC = "", nodosF = null;
let buscado = ""; // el que se eligió en el buscador: si no llegó su precio hay que decirlo, no mostrar otro como si nada
window.elegirFuturo = (s, nombre) => { elegido = s; buscado = nombre; parte = "futuros"; guardar("derivados-futuro", s); guardar("derivados-parte", parte); curva = null; errorC = ""; if (location.hash === "#derivados") { pintar(); traerCurva(); } else location.hash = "#derivados"; }; // desde el buscador
const deLista = s => lista?.grupos.flatMap(g => g.filas).find(f => f.s === s);
function pintarFuturos() {
  if (!lista) { nodosF = null; nodos.cuerpo.className = ""; nodos.cuerpo.replaceChildren(p(errorF || "Buscando los precios…", "cargando")); return; }
  if (!nodosF?.izq.isConnected) { nodosF = {izq: crear("div", "lista-futuros"), der: crear("section", "detalle-derivado")}; nodosF.der.tabIndex = -1; nodos.cuerpo.className = "dos-derivados"; nodos.cuerpo.replaceChildren(nodosF.izq, nodosF.der); }
  const cierre = deLista("DLR")?.dia, gp = lista.grupos.flatMap(g => g.filas).filter(f => f.pizarra);
  if (deLista(elegido)) buscado = ""; else elegido = lista.grupos.find(g => g.filas.length)?.filas[0].s;
  const foco = nodosF.izq.contains(document.activeElement) ? document.activeElement.dataset.s : null;
  const partes = lista.grupos.filter(g => g.filas.length).map(g => {
    const s = crear("section"), t = crear("table"), cu = crear("tbody"), h = crear("tr"), th = crear("thead");
    for (const [x, c, k] of [[g.nombre, "titulo-grupo"], ["Precio", "n", "precio-futuro"], ["En el día", "n", "variacion"]]) { const e = k ? conTermino("th", c, x, k) : crear("th", c, x); e.scope = "col"; h.append(e); }
    for (const f of g.filas) {
      const tr = crear("tr"), q = crear("th"), b = crear("button", "un-futuro", f.nombre), v = crear("td", "n " + color(f.pct)), pr = crear("td", "n");
      b.type = "button"; b.dataset.s = f.s; if (f.s === elegido) { b.setAttribute("aria-current", "true"); tr.className = "elegida-f"; }
      b.onclick = () => { elegido = f.s; buscado = ""; guardar("derivados-futuro", f.s); curva = null; errorC = ""; pintarFuturos(); traerCurva().then(() => { if (matchMedia("(max-width:1180px)").matches) { nodosF.der.scrollIntoView({block: "start"}); nodosF.der.focus({preventScroll: true}); } }); };
      q.scope = "row"; q.append(b); pr.append(crear("strong", "", precioF(f, f.p)), crear("small", "", unidad(f))); v.append(flecha(f.pct), f.pct == null ? "" : signo(f.pct)); tr.append(q, pr, v); cu.append(tr);
    }
    th.append(h); t.append(th, cu); s.append(t); return s;
  });
  const nota = `Los de afuera son de Yahoo Finance, con unos 10 minutos de atraso.` + (cierre ? ` Los argentinos son de A3 Mercados: un precio por día, el del cierre del ${diaCorto(cierre)}.` : "") + (gp.length ? ` La pizarra es de la Cámara Arbitral de Cereales de Rosario, del ${diaCorto(gp[0].dia)}.` : "") + " Los granos se muestran en dólares por tonelada.";
  if (!explica.apretado()) nodosF.izq.replaceChildren(...(errorF ? [p(errorF, "falla")] : []), ...(buscado ? [p(`Ahora no hay precio de ${buscado}: la fuente no responde. Probá más tarde.`, "falla")] : []), ...(lista.fallas.length ? [p(`No respondió ${lista.fallas.join(" ni ")}. Se vuelve a intentar solo.` + (gp.length ? ` Mientras tanto, los granos de Rosario van al precio de pizarra, que es lo que se paga al contado y no un futuro.` : "") + (lista.fallas.includes("A3 Mercados") && !cierre ? " El dólar futuro queda sin precio." : ""), "falla")] : []), ...partes, p(nota, "aviso"));
  if (foco) nodosF.izq.querySelector(`[data-s="${CSS.escape(foco)}"]`)?.focus({preventScroll: true});
  pintarCurva();
}
function pintarCurva() {
  const f = deLista(elegido), d = nodosF?.der; if (!d || !f || explica.apretado()) return;
  const firma = JSON.stringify([f, curva, errorC]); if (d.firma === firma) return; d.firma = firma;
  const cab = crear("div", "cab-detalle"), g = crear("div", "grande-d"), cam = crear("span", "cambio-d " + color(f.pct)), acc = crear("div", "acciones-d");
  g.append(crear("strong", "", precioF(f, f.p)), crear("small", "", unidad(f))); if (f.pct != null) { cam.append(flecha(f.pct), signo(f.pct)); g.append(cam); }
  if (!f.a3) { const a = crear("a", "enlace", "Ver el gráfico"); a.href = "#" + encodeURIComponent(f.s); acc.append(a, watchList.boton(f.s, f.nombre + " (futuro)", {texto: true, exacto: true})); }
  cab.append(crear("h3", "", f.nombre), g, acc); const partes = [cab, p(f.que)];
  if (f.pizarra) {
    const s = crear("section"); s.append(conTermino("h4", "", "Precio de pizarra", "pizarra"), p(`En pesos son ${plata(f.pizarra.pesos, "ARS")} por tonelada` + (f.pizarra.estimado ? ". Ese día no hubo ventas suficientes y el precio es estimado." : ".")), p("Es lo que se paga ahora por el grano ya cosechado, entregado en la zona de Rosario. No es un futuro: por eso no hay precios para los próximos meses."));
    d.replaceChildren(...partes, s, p(`Cámara Arbitral de Cereales de Rosario, del ${diaCorto(f.dia)}. Se muestra porque A3 Mercados, que publica los futuros, no responde.`, "aviso")); return;
  }
  if (!curva) { d.replaceChildren(...partes, p(errorC || "Buscando los próximos meses…", "cargando")); return; }
  const vale = f.p * curva.tam, m = f.moneda, u = curva.puntos, uno = crear("section");
  uno.append(conTermino("h4", "", "Qué mueve un contrato", "contrato-futuro"), frase(`Un contrato son ${curva.contrato}: mueve ${plata(vale, m)}. Si el precio cambia 1%, se ganan o se pierden ${plata(vale / 100, m)}.`),
    frase("Para entrar no se paga todo: se deja una ", termino("garantía", "garantia"), ", que es una parte. Por eso la ganancia y la pérdida son grandes para lo que se puso."));
  const dos = crear("section"), lz = crear("div", "lienzo"), t = u.at(-1), a = u[0];
  dos.append(conTermino("h4", "", f.s === "DLR" ? "El dólar que se acuerda para cada mes" : "Precio según el mes de entrega", "curva-futuros"));
  if (f.s === "DLR") { const lejos = u.findLast(x => x.anual != null); dos.append(p(`El mayorista cerró a ${precio(curva.contado, m)}. Para fin de ${mesLargo(lejos.mes)} se acuerda ${precio(lejos.p, m)}: ${num(lejos.suba, 0, 0)}% más.`)); }
  else if (u.length > 1) { const c = (t.p / a.p - 1) * 100; dos.append(p(`Para ${mesLargo(t.mes)} se acuerda ` + (Math.abs(c) < .5 ? "casi el mismo precio" : `${num(Math.abs(c), 0, Math.abs(c) < 10 ? 1 : 0)}% ${c > 0 ? "más" : "menos"}`) + ` que para ${mesLargo(a.mes)}.`)); }
  else dos.append(p("Por ahora solo se opera con volumen el mes más cercano."));
  if (u.length > 2) dos.append(lz);
  dos.append(tablaMeses(f, u));
  const pie = p(f.a3 ? `Precios de cierre del ${diaCorto(curva.dia)}, publicados por A3 Mercados.` : `Yahoo Finance. Solo los meses con al menos 50 contratos abiertos: en los demás casi no se opera.`, "aviso");
  if (f.s === "DLR") pie.textContent += " Que se acuerde un precio no quiere decir que vaya a pasar: además de lo que se espera, incluye la tasa en pesos.";
  d.replaceChildren(...partes, uno, dos, pie); if (u.length > 2) dibujarCurva(lz, f, u);
}
function tablaMeses(f, u) {
  const c = crear("div", "caja-tabla"), t = crear("table"), h = crear("tr"), th = crear("thead"), cu = crear("tbody"), dolar = f.s === "DLR";
  const cols = dolar ? [["Fin de"], ["Dólar", "precio-futuro"], ["Desde hoy", "suba-dolar-futuro"], ["Por mes", "tasa-implicita"], ["Por año", "tasa-implicita"], ["Contratos abiertos", "interes-abierto"]] : [["Mes"], ["Precio", "precio-futuro"], ["Contra el primero", "curva-futuros"], ["Contratos abiertos", "interes-abierto"]];
  cols.forEach(([x, k], i) => { const e = k ? conTermino("th", i ? "n" : "", x, k) : crear("th", "", x); e.scope = "col"; h.append(e); });
  for (const x of u) {
    const tr = crear("tr"), q = crear("th", "", mesCorto(x.mes)), td = v => tr.append(crear("td", "n", v)); q.scope = "row"; tr.append(q); td(precioF(f, x.p));
    if (dolar) { td(signo(x.suba)); td(x.mensual == null ? "" : num(x.mensual, 1, 1) + "%"); td(x.anual == null ? "" : num(x.anual, 1, 1) + "%"); } else td(x === u[0] ? "" : signo((x.p / u[0].p - 1) * 100));
    td(num(x.abiertos || 0, 0, 0)); cu.append(tr);
  }
  th.append(h); t.append(th, cu); c.append(t); return c;
}
function dibujarCurva(lz, f, u) {
  const W = Math.max(300, lz.clientWidth), H = 190, der = 62, w = W - der - 8, v = u.map(x => x.p), aire = (Math.max(...v) - Math.min(...v)) * .12 || v[0] * .01, a = Math.min(...v) - aire, b = Math.max(...v) + aire;
  const t = u.map(x => +x.mes.slice(0, 4) * 12 + +x.mes.slice(5)), x = i => 6 + (t[i] - t[0]) / (t.at(-1) - t[0]) * w, y = n => H - (n - a) / (b - a) * H;
  const g = lienzoVacio(H + 24, `Precio de ${f.nombre} según el mes: de ${precioF(f, v[0])} en ${mesLargo(u[0].mes)} a ${precioF(f, v.at(-1))} en ${mesLargo(u.at(-1).mes)}`, W), globo = crear("div", "globo"), dd = b - a < .1 ? 3 : b - a < 5 ? 2 : b - a < 50 ? 1 : 0;
  for (const n of pasos(a, b, 4)) g.append(svg("line", {x1: 0, x2: w + 8, y1: y(n), y2: y(n), class: "guia"}), svg("text", {x: w + 16, y: y(n) + 4}, num(n, dd, dd)));
  let ult = -99; u.forEach((q, i) => { const fin = i === u.length - 1; if (x(i) - ult < 58 || !fin && x(u.length - 1) - x(i) < 58) return; ult = x(i); g.append(svg("text", {x: x(i), y: H + 20, "text-anchor": i === 0 ? "start" : fin ? "end" : "middle"}, mesCorto(q.mes))); });
  g.append(svg("path", {d: "M" + u.map((q, i) => x(i).toFixed(1) + "," + y(q.p).toFixed(1)).join("L"), fill: "none", stroke: "var(--serie1)", "stroke-width": 2, "stroke-linejoin": "round"}));
  const puntos = u.map((q, i) => svg("circle", {cx: x(i), cy: y(q.p), r: 4, fill: "var(--serie1)", stroke: "var(--fondo)", "stroke-width": 2})); g.append(...puntos);
  const mostrar = e => { const r = g.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * W; let k = 0; u.forEach((_, i) => { if (Math.abs(x(i) - px) < Math.abs(x(k) - px)) k = i; }); puntos.forEach((c, i) => c.setAttribute("r", i === k ? 6 : 4)); globoEn(g, globo, W, x(k), crear("strong", "", precioF(f, u[k].p)), mesLargo(u[k].mes)); };
  g.addEventListener("pointermove", mostrar); g.addEventListener("pointerdown", mostrar); g.addEventListener("pointerleave", () => { globo.style.visibility = "hidden"; puntos.forEach(c => c.setAttribute("r", 4)); });
  globo.style.visibility = "hidden"; lz.replaceChildren(g, globo);
}
async function traerCurva() {
  const s = elegido; if (deLista(s)?.pizarra) return; try { const d = await pedir("/api/curva?s=" + encodeURIComponent(s)); if (s === elegido) { curva = d; errorC = ""; } } catch (e) { if (s === elegido) { if (!curva) errorC = e.message + "."; } }
  if (abierta && parte === "futuros" && lista && s === elegido) pintarCurva();
}

// ---------- opciones ----------
const EJEMPLOS = [["GGAL.BA", "Galicia"], ["YPFD.BA", "YPF"], ["AAPL", "Apple"], ["NVDA", "Nvidia"], ["MELI", "Mercado Libre"], ["SPY", "S&P 500 (SPY)"]];
let accion = JSON.parse(leer("derivados-accion", '["GGAL.BA","Galicia"]')), cadena = null, errorO = "", lado = "calls", vence = "", ejercicio = null, todas = false, final = null, nodosO = null;
const nombre = () => accion[1];
function elegirAccion(s, n) { accion = [s, n]; guardar("derivados-accion", JSON.stringify(accion)); cadena = null; errorO = ""; vence = ""; ejercicio = final = null; todas = false; pintarOpciones(); traerCadena(); }
function pintarOpciones() {
  if (!nodosO?.barra.isConnected) {
    const barra = crear("div", "barra-opciones"), ej = crear("p", "ideas"), cont = crear("div");
    barra.append(combo({id: "para-opciones", texto: "Buscar una empresa o un fondo", etiqueta: "Empresa o fondo del que querés ver las opciones", url: "/api/buscar?pais=cartera", filtro: x => !x.s.includes("-USD"),
      cerca: q => [...conocidas].filter(([s, [n, r]]) => (r === "us" || r === "ar") && coincide(q)([s, n])).slice(0, 5).map(([s, [n, r]]) => ({s, nombre: n, bolsa: paises[r]?.nombre || "", local: true})),
      vacio: () => "No aparece. Probá con el nombre en inglés o el símbolo.", alElegir: x => elegirAccion(x.s, x.nombre)}));
    ej.append("Por ejemplo: ", ...EJEMPLOS.map(([s, n]) => { const b = crear("button", "enlace", n); b.type = "button"; b.onclick = () => elegirAccion(s, n); return b; }));
    nodosO = {barra, cont}; nodos.cuerpo.className = ""; nodos.cuerpo.replaceChildren(barra, ej, cont);
  }
  const c = nodosO.cont;
  if (!cadena) { c.replaceChildren(p(errorO || `Buscando las opciones de ${nombre()}…`, "cargando")); return; }
  const d = cadena, m = d.moneda, call = lado === "calls", filas = d[lado];
  if (!filas.some(o => o.k === ejercicio)) ejercicio = [...filas].sort((a, b) => Math.abs(a.k / d.p - 1) - Math.abs(b.k / d.p - 1))[0]?.k ?? null;
  const cab = crear("div", "cab-accion"), h = crear("h3"), a = crear("a", "", nombre()); a.href = "#" + encodeURIComponent(d.s); h.append(a);
  const pr = p("", "precio-accion"); pr.append(crear("strong", "", precio(d.p, m)), " " + (d.fuente === "yahoo" ? "la acción" + (d.abierta ? "" : ", con el mercado cerrado") : "la acción, en Buenos Aires"));
  cab.append(h, pr);
  if (d.movimiento) { const x = p(""); x.append("Según estos precios, se espera que se mueva cerca de ", crear("strong", "", num(d.movimiento.pct, 0, d.movimiento.pct < 10 ? 1 : 0) + "%"), `, para arriba o para abajo, hasta el ${dia(d.vence)}. `, duda("movimiento-esperado")); cab.append(x); }
  const con = crear("div", "controles-opciones"), g = crear("div", "grupo"), cv = crear("div", "campo-vence"), fl = crear("span", "con-flecha"), sel = crear("select", "pais"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Qué tiene que hacer la acción");
  for (const [v, t] of [["calls", "Que suba (call)"], ["puts", "Que baje (put)"]]) { const b = crear("button", "", t); b.type = "button"; b.setAttribute("aria-pressed", v === lado); b.onclick = () => { lado = v; final = null; pintarOpciones(); nodosO.cont.querySelector(".controles-opciones [aria-pressed=true]").focus({preventScroll: true}); }; g.append(b); }
  for (const f of d.vencimientos) { const o = crear("option", "", dia(f)); o.value = f; o.selected = f === d.vence; sel.append(o); }
  sel.setAttribute("aria-label", "Fecha de vencimiento"); sel.onchange = () => { vence = sel.value; final = null; sel.disabled = true; traerCadena().then(() => nodosO.cont.querySelector("select")?.focus({preventScroll: true})); }; fl.append(sel); cv.append(termino("Vence el", "vencimiento"), " ", fl); con.append(g, duda(call ? "call" : "put"), cv);
  const cuerpo = crear("div", "dos-derivados con-cadena"), izq = crear("div"), der = crear("section", "detalle-derivado"); cuerpo.append(izq, der); der.tabIndex = -1;
  if (!filas.length) { izq.append(p("Para esta fecha no hay opciones con precio de este lado. Probá con otra.", "nada")); }
  else { izq.append(tablaOpciones(d, filas, call)); pintarOpcion(der, d, filas.find(o => o.k === ejercicio), call); }
  c.replaceChildren(cab, con, cuerpo); nodosO.der = der; const lz = der.querySelector(".lienzo"); lz?.dibujar?.();
  const el = izq.querySelector(".elegida-f"), cj = izq.querySelector(".caja-tabla"); if (todas && el && cj) cj.scrollTop = el.offsetTop - cj.clientHeight / 2;
}
function tablaOpciones(d, filas, call) {
  const m = d.moneda, j = Math.max(0, filas.findIndex(o => o.k >= d.p)), n = 7, ver = todas ? filas : filas.slice(Math.max(0, j - n), j + n), marco = crear("div"), c = crear("div", "caja-tabla"), t = crear("table", "tabla-opciones"), h = crear("tr"), th = crear("thead"), cu = crear("tbody");
  for (const [x, k, cl] of [["Precio fijado", "ejercicio", ""], ["Cuesta el contrato", "prima", "n"], ["Empieza a ganar en", "equilibrio", "n"], ["Volatilidad", "volatilidad-implicita", "n angosta-no"], ["Operados hoy", "volumen-opciones", "n angosta-no"]]) { const e = conTermino("th", cl, x, k); e.scope = "col"; h.append(e); }
  let corte = false;
  for (const o of ver) {
    if (!corte && o.k >= d.p) { corte = true; const tr = crear("tr", "ahora"), e = crear("td", "", `${nombre()} vale ${precio(d.p, m)}`); e.colSpan = 5; tr.append(e); cu.append(tr); }
    const tr = crear("tr", o.k === ejercicio ? "elegida-f" : ""), q = crear("th"), b = crear("button", "un-futuro", fijado(o.k, m)), td = (a, z, cl = "") => { const e = crear("td", "n " + cl); e.append(crear("span", "", a), crear("small", "", z || "")); tr.append(e); };
    q.scope = "row"; b.type = "button"; b.dataset.k = o.k; if (o.k === ejercicio) b.setAttribute("aria-current", "true"); q.append(b); tr.append(q);
    b.onclick = () => { ejercicio = o.k; final = null; const y = scrollY; pintarOpciones(); scrollTo(0, y); if (matchMedia("(max-width:1180px)").matches) { nodosO.der.scrollIntoView({block: "start"}); nodosO.der.focus({preventScroll: true}); } else nodosO.cont.querySelector(`[data-k="${o.k}"]`)?.focus({preventScroll: true}); };
    td(plata(o.p * d.lote, m), o.como === "ultimo" ? (o.operados ? "última operación" : "sin operar hoy") : "");
    const ya = call ? o.falta <= 0 : o.falta >= 0; td(precio(o.equilibrio, m), ya ? "ya está ahí" : `${call ? "si sube" : "si baja"} ${num(Math.abs(o.falta), 1, 1)}%`);
    td(o.vol ? num(o.vol, 0, 0) + "%" : "", "", "angosta-no"); td(num(o.operados, 0, 0), "", "angosta-no"); cu.append(tr);
  }
  th.append(h); t.append(th, cu); c.append(t); marco.append(c); if (todas) c.classList.add("larga");
  if (filas.length > ver.length || todas) { const b = crear("button", "enlace", todas ? "Ver solo las cercanas al precio" : `Ver las ${filas.length}`); b.type = "button"; b.onclick = () => { todas = !todas; pintarOpciones(); }; marco.append(b); }
  marco.append(p(d.fuente === "yahoo" ? "Yahoo Finance, con unos 15 minutos de atraso. El precio es el punto medio entre lo que ofrecen y lo que piden; con la bolsa cerrada, el de la última operación. Las que quedaron con un precio viejo no se muestran. La volatilidad la calcula Noobinal." : "data912, que copia a BYMA, la bolsa argentina. En muchas casi no se opera: el precio puede ser de otro día, y las que quedaron muy viejas no se muestran. La volatilidad la calcula Noobinal.", "aviso")); return marco;
}
const gana = (o, call, x) => Math.max(0, call ? x - o.k : o.k - x) - o.p;
function pintarOpcion(der, d, o, call) {
  const m = d.moneda, L = d.lote, pagas = o.p * L, tope = (d.movimiento?.pct || 15) / 100, izq = Math.max(0, Math.min(d.p, o.k, o.equilibrio) * (1 - Math.max(.1, tope * 1.6))), fin = Math.max(d.p, o.k, o.equilibrio) * (1 + Math.max(.1, tope * 1.6));
  const h = crear("h4", "titulo-opcion", `Comprar un ${call ? "call" : "put"} de ${nombre()} a ${fijado(o.k, m)}`), ul = crear("ul", "claves-opcion"), li = (...x) => { const e = crear("li"); e.append(...x); ul.append(e); };
  li("Pagás ", crear("strong", "", plata(pagas, m)), ` por el derecho a ${call ? "comprar" : "vender"} ${L} acciones a ${fijado(o.k, m)} hasta el ${dia(d.vence)}.`);
  li("Lo más que podés perder es eso, ", crear("strong", "", plata(pagas, m)), `: pasa si la acción termina en ${fijado(o.k, m)} o ${call ? "menos" : "más"}.`);
  const ya = call ? o.falta <= 0 : o.falta >= 0;
  li(`Ganás si termina ${call ? "por encima" : "por debajo"} de `, crear("strong", "", precio(o.equilibrio, m)), ya ? ", donde ya está hoy." : `: tiene que ${call ? "subir" : "bajar"} ${num(Math.abs(o.falta), 1, 1)}% o más.`);
  if (o.delta != null) li(`Si hoy la acción ${call ? "sube" : "baja"} 1%, el contrato pasa a valer unos ${plata(Math.abs(o.delta) * d.p * .01 * L, m)} más. `, duda("delta"));
  if (o.theta != null && o.theta < 0) li(`Por cada día que pasa sin que la acción se mueva, pierde unos ${plata(-o.theta * L, m)}. `, duda("theta"));
  const lz = crear("div", "lienzo"), sim_ = crear("div", "simulador"), et = crear("label", "", "Probá: si al vencer la acción vale"), r = crear("input"), res = crear("p", "resultado-op");
  final ??= call ? Math.min(fin, o.equilibrio * (1 + tope / 2)) : Math.max(izq, o.equilibrio * (1 - tope / 2));
  r.type = "range"; r.min = 0; r.max = 200; r.id = "precio-final"; et.htmlFor = r.id; r.value = Math.round((final - izq) / (fin - izq) * 200); res.setAttribute("aria-live", "polite");
  const mostrar = () => { const g = gana(o, call, final) * L, c = (final / d.p - 1) * 100, s = crear("strong", color(g), Math.abs(g) < pagas / 200 ? "salís hecho" : (g > 0 ? "ganás " : "perdés ") + plata(Math.abs(g), m)); res.replaceChildren(crear("span", "", precio(final, m)), ` (${signo(c)}): `, s, g > 0 && g >= pagas / 200 ? `, ${num(g / pagas * 100, 0, 0)}% de lo que pagaste.` : g <= -pagas * .999 ? ", todo lo que pagaste." : "."); r.setAttribute("aria-valuetext", res.textContent); lz.marcar?.(); };
  r.oninput = () => { final = izq + r.value / 200 * (fin - izq); mostrar(); };
  lz.dibujar = () => { dibujarPago(lz, d, o, call, izq, fin); mostrar(); };
  sim_.append(et, r, res);
  der.replaceChildren(h, ul, conTermino("h4", "", "Cuánto ganás o perdés el día que vence", "grafico-opcion"), lz, sim_, p("Sin comisiones. Se puede vender antes de que venza, a lo que valga ese día. La cuenta por día y por cada 1% es aproximada: supone que lo demás no cambia.", "aviso"));
}
function dibujarPago(lz, d, o, call, izq, fin) {
  const W = Math.max(300, lz.clientWidth), H = 210, der = 74, w = W - der, L = d.lote, m = d.moneda, f = x => gana(o, call, x) * L, max = Math.max(f(izq), f(fin), o.p * L * .4), a = -o.p * L * 1.25, b = max * 1.08, x = v => (v - izq) / (fin - izq) * w, y = v => H - (v - a) / (b - a) * H;
  const g = lienzoVacio(H + 24, `Resultado al vencer: se pierden ${plata(o.p * L, m)} como máximo y se empieza a ganar en ${precio(o.equilibrio, m)}`, W), globo = crear("div", "globo");
  for (const v of pasos(a, b, 4)) g.append(svg("line", {x1: 0, x2: w, y1: y(v), y2: y(v), class: v ? "guia" : "cero"}), svg("text", {x: w + 8, y: y(v) + 4}, (v < 0 ? "−" : "") + num(Math.abs(v), 0, 0)));
  const eq = Math.max(izq, Math.min(fin, o.equilibrio)), area = (desde, hasta, c) => { const ps = [desde, ...(o.k > desde && o.k < hasta ? [o.k] : []), hasta]; g.append(svg("path", {d: `M${x(desde)},${y(0)}L` + ps.map(v => `${x(v)},${y(f(v))}`).join("L") + `L${x(hasta)},${y(0)}Z`, fill: c, opacity: .16}), svg("path", {d: "M" + ps.map(v => `${x(v)},${y(f(v))}`).join("L"), fill: "none", stroke: c, "stroke-width": 2.5, "stroke-linejoin": "round"})); };
  area(izq, eq, call ? "var(--baja)" : "var(--sube)"); area(eq, fin, call ? "var(--sube)" : "var(--baja)");
  g.append(svg("line", {x1: x(d.p), x2: x(d.p), y1: 0, y2: H, class: "hoy-op"}), svg("text", {x: x(d.p) + (x(d.p) > w / 2 ? -6 : 6), y: 12, "text-anchor": x(d.p) > w / 2 ? "end" : "start"}, "Hoy"));
  let ult = -99; for (const v of pasos(izq, fin, Math.max(3, Math.floor(w / 95)))) if (x(v) - ult > 60 && x(v) > 16 && x(v) < w - 16) { ult = x(v); g.append(svg("text", {x: x(v), y: H + 20, "text-anchor": "middle"}, num(v, 0, v < 100 ? 1 : 0))); }
  const punto = svg("circle", {r: 6, stroke: "var(--fondo)", "stroke-width": 2}); g.append(punto);
  lz.marcar = () => { const v = f(final); punto.setAttribute("cx", x(final)); punto.setAttribute("cy", y(v)); punto.setAttribute("fill", v >= 0 ? "var(--sube)" : "var(--baja)"); };
  const mostrar = e => { const r = g.getBoundingClientRect(), v = Math.max(izq, Math.min(fin, izq + (e.clientX - r.left) / r.width * W / w * (fin - izq))), q = f(v); globoEn(g, globo, W, x(v), crear("strong", "", (q >= 0 ? "Ganás " : "Perdés ") + plata(Math.abs(q), m)), "si termina en " + precio(v, m)); };
  g.addEventListener("pointermove", mostrar); g.addEventListener("pointerdown", mostrar); g.addEventListener("pointerleave", () => { globo.style.visibility = "hidden"; }); globo.style.visibility = "hidden"; lz.replaceChildren(g, globo); lz.marcar();
}
async function traerCadena() {
  const s = accion[0], v = vence; let cambio = true;
  try { const d = await pedir(`/api/opciones?s=${encodeURIComponent(s)}&v=${v}`); if (s !== accion[0] || v !== vence) return; cambio = JSON.stringify(d) !== JSON.stringify(cadena); cadena = d; errorO = ""; }
  catch (e) { if (s !== accion[0] || v !== vence) return; if (cadena && cadena.vence === (v || cadena.vence)) return; cadena = null; errorO = e.message + "."; }
  // si está probando un precio o por tocar una palabra, no se redibuja debajo de la mano
  if (abierta && parte === "opciones" && cambio && !explica.apretado() && document.activeElement?.type !== "range") { const f = nodosO?.cont.contains(document.activeElement) ? document.activeElement.dataset.k : null; pintarOpciones(); if (f) nodosO.cont.querySelector(`[data-k="${f}"]`)?.focus({preventScroll: true}); }
}

// ---------- datos ----------
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno, cual = parte;
  if (cual === "futuros") {
    try { const d = await pedir("/api/derivados"); if (mio !== turno) return; lista = d; errorF = ""; } catch (e) { if (mio !== turno) return; errorF = e.message + "."; }
    if (!abierta) return; pintarFuturos(); if (lista && (!curva || curva.s !== elegido || !curva.t || Date.now() - (curva.leida || 0) > 3e5)) { await traerCurva(); if (curva) curva.leida = Date.now(); }
  } else await traerCadena();
  if (abierta && mio === turno) reloj = setTimeout(vuelta, cual === "futuros" ? 15000 : 60000);
}
let ancho = innerWidth; addEventListener("resize", () => { if (!abierta || ancho === innerWidth) return; ancho = innerWidth; if (parte === "futuros" && nodosF) { nodosF.der.firma = ""; if (lista) pintarCurva(); } else if (parte === "opciones" && nodosO?.der?.isConnected) nodosO.der.querySelector(".lienzo")?.dibujar?.(); });
return ver => { if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; if (ver) { pintar(); vuelta(); } };
})();
