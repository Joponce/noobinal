// Clima del mercado: cómo viene el S&P 500 por dentro, el VIX y los sectores. Los datos los arma clima.py.
const verClima = (() => {
const caja = $("#clima"), PLAZOS = [["1m", "1 mes"], ["3m", "3 meses"], ["6m", "6 meses"], ["1a", "1 año"]], EN = {"1m": "en el último mes", "3m": "en los últimos tres meses", "6m": "en los últimos seis meses", "1a": "en el último año"};
let info = null, abierta = false, reloj = null, turno = 0, error = "", plazo = leer("clima-plazo", "3m"), todos = false, recien = false;
const p = (t, c = "") => crear("p", c, t), mayus = t => t[0].toUpperCase() + t.slice(1), aDia = d => new Date(d + "T12:00:00Z");
const entero = d => aDia(d).toLocaleDateString("es-AR", {day: "numeric", month: "short", year: "numeric"}), corta = d => aDia(d).toLocaleDateString("es-AR", {month: "short", year: "2-digit"}), largo = d => aDia(d).toLocaleDateString("es-AR", {weekday: "long", day: "numeric", month: "long"});
const pc = v => num(v, 0, 0) + "%", empresa = ([s, n]) => { const a = crear("a", "", n); a.href = "#" + encodeURIComponent(s); return a; };
const seguidas_ = l => l.flatMap((x, i) => [i ? (i === l.length - 1 ? " y " : ", ") : "", empresa(x)]);
const bloque = (t, clave, ...c) => { const b = crear("section", "comparacion"); b.append(conTermino("h3", "", t, clave), ...c); return b; };

function amplitud() {
  const d = info, hoy = d.sobre / d.empresas * 100, dif = hoy - d.hace_mes;
  const t = p(""); t.append(crear("strong", "", `${d.sobre} de ${d.empresas}`), ` empresas, el ${pc(hoy)}, valen más que su promedio de las últimas 200 ruedas. Hace un mes era el ${pc(d.hace_mes)}${Math.abs(dif) < 2 ? ", casi lo mismo." : dif > 0 ? ": son más que antes." : ": son menos que antes."}`);
  return bloque("Cuántas empresas vienen en suba", "amplitud", t, crear("div", "lienzo"), p("El índice puede subir gracias a unas pocas empresas gigantes. Acá todas pesan igual: con el número alto, la suba es de muchas; con el número bajo, de pocas. Hacia atrás se cuentan las empresas que hoy están en el índice.", "aviso"));
}
function nervios() {
  const v = info.vix, t = p(""); t.append("Está en ", crear("strong", "", num(v.hoy, 1, 1)), `. En el último año, ${v.menor < 1 ? "nunca estuvo más bajo" : v.menor > 99 ? "nunca estuvo más alto" : `estuvo más bajo el ${pc(v.menor)} de los días y más alto el resto`}; lo más común fue cerca de ${num(v.medio, 0, 0)}.`);
  return bloque("El nerviosismo: VIX", "vix", t, crear("div", "lienzo"), p("Sale de lo que se paga por cubrirse de una caída del S&P 500 en los próximos 30 días. Sube cuando hay miedo, casi siempre porque la bolsa ya está cayendo. Que esté bajo no quiere decir que no haya riesgo.", "aviso"));
}
function rueda() {
  const d = info, total = d.suben + d.bajan, b = crear("div", "suben-bajan"), i = crear("i"), j = crear("i"); i.style.flexGrow = d.suben; j.style.flexGrow = d.bajan; b.append(i, j); b.setAttribute("aria-hidden", "true");
  const t = p(""), q = crear("div", "cuenta-rueda"), uno = (n, c, f, txt) => { const e = crear("span", c); e.append(crear("b", "", `${f} ${n}`), " " + txt); return e; };
  q.append(uno(d.suben, "sube", "▲", d.suben === 1 ? "subió" : "subieron"), uno(d.bajan, "baja", "▼", d.bajan === 1 ? "bajó" : "bajaron"));
  t.append(`${d.abierta ? "Hoy, con la bolsa todavía abierta, el" : `El ${largo(d.dia)} el`} S&P 500 ${d.indice > 0 ? "subió" : d.indice < 0 ? "bajó" : "quedó igual"}${d.indice ? " " + num(Math.abs(d.indice)) + "%" : ""}` + (total ? d.indice > 0 === d.suben > d.bajan ? ", y la mayoría de sus empresas hizo lo mismo." : ", pero la mayoría de sus empresas hizo lo contrario." : "."));
  return bloque("La última rueda", "suben-bajan", t, b, q);
}
function extremos() {
  const d = info, b = bloque("Máximos y mínimos del año", "maximos-minimos"), fila = (l, que) => {
    const e = p(""), ver = todos ? l : l.slice(0, 12); e.append(crear("strong", "", l.length ? `${l.length} ${l.length === 1 ? "tocó" : "tocaron"} su ${que}` : `Ninguna tocó su ${que}`), l.length ? ": " : ".", ...seguidas_(ver));
    if (l.length > ver.length) { const m = crear("button", "enlace", `y ${l.length - ver.length} más`); m.type = "button"; m.onclick = () => { todos = true; pintar(); }; e.append(" ", m); } else if (l.length) e.append("."); return e; };
  b.append(fila(d.maximos, "precio más alto del año"), fila(d.minimos, "precio más bajo"), p("Muchos máximos acompañan una suba pareja; muchos mínimos, una caída que llega a todos lados. Están ordenadas por lo que vale cada una.", "aviso")); return b;
}
function barras(l) {
  const sp = info.sp[plazo], filas = info.sectores.filter(x => x.cambia[plazo] != null).map(x => ({...x, dif: x.cambia[plazo] - sp})).sort((a, b) => b.dif - a.dif), mayor = Math.max(1, ...filas.map(x => Math.abs(x.dif)));
  const c = crear("div", "tabla"), t = crear("table", "sectores-clima"), th = crear("thead"), r = crear("tr"), cuerpo = crear("tbody");
  for (const [x, cl, k] of [["Sector", ""], ["Contra el S&P 500", "", "sector-lidera"], ["Cambió", "n", "variacion-plazo"], ["Empresas en suba", "n", "amplitud"], ["Las más grandes", ""]]) { const e = k ? conTermino("th", cl, x, k) : crear("th", cl, x); e.scope = "col"; r.append(e); }
  for (const x of filas) {
    const tr = crear("tr"), n = crear("th", "", mayus(x.n)), v = crear("td", "contra"), via = crear("div", "via-sector"), i = crear("i"), ancho = Math.abs(x.dif) / mayor * 50, g = crear("td", "grandes-sector"); n.scope = "row";
    i.style.width = ancho + "%"; i.style.left = (x.dif < 0 ? 50 - ancho : 50) + "%"; i.className = x.dif < 0 ? "menos" : "mas"; via.append(i); via.setAttribute("aria-hidden", "true");
    v.append(via, crear("b", "", `${x.dif > 0 ? "+" : x.dif < 0 ? "−" : ""}${num(Math.abs(x.dif), 1, 1)} puntos`)); g.append(...seguidas_(x.grandes)); const cam = crear("td", "n", signo(x.cambia[plazo])), arr = crear("td", "n", x.sobre == null ? "—" : `${x.sobre}%`); cam.dataset.t = "Cambió"; arr.dataset.t = "En suba";
    tr.append(n, v, cam, arr, g); cuerpo.append(tr);
  }
  th.append(r); t.append(th, cuerpo); c.append(t);
  const gana = filas.filter(x => x.dif > 0), frase = p(""); frase.append(`El S&P 500 ${sp > 0 ? "subió" : "bajó"} ${num(Math.abs(sp), 1, 1)}% ${EN[plazo]}. `, gana.length ? `${gana.length === 1 ? "Un sector le ganó" : `${gana.length} de ${filas.length} sectores le ganaron`}; el que más, ` : "", gana.length ? crear("strong", "", filas[0].n) : "", gana.length ? `, y el que más atrás quedó, ` : "Ningún sector le ganó; el más atrasado fue ", crear("strong", "", filas.at(-1).n), ".");
  l.replaceChildren(frase, c);
}
function pintar() {
  const cab = crear("div", "cab-movidas"), h = conTermino("h2", "", "Clima del mercado", "clima"), estado = p("", "estado-noticias"); cab.append(partesMovidas("#clima"), h, estado);
  const falla = p(error, "falla"); falla.setAttribute("role", "alert"); falla.hidden = !error;
  if (!info) { estado.textContent = error ? "" : "Contando las 500 empresas… La primera vez tarda unos segundos."; caja.replaceChildren(cab, falla); return; }
  estado.textContent = `Las 500 empresas del S&P 500, de Estados Unidos. ${info.abierta ? "La bolsa está abierta: los números cambian durante el día." : `Con los precios del ${largo(info.dia)}.`}`;
  const a = crear("div", "mitades"), b = crear("div", "mitades"), sec = crear("section", "comparacion sectores"), op = crear("div", "barraop"), g = crear("div", "grupo"), l = crear("div");
  a.append(amplitud(), nervios()); b.append(rueda(), extremos());
  g.setAttribute("role", "group"); g.setAttribute("aria-label", "Período"); for (const [k, t] of PLAZOS) { const x = crear("button", "", t); x.type = "button"; x.setAttribute("aria-pressed", k === plazo); x.onclick = () => { plazo = k; guardar("clima-plazo", k); g.querySelectorAll("button").forEach(y => y.setAttribute("aria-pressed", y === x)); barras(l); }; g.append(x); }
  op.append(conTermino("h3", "", "Qué sectores van adelante", "sector-lidera"), g); sec.append(op, l, p("Cada sector se mide con el fondo que sigue a sus empresas del S&P 500, sin contar dividendos. Los puntos son la diferencia entre lo que cambió el sector y lo que cambió el índice. Los sectores se turnan: que uno venga adelante no quiere decir que vaya a seguir ahí.", "aviso")); barras(l);
  caja.replaceChildren(cab, falla, a, b, sec, graficoFuerza.nodo(), p("Son datos sueltos de cómo está la bolsa de Estados Unidos: no forman un puntaje ni dicen si conviene comprar o esperar. Precios de Yahoo Finance; las cuentas las hace Noobinal.", "aviso")); dibujar(); graficoFuerza.mirar(recien); recien = false;
}
function dibujar() {
  const l = caja.querySelectorAll(".lienzo"); if (!l.length || !info) return;
  graficoLineas(l[0], {filas: info.marcha, series: [["Empresas en suba", 1, "var(--serie1)"]], fecha: entero, corta, rango: [0, 100], marcas: [0, 25, 50, 75, 100], lineas: [50], numero: (v, k) => num(v, 0, 0) + "%", descripcion: "Parte de las empresas del S&P 500 por encima de su promedio de 200 ruedas, en el último año"});
  graficoLineas(l[1], {filas: info.vix.marcha, series: [["VIX", 1, "var(--serie1)"]], fecha: entero, corta, descripcion: "El VIX en el último año"});
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try { const r = await fetch("/api/clima"), d = await r.json(); if (!r.ok) throw 0; if (mio !== turno) return; info = d; error = ""; }
  catch (e) { if (mio !== turno) return; error = e instanceof TypeError ? SIN_HUD + "." : "Yahoo no respondió. Se vuelve a intentar solo."; }
  if (!abierta) return;
  if (!explica.apretado() && !(caja.contains(document.activeElement) && info && !error)) pintar(); reloj = setTimeout(vuelta, error ? 10000 : info.abierta ? 60000 : 300000);
}
let ancho = innerWidth; addEventListener("resize", () => { if (abierta && innerWidth !== ancho) { ancho = innerWidth; dibujar(); graficoFuerza.ajustar(); } });
return ver => { if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; recien = ver; if (ver) { pintar(); vuelta(); } };
})();
