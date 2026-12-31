// ¿Y si hubiera invertido? (invertido.py): cuánto valdría hoy una plata puesta en una empresa hace un tiempo, con dividendos, contra el S&P 500. Mira para atrás: no recomienda nada.
const {verInvertido, suponerCon} = (() => {
const cont = $("#invertido"), {dia, juntar} = DIV, p = (t, c = "") => crear("p", c, t), fuerte = t => crear("strong", "", t), pc = n => num(Math.abs(n), Math.abs(n) >= 100 ? 0 : 1, Math.abs(n) >= 100 ? 0 : 1) + "%";
const cambio = n => Math.abs(n) >= 100 ? (n > 0 ? "+" : "−") + num(Math.abs(n), 0, 0) + "%" : signo(n);
const iso = d => d.toLocaleDateString("en-CA", {timeZone: "America/Argentina/Buenos_Aires"}), haceAnios = n => { const d = new Date(); d.setFullYear(d.getFullYear() - n); return iso(d); };
const guardado = (() => { try { return JSON.parse(leer("invertido", "")) || {}; } catch { return {}; } })();
const f = {empresa: guardado.empresa || null, monto: guardado.monto || "1.000", moneda: guardado.moneda || "USD", fecha: guardado.fecha || haceAnios(10)};
const plata = n => (f.moneda === "ARS" ? "$\u00a0" : "US$\u00a0") + num(n, 0, 0), usd = n => "US$\u00a0" + num(n, 0, 0);
let d = null, turno = 0, falla = "", espera = 0;
const recordar = () => guardar("invertido", JSON.stringify(f));

function ver(si) { cont.hidden = !si; if (!si) { turno++; return; } armar(); if (f.empresa) calcular(); }
function suponerCon(x) { f.empresa = x; d = null; recordar(); }

function armar() {
  const cab = crear("div", "cab-comparar"), form = crear("div", "suponer"), sal = crear("div", "resultado-inv"); sal.setAttribute("aria-live", "polite");
  cab.append(partesComparar("#invertido"), conTermino("h2", "", "¿Y si hubiera invertido?", "invertido"), p("Elegí una empresa, un monto y una fecha, y mirá cuánto tendrías hoy contando los dividendos.", "que-es-comparar"));
  const quien = crear("div", "campo"), cuanto = crear("div", "campo"), cuando = crear("label", "campo"); quien.append(crear("span", "", "Empresa, CEDEAR o fondo"));
  if (f.empresa) {
    const c = crear("div", "elegida"), o = crear("button", "enlace", "Cambiar"); o.onclick = () => { f.empresa = null; d = null; falla = ""; turno++; armar(); cont.querySelector(".suponer input").focus(); };
    c.append(crear("strong", "", f.empresa.nombre), crear("small", "", f.empresa.s.replace(/\.BA$/, "")), o); quien.append(c);
  } else quien.append(combo({id: "para-suponer", texto: "Buscar por nombre o símbolo", etiqueta: "Empresa, CEDEAR o fondo", url: "/api/buscar?pais=cartera",
    cerca: q => [...conocidas].filter(([s, [n]]) => coincide(q)([s, n])).slice(0, 4).map(([s, [n, r]]) => ({s, nombre: n, bolsa: paises[r]?.nombre || "", local: true})),
    vacio: () => "No aparece. Probá con el nombre en inglés o el símbolo.", alElegir: x => { f.empresa = {s: x.s, nombre: x.nombre}; d = null; recordar(); armar(); calcular(); }}));
  const plataCaja = crear("div", "plata"), g = crear("div", "grupo"), inp = crear("input"); inp.inputMode = "decimal"; inp.autocomplete = "off"; inp.value = f.monto; inp.setAttribute("aria-label", "Monto"); g.setAttribute("role", "group"); g.setAttribute("aria-label", "Moneda");
  for (const [k, t] of [["USD", "US$"], ["ARS", "$"]]) { const b = crear("button", "", t); b.setAttribute("aria-label", k === "USD" ? "En dólares" : "En pesos"); b.setAttribute("aria-pressed", k === f.moneda);
    b.onclick = () => { if (k === f.moneda) return; if (["1.000", "100.000"].includes(f.monto)) inp.value = f.monto = k === "ARS" ? "100.000" : "1.000"; f.moneda = k; d = null; recordar(); g.querySelectorAll("button").forEach(z => z.setAttribute("aria-pressed", z === b)); calcular(); }; g.append(b); }
  inp.oninput = () => { f.monto = inp.value; recordar(); clearTimeout(espera); espera = setTimeout(calcular, 400); };
  plataCaja.append(g, inp); cuanto.append(crear("span", "", "Cuánta plata"), plataCaja);
  const fe = crear("input"); fe.type = "date"; fe.min = "1970-01-01"; fe.max = iso(new Date(Date.now() - 8 * 864e5)); fe.value = f.fecha; cuando.append(crear("span", "", "Cuándo"), fe);
  fe.oninput = () => { if (fe.value.length !== 10 || fe.value < fe.min) return; f.fecha = fe.value; recordar(); clearTimeout(espera); espera = setTimeout(calcular, 400); };
  const at = crear("div", "plazos"); at.append("Hace"); for (const n of [1, 3, 5, 10, 20]) { const b = crear("button", "enlace", n === 1 ? "1 año" : n + " años"); b.onclick = () => { fe.value = f.fecha = haceAnios(n); recordar(); calcular(); }; at.append(b); }
  form.append(quien, cuanto, cuando, at);
  cont.replaceChildren(cab, form, sal, p("Es fácil acertar mirando para atrás: ya sabemos cuáles ganaron, y las que quebraron no aparecen en el buscador. Lo que pasó puede no repetirse. No cuenta comisiones ni impuestos. Es informativo, no una recomendación de compra o venta.", "aviso"));
  mostrar();
}
async function calcular() {
  clearTimeout(espera); if (!f.empresa) return; const n = leerNumero(f.monto), sal = cont.querySelector(".resultado-inv"), mio = ++turno;
  if (!(n > 0)) { falla = "Poné un monto mayor que cero."; d = null; mostrar(); return; }
  if (d) sal.classList.add("espera"); else sal.replaceChildren(p("Haciendo la cuenta…", "cargando"));
  let r, m = ""; try { const x = await fetch(`/api/invertido?s=${encodeURIComponent(f.empresa.s)}&f=${f.fecha}&n=${n}&m=${f.moneda}`); r = await x.json(); if (!x.ok) { m = x.status === 404 ? r.error + "." : "No se pudieron traer los precios. Probá de nuevo en un rato."; r = null; } } catch { r = null; m = SIN_HUD + "."; }
  if (mio !== turno) return; d = r && {...r, monto: n}; falla = m; mostrar();
}
function mostrar() {
  const sal = cont.querySelector(".resultado-inv"); if (!sal) return; sal.classList.remove("espera");
  if (falla && !d) { sal.replaceChildren(p(falla, "cargando")); return; }
  if (!d) { sal.replaceChildren(...(f.empresa ? [] : [p("Todavía no elegiste ninguna empresa.", "vacia")])); return; }
  const nombre = f.empresa.nombre.replace(/ \(CEDEAR\)$/, ""), g = (d.total / d.monto - 1) * 100, i = p("", "que-es-analisis"), l = crear("div", "lienzo");
  i.append(`Si el ${dia(d.compra, {day: "numeric", month: "long", year: "numeric"})} ponías ${plata(d.monto)} en ${nombre}, hoy tendrías `, fuerte(plata(d.total)), ` (${cambio(g)}). `);
  if (d.sp != null) { const x = d.total / d.sp - 1; i.append("En el S&P 500 tendrías ", fuerte(plata(d.sp)), Math.abs(x) < .02 ? ": casi lo mismo. " : x > 0 ? ": te habría ido mejor con la empresa. " : ": te habría ido mejor con el índice. "); }
  if (d.inflacion) i.append(d.total >= d.inflacion ? "Le habrías ganado a la inflación: " : "Habrías perdido contra la inflación: ", `para comprar lo mismo que entonces hacen falta ${plata(d.inflacion)}.`);
  const c = d.caida, q = c && -c.pct, notas = [];
  const camino = c && q >= 5 ? p(`En el camino hubo que aguantar: entre el ${dia(c.desde)} y el ${dia(c.hasta)} llegó a caer ${pc(q)}` + (c.vuelta ? `, y tardó hasta el ${dia(c.vuelta)} en recuperarse.` : ", y todavía no se recuperó.") + (f.moneda === "ARS" ? " Medido en pesos." : ""), "camino") : null;
  const series = [[nombre, 1, "var(--serie1)"], ...(d.sp != null ? [["S&P 500", 2, "var(--serie2)", "sp500-dividendos"]] : []), ...(d.inflacion ? [["Para empatarle a la inflación", 4, "var(--serie3)", "inflacion-pais"]] : []), ["Lo que pusiste", 3, "var(--medio)", null, true]];
  const filas = [[nombre, d.total, d.anual], ...(d.sp != null ? [["S&P 500", d.sp]] : []), ...(d.inflacion ? [["Inflación", d.inflacion]] : [])], anios = (Date.parse(d.hoy) - Date.parse(d.compra)) / 864e5 / 365.25;
  const t = DIV.tabla([[""], ["Tendrías hoy"], ["Cambió"], ...(anios >= 1 ? [["Por año", "por-anio"]] : [])], filas.map(([n, v]) => [n, plata(v), cambio((v / d.monto - 1) * 100), ...(anios >= 1 ? [signo(((v / d.monto) ** (1 / anios) - 1) * 100)] : [])]));
  if (d.pagos) notas.push(`De lo de ${nombre}, ${plata(d.total - d.sin)} vienen de haber usado ${d.pagos === 1 ? "el dividendo" : `los ${d.pagos} dividendos`} para comprar más.`); else notas.push(`${nombre} no pagó dividendos en ese tiempo.`);
  if (d.usd) notas.push(`En dólares CCL, pusiste ${usd(d.usd[0])} y hoy serían ${usd(d.usd[1])}.`);
  if (d.dudosos) notas.push("Yahoo informa algún dividendo que no coincide con sus propios precios: no lo contamos.");
  if (d.sp == null) notas.push("Del S&P 500 con dividendos hay datos desde 1988: por eso no se compara.");
  if (d.cedear) notas.push("Un CEDEAR sigue a la acción original, así que la cuenta se hace con ella y el dólar CCL.");
  if (d.inflacion_al) notas.push(`La inflación llega hasta ${dia(d.inflacion_al, {month: "long", year: "numeric"})}, el último mes publicado.`);
  sal.replaceChildren(i, ...(camino ? [camino] : []), l, t, p(notas.join(" "), "aviso")); dibujar(series);
  redibujar = () => dibujar(series);
}
let redibujar = null, ancho = 0;
function dibujar(series) { const l = cont.querySelector(".lienzo"); if (l && d) graficoLineas(l, {filas: d.marcha, series, fecha: q => dia(q), corta: q => dia(q, {month: "short", year: "2-digit"}), numero: v => num(v, 0, 0), alto: innerWidth < 700 ? 220 : 300, descripcion: `Desde el ${dia(d.compra)}, ${plata(d.monto)} en ${f.empresa.nombre} llegaron a ${plata(d.total)}`}); }
new ResizeObserver(() => { const l = cont.querySelector(".lienzo"); if (l && d && redibujar && l.clientWidth && Math.abs(l.clientWidth - ancho) > 4) { ancho = l.clientWidth; redibujar(); } }).observe(cont);
return {verInvertido: ver, suponerCon};
})();
