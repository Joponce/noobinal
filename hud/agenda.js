// Agenda: un calendario con los balances, la Reserva Federal y los datos económicos. Los datos los junta agenda.py.
const partesAgenda = cual => {
  const n = crear("nav", "partes"); n.setAttribute("aria-label", "Partes de Agenda");
  for (const [h, t] of [["#agenda", "Calendario"], ["#salidas", "Salidas a la bolsa"]]) { const a = crear("a", "", t); a.href = h; if (h === cual) a.setAttribute("aria-current", "page"); n.append(a); }
  return n;
};
const verAgenda = (() => {
const caja = $("#agenda");
const POR_DIA = 3, POR_GRUPO = 40;
let info = null, abierta = false, reloj = null, error = "", mes = "", dia = null, abiertos = new Set(), nodos = null, tasa = 0;
let quien = leer("agenda-quien", "todas");

// ---------- fechas: siempre texto AAAA-MM-DD, sin horas de por medio ----------
const aFecha = d => new Date(d + "T12:00:00"), aTexto = f => `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`;
const sumar = (d, n) => { const f = aFecha(d); f.setDate(f.getDate() + n); return aTexto(f); };
const otroMes = (m, n) => { const [a, b] = m.split("-").map(Number), k = a * 12 + b - 1 + n; return `${Math.floor(k / 12)}-${String(k % 12 + 1).padStart(2, "0")}`; };
const mayus = t => t[0].toUpperCase() + t.slice(1);
const largo = d => aFecha(d).toLocaleDateString("es-AR", {weekday: "long", day: "numeric", month: "long"}).replace(",", "");
const corto = d => aFecha(d).toLocaleDateString("es-AR", {day: "numeric", month: "long"});
const nombreMes = m => { const [a, b] = m.split("-"); return mayus(aFecha(m + "-01").toLocaleDateString("es-AR", {month: "long"})) + " de " + a; };
const falta = d => { const n = Math.round((aFecha(d) - aFecha(info.hoy)) / 864e5); return n === 0 ? "hoy" : n === 1 ? "mañana" : n === -1 ? "ayer" : n > 0 ? `en ${n} días` : `hace ${-n} días`; };

// ---------- qué hay cada día ----------
const esMia = x => watchList.de(x.s);
const balancesDe = d => (info.porDia[d] || []).filter(x => quien === "todas" || esMia(x)).sort((a, b) => !!esMia(b) - !!esMia(a) || b.cap - a.cap);
const fedDe = d => info.fed.filter(x => x.dia === d), datosDe = d => info.datos.filter(x => x.dia === d);
const FED = {decision: "Fed: tasa de interés", actas: "Actas de la Fed", estrategia: "Fed: estrategia"};
const punto = x => { const p = crear("i", "punto" + (x.firme ? " firme" : "")); return p; };

function mes_() {
  const t = crear("table", "calendario"), cab = crear("tr"), cuerpo = crear("tbody"); t.setAttribute("aria-label", nombreMes(mes));
  for (const [c, l] of [["lun", "lunes"], ["mar", "martes"], ["mié", "miércoles"], ["jue", "jueves"], ["vie", "viernes"], ["sáb", "sábado"], ["dom", "domingo"]]) { const th = crear("th", "", c); th.scope = "col"; th.abbr = l; cab.append(th); }
  const thead = crear("thead"); thead.append(cab);
  const uno = mes + "-01", hueco = (aFecha(uno).getDay() + 6) % 7; let d = uno, fila = crear("tr");
  for (let i = 0; i < hueco; i++) fila.append(crear("td", "fuera"));
  while (d.startsWith(mes)) {
    if (fila.children.length === 7) { cuerpo.append(fila); fila = crear("tr"); }
    fila.append(celda(d)); d = sumar(d, 1);
  }
  while (fila.children.length < 7) fila.append(crear("td", "fuera"));
  cuerpo.append(fila); t.append(thead, cuerpo); return t;
}
function celda(d) {
  const td = crear("td"), b = crear("button", "dia" + (d < info.hoy ? " pasado" : d === info.hoy ? " hoy" : "")), fs = fedDe(d), ds = datosDe(d), bs = balancesDe(d);
  b.type = "button"; b.dataset.d = d; b.setAttribute("aria-pressed", d === dia); if (d === info.hoy) b.setAttribute("aria-current", "date");
  b.append(crear("span", "numero", Number(d.slice(8))));
  for (const f of fs) b.append(crear("span", "marca fed-" + f.tipo, FED[f.tipo]));
  for (const x of ds) b.append(crear("span", "marca dato", x.titulo.replace(" de la ", " ").replace(" de ", " ")));
  const cuantas = Math.max(1, (quien === "mias" ? 2 * POR_DIA : POR_DIA) - fs.length - ds.length), ver = bs.length === cuantas + 1 ? bs.length : cuantas;
  for (const x of bs.slice(0, ver)) { const s = crear("span", "empresa" + (quien === "todas" && esMia(x) ? " mia" : "")); s.append(punto(x), crear("span", "", x.nombre)); b.append(s); }
  if (bs.length > ver) b.append(crear("span", "otras", `y ${bs.length - ver} más`));
  if (bs.length) b.append(crear("span", "cuenta", bs.length)); // en pantallas angostas reemplaza a los nombres
  const hay = [...fs.map(f => FED[f.tipo]), ...ds.map(x => x.titulo), ...(bs.length ? [bs.length === 1 ? "balance de " + bs[0].nombre : bs.length + " balances"] : [])];
  b.setAttribute("aria-label", largo(d) + ": " + (hay.join(", ") || "sin fechas"));
  b.onclick = () => { dia = dia === d ? null : d; pintar(); if (dia && innerWidth <= 1180) nodos.detalle.scrollIntoView({block: "start", behavior: mover.menos() ? "auto" : "smooth"}); };
  td.append(b); return td;
}

// ---------- detalle ----------
const PERIODO = {Jan: "enero", Feb: "febrero", Mar: "marzo", Apr: "abril", May: "mayo", Jun: "junio", Jul: "julio", Aug: "agosto", Sep: "septiembre", Oct: "octubre", Nov: "noviembre", Dec: "diciembre",
  Q1: "primer trimestre", Q2: "segundo trimestre", Q3: "tercer trimestre", Q4: "cuarto trimestre"};
const cifra = (v, u) => { const n = Number(v); return (n < 0 ? "−" : "") + num(Math.abs(n), 0, 2) + (u[0] === "%" ? "" : " ") + u; };
const plata = (n, m) => (n < 0 ? "−" : "") + (MONEDA[m] || m) + " " + num(Math.abs(n), 2, 2);
function suceso(clase, titulo, texto, enlace, clave) {
  const x = crear("div", "suceso " + clase); x.append(conTermino("h4", "", titulo, clave), crear("p", "", texto));
  if (enlace) { const a = crear("a", "", "Leer el comunicado, en inglés"); a.href = enlace; a.target = "_blank"; a.rel = "noopener noreferrer"; x.append(a); }
  return x;
}
function sucesoFed(f) {
  const paso = f.dia < info.hoy, h = f.hora ? `A las ${f.hora}. ` : "";
  if (f.tipo === "actas") return suceso("", `Actas de la reunión de la Fed del ${corto(f.reunion)}`, h + "Cuentan qué se discutió antes de decidir la tasa.", "", "fed-actas");
  if (f.tipo === "estrategia") return suceso("", "Reunión de estrategia de la Fed", `Del ${corto(f.desde)} al ${corto(f.dia)}. La Fed la anuncia aparte de sus reuniones de tasa.`, "", "fed-estrategia");
  return suceso("fuerte", paso ? "La Reserva Federal decidió la tasa de interés" : "La Reserva Federal decide la tasa de interés",
    h + (paso ? "" : `La reunión empieza el ${corto(f.desde)}. `) + (f.proyecciones ? "Incluye sus proyecciones de crecimiento, inflación y tasas. " : "") + (paso ? "" : tasaFed.frase(f.dia)), f.enlace, "fed");
}
function sucesoDato(x) {
  const p = PERIODO[x.periodo], partes = [x.hora ? `A las ${x.hora}.` : ""];
  if (x.real != null) partes.push(`Dio ${cifra(x.real, x.unidad)}${x.anterior != null ? "; el anterior, " + cifra(x.anterior, x.unidad) : ""}.`);
  else { if (x.espera != null) partes.push(`Se espera ${cifra(x.espera, x.unidad)}.`); if (x.anterior != null) partes.push(`El anterior fue ${cifra(x.anterior, x.unidad)}.`); }
  return suceso("", x.titulo + (p ? ", " + p : ""), partes.filter(Boolean).join(" "), "", x.titulo);
}
function filaBalance(x) {
  const l = crear("li"), a = crear("a", "", x.nombre), sub = [info.paises[x.pais]]; a.href = "#" + encodeURIComponent(x.s);
  if (!x.pasada) sub.push(x.firme ? "fecha confirmada" : "fecha estimada");
  const q = crear("div", "quien-presenta"); q.append(a, crear("small", "", mayus(sub.filter(Boolean).join(", ")) || ""));
  const c = crear("div", "ganancia"), v = x.gano ?? x.espera;
  if (v != null) {
    c.append(crear("span", "", plata(v, x.moneda)));
    if (x.gano != null && x.espera != null) {
      const p = (x.gano / x.espera - 1) * 100, igual = Math.abs(x.gano - x.espera) < .005; // con ganancias cerca de cero el porcentaje no dice nada
      c.append(crear("small", "", igual ? "lo esperado" : x.espera > .05 && Math.abs(p) < 200 ? `${num(Math.abs(p), 0, 0) === "0" ? "apenas" : num(Math.abs(p), 0, 0) + "%"} ${p > 0 ? "más" : "menos"} que lo esperado` : x.gano > x.espera ? "más que lo esperado" : "menos que lo esperado"));
    }
  }
  l.append(watchList.boton(x.s, x.nombre), q, c); return l;
}
function grupo(clave, titulo, l) {
  if (!l.length) return [];
  const todo = abiertos.has(clave), ul = crear("ul", "presentan"); ul.append(...l.slice(0, todo ? l.length : POR_GRUPO).map(filaBalance));
  const h = crear("h4", "cab-grupo"), t = conTermino("span", "", titulo, clave === "a" || clave === "d" ? "momento-balance" : "balance"), r = [h, ul]; h.append(t); if (l.length > 1) t.append(` (${l.length})`);
  if (l.some(x => (x.gano ?? x.espera) != null)) { h.append(conTermino("small", "", dia < info.hoy ? "ganancia por acción" : "ganancia esperada por acción", "ganancia-esperada")); }
  if (!todo && l.length > POR_GRUPO) { const b = crear("button", "enlace", `Ver las ${l.length}`); b.type = "button"; b.onclick = () => { abiertos.add(clave); pintarDetalle(); }; r.push(b); }
  return r;
}
function detalleDia() {
  const bs = balancesDe(dia), paso = dia < info.hoy, cab = crear("div", "cab-detalle"), v = crear("button", "enlace", "Ver lo que viene"); v.type = "button"; v.onclick = () => { dia = null; pintar(); };
  const h = crear("h3", "", mayus(largo(dia))); cab.append(h, crear("span", "", falta(dia)), v);
  const r = [cab, ...fedDe(dia).map(sucesoFed), ...datosDe(dia).map(sucesoDato)];
  if (bs.length) {
    const g = k => bs.filter(x => x.momento === k), hay = !paso && (g("antes").length || g("despues").length);
    r.push(...(hay ? [...grupo("a", "Balances antes de que abra la bolsa", g("antes")), ...grupo("d", "Balances después del cierre", g("despues")), ...grupo("s", "Balances sin hora informada", g(""))]
      : grupo("t", paso ? "Presentaron balance" : "Balances", bs)));
  }
  if (r.length === 1) r.push(crear("p", "nada", quien === "mias" ? "Ninguna empresa de tu watch list presenta balance este día." : "No hay fechas cargadas para este día."));
  return r;
}
function loQueViene() {
  const cab = crear("div", "cab-detalle"); cab.append(crear("h3", "", "Lo que viene"));
  const r = [cab], dias = [...new Set([...info.fed, ...info.datos, ...info.balances.filter(x => quien === "todas" || esMia(x))].map(x => x.dia))].filter(d => d >= info.hoy).sort();
  for (const d of dias.slice(0, 6)) {
    const b = crear("button", "proximo"), bs = balancesDe(d), que = crear("span", "que"); b.type = "button"; b.onclick = () => { dia = d; mes = d.slice(0, 7); pintar(); };
    b.append(crear("span", "cuando", mayus(largo(d))), crear("small", "", falta(d)));
    for (const f of fedDe(d)) que.append(crear("strong", "", f.tipo === "decision" ? "La Fed decide la tasa" : FED[f.tipo]));
    for (const x of datosDe(d)) que.append(crear("strong", "", x.titulo));
    if (bs.length) que.append(crear("span", "", (bs.length > 1 ? "Balances: " : "Balance: ") + bs.slice(0, 3).map(x => x.nombre).join(", ") + (bs.length > 3 ? ` y ${bs.length - 3} más` : "")));
    b.append(que); r.push(b);
  }
  const f = info.fed.find(x => x.tipo === "decision" && x.dia >= info.hoy);
  if (f && !dias.slice(0, 6).includes(f.dia)) r.push(crear("p", "nada", `Próxima decisión de la Fed: ${corto(f.dia)}, ${falta(f.dia)}. ${tasaFed.frase(f.dia)}`));
  if (!dias.length) r.push(crear("p", "nada", "No hay fechas próximas cargadas."));
  return r;
}
function pintarDetalle() {
  const r = dia ? detalleDia() : loQueViene();
  if (quien === "mias" && info.sin_fecha.length) r.push(crear("p", "nada", "Todavía sin fecha de balance: " + info.sin_fecha.join(", ") + "."));
  if (dia && info.fed.some(f => f.dia === dia && tasaFed.frase(dia))) { const a = crear("a", "enlace", "Ver qué se espera de cada reunión"); a.href = "#bonos"; a.onclick = () => verBonos.ir("us"); r.push(a); }
  nodos.detalle.replaceChildren(...r);
}

// ---------- armado ----------
const FLECHA = d => `<svg viewBox="0 0 12 12" aria-hidden="true"><path d="${d}"/></svg>`;
function armar() {
  const cab = crear("div", "cab-agenda"), h = crear("h2"), mov = crear("div", "mover"), der = crear("div", "elegir-quien"); h.setAttribute("aria-live", "polite");
  const mover = (t, d, n) => { const b = crear("button"); b.type = "button"; b.title = t; b.setAttribute("aria-label", t); b.innerHTML = FLECHA(d); b.onclick = () => { mes = otroMes(mes, n); dia = null; pintar(); }; return b; };
  const antes = mover("Mes anterior", "M8 2L4 6l4 4", -1), sigue = mover("Mes siguiente", "M4 2l4 4-4 4", 1), hoy = crear("button", "enlace", "Hoy"); hoy.type = "button"; hoy.onclick = () => { mes = info.hoy.slice(0, 7); dia = null; pintar(); };
  mov.append(antes, sigue, hoy);
  const g = crear("div", "grupo"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "De qué empresas");
  for (const [v, t] of [["todas", "Todas las empresas"], ["mias", "Watch list"]]) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = v; b.onclick = () => { quien = v; guardar("agenda-quien", v); pintar(); }; g.append(b); }
  const elegir = watchList.enlace();
  der.append(g, elegir); cab.append(h, mov, der);
  const lugar = crear("div"), cuerpo = crear("div", "cuerpo-agenda"), izq = crear("div"), cal = crear("div"), detalle = crear("aside", "detalle-agenda"), ley = crear("p", "claves-agenda"), aviso = crear("p", "aviso-agenda"), nota = crear("p", "nota-noticias"); detalle.setAttribute("aria-label", "Detalle");
  const l = (firme, t) => { const s = crear("span"); s.append(punto({firme}), termino(t)); return s; };
  ley.append(l(true, "Fecha confirmada por la empresa"), l(false, "Fecha estimada: puede cambiar"), crear("strong", "", "En negrita, las de tu watch list"));
  const chica = crear("p", "claves-chicas"); // la de pantallas angostas, donde no entran los nombres
  for (const [c, t] of [["fed-decision", "Tasa de la Fed"], ["fed-actas", "Actas de la Fed"], ["dato", "Dato económico"]]) { const s = crear("span"); s.append(crear("i", "marca " + c), termino(t)); chica.append(s); }
  chica.append("El número es la cantidad de balances.");
  izq.append(cal, ley, chica, nota); cuerpo.append(izq, detalle); aviso.setAttribute("role", "status"); caja.replaceChildren(partesAgenda("#agenda"), cab, lugar, aviso, cuerpo);
  cal.addEventListener("keydown", e => { // con las flechas se pasa de un día a otro
    const d = e.target.dataset?.d, n = {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7}[e.key]; if (!d || !n) return;
    e.preventDefault(); cal.querySelector(`[data-d="${sumar(d, n)}"]`)?.focus();
  });
  nodos = {h, antes, sigue, hoy, g, elegir, lugar, cuerpo, cal, detalle, ley, nota, aviso};
}
function pintar() {
  if (!nodos) armar();
  if (!info) { nodos.h.textContent = "Agenda"; nodos.cuerpo.hidden = nodos.elegir.hidden = nodos.g.hidden = nodos.hoy.parentNode.hidden = true; nodos.lugar.replaceChildren(crear("p", "cargando", error || "Buscando las fechas…")); return; }
  for (const k of ["cuerpo", "elegir", "g"]) nodos[k].hidden = false; nodos.hoy.parentNode.hidden = false;
  mes ||= info.hoy.slice(0, 7);
  nodos.h.textContent = nombreMes(mes); nodos.antes.disabled = mes <= info.desde.slice(0, 7); nodos.sigue.disabled = mes >= info.hasta; nodos.hoy.hidden = mes === info.hoy.slice(0, 7);
  nodos.g.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === quien));
  nodos.elegir.repintar(); nodos.lugar.replaceChildren(...quien === "mias" && !watchList.cantidad ? [crear("p", "nada", "Tu watch list todavía no tiene empresas. Con «Armar la watch list» las elegís, y acá aparecen solo sus balances.")] : []);
  const foco = nodos.cal.contains(document.activeElement) ? document.activeElement.dataset.d : null;
  const era = nodos.cal.mes; nodos.cal.mes = mes; nodos.cal.replaceChildren(mes_()); if (era && era !== mes) mover.pasar(nodos.cal.firstChild, mes > era ? 1 : -1); if (foco) nodos.cal.querySelector(`[data-d="${foco}"]`)?.focus({preventScroll: true});
  nodos.ley.lastChild.hidden = quien === "mias" || !watchList.cantidad;
  const e = info.estado, buscando = e.balances.hace == null && !e.balances.error, avisos = [];
  if (error) avisos.push(error);
  if (buscando) avisos.push("Buscando las fechas de los balances. Tarda unos segundos…");
  else if (e.balances.hace == null) avisos.push("Yahoo no respondió y faltan los balances. Se vuelve a intentar cada dos minutos.");
  if (e.fed.hace == null && e.fed.error) avisos.push("La página de la Reserva Federal no respondió: faltan sus reuniones.");
  if (!buscando && mes > otroMes(info.hoy.slice(0, 7), 2)) avisos.push("Las fechas de los balances se conocen con unos tres meses de anticipación.");
  nodos.aviso.textContent = avisos.join(" "); nodos.aviso.hidden = !avisos.length;
  nodos.nota.textContent = "Están las empresas del S&P 500, las de las listas de Mercados y las de tu watch list. Balances e indicadores: Yahoo Finance; la inflación, el empleo y el PBI aparecen unas tres semanas antes, y de los ya publicados quedan solo los más nuevos. Reserva Federal (Fed, el banco central de EE.UU.): su página oficial. Días y horas de Buenos Aires.";
  pintarDetalle();
}

// ---------- datos ----------
async function traer() {
  try {
    const r = await fetch("/api/agenda"), d = await r.json(); if (!r.ok) throw 0;
    const antes = info && JSON.stringify([info.balances.length, info.fed, info.datos, info.mias, info.hoy, info.sin_fecha, info.estado.balances.hace == null]), cayo = error; error = ""; info = d; info.porDia = {};
    for (const x of d.balances) (info.porDia[x.dia] ||= []).push(x);
    info.hasta = (d.fed.at(-1)?.dia || sumar(d.hoy, 150)).slice(0, 7);
    if (abierta && (cayo || antes !== JSON.stringify([d.balances.length, d.fed, d.datos, d.mias, d.hoy, d.sin_fecha, d.estado.balances.hace == null]))) pintar();
  } catch { if (!error) { error = SIN_HUD + "."; if (abierta) pintar(); } }
}
async function vuelta() { clearTimeout(reloj); tasaFed.traer().then(d => { if (d.hora !== tasa) { tasa = d.hora; if (abierta && info) pintarDetalle(); } }, () => {}); await traer(); clearTimeout(reloj); if (abierta) reloj = setTimeout(vuelta, info?.estado.balances.hace == null ? 2000 : 60000); }
document.addEventListener("watch-list", () => { if (abierta && info) { pintar(); vuelta(); } });

return ver => {
  if (ver === abierta) return;
  abierta = ver; caja.hidden = !ver; clearTimeout(reloj);
  if (ver) { pintar(); vuelta(); }
};
})();
