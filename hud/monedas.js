// Monedas del mundo (monedas.py): un conversor, cuánto se movió cada una contra el dólar y las principales cruzadas entre sí. Comparte la sección con Economía por país y Bonos.
const verMonedas = (() => {
const cont = $("#monedas"), p = (t, c = "") => crear("p", c, t);
const PLAZOS = [["hoy", "Hoy"], ["semana", "Una semana"], ["mes", "Un mes"], ["anio", "Un año"]], CRUCE = ["USD", "EUR", "BRL", "ARS", "UYU", "CLP", "GBP", "JPY", "CNY"], CASAS = ["oficial", "bolsa", "contadoconliqui", "blue", "tarjeta"];
let d = null, abierta = false, reloj = 0, turno = 0, falla = "", nodos = null, plazo = leer("monedas-plazo", "mes"), de = leer("monedas-de", "BRL"), a = leer("monedas-a", "ARS"), monto = leer("monedas-monto", "100"), casa = leer("monedas-casa", "oficial");
const tasa = n => n >= 1000 ? num(n, 0, 0) : n >= 100 ? num(n, 1, 1) : n >= 1 ? num(n, 2, 2) : n.toLocaleString("es-AR", {maximumSignificantDigits: 3, minimumSignificantDigits: 2});
const nombres = () => Object.fromEntries(Object.values(d.lista).flat().map(([c, n, x]) => [c, [n, x]]));
const pesos = () => dolares.find(x => x.casa === casa)?.venta; // el dólar elegido, en la fuente de la pantalla de Mercados
const x = c => c === "ARS" && pesos() || d.monedas.find(m => m.c === c)?.x; // cuántas se dan por un dólar

function armar() {
  const cab = crear("div", "cab-monedas"), form = crear("div", "suponer cambio-m"), sal = p("", "sale-cambio"), g = crear("div", "grupo"), izq = crear("section"), der = crear("section"), inp = crear("input"); sal.setAttribute("aria-live", "polite");
  cab.append(partesEconomia("#monedas"), conTermino("h2", "", "Monedas del mundo", "monedas"), p("Pasá de una moneda a otra y mirá cuáles ganaron o perdieron valor contra el dólar.", "que-es-comparar"));
  const campo = (t, e) => { const l = crear("label", "campo"); l.append(crear("span", "", t), e); return l; };
  const elegir = (v, cambia) => { const s = crear("select", "elige-moneda"); for (const [r, l] of Object.entries(d.lista)) { const o = crear("optgroup"); o.label = r; for (const [c, n, q] of l) if (d.monedas.some(m => m.c === c)) { const k = crear("option", "", `${n} (${c})`); k.value = c; k.selected = c === v; o.append(k); } s.append(o); } s.onchange = () => cambia(s.value); return s; };
  inp.inputMode = "decimal"; inp.autocomplete = "off"; inp.value = monto; inp.oninput = () => { monto = inp.value; guardar("monedas-monto", monto); cuenta(); };
  const sDe = elegir(de, v => { de = v; guardar("monedas-de", v); cuenta(); }), sA = elegir(a, v => { a = v; guardar("monedas-a", v); cuenta(); }), dar = crear("button", "enlace", "Dar vuelta"), sCasa = crear("select", "elige-moneda");
  dar.type = "button"; dar.onclick = () => { [de, a] = [a, de]; guardar("monedas-de", de); guardar("monedas-a", a); sDe.value = de; sA.value = a; cuenta(); };
  for (const c of CASAS) { const o = crear("option", "", c === "oficial" ? "Oficial" : DOLARES[c][0]); o.value = c; o.selected = c === casa; sCasa.append(o); }
  sCasa.onchange = () => { casa = sCasa.value; guardar("monedas-casa", casa); cuenta(); cruzar(); };
  const cCasa = campo("Pesos argentinos al dólar", sCasa); form.append(campo("Monto", inp), campo("De", sDe), campo("A", sA), dar, cCasa, sal);
  g.setAttribute("role", "group"); g.setAttribute("aria-label", "Período"); for (const [k, t] of PLAZOS) { const b = crear("button", "", t); b.type = "button"; b.dataset.v = k; b.onclick = () => { plazo = k; guardar("monedas-plazo", k); lista(true); }; g.append(b); }
  const tl = crear("div"), tc = crear("div"), bar = crear("div", "barraop"), dos = crear("div", "dos-monedas"), frase = p(""); bar.append(conTermino("h3", "", "Contra el dólar", "moneda-dolar"), g); izq.append(bar, frase, tl); der.append(conTermino("h3", "", "Las principales, todas contra todas", "cruce-monedas"), p("Cada fila dice cuánto vale una unidad de esa moneda en las de arriba."), tc); dos.append(izq, der);
  cont.replaceChildren(cab, form, dos, p("Son precios de referencia entre bancos: una casa de cambio o una tarjeta cobran más. En algunos países, el cambio que consigue la gente es otro. Fuentes: Yahoo Finance para el precio de ahora; Banco Central de la República Argentina y Banco Central Europeo para los cambios de una semana, un mes y un año; dolarapi para los dólares argentinos. Es informativo, no una recomendación de compra o venta.", "aviso"));
  nodos = {sal, tl, tc, g, cCasa, frase};
}
function cuenta() {
  const n = leerNumero(monto), N = nombres(), s = nodos.sal, xd = x(de), xa = x(a); if (!xd || !xa) { s.textContent = "Falta el precio de una de las dos."; return; }
  if (!(n > 0)) { s.textContent = "Escribí un monto."; return; }
  const r = n / xd * xa; const cu = s.querySelector("strong") || crear("strong"); mover.rodar(cu, `${num(r, 2, r < 1 ? 5 : 2)} ${a}`); s.replaceChildren(cu, crear("span", "", `1 ${de} son ${tasa(xa / xd)} ${a}, y 1 ${a}, ${tasa(xd / xa)} ${de}` + ([de, a].includes("ARS") ? `. Con el dólar ${DOLARES[casa][0].replace(/^[A-Z](?=[a-z])/, x => x.toLowerCase())}` : "")));
}
const color = n => n > 0 ? "sube" : n < 0 ? "baja" : "";
function lista(mueve) {
  const N = nombres(), l = d.monedas.filter(m => m.c !== "USD"), con = l.filter(m => m[plazo] != null).sort((p, q) => q[plazo] - p[plazo]), sin = l.filter(m => m[plazo] == null), tope = Math.max(...con.map(m => Math.min(Math.abs(m[plazo]), 20)), .5);
  nodos.g.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === plazo)); if (explica.apretado()) return;
  const ganan = con.filter(m => m[plazo] > .005).length; nodos.frase.textContent = con.length ? `${{hoy: "Hoy", semana: "En una semana", mes: "En un mes", anio: "En un año"}[plazo]}, ${ganan} de ${con.length} ganaron valor contra el dólar. La que más ganó: ${N[con[0].c][0].toLowerCase()}, ${signo(con[0][plazo])}. La que más perdió: ${N[con.at(-1).c][0].toLowerCase()}, ${signo(con.at(-1)[plazo])}.` : "Todavía no llegaron los cambios de ese período.";
  const antes = mueve ? mover.lugares(nodos.tl.querySelectorAll("tbody tr")) : null, t = DIV.tabla([["Moneda"], ["Por un dólar", "moneda-dolar"], [PLAZOS.find(z => z[0] === plazo)[1], "moneda-dolar"], [""]], [...con, ...sin].map(m => {
    const v = m[plazo], b = crear("span", "barra-m " + color(v)), i = crear("i"); if (v != null) { i.style.width = Math.min(Math.abs(v), tope) / tope * 50 + "%"; b.append(i); } b.setAttribute("aria-hidden", "true");
    return [[N[m.c][0], crear("small", "", N[m.c][1] + (m.c === "ARS" ? ", oficial" : ""))], tasa(m.x), v == null ? crear("span", "igual-m", "sin datos") : crear("span", color(v), signo(v)), b]; }), "tabla-monedas");
  t.querySelectorAll("tbody tr").forEach((r, i) => { r.dataset.id = [...con, ...sin][i].c; }); nodos.tl.replaceChildren(t); if (antes) mover.filtrar(t.querySelectorAll("tbody tr"), antes);
}
function cruzar() {
  if (explica.apretado()) return; const N = nombres(), hay = CRUCE.filter(x);
  nodos.tc.replaceChildren(DIV.tabla([["Una unidad de"], ...hay.map(c => [c])], hay.map(f => [[N[f][0], crear("small", "", f)], ...hay.map(c => f === c ? crear("span", "igual-m", "1") : tasa(x(c) / x(f)))]), "tabla-cruce"));
}
async function vuelta() {
  clearTimeout(reloj); const mio = ++turno; let r;
  try { const q = await fetch("/api/monedas"); r = await q.json(); if (!q.ok) throw new Error("Yahoo no respondió"); falla = ""; } catch (e) { r = null; falla = e.message === "Yahoo no respondió" ? "Yahoo no respondió. Se vuelve a intentar solo." : SIN_HUD + "."; }
  if (mio !== turno || !abierta) return;
  if (r) { const primera = !d; d = r; if (primera || !nodos) armar(); cuenta(); lista(); cruzar(); }
  else if (!d) cont.replaceChildren(partesEconomia("#monedas"), p(falla, "cargando"));
  reloj = setTimeout(vuelta, r ? 60000 : 15000);
}
return si => { if (si === abierta) return; abierta = si; cont.hidden = !si; clearTimeout(reloj); turno++; if (!si) return; if (!d) cont.replaceChildren(partesEconomia("#monedas"), p("Buscando las monedas…", "cargando")); vuelta(); };
})();
