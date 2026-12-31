// Quién gana y quién pierde fuerza: cada círculo es un sector o una empresa. De izquierda a derecha, cómo le fue antes contra el S&P 500; de abajo hacia arriba, cómo le va ahora.
// Los datos los arma fuerza.py. Va dentro del clima del mercado (clima.js), que lo vuelve a colocar cada vez que se redibuja.
const graficoFuerza = (() => {
const SVG = "http://www.w3.org/2000/svg", GRUPOS = [["Ganan fuerza", "Antes quedaban atrás y ahora le ganan", -1, 1], ["Siguen ganando", "Le ganaban y le siguen ganando", 1, 1], ["Siguen atrás", "Quedaban atrás y siguen así", -1, -1], ["Pierden fuerza", "Le ganaban y ahora quedan atrás", 1, -1]];
const svg = (tag, attrs, texto) => { const e = document.createElementNS(SVG, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (texto != null) e.textContent = texto; return e; };
const metro = document.createElement("canvas").getContext("2d"), mide = t => { metro.font = '600 13px "Segoe UI Variable Text","Segoe UI",sans-serif'; return metro.measureText(t).width; };
const mayus = t => t[0].toUpperCase() + t.slice(1), aDia = d => new Date(d + "T12:00:00Z"), dia = d => aDia(d).toLocaleDateString("es-AR", {day: "numeric", month: "long"});
const puntos = v => Math.abs(v) < .05 ? "igual que el S&P 500" : `${num(Math.abs(v), 1, 1)} puntos ${v > 0 ? "más" : "menos"} que el S&P 500`;
const nombre = x => info.de === "sectores" ? mayus(x.n) : x.n;
let info = null, de = leer("fuerza-de", "sectores"), t = 0, corre = 0, sobre = null, error = "", turno = 0, pedido = 0, nodos = null, plano = null, abiertos = new Set(), reloj = null;

// ---------- armado ----------
function armar() {
  const s = crear("section", "comparacion fuerza"), op = crear("div", "titulo-mapa"), c = crear("span", "con-flecha"), sel = crear("select", "pais"), frase = crear("p"), cuerpo = crear("div", "cuerpo-fuerza"), izq = crear("div"), lienzo = crear("div", "lienzo"), listas = crear("div", "listas-fuerza");
  sel.setAttribute("aria-label", "Qué mostrar en el gráfico"); sel.onchange = () => elegir(sel.value); c.append(sel); op.append(conTermino("h3", "", "Quién gana y quién pierde fuerza", "fuerza"), c);
  const barra = crear("div", "tiempo-fuerza"), boton = crear("button", "enlace", ""), rango = crear("input"), cuando = crear("span"); boton.type = "button"; boton.onclick = () => corre ? parar() : andar();
  rango.type = "range"; rango.min = 0; rango.step = 1; rango.setAttribute("aria-label", "Semana"); rango.oninput = () => { parar(); t = +rango.value; mostrar(); };
  barra.append(boton, rango, cuando); izq.append(lienzo, barra); cuerpo.append(izq, listas);
  const nota = crear("p", "aviso"); s.append(op, frase, cuerpo, nota);
  lienzo.addEventListener("pointermove", e => { if (e.pointerType !== "touch") marcar(cerca(e)); }); lienzo.addEventListener("pointerleave", e => { if (e.pointerType !== "touch") marcar(null); });
  let dedo = null; lienzo.addEventListener("pointerdown", e => { dedo = e.pointerType === "touch" ? cerca(e) !== sobre || !sobre : false; if (dedo) marcar(cerca(e)); });
  lienzo.addEventListener("click", e => { const x = cerca(e); if (x && !dedo) abrir(x); }); // con el dedo, el primer toque muestra los datos y el segundo entra
  nodos = {s, sel, frase, cuerpo, lienzo, listas, nota, boton, rango, cuando, barra};
}
const abrir = x => { if (info.de === "sectores") elegir(x.sector); else location.hash = "#" + encodeURIComponent(x.s); };
function elegir(k) { parar(); de = k; guardar("fuerza-de", k); sobre = null; abiertos = new Set(); pedido = 0; nodos.sel.value = k; pedir(); }

// ---------- el gráfico ----------
const redondo = v => { const m = 10 ** Math.floor(Math.log10(v)); return [1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10].find(k => k * m >= v * .999) * m; };
function tope(eje) { // la escala no cambia de una semana a otra; en las listas largas, las pocas que se van muy lejos quedan en el borde
  const vs = info.filas.flatMap(x => x.puntos.filter(Boolean).map(p => Math.abs(p[eje]))).sort((a, b) => a - b), n = info.filas.length;
  return redondo(Math.max(2, n > 20 ? vs[Math.floor(vs.length * .97)] : vs.at(-1) * 1.08));
}
function dibujar() {
  if (!info || !nodos.lienzo.clientWidth) return;
  const W = Math.max(280, nodos.lienzo.clientWidth), H = W < 560 ? 400 : 480, m = {i: 40, d: 8, s: 8, a: 44}, X = tope(0), Y = tope(1), w = W - m.i - m.d, h = H - m.s - m.a, mayor = Math.max(...info.filas.map(x => x.vale));
  const chico = W < 560, sectores = info.de === "sectores", rad = x => { const [a, b] = sectores ? [7, 14] : [4.5, 20]; return (a + (b - a) * Math.sqrt(x.vale / mayor)) * (chico ? .8 : 1); };
  const x = v => m.i + (Math.max(-X, Math.min(X, v)) + X) / (2 * X) * w, y = v => m.s + (Y - Math.max(-Y, Math.min(Y, v))) / (2 * Y) * h;
  const g = svg("svg", {viewBox: `0 0 ${W} ${H}`, height: H, "aria-hidden": "true"}), rot = v => v ? `${v > 0 ? "+" : "−"}${num(Math.abs(v), 0, 1)}` : "0";
  for (const k of [-1, -.5, 0, .5, 1]) {
    g.append(svg("line", {x1: x(k * X), x2: x(k * X), y1: m.s, y2: m.s + h, class: k ? "guia" : "guia marcada"}), svg("line", {x1: m.i, x2: m.i + w, y1: y(k * Y), y2: y(k * Y), class: k ? "guia" : "guia marcada"}));
    g.append(svg("text", {x: x(k * X), y: m.s + h + 17, "text-anchor": k === 1 ? "end" : k === -1 ? "start" : "middle"}, rot(k * X)), svg("text", {x: m.i - 7, y: y(k * Y) + (k === 1 ? 10 : k === -1 ? 0 : 4), "text-anchor": "end"}, rot(k * Y)));
  }
  g.append(svg("text", {x: m.i + w / 2, y: H - 6, "text-anchor": "middle", class: "eje-fuerza"}, chico ? "Tres meses anteriores (puntos)" : "Contra el S&P 500 en los tres meses anteriores, en puntos"), svg("text", {x: -(m.s + h / 2), y: 10, transform: "rotate(-90)", "text-anchor": "middle", class: "eje-fuerza"}, chico ? "Último mes (puntos)" : "Contra el S&P 500 en el último mes, en puntos"));
  for (const [n, , a, b] of GRUPOS) g.append(svg("text", {x: a < 0 ? m.i + 8 : m.i + w - 8, y: b > 0 ? m.s + 18 : m.s + h - 9, "text-anchor": a < 0 ? "start" : "end", class: "cuadrante"}, n));
  const colas = svg("g"), bolas = svg("g"), rotulos = svg("g"), globo = crear("div", "globo"), piezas = info.filas.map(f => {
    const r = rad(f), c = svg("circle", {r, class: "bola"}), n = svg("text", {class: "nombre-bola"}, sectores || nombre(f).length < 19 ? nombre(f) : f.s), cola = svg("path", {class: "cola"});
    return {f, r, c, n, cola, ancho: mide(n.textContent)};
  });
  for (const p of piezas) { colas.append(p.cola); bolas.append(p.c); rotulos.append(p.n); }
  g.append(colas, bolas, rotulos); plano = {x, y, X, Y, W, H, m, w, h, piezas, globo, sectores, g}; nodos.lienzo.replaceChildren(g, globo); ubicar(); rotular();
}
function donde(f, k) { // entre una semana y la otra, el punto intermedio
  const a = f.puntos[Math.floor(k)], b = f.puntos[Math.ceil(k)], q = k % 1; return a && b ? [a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q] : null;
}
const camino = (f, desde, hasta) => { const l = []; for (let k = Math.max(0, desde); k < hasta; k = Math.floor(k) + 1) l.push(donde(f, k)); l.push(donde(f, hasta)); const v = l.filter(Boolean); return v.length > 1 ? "M" + v.map(p => plano.x(p[0]).toFixed(1) + "," + plano.y(p[1]).toFixed(1)).join("L") : ""; };
function ubicar() {
  for (const p of plano.piezas) {
    const q = donde(p.f, t), es = p.f === sobre; p.q = q; for (const e of [p.c, p.n, p.cola]) e.style.display = q ? "" : "none"; if (!q) continue;
    p.cx = plano.x(q[0]); p.cy = plano.y(q[1]); p.c.setAttribute("cx", p.cx); p.c.setAttribute("cy", p.cy); p.c.setAttribute("class", `bola ${q[1] >= 0 ? "mas" : "menos"}${es ? " elegida" : ""}${sobre && !es ? " apagada" : ""}`);
    p.n.classList.toggle("apagada", !!sobre && !es); p.cola.setAttribute("class", `cola ${q[1] >= 0 ? "mas" : "menos"}${es ? " elegida" : ""}`); p.cola.setAttribute("d", es ? camino(p.f, 0, t) : plano.sectores && !sobre ? camino(p.f, t - 3, t) : "");
    if (p.lado) escribir(p);
  }
}
const LADOS = [["start", 1, .35], ["end", -1, .35], ["middle", 0, -1], ["middle", 0, 1]];
const caja = (p, [a, dx, dy]) => { const x = p.cx + dx * (p.r + 5), y = p.cy + (dx ? 0 : dy * (p.r + 10)); return {a, x, y: y + 4.5, i: a === "start" ? x : a === "end" ? x - p.ancho : x - p.ancho / 2, s: y - 8, w: p.ancho, h: 16}; };
const escribir = p => { const c = caja(p, p.lado); p.n.setAttribute("x", c.x); p.n.setAttribute("y", c.y); p.n.setAttribute("text-anchor", c.a); };
function rotular() { // primero los más grandes; el nombre que no entra sin pisar a otro no se escribe: está en las listas y al pasar el mouse
  const {m, w, h, piezas, W} = plano, ocupa = [], pisa = (a, b) => a.i < b.i + b.w && b.i < a.i + a.w && a.s < b.s + b.h && b.s < a.s + a.h, bolas = piezas.filter(p => p.q).map(p => ({p, i: p.cx - p.r, s: p.cy - p.r, w: 2 * p.r, h: 2 * p.r}));
  const esquinas = GRUPOS.map(([n, , a, b]) => { const an = mide(n); return {i: a < 0 ? m.i + 8 : m.i + w - 8 - an, s: b > 0 ? m.s + 4 : m.s + h - 24, w: an, h: 18}; });
  for (const p of piezas) {
    const entra = tapa => LADOS.find(l => { const c = caja(p, l); return c.i >= m.i + 2 && c.i + c.w <= W - 2 && c.s >= m.s && c.s + c.h <= m.s + h && ![...ocupa, ...esquinas].some(o => pisa(c, o)) && (tapa || !bolas.some(b => b.p !== p && pisa(c, b))); });
    p.lado = p.q && (entra() || plano.sectores && entra(true)) || null; // los sectores son pocos: van todos con nombre, aunque roce otro círculo
    p.n.style.visibility = p.lado ? "" : "hidden"; if (p.lado) { ocupa.push(caja(p, p.lado)); escribir(p); }
  }
}
function cerca(e) {
  if (!plano) return null; const r = plano.g.getBoundingClientRect(), k = plano.W / r.width, x = (e.clientX - r.left) * k, y = (e.clientY - r.top) * k; let mejor = null, menos = Infinity;
  for (const p of plano.piezas) if (p.q) { const d = Math.hypot(p.cx - x, p.cy - y) - p.r; if (d < 10 && d < menos) { menos = d; mejor = p.f; } }
  return mejor;
}
function marcar(f) {
  if (f === sobre) return; sobre = f; if (!plano) return;
  const g = plano.globo; plano.g.style.cursor = f ? "pointer" : ""; ubicar(); if (!f) { g.style.visibility = "hidden"; return; }
  globo();
}
function globo() {
  const g = plano.globo, p = plano.piezas.find(p => p.f === sobre); if (!p?.q) { g.style.visibility = "hidden"; return; }
  g.replaceChildren(crear("strong", "", nombre(p.f)), crear("div", "", "Último mes: " + puntos(p.q[1])), crear("div", "", "Tres meses anteriores: " + puntos(p.q[0])), crear("div", "", info.de === "sectores" ? "Tocalo para ver sus empresas" : "Tocalo para ver su ficha"));
  g.style.left = Math.max(0, Math.min(plano.W - g.offsetWidth, p.cx - g.offsetWidth / 2)) + "px"; const alto = g.offsetHeight; g.style.top = (p.cy - p.r - alto - 10 > 0 ? p.cy - p.r - alto - 10 : p.cy + p.r + 10) + "px"; g.style.visibility = "visible";
}

// ---------- el paso de las semanas ----------
function parar() { cancelAnimationFrame(corre); corre = 0; nodos.boton.textContent = "Ver cómo se movieron"; }
function andar() {
  const fin = info.fechas.length - 1, quieto = mover.menos(); if (t >= fin) t = 0; marcar(null); nodos.boton.textContent = "Pausar"; let antes = performance.now(), desde = t; mostrar();
  const paso = ahora => {
    if (!nodos.s.isConnected || !nodos.lienzo.clientWidth) return parar();
    const k = Math.min(fin, desde + (ahora - antes) / 700), nuevo = quieto ? Math.floor(k) : k; const cambia = Math.round(nuevo) !== Math.round(t); t = nuevo;
    if (cambia || k === fin) mostrar(); else ubicar(); if (k < fin) corre = requestAnimationFrame(paso); else parar();
  };
  corre = requestAnimationFrame(paso);
}
function mostrar() { // todo lo que depende de la semana
  const fin = info.fechas.length - 1, k = Math.round(t); nodos.rango.max = fin; nodos.rango.value = k; const f = `${k === fin ? "Al" : "Como estaba el"} ${dia(info.fechas[k])}`; nodos.cuando.textContent = f; nodos.rango.setAttribute("aria-valuetext", f);
  if (plano) { ubicar(); if (!corre || t % 1 === 0) rotular(); if (sobre) globo(); } listar(k);
}
function listar(k) {
  const con = info.filas.filter(x => x.puntos[k]), ahora = con.filter(x => x.puntos[k][1] > 0).length, antes = con.filter(x => x.puntos[k][0] > 0).length, que = info.de === "sectores" ? "sectores" : "empresas", fin = k === info.fechas.length - 1;
  nodos.frase.textContent = !con.length ? "" : fin ? `En el último mes, ${ahora} de ${con.length} ${que} ${ahora === 1 ? "le ganó" : "le ganaron"} al S&P 500. En los tres meses anteriores habían sido ${antes}.` : `En el mes que terminó el ${dia(info.fechas[k])}, ${ahora} de ${con.length} ${que} ${ahora === 1 ? "le había ganado" : "le habían ganado"} al S&P 500. En los tres meses anteriores, ${antes}.`;
  nodos.listas.replaceChildren(...GRUPOS.map(([n, que, a, b]) => {
    const l = con.filter(x => (x.puntos[k][0] > 0 ? 1 : -1) === a && (x.puntos[k][1] > 0 ? 1 : -1) === b), ver = abiertos.has(n) ? l : l.slice(0, 10), s = crear("div"), h = crear("h4", "", n), p = crear("p"); h.append(crear("span", "", ` ${l.length}`));
    ver.forEach((x, i) => {
      const e = crear(info.de === "sectores" ? "button" : "a", "", nombre(x)); e.dataset.que = x.s; if (info.de === "sectores") { e.type = "button"; e.setAttribute("aria-label", `Ver las empresas de ${x.n}`); e.onclick = () => abrir(x); } else e.href = "#" + encodeURIComponent(x.s);
      e.onpointerenter = v => { if (v.pointerType !== "touch" && !corre) marcar(x); }; e.onpointerleave = () => marcar(null); e.onfocus = () => { if (e.matches(":focus-visible") && !corre) marcar(x); }; e.onblur = () => marcar(null);
      p.append(e, i < ver.length - 1 ? ", " : "");
    });
    if (l.length > ver.length) { const m = crear("button", "enlace", `y ${l.length - ver.length} más`); m.type = "button"; m.onclick = () => { abiertos.add(n); listar(Math.round(t)); }; p.append(" ", m); }
    if (!l.length) p.textContent = info.de === "sectores" ? "Ninguno" : "Ninguna"; s.append(h, crear("small", "", que), p); return s;
  }));
}
function pintar() {
  if (!nodos) armar(); const n = nodos, listo = info && info.de === de;
  if (info && document.activeElement !== n.sel) { // las opciones llegan con los datos
    const op = (v, x) => { const o = crear("option", "", x); o.value = v; return o; };
    if (!n.sel.options.length) n.sel.append(op("sectores", "Los once sectores"), op("mias", "Mi watch list"), ...Object.entries(info.sectores).sort((a, b) => a[1].localeCompare(b[1], "es")).map(([k, x]) => op(k, "Empresas de " + x)));
    n.sel.value = de;
  }
  n.sel.parentNode.hidden = !info; n.cuerpo.hidden = n.nota.hidden = !listo || !info.filas.length;
  if (!listo) { n.frase.textContent = error || "Comparando con el S&P 500…"; return; }
  if (!info.filas.length) { n.frase.textContent = info.afuera.length ? "Nada de tu watch list se puede comparar acá: tiene que ser una empresa que cotice en Nueva York, o su CEDEAR, con más de cuatro meses en la bolsa." : "Tu watch list está vacía. Agregá empresas en la sección Watch list y las vas a ver acá."; return; }
  const l = info.afuera, faltan = l.length ? ` No ${l.length === 1 ? "está" : "están"} ${l.slice(0, 5).join(", ")}${l.length > 5 ? ` y ${l.length - 5} más` : ""}: ${info.de === "mias" ? `solo entran empresas que cotizan en Nueva York, o su CEDEAR, con más de cuatro meses en la bolsa` : `${l.length === 1 ? "cotiza" : "cotizan"} hace muy poco`}.` : "";
  n.nota.textContent = `El tamaño del círculo es lo que vale ${info.de === "sectores" ? "el sector" : "la empresa"} y la línea, por dónde pasó en las últimas semanas.${info.filas.length > 20 ? " Las que quedan en el borde se movieron más de lo que entra." : ""} Los plazos no se pisan: el último mes no está contado en los tres anteriores. Que algo gane fuerza no quiere decir que vaya a seguir.` + faltan;
  dibujar(); mostrar();
}
async function pedir() {
  clearTimeout(reloj); const mio = ++turno, cual = de; if (!info || info.de !== de) pintar();
  try {
    const r = await fetch("/api/fuerza?de=" + encodeURIComponent(cual)), d = await r.json(); if (mio !== turno) return; if (!r.ok) throw 0; const era = info; info = d; error = ""; pedido = Date.now();
    if (!era || era.de !== d.de || t >= era.fechas.length - 1) t = d.fechas.length - 1; sobre = null;
  } catch (e) { if (mio !== turno) return; error = e instanceof TypeError ? SIN_HUD + "." : "Yahoo no respondió. Se vuelve a intentar solo."; reloj = setTimeout(() => { if (nodos.s.offsetParent) pedir(); }, 10000); if (info?.de === cual) return; }
  pintar();
}
return {
  nodo: () => { if (!nodos) { armar(); parar(); } return nodos.s; },
  // al entrar a la pantalla y en cada vuelta: los cierres se renuevan cada hora, y la watch list puede haber cambiado
  mirar: entra => { if (!corre && (!info || Date.now() - pedido > 1800000 || entra && de === "mias")) pedir(); else if (entra) dibujar(), mostrar(); },
  ajustar: () => { if (info && info.de === de && info.filas.length) { parar(); dibujar(); mostrar(); } }
};
})();
