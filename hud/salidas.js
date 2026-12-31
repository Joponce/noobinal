// Salidas a la bolsa (salidas.py): las empresas que empezaron a cotizar hace poco en Estados Unidos y las que vienen. partesAgenda arma las solapas que comparten Agenda y esta pantalla.
const verSalidas = (() => {
const cont = $("#salidas"), p = (t, c = "") => crear("p", c, t), {dia} = DIV;
let d = null, abierta = false, turno = 0, reloj = 0, orden = leer("salidas-orden", "dia"), todas = false;
const ORDENES = [["dia", "Más nuevas"], ["cap", "Más grandes"], ["cambio", "Las que más subieron"]], TOPE_S = 15;
const color = n => n > 0 ? "sube" : n < 0 ? "baja" : "", precio = (n, m) => (MONEDA[m] || m) + "\u00a0" + num(n);
const queHace = x => [RUBROS[x.industry] || SECTORES[x.sector] || x.industry, NOMBRE_PAIS[x.country] || x.country].filter(Boolean);
const cab = () => { const c = crear("div"); c.append(partesAgenda("#salidas"), conTermino("h2", "", "Salidas a la bolsa", "salida-bolsa"), p("Las empresas que empezaron a cotizar hace poco en Estados Unidos, y las que están por hacerlo.", "que-es-comparar")); return c; };

function pintar(mueve) {
  if (explica.apretado()) return;
  const v = crear("section"), s = crear("section"), l = crear("ul", "salen"), g = crear("div", "grupo"), bar = crear("div", "barraop"); v.append(crear("h3", "", "Por salir"));
  if (d.vienen.length) { for (const x of d.vienen) { const li = crear("li"), q = crear("div"), hace = queHace(x), rango = x.de && x.a ? `entre US$ ${num(x.de)} y US$ ${num(x.a)}` : x.precio ? `a US$ ${num(x.precio)}` : ""; q.append(crear("strong", "", x.nombre), crear("small", "", [x.s, x.bolsa, ...hace].filter(Boolean).join(", "))); li.append(q, crear("span", "", dia(x.dia, {weekday: "long", day: "numeric", month: "long"}).replace(",", "") + (rango ? ", " + rango : ""))); l.append(li); } v.append(l, p("La fecha puede cambiar o cancelarse: muchas empresas la confirman uno o dos días antes, así que esta lista suele ser corta.", "aviso")); }
  else v.append(p("No hay ninguna confirmada. Las empresas suelen confirmar la fecha uno o dos días antes, así que esta lista se llena sobre la hora."));
  const con = d.salieron.filter(x => x.cambio != null), suben = con.filter(x => x.cambio > 0).length, r = [...d.salieron];
  if (orden === "cap") r.sort((a, b) => b.cap - a.cap); if (orden === "cambio") r.sort((a, b) => (b.cambio ?? -999) - (a.cambio ?? -999));
  g.setAttribute("role", "group"); g.setAttribute("aria-label", "Ordenar"); for (const [k, t] of ORDENES) { const b = crear("button", "", t); b.type = "button"; b.setAttribute("aria-pressed", k === orden); b.onclick = () => { orden = k; guardar("salidas-orden", k); pintar(true); cont.querySelector(".grupo [aria-pressed=true]").focus({preventScroll: true}); }; g.append(b); }
  bar.append(crear("h3", "", "Salieron en los últimos tres meses"), ...(r.length > 1 ? [g] : [])); s.append(bar);
  if (!r.length) s.append(p("No encontramos ninguna en este período."));
  else {
    if (con.length > 4) s.append(p(`De ${con.length}, ${suben} ${suben === 1 ? "vale" : "valen"} hoy más que al cierre de su primer día y ${con.length - suben}, menos. Una empresa recién salida se mueve mucho y tiene poca historia para mirar.`));
    const antes = mueve ? mover.lugares(cont.querySelectorAll(".tabla-salidas tbody tr")) : null, ver = todas ? r : r.slice(0, TOPE_S), T = ["", "", "Salió", "Primer día", "Ahora", "Desde entonces", "Vale"];
    const armada = ver => DIV.tabla([["Empresa"], ["Qué hace"], ["Salió"], ["Cierre del primer día", "primer-dia"], ["Ahora"], ["Desde el primer día", "primer-dia"], ["Vale en total", "Valor de mercado"]], ver.map(x => {
      const a = crear("a", "", nombreCorto(x.nombre)), [que, pais] = queHace(x); a.href = "#" + encodeURIComponent(x.s);
      return [[a, crear("small", "", x.s + (x.bolsa ? ", " + x.bolsa : ""))], que ? [que, ...(pais ? [crear("small", "", pais)] : [])] : "—", dia(x.dia), x.primero ? [precio(x.primero, x.moneda), ...(x.precio ? [crear("small", "", "salió a " + precio(x.precio, x.moneda))] : [])] : "—", x.p ? precio(x.p, x.moneda) : "—", x.cambio == null ? "—" : crear("span", color(x.cambio), signo(x.cambio)), plataGrande(x.cap, x.moneda)]; }), "tabla-salidas"), t = armada(ver); tablasCompletas.salidas = () => { const x = armada(r).firstChild; x.dataset.hoja = "Salidas a la bolsa"; return [x]; };
    t.querySelectorAll("tbody tr").forEach((f, i) => { f.dataset.id = ver[i].s; [...f.children].forEach((c, j) => { if (T[j]) c.dataset.t = T[j]; }); }); s.append(t);
    if (r.length > ver.length) { const m = crear("button", "enlace", `Ver las ${r.length}`); m.type = "button"; m.onclick = () => { todas = true; pintar(); }; s.append(m); }
    cont.replaceChildren(cab(), v, s, nota()); if (antes) mover.filtrar(cont.querySelectorAll(".tabla-salidas tbody tr"), antes); return;
  }
  cont.replaceChildren(cab(), v, s, nota());
}
const nota = () => p(`Solo bolsas de Estados Unidos. No se muestran los fondos, las empresas que solo cambian de bolsa${d.vacias ? ` ni las ${d.vacias} sociedades vacías que juntan plata para comprar otra empresa (se llaman SPAC)` : ""}. Puede aparecer alguna que se separó de otra o que venía de un mercado más chico, porque Yahoo no lo aclara. Fuente: Yahoo Finance. Es informativo, no una recomendación de compra o venta.`, "aviso");
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno; let r, falla;
  try { const q = await fetch("/api/salidas"); r = await q.json(); if (!q.ok) { r = null; falla = "Yahoo no respondió. Se vuelve a intentar solo."; } } catch { r = null; falla = SIN_HUD + "."; }
  if (mio !== turno || !abierta) return; if (r) { d = r; pintar(); } else if (!d) cont.replaceChildren(cab(), p(falla, "cargando")); reloj = setTimeout(vuelta, r ? 1800000 : 20000);
}
return si => { if (si === abierta) return; abierta = si; cont.hidden = !si; clearTimeout(reloj); turno++; if (!si) return; if (d) pintar(); else cont.replaceChildren(cab(), p("Buscando las salidas. La primera vez tarda unos segundos…", "cargando")); vuelta(); };
})();
