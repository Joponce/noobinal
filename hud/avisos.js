// Los avisos de la watch list: lo que le pasó a cada cosa que se sigue, y el punto del menú que dice que hay algo sin ver. Los arma avisos.py.
const avisosWatch = (() => {
const menu = $("#irWatch"), punto = crear("span", "punto-aviso"); let d = null, falla = false, reloj = null, turno = 0, viendo = false, vistos = new Set(leer("avisos-vistos", []));
const clave = (x, h) => `${x.s}|${h.tipo}|${h.clave}`, todas = () => (d?.lista || []).flatMap(x => x.hechos.map(h => clave(x, h)));
const dia = s => { const [a, m, n] = s.split("-").map(Number); return new Date(a, m - 1, n); }, enDias = s => Math.round((dia(s) - dia(d.hoy)) / 864e5), cuando = s => { const n = enDias(s); return n === 0 ? "hoy" : n === -1 ? "ayer" : `el ${dia(s).toLocaleDateString("es-AR", {weekday: "long"})} ${dia(s).getDate()}/${dia(s).getMonth() + 1}`; };
const TEXTO = {
  balance: h => { const n = enDias(h.dia); return `Presenta su balance ${n <= 0 ? "hoy" : n === 1 ? "mañana" : cuando(h.dia)}${h.firme ? "" : " (fecha estimada)"}`; },
  movimiento: h => `${h.pct > 0 ? "Subió" : "Bajó"} ${num(Math.abs(h.pct))}% ${cuando(h.dia)}; un día común se mueve ${num(h.comun, 1, 1)}%`,
  maximo: h => `Superó ${cuando(h.dia)} todos sus cierres del último año`, minimo: h => `Quedó ${cuando(h.dia)} por debajo de todos sus cierres del último año`,
  promedio: h => `Pasó ${cuando(h.dia)} a estar por ${h.arriba ? "encima" : "debajo"} de su promedio de 200 ruedas`,
  volumen: h => `Se ${h.abierta ? "viene operando" : "operó"} ${num(h.veces, 1, 1)} veces lo habitual ${cuando(h.dia)}`,
  directivos: h => `${h.cuantas === 1 ? "Un directivo o accionista grande compró" : `${h.cuantas} directivos o accionistas grandes compraron`} acciones por US$ ${num(h.pago / 1e3, 0, 0)} mil en la última semana`};
function marcar() { // el punto se ve si hay algo que todavía no se miró
  const nuevos = todas().filter(k => !vistos.has(k)).length;
  if (viendo && nuevos) { vistos = new Set([...todas()]); guardar("avisos-vistos", [...vistos]); }
  punto.replaceChildren(crear("span", "solo-lector", nuevos === 1 ? " (un aviso nuevo)" : ` (${nuevos} avisos nuevos)`)); if (nuevos && !viendo) menu.append(punto); else punto.remove();
}
function pintar(l) {
  if (!watchList.lista.length) { l.replaceChildren(); return; }
  const n = [conTermino("h3", "", "Para prestar atención", "avisos-watch")];
  if (!d) n.push(crear("p", "aviso", falla ? "No se pudieron buscar los avisos. Se vuelve a intentar solo." : "Buscando qué hay para avisarte…"));
  else if (!d.lista.length) n.push(crear("p", "", "Nada fuera de lo común en lo que seguís: ningún balance en los próximos siete días ni movimientos raros en la última rueda."));
  else {
    const u = crear("ul", "lista-avisos");
    for (const x of d.lista) { const e = crear("li"), a = crear("a", "", x.nombre), h = crear("ul"); a.href = "#" + encodeURIComponent(x.s); a.dataset.foco = "a" + x.s; h.append(...x.hechos.map(h => crear("li", "", TEXTO[h.tipo](h) + "."))); e.append(a, h); u.append(e); }
    n.push(u); }
  if (d?.falla) n.push(crear("p", "aviso", "Yahoo no respondió por los precios anteriores: pueden faltar avisos."));
  if (d?.sin_sec) n.push(crear("p", "aviso", "No pudimos leer la SEC: pueden faltar las compras de los directivos."));
  const foco = l.contains(document.activeElement) ? document.activeElement.dataset.foco : null; l.replaceChildren(...n);
  if (foco) [...l.querySelectorAll("[data-foco]")].find(e => e.dataset.foco === foco)?.focus({preventScroll: true});
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  if (!watchList.lista.length) { d = null; marcar(); return; }
  try { const r = await fetch("/api/avisos"), x = await r.json(); if (!r.ok) throw 0; if (mio !== turno) return; d = x; falla = false; } catch { if (mio !== turno) return; falla = true; }
  marcar(); document.dispatchEvent(new CustomEvent("avisos")); reloj = setTimeout(vuelta, falla ? 20000 : viendo ? 60000 : 300000);
}
let antes = ""; document.addEventListener("watch-list", () => { const k = watchList.lista.map(x => x.s).join(); if (k !== antes) { antes = k; vuelta(); } });
return {pintar, mirar: v => { viendo = v; if (v) { marcar(); vuelta(); } }};
})();
