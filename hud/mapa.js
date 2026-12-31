// El mapa de calor: un rectángulo por empresa, agrupadas por sector. El tamaño es lo que vale y el color, cuánto se movió. Los datos los arma mapa.py.
// partesMovidas arma las solapas que comparten Qué se mueve, el mapa, el volumen inusual, el clima (clima.js) los directivos y fondos (grandes.js) y las apuestas a la baja (cortos.js).
const partesMovidas = cual => {
  const n = crear("nav", "partes"); n.setAttribute("aria-label", "Partes de Qué se mueve");
  for (const [h, t] of [["#movidas", "Movimientos"], ["#mapa", "Mapa de calor"], ["#volumen", "Volumen inusual"], ["#clima", "Clima del mercado"], ["#grandes", "Directivos y fondos"], ["#cortos", "Apuestas a la baja"]]) { const a = crear("a", "", t); a.href = h; if (h === cual) a.setAttribute("aria-current", "page"); n.append(a); }
  return n;
};

const verMapa = (() => {
// cada medida: [clave, botón, valores de la escala]
const MEDIDAS = [["dia", "El día", [1, 2, 3]], ["1s", "1 semana", [2, 4, 6]], ["1m", "1 mes", [4, 8, 12]], ["1a", "1 año", [15, 30, 45]], ["200", "Su promedio", [10, 20, 30]]], EN = {"1s": "en una semana", "1m": "en un mes", "1a": "en un año"}, HACE = {"1s": "una semana", "1m": "un mes", "1a": "un año"};
const caja = $("#mapa"), ENCABEZADO = 26, metro = document.createElement("canvas").getContext("2d");
let info = null, forma = null, abierta = false, reloj = null, error = "", nodos = null, pais = leer("mapa-pais", "us"), solo = "", turno = 0, cajas = new Map(), sobre = null, pide = leer("mapa-mide", "dia"), mide_ = "dia";
if (!MEDIDAS.some(x => x[0] === pide)) pide = "dia";

const mayus = t => t[0].toUpperCase() + t.slice(1);
const clase = p => p > 0 ? "sube" : p < 0 ? "baja" : "";
const escala = () => MEDIDAS.find(x => x[0] === mide_)[2], fuerza = p => Math.min(Math.abs(p || 0), escala()[2]) / escala()[2];
const val = x => mide_ === "dia" ? x.pct : x.cambia?.[mide_] ?? null, falta = () => mide_ === "dia" ? "sin operar" : "sin dato";
const plata = n => "US$ " + (n >= 1e12 ? num(n / 1e12) + " billones" : num(n / 1e6, 0, 0) + " millones");
const cuenta = (n, uno, varios) => n ? `${n === 1 ? uno : varios} ${n}` : `no ${uno} ninguna`;
const todas = () => info.sectores.flatMap(s => s.filas);

// reparte un rectángulo en partes proporcionales, lo más cuadradas que se pueda. Recibe los valores de mayor a menor
function repartir(vals, x, y, w, h) {
  const total = vals.reduce((a, b) => a + b, 0), escala = w * h / total, salida = []; let i = 0;
  while (i < vals.length) {
    const lado = Math.min(w, h); let n = 0, suma = 0, peor = Infinity;
    while (i + n < vals.length) {
      const s = suma + vals[i + n] * escala, p = Math.max(lado * lado * vals[i] * escala / (s * s), s * s / (lado * lado * vals[i + n] * escala));
      if (n && p > peor) break;
      suma = s; peor = p; n++;
    }
    const ancho = suma / lado; let corre = 0;
    for (let k = i; k < i + n; k++) { const l = vals[k] * escala / ancho; salida.push(w >= h ? [x, y + corre, ancho, l] : [x + corre, y, l, ancho]); corre += l; }
    if (w >= h) { x += ancho; w -= ancho; } else { y += ancho; h -= ancho; }
    i += n;
  }
  return salida;
}

// ---------- dibujo ----------
const mide = (t, px) => { metro.font = `600 ${px}px "Segoe UI Variable Text","Segoe UI",sans-serif`; return metro.measureText(t).width; };
function escribir(a, f, w, h) { // el nombre con la variación; si no entra, el símbolo; si tampoco, nada: está al pasar el mouse y al agrandar el sector
  const simbolo = f.s.replace(/\.[A-Z]+$/, "");
  for (const [t, con, tope] of [[f.nombre, true, 24], [simbolo, true, 18], [f.nombre, false, 15], [simbolo, false, 15]]) for (const px of [24, 20, 18, 15, 13]) {
    const chica = Math.max(13, Math.round(px * .72));
    if (px > tope || px * 1.25 + (con ? chica * 1.25 : 0) > h - 6 || Math.max(mide(t, px), con ? mide("−0,00%", chica) : 0) > w - 8) continue;
    const n = crear("span", "nombre-caja", t); n.style.fontSize = px + "px"; a.append(n); a.classList.add("con-nombre");
    if (con) { const p = crear("span", "pct-caja"); p.style.fontSize = chica + "px"; a.append(p); }
    return;
  }
}
const cifra = v => { if (mide_ === "dia") return signo(v); const d = Math.abs(v) < 9.95 ? 1 : 0; return `${v > 0 ? "+" : v < 0 ? "−" : ""}${num(Math.abs(v), d, d)}%`; }; // en plazos largos, menos decimales
function colorear(a, f) {
  const v = val(f); a.classList.toggle("sube", v > 0); a.classList.toggle("baja", v < 0); a.classList.toggle("sin-operar", v == null);
  a.style.setProperty("--fuerza", fuerza(v).toFixed(2));
  const p = a.querySelector(".pct-caja"); if (p) p.textContent = v == null ? falta() : cifra(v);
  a.setAttribute("aria-label", `${f.nombre}, ${v == null ? (mide_ === "dia" ? "todavía sin operar" : "sin dato") : cifra(v)}, vale ${plata(f.vale)}`);
}
const ubicar = (e, [x, y, w, h]) => { e.style.left = x + "px"; e.style.top = y + "px"; e.style.width = Math.max(0, w) + "px"; e.style.height = Math.max(0, h) + "px"; };
function dibujar() {
  const l = nodos.lienzo; let W = l.clientWidth; if (!W) return;
  const foco = l.contains(document.activeElement) ? document.activeElement.dataset.que : null;
  const grupos = info.sectores.filter(s => !solo || s.n === solo), cuantas = grupos.reduce((a, s) => a + s.filas.length, 0), angosta = W < 700;
  const H = Math.round(angosta ? Math.min(1100, 420 + cuantas * 3) : Math.max(cuantas > 60 ? 620 : 460, Math.min(innerHeight - 300, cuantas > 60 ? 900 : 620)));
  l.style.height = H + "px"; W = l.clientWidth; cajas = new Map(); sobre = null; nodos.globo.style.visibility = "hidden";
  const piezas = [];
  repartir(grupos.map(s => s.vale), 0, 0, W + 4, H + 4).forEach(([x, y, w, h], i) => {
    const s = grupos[i], g = crear("div", "sector-mapa"); w -= 4; h -= 4; ubicar(g, [x, y, w, h]); g.setAttribute("role", "group"); g.setAttribute("aria-label", mayus(s.n));
    let arriba = 0;
    if (h > 60) {
      const b = crear(solo ? "div" : "button", "cab-sector"); arriba = ENCABEZADO; b.append(crear("span", "", mayus(s.n)), crear("b", "", ""));
      if (!solo) { b.type = "button"; b.dataset.que = "sector:" + s.n; b.setAttribute("aria-label", `Agrandar ${s.n}`); b.onclick = () => agrandar(s.n); }
      g.append(b); cajas.set("sector:" + s.n, b);
    }
    repartir(s.filas.map(f => f.vale), 0, arriba, w + 1, h - arriba + 1).forEach((r, k) => {
      const f = s.filas[k], a = crear("a", "caja-mapa"); r[2] -= 1; r[3] -= 1; ubicar(a, r); a.href = "#" + encodeURIComponent(f.s); a.dataset.que = f.s; a.tabIndex = -1;
      escribir(a, f, r[2], r[3]); g.append(a); cajas.set(f.s, a);
    });
    piezas.push(g);
  });
  pintarColores(); l.replaceChildren(...piezas, nodos.globo); l.querySelector(".caja-mapa").tabIndex = 0;
  forma = {W, alto: innerHeight, pais: info.pais, dia: info.dia, solo, lista: todas().map(f => f.s).join()};
  if (foco) cajas.get(foco)?.focus({preventScroll: true});
}
function pintarColores() {
  for (const s of info.sectores) {
    const c = cajas.get("sector:" + s.n); if (c) { const b = c.lastChild; const v = val(s); b.textContent = v == null ? "" : cifra(v); b.className = clase(v); }
    for (const f of s.filas) { const a = cajas.get(f.s); if (a) colorear(a, f); }
  }
  if (sobre) contar(sobre);
}
function agrandar(n) { solo = n; pintar(); (n ? nodos.volver : cajas.get("sector:" + antes))?.focus({preventScroll: true}); antes = n; }
let antes = "";

// ---------- el globo con los datos de cada caja ----------
function contar(a) {
  const f = todas().find(x => x.s === a.dataset.que), g = nodos.globo; if (!f) return; sobre = a;
  const s = info.sectores.find(x => x.filas.includes(f)), v = val(f), p = crear("div", clase(v));
  const dice = mide_ === "dia" ? "" : mide_ === "200" ? ` ${v > 0 ? "por encima" : "por debajo"} de su promedio` : " " + EN[mide_];
  p.append(crear("b", "", v == null ? (mide_ === "dia" ? "Todavía no operó hoy" : mide_ === "200" ? "Cotiza hace menos de 200 ruedas" : `No cotizaba hace ${HACE[mide_]}`) : (v > 0 ? "▲ " : v < 0 ? "▼ " : "") + (mide_ === "200" ? num(Math.abs(v), 1, 1) + "%" + dice : cifra(v) + dice)), mide_ === "dia" ? `  ${MONEDA[f.moneda] || f.moneda} ${num(f.p)}` : "");
  g.replaceChildren(crear("strong", "", f.nombre), p, ...mide_ === "dia" ? [] : [crear("div", "", `${MONEDA[f.moneda] || f.moneda} ${num(f.p)}${f.pct == null ? "" : `, ${signo(f.pct)} en el día`}`)], crear("div", "", "Vale " + plata(f.vale)), crear("div", "", `${f.s.replace(/\.BA$/, "")}, ${s.n}`));
  const l = nodos.lienzo.getBoundingClientRect(), r = a.getBoundingClientRect(), w = g.offsetWidth, h = g.offsetHeight, x = r.left - l.left + r.width / 2;
  const abajo = r.bottom - l.top + 6, encima = r.top - l.top - h - 6;
  g.style.left = Math.max(0, Math.min(l.width - w, x - w / 2)) + "px";
  g.style.top = (r.bottom + h + 10 < innerHeight ? abajo : r.top - h - 10 > 0 ? encima : r.top - l.top + 6) + "px"; g.style.visibility = "visible";
}
const callar = () => { sobre = null; nodos.globo.style.visibility = "hidden"; };
function flechas(e) { // con el teclado se entra una vez y se recorre con las flechas
  const d = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key], a = e.target.closest?.(".caja-mapa"); if (!d || !a) return;
  e.preventDefault(); const centro = x => { const r = x.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }, [x, y] = centro(a); let mejor, menos = Infinity;
  for (const b of nodos.lienzo.querySelectorAll(".caja-mapa")) {
    const [u, v] = centro(b), va = (u - x) * d[0] + (v - y) * d[1], desvio = Math.abs((u - x) * d[1]) + Math.abs((v - y) * d[0]); if (b === a || va <= 1) continue;
    const n = va + 2 * desvio; if (n < menos) { menos = n; mejor = b; }
  }
  if (mejor) { a.tabIndex = -1; mejor.tabIndex = 0; mejor.focus(); }
}

// ---------- armado ----------
const listo = d => pide === "dia" || !!d.cambia;
function leyenda() {
  const [a, b, c] = escala(); nodos.op.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x.dataset.k === pide));
  if (nodos.escala.dataset.k === mide_) return; nodos.escala.dataset.k = mide_;
  nodos.que2.replaceChildren(...mide_ === "200" ? ["lejos está de su ", termino("promedio de 200 ruedas", "media-200")] : ["se movió ", mide_ === "dia" ? termino("en el día", "variacion") : termino(EN[mide_], "variacion-plazo")]);
  nodos.escala.replaceChildren(...[-c, -b, -a, 0, a, b, c].map(p => { const i = crear("span", clase(p), Math.abs(p) === c ? `${p > 0 ? "+" : "−"}${c}% o más` : p ? (p > 0 ? "+" : "−") + Math.abs(p) + "%" : "0"); i.style.setProperty("--fuerza", fuerza(p)); return i; }));
}
function resumen() {
  const vs = todas().map(val).filter(v => v != null), suben = vs.filter(v => v > 0).length, bajan = vs.filter(v => v < 0).length, v = val(info), [, m, d] = info.dia.split("-").map(Number);
  if (mide_ === "200") return `${suben} de ${vs.length} valen más que su promedio de las últimas 200 ruedas. Todas juntas están ${num(Math.abs(v), 1, 1)}% ${v < 0 ? "por debajo" : "por encima"}.`;
  const cambio = v > 0 ? `valen ${cifra(v).slice(1)} más` : v < 0 ? `valen ${cifra(v).slice(1)} menos` : "valen lo mismo";
  return mide_ === "dia" ? `${info.abierta ? "Hoy, hasta ahora" : `En la rueda del ${d}/${m}`}: ${cuenta(suben, "sube", "suben")} y ${cuenta(bajan, "baja", "bajan")}. Todas juntas ${cambio} que en el cierre anterior.`
    : `${mayus(EN[mide_])}: ${cuenta(suben, "subió", "subieron")} y ${cuenta(bajan, "bajó", "bajaron")}. Todas juntas ${cambio} que hace ${HACE[mide_]}.`;
}
function armar() {
  const cab = crear("div", "cab-movidas"), t = crear("div", "titulo-mapa"), c = crear("span", "con-flecha"), sel = crear("select", "pais"), estado = crear("p", "estado-noticias");
  sel.setAttribute("aria-label", "País del mapa"); sel.onchange = () => { pais = sel.value; guardar("mapa-pais", pais); solo = antes = ""; info = null; pintar(); vuelta(); };
  c.append(sel); t.append(conTermino("h2", "", "Mapa de calor", "mapa-calor"), c); cab.append(partesMovidas("#mapa"), t, estado);
  const guia = crear("div", "guia-mapa"), que = crear("p"), escala = crear("div", "escala-mapa"), que2 = crear("span"), op = crear("div", "grupo"), volver = crear("button", "enlace", "Ver todos los sectores"); volver.type = "button"; volver.onclick = () => agrandar("");
  que.append("Cada rectángulo es una empresa: más grande cuanto más ", termino("vale", "valor-mercado"), ", y de color más fuerte cuanto más ", que2, ". Tocá una empresa para ver su ficha, o el nombre de un sector para agrandarlo.");
  op.setAttribute("role", "group"); op.setAttribute("aria-label", "Qué muestra el color");
  for (const [k, x] of MEDIDAS) { const b = crear("button", "", x); b.type = "button"; b.dataset.k = k; b.onclick = () => { if (pide === k) return; pide = k; guardar("mapa-mide", k); error = ""; if (info && listo(info)) { mide_ = k; pintar(); } else { pintar(); vuelta(); } }; op.append(b); }
  const der = crear("div", "medidas-mapa"); der.append(op, escala); guia.append(que, der);
  const lienzo = crear("div", "lienzo-mapa"), globo = crear("div", "globo"), nota = crear("p", "nota-noticias");
  lienzo.onpointerover = e => { const a = e.target.closest(".caja-mapa"); if (e.pointerType !== "touch") a ? contar(a) : callar(); }; lienzo.onpointerleave = callar;
  lienzo.addEventListener("focusin", e => { if (e.target.matches(".caja-mapa:focus-visible")) contar(e.target); }); lienzo.addEventListener("focusout", callar); lienzo.onkeydown = flechas;
  let toque = ""; lienzo.addEventListener("pointerdown", e => { toque = e.pointerType; });
  lienzo.addEventListener("click", e => { // con el dedo, en una caja sin nombre no se sabe qué se toca: primero se agranda su sector
    const a = e.target.closest(".caja-mapa"); if (!a || toque !== "touch" || solo || a.classList.contains("con-nombre")) return;
    e.preventDefault(); agrandar(info.sectores.find(s => s.filas.some(f => f.s === a.dataset.que)).n);
  });
  caja.replaceChildren(cab, guia, volver, lienzo, nota); nodos = {estado, sel, volver, lienzo, globo, nota, guia, que2, op, escala};
}
function pintar() {
  if (!nodos) armar();
  const n = nodos; n.estado.classList.toggle("mal", !!error); n.volver.hidden = !solo; n.lienzo.hidden = n.nota.hidden = n.guia.hidden = !info;
  if (!info) { n.estado.textContent = error || "Buscando los precios de las empresas…"; n.sel.parentNode.hidden = !n.sel.options.length; return; }
  n.sel.parentNode.hidden = false;
  if (document.activeElement !== n.sel || !n.sel.options.length)
    n.sel.replaceChildren(...Object.entries(info.paises).sort((a, b) => a[1].localeCompare(b[1], "es")).map(([k, t]) => { const o = crear("option", "", t); o.value = k; o.selected = k === info.pais; return o; }));
  leyenda();
  n.estado.textContent = error || (pide !== mide_ ? "Buscando los precios anteriores… Por ahora el mapa sigue como estaba." : resumen());
  n.nota.textContent = (info.pais === "us" ? "Son las empresas del S&P 500. " : info.pais === "eu" ? "Son las más grandes de las listas de Mercados de los países de la Unión Europea, no todas las que cotizan. " : "Son las más grandes de ese país, de las listas de Mercados, no todas las que cotizan. ")
    + (mide_ === "dia" ? "" : `Los cambios no cuentan los dividendos${info.pais === "us" ? "" : " y están en la moneda de cada bolsa"}.${info.pais === "ar" ? " En pesos, una parte de la suba es inflación." : ""} `) + "Precios, valor de mercado y sectores: Yahoo Finance." + (info.sin_dato.length ? ` Sin datos en este momento: ${info.sin_dato.slice(0, 6).join(", ")}${info.sin_dato.length > 6 ? ` y ${info.sin_dato.length - 6} más` : ""}.` : "") + " Es información, no una recomendación.";
  // las cajas no cambian de lugar con cada precio: solo al cambiar de país, de rueda, de sector o de ventana
  const f = forma, igual = f && f.W === n.lienzo.clientWidth && f.alto === innerHeight && f.pais === info.pais && f.dia === info.dia && f.solo === solo && f.lista === todas().map(x => x.s).join();
  igual ? pintarColores() : dibujar();
}

// ---------- datos ----------
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try {
    const r = await fetch("/api/mapa?pais=" + pais + (pide === "dia" ? "" : "&plazos=1")), d = await r.json(); if (mio !== turno) return;
    if (!r.ok) error = (d.error || "No se pudo armar el mapa") + ". Se vuelve a intentar solo.";
    else {
      error = "";
      if (forma && info && info.pais === d.pais && info.dia === d.dia) { // el orden de las cajas queda como estaba, para no saltar mientras se mira
        const van = new Map(d.sectores.map(s => [s.n, s])), eran = info.sectores;
        if (eran.length === van.size && eran.every(s => van.get(s.n)?.filas.length === s.filas.length && s.filas.every(f => van.get(s.n).filas.some(x => x.s === f.s))))
          d.sectores = eran.map(s => { const y = van.get(s.n); return {...y, filas: s.filas.map(f => y.filas.find(x => x.s === f.s))}; });
      }
      info = d; if (listo(d)) mide_ = pide;
    }
  } catch { if (mio !== turno) return; error = SIN_HUD + "."; }
  if (!abierta) return;
  pintar(); reloj = setTimeout(vuelta, error ? 5000 : info.abierta ? 60000 : 300000);
}
let espera; addEventListener("resize", () => { clearTimeout(espera); espera = setTimeout(() => { if (abierta && info) pintar(); }, 120); });

return ver => {
  if (ver === abierta) return;
  abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++;
  if (ver) { pintar(); vuelta(); }
};
})();
