// Apuestas a la baja: las empresas con más acciones vendidas en corto. Los datos los arma cortos.py.
const verCortos = (() => {
const caja = $("#cortos"), CORTO = 20;
let info = null, abierta = false, reloj = null, turno = 0, error = "", todas = false, nodos = null, crecieron = false;
const p = (t, c = "") => crear("p", c, t), dia = d => new Date(d + "T12:00:00Z").toLocaleDateString("es-AR", {day: "numeric", month: "long"}), uno = n => num(n, 1, 1);
const nombre = f => { const a = crear("a", "", f.n); a.href = "#" + encodeURIComponent(f.s); a.dataset.foco = f.s; return a; };
function armar() {
  const cab = crear("div", "cab-movidas"), estado = p("", "estado-noticias"), que = p("", "que-es-volumen"), mias = p("", "mias-corto"), tabla = crear("div"), faltan = p("", "aviso"); faltan.hidden = true;
  que.append(termino("Vender en corto", "corto"), " es pedir acciones prestadas, venderlas y esperar que bajen para recomprarlas más baratas. Estas son las empresas donde más se apostó así.");
  cab.append(partesMovidas("#cortos"), conTermino("h2", "", "Apuestas a la baja", "apuestas-baja"), que, estado);
  caja.replaceChildren(cab, mias, tabla, faltan, p("Son las empresas del S&P 500 y las de tu watch list que cotizan solo en Estados Unidos. Que muchos apuesten en contra no quiere decir que tengan razón: a veces la acción sube, tienen que recomprar apurados y sube más todavía. Y parte de estas ventas no son apuestas, sino coberturas de quien tiene otra posición. Datos de Yahoo Finance; los porcentajes los calcula Noobinal. Es información, no una recomendación.", "aviso"));
  nodos = {estado, mias, tabla, faltan};
}
function pintar(mueve) {
  const n = nodos, filas = () => n.tabla.querySelectorAll("tbody tr"), antes = mueve ? mover.lugares(filas()) : null, d = info; n.estado.classList.toggle("mal", !!error);
  if (!d?.filas.length) { n.estado.textContent = error || (d?.fallo ? "Yahoo no está respondiendo con estos datos. Se vuelve a intentar solo." : d?.corre ? `Leyendo los datos: ${d.van} de ${d.total || "unas 500"} empresas. Tarda menos de un minuto.` : "Buscando los datos…"); n.mias.hidden = n.faltan.hidden = true; n.tabla.replaceChildren(); return; }
  n.estado.textContent = error || `Datos al ${dia(d.fecha)}, los últimos publicados. Salen dos veces por mes, con más de una semana de atraso. En la mitad de las empresas del S&P 500 son ${uno(d.medio)} o menos de cada 100 acciones.`;
  n.mias.hidden = !d.mias.length; n.mias.replaceChildren(crear("strong", "", "En tu watch list: "), ...d.mias.flatMap((f, i) => [i ? "; " : "", nombre(f), `, ${uno(f.de)} de cada 100`]), "." + (d.sin.length ? ` Sin este dato: ${d.sin.slice(0, 5).join(", ")}${d.sin.length > 5 ? ` y ${d.sin.length - 5} más` : ""}.` : ""));
  n.faltan.hidden = !d.faltan; n.faltan.textContent = `Faltan ${d.faltan} empresas del S&P 500, entre ellas varios bancos: Yahoo no tiene el dato o trae uno que no puede ser.`;
  const c = crear("div", "tabla"), t = crear("table", "tabla-cortos"), th = crear("thead"), tr = crear("tr"), b = crear("tbody"), tope = d.filas[0].de, foco = n.tabla.contains(document.activeElement) ? document.activeElement.dataset.foco : null;
  for (const [x, cl, k] of [["Empresa", ""], ["Vendidas de cada 100", "", "corto"], [d.fecha_antes ? "El " + dia(d.fecha_antes) : "Un mes antes", "n"], ["Días para recomprar", "n", "dias-recomprar"], ["Precio en el último año", "n", "variacion-anio"]]) { const e = k ? conTermino("th", cl, x, k) : crear("th", cl, x); e.scope = "col"; tr.append(e); } th.append(tr);
  for (const f of todas ? d.filas : d.filas.slice(0, CORTO)) {
    const r = crear("tr"), q = crear("th"), v = crear("td", "cuantas-corto"), riel = crear("span", "riel-corto"), i = crear("i"); q.scope = "row"; r.dataset.id = f.s; q.append(nombre(f), crear("small", "", [f.s, f.sector].filter(Boolean).join(", ")));
    i.style.width = f.de / tope * 100 + "%"; riel.append(i); v.append(crear("b", "", uno(f.de)), riel);
    const celda = (x, t, c = "") => { const e = crear("td", "n " + c, x); e.dataset.t = t; return e; };
    r.append(q, v, celda(f.antes == null ? "—" : uno(f.antes), d.fecha_antes ? "El " + dia(d.fecha_antes) + ":" : "Un mes antes:"), celda(f.dias == null ? "—" : uno(f.dias), "Días para recomprar:"), celda(f.anio == null ? "—" : (f.anio > 0 ? "+" : f.anio < 0 ? "−" : "") + uno(Math.abs(f.anio)) + "%", "En un año:", f.anio > 0 ? "sube-t" : f.anio < 0 ? "baja-t" : "")); b.append(r);
  }
  t.append(th, b); c.append(t); const x = [c];
  if (d.filas.length > CORTO) { const m = crear("button", "enlace", todas ? `Ver solo las primeras ${CORTO}` : `Ver las ${d.filas.length} primeras`); m.type = "button"; m.dataset.foco = "mas"; m.onclick = () => { todas = !todas; pintar(true); }; x.push(m); }
  n.tabla.replaceChildren(...x); if (mueve) mover.filtrar(filas(), antes); if (foco) n.tabla.querySelector(`[data-foco="${CSS.escape(foco)}"]`)?.focus({preventScroll: true});
  if (!crecieron) { crecieron = true; mover.crecer(n.tabla.querySelectorAll(".riel-corto i")); } // solo la primera vez
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try { const r = await fetch("/api/cortos"), d = await r.json(); if (mio !== turno) return; if (!r.ok) throw 0; info = d; error = ""; } catch (e) { if (mio !== turno) return; error = e instanceof TypeError ? SIN_HUD + "." : "Yahoo no respondió. Se vuelve a intentar solo."; }
  if (!abierta) return; if (!explica.apretado()) pintar(); reloj = setTimeout(vuelta, error ? 10000 : info.corre && !info.listo ? 2000 : 300000);
}
document.addEventListener("watch-list", () => { if (abierta) vuelta(); });
return ver => { if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; if (ver) { if (!nodos) armar(); pintar(); vuelta(); } };
})();
