// La sección Watch list: cada instrumento elegido, con su precio en vivo. Los datos del año y del balance los junta watch.py.
const verWatch = (() => {
const caja = $("#watchlist");
let info = null, abierta = false, reloj = null, nodos = null, filas = [], sacados = null, error = "", orden = leer("watch-orden", "lista"), turno = 0;
const ORDENES = [["lista", "Como la armaste"], ["pct", "Variación del día"], ["nombre", "Nombre"]];
const sinBA = s => simboloDe(s).replace(/=F$/, "");
const enPuntos = x => x.s.startsWith("^") || /puntos/.test(x.cotiza || "");
const flecha = n => crear("b", "", n > 0 ? "▲ " : n < 0 ? "▼ " : "");
const color = n => n > 0 ? "sube" : n < 0 ? "baja" : "";
const dia = d => { const [a, m, n] = d.split("-").map(Number); return `${n}/${m}` + (a !== new Date().getFullYear() ? "/" + a : ""); };
const quePasa = x => [sinBA(x.s), x.cotiza, x.compra ? "en tu portafolio" : ""].filter(Boolean).join(", ");

function armar() {
  const cab = crear("div", "cab-watch"), h = conTermino("h2", "", "Watch list", "watch-list"), estado = crear("p", "que-es-comparar", "Lo que elegís seguir, con el precio en vivo. Encabeza Qué se mueve y filtra la Agenda y las Noticias.");
  const barra = crear("div", "barra-watch"), g = crear("div", "grupo"), acciones = crear("div", "acciones-watch"), falla = crear("p", "falla"), aviso = crear("p", "deshacer"), avisos = crear("section", "avisos-w"), precios = crear("section", "precios-w"), lugar = crear("div");
  const busca = combo({id: "para-watch", texto: "Agregar por nombre o símbolo", etiqueta: "Agregar a la watch list", url: "/api/buscar?pais=watch",
    cerca: q => [...conocidas].filter(([s, [n]]) => coincide(q)([s, n])).slice(0, 5).map(([s, [n, r]]) => ({s, nombre: n, bolsa: paises[r]?.nombre || "", local: true})),
    vacio: () => "No aparece. Probá con el nombre en inglés o el símbolo.", alElegir: x => { sacados = null; watchList.cambiar({agregar: [[x.s, x.completo || x.nombre]]}); }});
  g.setAttribute("role", "group"); g.setAttribute("aria-label", "Ordenar");
  for (const [v, t] of ORDENES) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = v; b.onclick = () => { orden = v; guardar("watch-orden", v); pintar(); }; g.append(b); }
  falla.setAttribute("role", "alert"); aviso.setAttribute("role", "status"); cab.append(h, estado); barra.append(busca, g);
  const nota = crear("p", "aviso", "Lo que cargás en Portafolio entra solo, y se queda aunque después lo quites de ahí. El precio llega en vivo o con el atraso de cada bolsa; los futuros, con unos 10 minutos. El último año es de Yahoo Finance, y en lo que cotiza en Buenos Aires lo calcula Noobinal. No incluye dividendos y, en pesos, no descuenta la inflación. Los bonos argentinos van por cada 100 de deuda, y su último año ya cuenta lo que pagaron; el valor de los fondos argentinos sale una vez por día.");
  caja.replaceChildren(cab, avisos, barra, falla, aviso, lugar, acciones, precios, nota); nodos = {precios, g, acciones, falla, aviso, avisos, lugar, nota};
}
function pintar() {
  if (!nodos) armar();
  const lista = watchList.lista, n = nodos, extra = Object.fromEntries((info?.lista || []).map(x => [x.s, x]));
  n.falla.textContent = watchList.error || error; n.falla.hidden = !n.falla.textContent; n.g.hidden = lista.length < 2; n.nota.hidden = !lista.length;
  avisosWatch.pintar(n.avisos); avisosPrecio.pintar(n.precios);
  n.g.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === orden));
  n.aviso.hidden = !sacados;
  if (sacados && n.aviso.de !== sacados) { n.aviso.de = sacados; const b = crear("button", "enlace", "Deshacer"); b.type = "button"; b.onclick = () => { const l = sacados; sacados = null; watchList.cambiar({agregar: l, orden: l.orden}); }; n.aviso.replaceChildren(sacados.length > 1 ? `Quitaste ${sacados.length}. ` : `Quitaste ${sacados[0][1]}. `, b); }
  const faltan = Object.values(regiones).flat().filter(([s]) => !watchList.tiene(s)), accion = (t, f) => { const b = crear("button", "enlace", t); b.type = "button"; b.onclick = f; return b; };
  n.acciones.replaceChildren(...faltan.length && lista.length + faltan.length <= 200 ? [accion(`Agregar las ${faltan.length} empresas de tus columnas de Mercados`, () => { sacados = null; watchList.cambiar({agregar: faltan}); })] : [],
    ...lista.length > 1 ? [accion("Vaciar la lista", () => quitar(lista))] : []);
  if (!lista.length) { filas = []; n.lugar.replaceChildren(crear("p", "vacia", "Todavía no hay nada. Buscá arriba una empresa, un CEDEAR, un bono, un fondo, un índice, una cripto o un futuro. También podés tocar la estrella en cada ficha, y lo que cargues en Portafolio se agrega solo.")); return; }
  const ordenada = [...lista];
  if (orden === "nombre") ordenada.sort((a, b) => a.nombre.localeCompare(b.nombre, "es")); if (orden === "pct") ordenada.sort((a, b) => (datos[b.s]?.pct ?? -999) - (datos[a.s]?.pct ?? -999));
  const foco = n.lugar.contains(document.activeElement) ? document.activeElement.dataset.foco : null;
  const cajaT = crear("div", "caja-tabla"), t = crear("table"), h = crear("tr"), th = crear("thead"), cuerpo = crear("tbody"); t.dataset.hoja = "Watch list";
  for (const [x, c, k] of [["Instrumento", ""], ["Precio", "n"], ["En el día", "n", "variacion"], ["En un año", "n", "variacion-anio"], ["Dentro del último año", "del-anio", "rango-anual"], ["Próximo balance", "", "balance"], ["", ""]]) { const e = x ? conTermino("th", c, x, k) : crear("th"); e.scope = "col"; if (!x) e.append(crear("span", "solo-lector", "Quitar")); h.append(e); }
  filas = ordenada.map(x => fila({...extra[x.s], ...x}, !!extra[x.s] || !!info?.falla)); cuerpo.append(...filas.map(f => f.tr)); th.append(h); t.append(th, cuerpo); cajaT.append(t); n.lugar.replaceChildren(cajaT); filas.forEach(precio);
  if (foco) [...n.lugar.querySelectorAll("[data-foco]")].find(e => e.dataset.foco === foco)?.focus({preventScroll: true});
}
function fila(x, listo) {
  const tr = crear("tr"), td = c => { const e = crear("td", c); tr.append(e); return e; }, quien = td("empresa"), a = crear("a", "", x.nombre);
  a.href = irA(x.s); a.dataset.foco = "v" + x.s; quien.append(a, crear("small", "", quePasa(x)));
  const f = {x, tr, p: td("n"), v: td("n"), anual: td("n"), rango: td("del-anio")}, b = td("balance-w"), q = td("acciones"), s = crear("button", "enlace", "Quitar");
  if (!listo) f.anual.append(crear("small", "", "buscando…"));
  else if (x.anual != null) { f.anual.className += " " + color(x.anual); f.anual.append(flecha(x.anual), signo(x.anual)); } else f.anual.append(crear("small", "", "sin datos"));
  if (x.balance) b.append(crear("span", "", dia(x.balance.dia)), crear("small", "", x.balance.firme ? "confirmado" : "fecha estimada"));
  s.type = "button"; s.dataset.foco = "q" + x.s; s.setAttribute("aria-label", "Quitar " + x.nombre + " de la watch list"); s.onclick = () => quitar([x]); q.append(s); return f;
}
async function quitar(l) { const antes = Object.assign(l.map(x => [x.s, x.nombre]), {orden: watchList.lista.map(x => x.s)}); if (await watchList.cambiar({quitar: l.map(x => x.s), exacto: true})) { sacados = antes; pintar(); nodos.aviso.querySelector("button").focus({preventScroll: true}); } }
function precio(f) {
  const {x} = f, d = datos[x.s];
  if (d?.p == null) { f.p.replaceChildren(crear("small", "", d?.falta || "buscando…")); f.v.replaceChildren(); f.rango.replaceChildren(); return; }
  const m = enPuntos(x) ? "" : (MONEDA[d.moneda] || d.moneda || "") + " ", dec = SIN_CENTAVOS.includes(d.moneda) ? 0 : 2, chico = d.p < 10 && !enPuntos(x) && (x.s.endsWith("=F") || esFci(x.s)) ? 4 : 2, pct = d.pct ?? 0;
  const pr = crear("strong"); pr.append(...mover.viva("watch " + x.s, m + num(d.p, dec, chico)));
  f.p.replaceChildren(pr, crear("small", "", d.nota ?? (d.estado === "REGULAR" ? "" : "mercado cerrado")), ...nocheEnTabla(d, "watch"));
  f.v.className = "n " + color(pct); f.v.replaceChildren(flecha(pct), signo(pct));
  if (x.min == null) { f.rango.replaceChildren(); return; }
  const alto = Math.max(x.max, d.p), bajo = Math.min(x.min, d.p), via = crear("div", "via-w"), punto = crear("i"), cae = (1 - d.p / alto) * 100;
  punto.style.left = (alto > bajo ? (d.p - bajo) / (alto - bajo) * 100 : 50) + "%"; via.append(punto);
  f.rango.replaceChildren(via, crear("small", "", cae < .5 ? "en su máximo" : `${num(cae, 0, 0)}% debajo del máximo`));
}
document.addEventListener("precio", e => { if (abierta && !explica.apretado()) for (const f of filas) if (f.x.s === e.detail.s) precio(f); });

async function vuelta() {
  clearTimeout(reloj); const mio = ++turno;
  try { const r = await fetch("/api/watch?detalle=1"), d = await r.json(); if (!r.ok) throw 0; if (mio !== turno) return; error = d.falla ? "Yahoo no respondió: faltan los datos del último año. Se vuelve a intentar solo" : ""; info = d; }
  catch { if (mio !== turno) return; error = SIN_HUD; }
  if (!abierta) return;
  if (!explica.apretado()) pintar(); reloj = setTimeout(vuelta, error ? 10000 : info.balances ? 60000 : 5000);
}
document.addEventListener("avisos", () => { if (abierta && !explica.apretado()) avisosWatch.pintar(nodos.avisos); });
document.addEventListener("watch-list", () => { if (abierta) { pintar(); vuelta(); } });
return ver => { if (ver === abierta) return; abierta = ver; caja.hidden = !ver; clearTimeout(reloj); turno++; avisosWatch.mirar(ver); if (ver) { sacados = null; pintar(); vuelta(); } };
})();
