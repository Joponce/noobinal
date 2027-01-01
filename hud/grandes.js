// Directivos y fondos: qué compraron los que manejan las empresas (directivos.py) y qué tienen los grandes fondos (fondos.py).
const verGrandes = (() => {
const caja = $("#grandes"), CORTO = 12;
let dir = null, fon = null, abierta = false, reloj = null, turno = 0, turnoF = 0, errorD = "", errorF = "", cual = leer("fondo", ""), todas = false, nodos = null, abiertas = new Set();
const p = (t, c = "") => crear("p", c, t), aDia = d => new Date(d + "T12:00:00Z"), dia = (d, o = {day: "numeric", month: "numeric"}) => aDia(d).toLocaleDateString("es-AR", o), largo = d => dia(d, {day: "numeric", month: "long", year: "numeric"});
const plata = n => "US$ " + (n >= 1e9 ? num(n / 1e6, 0, 0) + " millones" : n >= 1e6 ? num(n / 1e6, 1, 1) + (n >= 1.95e6 ? " millones" : " millón") : num(n / 1e3, 0, 0) + " mil"), afuera = (t, u) => { const a = crear("a", "", t); a.href = u; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; };
const empresa = x => { if (!x.s) return crear("span", "", x.nombre); const a = crear("a", "", x.nombre); a.href = "#" + encodeURIComponent(x.s); return a; };
const pedir = async u => { const r = await fetch(u), d = await r.json(); if (!r.ok) throw new Error(); return d; };
const falla = (e, quien) => e instanceof TypeError ? SIN_HUD + "." : `${quien} no respondió. Se vuelve a intentar solo.`;
const sinCorreo = () => p("Para consultar a la SEC hace falta un correo de contacto. Cargalo acá arriba."), conCorreo = () => { dir = fon = null; directivos(); vuelta(); traerFondo(); };

// ---------- directivos ----------
function detalle(c) { const e = crear("div", "compra-d"), cu = c.del === c.al ? `el ${dia(c.al)}` : `del ${dia(c.del)} al ${dia(c.al)}`; e.append(crear("strong", "", c.quien), c.puesto ? `, ${c.puesto}` : "", `: ${plata(c.pago)} a US$ ${num(c.precio)} ${c.local ? "cada acción local" : "cada una"}, ${cu}. `, afuera("Ver el aviso", c.url)); return e; }
function directivos() {
  const l = nodos.dir, d = dir;
  if (!d) { l.replaceChildren(p(errorD || "Buscando los avisos a la SEC…", errorD ? "falla" : "cargando")); return; }
  if (d.sin_correo) { if (!l.querySelector(".correo-sec")) l.replaceChildren(pedirCorreo(conCorreo)); return; }
  const n = []; const faltan = d.buscando && (d.faltan || !d.total), van = d.total - d.faltan;
  if (faltan) n.push(p(d.total && van ? `Leyendo los avisos de cada día: van ${van} de ${d.total}. La primera vez tarda unos diez minutos; después queda guardado y podés seguir usando el resto.` : "Buscando los avisos de los últimos 30 días…", "progreso"));
  if (d.error || errorD) n.push(p(errorD || d.error, "falla"));
  const lista = d.lista;
  if (!lista.length) { if (!faltan && d.leidos) n.push(p("Ningún directivo de estas empresas informó compras en los últimos 30 días.")); l.replaceChildren(...n); return; }
  const c = crear("div", "tabla"), t = crear("table", "tabla-directivos"), th = crear("thead"), r = crear("tr"), b = crear("tbody");
  for (const [x, cl, k] of [["Empresa", ""], ["Compraron por", "n"], ["Quién", "", "formulario-4"], ["Última compra", ""]]) { const e = k ? conTermino("th", cl, x, k) : crear("th", cl, x); e.scope = "col"; r.append(e); } th.append(r);
  for (const x of todas ? lista : lista.slice(0, CORTO)) {
    const tr = crear("tr"), q = crear("th", ""), m = crear("td", "n", plata(x.total)), quien = crear("td", "quien-compro"), u = crear("td", "", dia(x.compras[0].al)); q.scope = "row"; q.append(empresa(x)); u.dataset.t = "Última compra";
    const ab = abiertas.has(x.s), muestra = ab ? x.compras : x.compras.slice(0, 2); quien.append(...muestra.map(detalle));
    if (x.compras.length > 2) { const m2 = crear("button", "enlace", ab ? "Ver menos" : `Ver ${x.compras.length - 2} más`); m2.type = "button"; m2.dataset.foco = x.s; m2.setAttribute("aria-expanded", ab); m2.onclick = () => { ab ? abiertas.delete(x.s) : abiertas.add(x.s); directivos(); nodos.dir.querySelector(`[data-foco="${CSS.escape(x.s)}"]`)?.focus({preventScroll: true}); }; quien.append(m2); }
    tr.append(q, m, quien, u); b.append(tr);
  }
  t.append(th, b); c.append(t); n.push(c);
  if (lista.length > CORTO) { const m = crear("button", "enlace", todas ? "Ver solo las más grandes" : `Ver las ${lista.length} empresas`); m.type = "button"; m.onclick = () => { todas = !todas; directivos(); nodos.dir.querySelector(":scope>.enlace")?.focus({preventScroll: true}); }; n.push(m); }
  l.replaceChildren(...n);
}

// ---------- fondos ----------
function cambio(x) {
  if (x.que === "nueva") return "No la tenía"; if (x.que === "salio") return "Vendió todo"; if (x.que === "menos") return x.pct <= -95 ? "Vendió casi todo" : `Vendió el ${Math.abs(x.pct)}% de lo que tenía`;
  return x.pct >= 900 ? "Tenía muy poco" : x.pct >= 95 && x.pct < 105 ? "Ahora tiene el doble" : x.pct >= 105 ? `Ahora tiene ${num(1 + x.pct / 100, 0, 1)} veces lo que tenía` : `Sumó ${x.pct}% a lo que tenía`;
}
function fondos() {
  const l = nodos.fon, d = fon;
  if (d?.sin_correo) { l.replaceChildren(sinCorreo()); return; }
  if (!d) { l.replaceChildren(p(errorF || "Leyendo la lista que presentó…", errorF ? "falla" : "cargando")); return; }
  const que = p(d.que + " "), fecha = p("", "fecha-fondo"); que.append(`Informó ${d.cuantas === 1 ? "una posición" : `${num(d.cuantas, 0, 0)} posiciones`} por ${plata(d.total)}.`);
  fecha.append(crear("strong", "", `Es lo que tenía el ${largo(d.cierra)}`), `, no lo que tiene hoy. Lo presentó el ${largo(d.presentado)}. `, afuera("Ver el formulario", d.url));
  const tiene = crear("section", "comparacion"), ul = crear("ul", "reparto"), tope = Math.max(...d.mayores.map(x => x.pct)); tiene.append(crear("h4", "", d.cuantas > d.mayores.length ? `Sus ${d.mayores.length} posiciones más grandes` : "Todo lo que tiene"));
  for (const x of d.mayores) { const e = crear("li"), n = crear("span"), v = crear("span", "riel"), i = crear("i"); n.append(empresa(x), x.s ? crear("small", "", " " + x.s) : ""); i.style.width = x.pct / tope * 100 + "%"; v.append(i); e.append(n, crear("b", "", num(x.pct, 1, 1) + "%"), v); ul.append(e); } tiene.append(ul);
  const mov = crear("section", "comparacion"), lista = (t, xs, vacio) => { const u = crear("ul", "cambios-fondo"); for (const x of xs) { const e = crear("li"), n = crear("span"); n.append(empresa(x), x.s ? crear("small", "sim", " " + x.s) : "", crear("small", "", cambio(x))); e.append(n, crear("b", "", plata(x.plata))); u.append(e); } return [crear("h4", "", t), xs.length ? u : p(vacio)]; };
  if (d.antes) mov.append(...lista("Lo que más compró en el trimestre", d.compro, "No hizo compras importantes."), ...lista("Lo que más vendió", d.vendio, "No hizo ventas importantes."), p("La plata es aproximada: los formularios dicen cuántas acciones tenía al empezar y al terminar el trimestre, no a qué precio operó. Los cambios de menos de 10% no se muestran.", "aviso"));
  else mov.append(p("No presentó la lista del trimestre anterior, así que no se puede saber qué cambió."));
  const dos = crear("div", "mitades"); dos.append(tiene, mov); l.replaceChildren(que, fecha, dos);
}
function elegir() { const s = nodos.sel; if (!fon?.fondos || s.options.length) return; for (const [id, n] of fon.fondos) { const o = crear("option", "", n); o.value = id; s.append(o); } s.value = cual && [...s.options].some(o => o.value === cual) ? cual : s.options[0].value; nodos.conSel.hidden = !!fon.sin_correo; }
async function traerFondo() {
  const mio = ++turnoF; if (abierta) fondos();
  try { const d = await pedir("/api/fondos?id=" + encodeURIComponent(cual)); if (mio !== turnoF) return; fon = d; errorF = ""; } catch (e) { if (mio !== turnoF) return; errorF = falla(e, "La SEC"); setTimeout(() => { if (mio === turnoF && abierta) traerFondo(); }, 15000); }
  if (abierta) { elegir(); fondos(); }
}
function armar() {
  const cab = crear("div", "cab-movidas"), uno = crear("section", "comparacion bloque-grandes"), dos = crear("section", "comparacion bloque-grandes"), sel = crear("select", "pais"), conSel = crear("span", "con-flecha"), op = crear("div", "titulo-mapa");
  cab.append(partesMovidas("#grandes"), conTermino("h2", "", "Directivos y fondos", "directivos-fondos"), p("Qué hacen con su plata los que manejan las empresas y algunos de los inversores más conocidos.", "estado-noticias"));
  sel.setAttribute("aria-label", "Fondo"); sel.onchange = () => { cual = sel.value; guardar("fondo", cual); fon = null; traerFondo(); }; conSel.append(sel); conSel.hidden = true;
  nodos = {dir: crear("div"), fon: crear("div", "un-fondo"), sel, conSel}; op.append(conTermino("h3", "", "Lo que tienen los grandes fondos", "formulario-13f"), conSel);
  uno.append(conTermino("h3", "", "Directivos y grandes accionistas que compraron más de su empresa", "compras-directivos"), nodos.dir, p("Compras en la bolsa de los últimos 30 días, de US$ 10 mil o más, en las empresas de Noobinal que presentan avisos ante la SEC: no es todo el mercado. No cuentan los premios, las opciones ni los planes para empleados. Las ventas no se muestran porque se venden acciones por muchos motivos. Que un directivo compre dice que le tiene fe a su empresa, no que vaya a acertar.", "aviso"));
  dos.append(op, nodos.fon, p("En Estados Unidos, quien maneja más de US$ 100 millones en acciones tiene que presentar su lista cada tres meses, y tiene 45 días para hacerlo. No incluye lo que tengan en otros países, el efectivo ni las apuestas a la baja, y acá se dejan afuera las opciones. Copiarlos es comprar tarde, a otro precio y sin saber por qué lo hicieron.", "aviso"));
  caja.replaceChildren(cab, uno, dos, p("Es información pública de la SEC, el organismo que controla el mercado de Estados Unidos. Es informativa, no una recomendación de compra o venta.", "aviso"));
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try { const d = await pedir("/api/directivos"); if (mio !== turno) return; dir = d; errorD = ""; } catch (e) { if (mio !== turno) return; errorD = falla(e, "La SEC"); }
  if (!abierta) return;
  if (!explica.apretado() && !nodos.dir.contains(document.activeElement)) directivos(); reloj = setTimeout(vuelta, dir?.buscando || errorD ? 5000 : 300000);
}
return ver => { if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; if (ver) { if (!nodos) armar(); directivos(); fondos(); vuelta(); if (!fon) traerFondo(); } };
})();

// El correo que pide la SEC. Lo usan esta pantalla y la solapa Documentos cuando no hay ninguno cargado.
function pedirCorreo(listo) {
  const f = crear("form", "correo-sec"), que = crear("p"), falla = crear("p", "falla"), fila = crear("div", "fila-correo"), l = crear("label", "", "Tu correo"), i = crear("input"), b = crear("button", "principal", "Guardar");
  que.append("Para ver todo lo que se presenta ante la SEC hace falta un ", termino("correo de contacto", "correo-sec"), ". Queda guardado en " + TU_APARATO + " y solo se le manda a la SEC.");
  if (EN_CELULAR && !EN_APP) { que.append(" Se carga desde la computadora."); f.append(que); return f; }
  i.type = "email"; i.required = true; i.maxLength = 120; i.autocomplete = "email"; i.id = "correo-sec-" + Math.random().toString(36).slice(2); l.htmlFor = i.id; falla.setAttribute("role", "alert");
  fila.append(l, i, b); f.append(que, fila, falla);
  f.onsubmit = async e => {
    e.preventDefault(); b.disabled = true; falla.textContent = "";
    try { const r = await fetch("/api/correo", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({correo: i.value})}), d = await r.json(); if (!r.ok) throw new Error(d.error); f.remove(); listo(); }
    catch (x) { falla.textContent = x instanceof TypeError ? SIN_HUD + "." : x.message + "."; b.disabled = false; }
  };
  return f;
}
