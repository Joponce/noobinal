// Qué se mueve y por qué: primero las empresas de la watch list, después las que más se movieron del resto. Los datos los junta movidas.py.
// La misma lista sirve para las que se operan mucho más que de costumbre (porVolumen).
const listaMovidas = (caja, porVolumen) => {
let info = null, abierta = false, reloj = null, error = "", nodos = null, pais = leer("movidas-pais", ""), turno = 0;

const dia = d => { const [, m, n] = d.split("-").map(Number); return new Date(d + "T12:00").toLocaleDateString("es-AR", {weekday: "long"}) + ` ${n}/${m}`; };
const enlace = (h, t) => { const a = crear("a", "", t); if (/^https:\/\//.test(h.url)) a.href = h.url; a.target = "_blank"; a.rel = "noopener noreferrer"; if (h.ingles) a.lang = "en"; return a; };

const sinMotivo = resto => { const p = crear("p", "sin-motivo"); p.append(termino("Sin motivo claro"), resto); return p; };
function hecho(h) {
  const li = crear("li"), t = conTermino("span", "que-es", h.tipo, "mov:" + h.tipo), c = crear("span");
  if (h.tras) c.append(crear("em", "", "Después del cierre: "));
  if (h.tipo === "Noticia") c.append(enlace(h, h.texto), crear("small", "", ` ${h.medio}` + (h.ingles ? ", en inglés" : "")));
  else { c.append(h.texto + (h.texto.endsWith("…") ? "" : ".")); if (h.url) c.append(" ", enlace({...h, ingles: false}, h.ingles ? "Documento en inglés" : "Documento")); }
  li.append(t, c); return li;
}
function fila(f, sola) { // sola: está en la lista por el movimiento y nada más
  const li = crear("li", "movida"), quien = crear("div", "quien-mueve"), cuanto = crear("div", "cuanto " + (f.pct > 0 ? "sube" : f.pct < 0 ? "baja" : "")), porque = crear("div", "porque");
  const a = crear("a", "", f.nombre), dato = crear("small", "", [f.s.replace(/\.BA$/, ""), info.paises[f.pais]].filter(Boolean).join(", ")); a.href = "#" + encodeURIComponent(f.s); quien.append(a, dato);
  const p = crear("strong"), v = f.volumen; p.append(crear("b", "", f.pct > 0 ? "▲ " : f.pct < 0 ? "▼ " : ""), signo(f.pct));
  const veces = f.habitual ? Math.abs(f.pct) / f.habitual : 0;
  if (v) {
    const t = crear("div", "veces-volumen"); t.append(termino(`${num(v.veces, 1, 1)} veces`, "volumen-inusual", {valor: `${f.nombre}: se operaron ${num(v.hoy, 0, 0)} acciones. ` + (v.parte < 1 ? `En un día común, a esta hora van unas ${num(v.comun * v.parte, 0, 0)}, y al terminar el día, ${num(v.comun, 0, 0)}.` : `En un día común se operan ${num(v.comun, 0, 0)}.`)}));
    cuanto.append(t, crear("small", "", v.parte < 1 ? "lo común a esta hora" : "su volumen común"));
  }
  cuanto.append(p, crear("small", "", `${MONEDA[f.moneda] || f.moneda} ${num(f.p)}`));
  if (!v && veces >= 1.95) { const v = conTermino("small", "", `${num(veces, 0, veces < 10 ? 1 : 0)} veces lo habitual`, "habitual", {valor: `${f.nombre}: en un día común se mueve ${num(f.habitual, 1, 1)}%, para arriba o para abajo`}); cuanto.append(v); }
  if (f.dia !== info.hoy) quien.append(crear("small", "", (f.abierta ? "" : "Rueda del ") + dia(f.dia)));
  if (f.buscando) porque.append(crear("p", "buscando", "Buscando qué pasó…"));
  else {
    if (!f.claro && (f.movida || v || sola && f.hechos.length)) porque.append(sinMotivo(f.hechos.length ? ". Esto es lo que encontramos:" : ": no encontramos un balance, un aviso oficial, cambios de analistas ni noticias que la nombren."));
    else if (!f.hechos.length) porque.append(sinMotivo(", aunque se movió dentro de lo que suele moverse."));
    if (f.hechos.length) { const ul = crear("ul"); ul.append(...f.hechos.map(hecho)); porque.append(ul); }
  }
  li.append(quien, cuanto, porque); return li;
}

// ---------- armado ----------
function armar() {
  const cab = crear("div", "cab-movidas"), estado = crear("p", "estado-noticias");
  cab.append(partesMovidas("#" + caja.id), porVolumen ? conTermino("h2", "", "Volumen inusual", "volumen-inusual") : crear("h2", "", "Qué se mueve y por qué"), ...(porVolumen ? [crear("p", "que-es-volumen", "Acciones que hoy cambian de mano mucho más que en un día común: al menos una vez y media lo habitual. Suele ser señal de que algo está llamando la atención, para bien o para mal.")] : []), estado);
  const uno = crear("section"), cabUno = crear("div", "cab-lista"), elegir = watchList.enlace(), mias = crear("ul", "lista-movidas"), quietas = crear("p", "quietas");
  cabUno.append(conTermino("h3", "", "Tu watch list", "watch-list"), elegir); uno.append(cabUno, mias, quietas);
  const dos = crear("section"), cabDos = crear("div", "cab-lista"), c = crear("span", "con-flecha"), sel = crear("select", "pais"), resto = crear("ul", "lista-movidas");
  sel.setAttribute("aria-label", "País de las empresas"); sel.onchange = () => { pais = sel.value; guardar("movidas-pais", pais); info = {...info, resto: [], listo: false}; pintar(); vuelta(); };
  c.append(sel); cabDos.append(crear("h3", "", porVolumen ? "El resto, de mayor a menor" : "Las que más se movieron del resto"), c); dos.append(cabDos, resto);
  const nota = crear("p", "nota-noticias", porVolumen ? "Con la bolsa abierta se compara con lo que suele operarse hasta esa hora, que es una estimación; con la bolsa cerrada, con el promedio diario de los últimos tres meses. Lo que aparece a la derecha pasó al mismo tiempo: no prueba que sea la causa. «El resto» son las empresas del S&P 500 y las de las listas de Mercados. Volumen, precios, analistas y noticias por empresa: Yahoo Finance; avisos oficiales y operaciones de directivos: la SEC. Es información, no una recomendación."
    : "Muestra lo que pasó al mismo tiempo que el movimiento, entre el cierre anterior y el de esa rueda. Que coincidan no prueba que sea la causa, y puede haber motivos que no están acá. «El resto» son las empresas del S&P 500 y las de las listas de Mercados. Precios, analistas y noticias por empresa: Yahoo Finance; avisos oficiales y operaciones de directivos: la SEC, solo de las que cotizan en EE.UU. Es información, no una recomendación.");
  caja.replaceChildren(cab, uno, dos, nota);
  nodos = {estado, elegir, mias, quietas, sel, resto, nota};
}
// si casi todas operan poco, como en vísperas de fiesta, llegar a lo común ya es bastante
const ambiente = a => !a || a.veces > .75 && a.veces < 1.3 ? "" : ` Hoy en ${info.paises[a.pais]} se opera ${a.veces < 1 ? "menos" : "más"} que de costumbre: en general, cerca del ${num(Math.round(a.veces * 20) * 5, 0, 0)}% de lo común.`;
const vacia = t => crear("li", "nada-movidas", t);
function pintar() {
  if (!nodos) armar();
  const n = nodos, m = watchList.cantidad;
  n.elegir.repintar();
  n.estado.classList.toggle("mal", !!error || !!info?.error);
  if (!info) { n.estado.textContent = error || "Comparando los precios de unas 800 empresas. La primera vez tarda unos segundos…"; n.mias.replaceChildren(); n.resto.replaceChildren(); n.quietas.hidden = true; n.sel.parentNode.hidden = true; return; }
  const buscando = !info.listo, vivas = [...info.mias, ...info.quietas, ...info.resto].some(f => f.abierta);
  n.estado.textContent = error || info.error || (buscando ? "Buscando qué pasó con cada una…" : vivas ? "Se actualiza solo cada un minuto y medio." : "Las bolsas están cerradas: es lo que pasó en la última rueda.") + (porVolumen && !error && !info.error ? ambiente(info.ambiente) : "");
  n.sel.parentNode.hidden = false;
  if (document.activeElement !== n.sel || n.sel.options.length < 2) {
    const o = (v, t) => { const x = crear("option", "", t); x.value = v; x.selected = v === pais; return x; };
    n.sel.replaceChildren(o("", "Todos los países"), ...Object.entries(info.paises).filter(([k]) => k !== "eu").sort((a, b) => a[1].localeCompare(b[1], "es")).map(([k, t]) => o(k, t)));
  }
  const foco = caja.contains(document.activeElement) ? document.activeElement.href : null;
  n.mias.replaceChildren(...(info.mias.length ? info.mias.map(f => fila(f, false)) : !m ? [vacia("Tu watch list todavía no tiene empresas. Cuando la armes, acá van a aparecer primero las tuyas.")] : buscando && !info.quietas.length ? [vacia("Buscando…")] : [vacia(buscando ? "Buscando novedades…" : porVolumen ? "Ninguna se está operando mucho más que de costumbre." : "Ninguna se movió más de lo habitual ni tuvo novedades de peso.")]));
  n.quietas.hidden = !info.quietas.length || buscando && !info.mias.length;
  if (info.quietas.length) {
    n.quietas.replaceChildren(info.mias.length ? "Sin novedades y con movimientos habituales: " : "Últimos movimientos: ");
    info.quietas.forEach((f, i) => { const a = crear("a", "", f.nombre); a.href = "#" + encodeURIComponent(f.s); n.quietas.append(i ? ", " : "", a, " " + signo(f.pct)); }); n.quietas.append(".");
  }
  n.resto.replaceChildren(...(info.resto.length ? info.resto.map(f => fila(f, true)) : [vacia(buscando ? "Buscando…" : porVolumen ? "Ninguna de estas empresas opera una vez y media su volumen común. Si la bolsa recién abre, esperá unos minutos: con pocas operaciones no se puede comparar." : "Ninguna de estas empresas se movió más de 1,5% en la última rueda.")]));
  if (foco) [...caja.querySelectorAll("a")].find(a => a.href === foco)?.focus({preventScroll: true});
}

// ---------- datos ----------
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno, antes = JSON.stringify([info, error]);
  try { const r = await fetch("/api/movidas?pais=" + pais + (porVolumen ? "&por=volumen" : "")), d = await r.json(); if (!r.ok) throw 0; if (mio !== turno) return; error = ""; info = d.listo || d.mias.length || d.resto.length || d.quietas.length || d.error ? d : info && {...info, paises: d.paises}; if (info) delete info.hace; }
  catch { if (mio !== turno) return; error = SIN_HUD + "."; }
  if (!abierta) return;
  if (antes !== JSON.stringify([info, error])) pintar();
  reloj = setTimeout(vuelta, error ? 5000 : info?.listo ? 30000 : 2000);
}
document.addEventListener("watch-list", () => { if (abierta) { pintar(); vuelta(); } });

return ver => {
  if (ver === abierta) return;
  abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++;
  if (ver) { const p = leer("movidas-pais", ""); if (p !== pais) { pais = p; if (info) info = {...info, resto: [], listo: false}; if (nodos) nodos.sel.replaceChildren(); } pintar(); vuelta(); }
};
};
const verMovidas = listaMovidas($("#movidas"), false), verVolumen = listaMovidas($("#volumen"), true);
