// Dividendos (dividendos.py): cuánto te pagó lo que tenés en Portafolio, y la historia de pagos de cada empresa, en su ficha.
const DIV = (() => {
  const dia = (f, op = {day: "numeric", month: "numeric", year: "numeric"}) => new Date(f + "T12:00:00Z").toLocaleDateString("es-AR", {timeZone: "UTC", ...op});
  const usd = n => "US$\u00a0" + num(n, n >= 1000 ? 0 : 2, n >= 1000 ? 0 : 2), pc = n => num(n, 1, 1) + "%";
  const monto = (n, m) => (MONEDA[m] || m) + "\u00a0" + num(n, 2, n < 1 ? 4 : 2);
  const juntar = l => l.length < 2 ? l[0] : l.slice(0, -1).join(", ") + (/^h?i[^ae]/i.test(l.at(-1)) ? " e " : " y ") + l.at(-1);
  const tabla = (cabeza, filas, clase = "") => {
    const t = crear("table", clase), c = crear("thead"), r = crear("tr"), b = crear("tbody"), caja = crear("div", "tabla");
    for (const [n, k] of cabeza) { const th = k ? conTermino("th", "", n, k) : crear("th", "", n); th.scope = "col"; r.append(th); } c.append(r);
    for (const f of filas) { const tr = crear("tr"); f.forEach((v, i) => { const e = crear(i ? "td" : "th"); if (!i) e.scope = "row"; e.append(...[v].flat()); tr.append(e); }); b.append(tr); }
    t.append(c, b); caja.append(t); return caja;
  };
  return {dia, usd, pc, monto, juntar, tabla};
})();

// ---------- en Portafolio ----------
const verDividendos = (() => {
const cont = $("#dividendos"), {dia, usd, pc, monto, juntar, tabla} = DIV, p = (t, c = "") => crear("p", c, t), fuerte = t => crear("strong", "", t);
let d = null, turno = 0, todos = false;

async function ver(si) {
  cont.hidden = !si; if (!si) { turno++; return; }
  const mio = ++turno; if (!d) armar(p("Buscando qué pagó cada una de tus empresas…", "cargando"));
  let r; try { const x = await fetch("/api/dividendos"); r = await x.json(); if (!x.ok) throw 0; } catch { r = null; }
  if (mio !== turno) return;
  if (r) { d = r; pintar(); return; }
  if (d) return; // queda el anterior
  const b = crear("button", "principal", "Reintentar"); b.onclick = () => ver(true);
  armar(p("No se pudieron traer los dividendos. Probá de nuevo en un rato.", "cargando"), b);
}
function armar(...partes) { const cab = crear("div", "cab-cartera"); cab.append(partesCartera("#dividendos"), conTermino("h2", "", "Dividendos de tu cartera", "dividendo")); cont.replaceChildren(cab, ...partes); }
const enlace = x => { const a = crear("a", "", x.n); a.href = "#" + encodeURIComponent(x.s); return a; };
const bloque = (t, k) => { const b = crear("section", "comparacion"); b.append(conTermino("h3", "", t, k)); return b; };

function pintar() {
  const aparte = d.aparte.length ? `Acá no van los bonos ni los fondos argentinos: ${juntar(d.aparte)}. Lo que pagó cada bono está en Mis compras.` : "";
  if (d.vacia && !d.sin_cantidad.length && aparte) { armar(p(aparte, "vacia")); return; }
  if (d.vacia) {
    const v = p(d.sin_cantidad.length ? "Para saber cuánto cobrás falta poner cuánto tenés de cada empresa. Agregá la cantidad en " : "Todavía no hay nada cargado. Primero anotá lo que tenés en ", "vacia"), a = crear("a", "", "Mis compras"); a.href = "#portafolio"; v.append(a, "."); armar(v); return;
  }
  const i = p("", "que-es-analisis"), rinde = d.valor ? d.anio / d.valor * 100 : 0;
  if (d.cobrado) i.append("Desde que compraste, tus empresas te pagaron cerca de ", fuerte(usd(d.cobrado)), d.cobrado_anio ? `, de los cuales ${usd(d.cobrado_anio)} fueron en los últimos doce meses. ` : ". ");
  else i.append(d.sin_fecha.length ? "No hay cobros para contar: poné la fecha en tus compras para saber qué te tocó. " : "Desde que compraste, ninguna de tus empresas pagó dividendos. ");
  if (d.anio) i.append("Si en el próximo año repiten lo del último, te tocarían unos ", fuerte(usd(d.anio)), `: el ${pc(rinde)} de lo que vale hoy lo que tenés.`);
  else if (d.cobrado) i.append("En el último año no pagaron.");
  const arriba = crear("div", "dos"), der = crear("div"); arriba.append(empresas(), der); der.append(viene());
  const nota = [d.sin_cantidad.length && `No se cuenta lo que no tiene cantidad: ${juntar(d.sin_cantidad)}.`, d.sin_fecha.length && d.cobrado && `Sin fecha de compra no se sabe qué te pagó ${juntar(d.sin_fecha)}.`, d.sin_datos.length && `No llegaron los datos de ${juntar(d.sin_datos)}.`,
    d.dudosos.length && `De ${juntar(d.dudosos)}, Yahoo informa pagos que no coinciden con sus propios precios: no los contamos. Fijate en tu cuenta.`, aparte].filter(Boolean).join(" ");
  armar(i, ...(nota ? [p(nota, "faltan")] : []), arriba, ...(d.cobros.length ? [cobros()] : []),
    p("Los montos son antes de impuestos y comisiones, así que en tu cuenta vas a ver menos: a los dividendos de empresas de Estados Unidos, por ejemplo, se les suele descontar el 30%. Los pesos se pasan al dólar CCL de cada día. Solo mira lo que cargaste en Mis compras. Una empresa puede bajar el dividendo o dejar de pagarlo: es informativo, no una recomendación de compra o venta.", "aviso"));
}
function empresas() {
  const b = bloque("Empresa por empresa"), pagan = d.empresas.filter(e => e.anio || e.cobrado), no = d.empresas.filter(e => !e.anio && !e.cobrado).map(e => e.n);
  if (pagan.length) b.append(tabla([["Empresa"], ["Te pagó", "dividendo-cobrado"], ["Próximo año", "dividendo-anual-estimado"], ["Rinde", "rinde-dividendo"]],
    pagan.map(e => [enlace(e), e.fecha || e.cobrado ? [usd(e.cobrado), crear("small", "", e.veces === 1 ? "1 pago" : `${e.veces} pagos`)] : "falta la fecha", e.anio ? usd(e.anio) : "—", e.anio && e.valor ? pc(e.anio / e.valor * 100) : "—"])));
  if (no.length) b.append(p(`${pagan.length ? "No pagaron" : "Ninguna pagó"} desde que las tenés ni en el último año${pagan.length ? `: ${juntar(no)}` : ""}. Muchas empresas prefieren usar esa plata para crecer.`, "aviso"));
  return b;
}
function viene() {
  const b = bloque("Lo que viene", "corte-dividendo"), l = crear("ul", "viene");
  if (!d.viene.length) { b.append(p("Ninguna de tus empresas tiene un pago anunciado. Suelen avisarlo unas semanas antes.")); return b; }
  for (const x of d.viene) {
    const li = crear("li"), t = crear("span", "", x.falta_corte ? `Para cobrarlo hay que tenerla antes del ${dia(x.corte, {day: "numeric", month: "long"})}.` : `El corte ya pasó: fue el ${dia(x.corte, {day: "numeric", month: "long"})}. Ya está sumado en lo que te pagó.`);
    if (x.pago) t.append(` La empresa paga el ${dia(x.pago, {day: "numeric", month: "long"})}.`); const cab = crear("div"); cab.append(enlace(x), ...(x.monto ? [crear("b", "", (x.falta_corte ? "cerca de " : "") + usd(x.monto))] : [])); li.append(cab, t); l.append(li);
  }
  b.append(l, p("A tu cuenta suele llegar unos días después, y a los CEDEAR, un poco más tarde.", "aviso")); return b;
}
function cobros() {
  const b = bloque("Lo que te pagaron", "corte-dividendo"), l = todos ? d.cobros : d.cobros.slice(0, 8);
  b.classList.add("cobros"); b.append(tabla([["Empresa"], ["Fecha de corte", "corte-dividendo"], ["Te tocó"], ["En dólares"]], l.map(c => [enlace(c), dia(c.dia), monto(c.propio, c.moneda), usd(c.usd)])));
  if (d.cobros.length > l.length) { const m = crear("button", "enlace", d.total_cobros > d.cobros.length ? `Ver los últimos ${d.cobros.length}` : `Ver los ${d.cobros.length}`); m.onclick = () => { todos = true; b.replaceWith(cobros()); }; b.append(m); }
  return b;
}
return ver;
})();

// ---------- en cada ficha ----------
const hojaDividendos = (() => {
const {dia, pc, monto, tabla} = DIV, p = (t, c = "") => crear("p", c, t), fuerte = t => crear("strong", "", t);
let guardada = null;
async function pintar(h, s, vive) {
  if (guardada?.s === s) { armar(h, guardada); return; }
  h.replaceChildren(p("Buscando los dividendos…", "cargando"));
  let d; try { const r = await fetch("/api/dividendos?s=" + encodeURIComponent(s)); d = await r.json(); if (!r.ok) throw 0; } catch { d = null; }
  if (!vive()) return;
  if (d) { guardada = d; armar(h, d); return; }
  const b = crear("button", "principal", "Reintentar"); b.onclick = () => pintar(h, s, vive); h.replaceChildren(p("No se pudieron traer los dividendos. Probá de nuevo en un rato.", "cargando"), b);
}
function armar(h, d) {
  const cedear = d.original !== d.s, m = d.moneda, ultimos = new Date().getFullYear() - 5, dudosos = d.dudosos.filter(x => +x[0].slice(0, 4) >= ultimos);
  const aviso = dudosos.length ? p(`Yahoo informa ${dudosos.length > 1 ? "pagos" : "un pago"} que no coincide${dudosos.length > 1 ? "n" : ""} con sus propios precios y no ${dudosos.length > 1 ? "los contamos" : "lo contamos"}: ${dudosos.map(x => `${monto(x[1], m)} el ${dia(x[0])}`).join(" y ")}.`, "chico") : null;
  if (!d.lista.length) { h.replaceChildren(p(`No pagó dividendos desde que hay datos, en ${d.desde}. Muchas empresas prefieren usar esa plata para crecer o para recomprar sus acciones.`), ...(aviso ? [aviso] : [])); return; }
  const r = d.ultimo / d.precio * 100, frase = p("", "frase-dividendo"), partes = [frase];
  if (d.ultimo) {
    frase.append("En los últimos doce meses pagó ", fuerte(`${monto(d.ultimo, m)} por acción`), d.pagos > 1 ? `, en ${d.pagos} pagos` : ", en un solo pago", ". Es el ", fuerte(pc(r)), ` de lo que cuesta hoy: con ${MONEDA[m] || m} 1.000 en acciones cobrarías unos ${MONEDA[m] || m} ${num(r * 10, 0, 0)} por año, si lo mantiene.`);
    if (d.anterior) { const c = (d.ultimo / d.anterior - 1) * 100; frase.append(Math.abs(c) < .5 ? " Es lo mismo que en los doce meses anteriores." : ` Es ${pc(Math.abs(c))} ${c > 0 ? "más" : "menos"} que en los doce meses anteriores${m === "ARS" ? ", en pesos y sin descontar la inflación" : ""}.`); }
  } else frase.append(dudosos.length ? "En los últimos doce meses no hay pagos confirmados." : "En los últimos doce meses no pagó dividendos.", ` El último que figura fue de ${monto(d.lista[0][1], m)} por acción, el ${dia(d.lista[0][0])}.`);
  if (aviso) partes.push(aviso);
  if (cedear) partes.push(p(d.ratio ? `Cada CEDEAR cobra una parte: ${d.ratio >= 1 ? `hacen falta ${num(d.ratio, 0, 2)} para formar una acción` : `cada uno equivale a ${num(1 / d.ratio, 0, 2)} acciones`}, así que en el último año le tocaron ${monto(d.ultimo / d.ratio, m)}.` : "Es un CEDEAR: cobra una parte de lo que paga la acción original, según su ratio.", "chico"));
  if (d.proximo) partes.push(p((d.proximo.falta_corte ? `Ya anunció el próximo: para cobrarlo hay que tenerla antes del ${dia(d.proximo.corte)}` : `El último corte fue el ${dia(d.proximo.corte)}`) + (d.proximo.pago ? `, y la empresa paga el ${dia(d.proximo.pago)}.` : "."), "chico"));
  const dos = crear("div", "dos"), izq = crear("section", "comparacion"), der = crear("section", "comparacion"), max = Math.max(...d.anios.map(a => a[1])), este = new Date().getFullYear(), cols = crear("ol", "barras-anio"), primero = este - d.seguidos + (d.anios.at(-1)[2] ? 1 : 0);
  izq.append(conTermino("h3", "", "Cuánto pagó cada año, por acción", "dividendo"));
  for (const [a, v, n] of d.anios) {
    const li = crear("li"), i = crear("i"); i.style.height = (max ? v / max * 164 : 0) + "px"; const caja = crear("div"); caja.append(crear("b", "", v ? num(v, v >= 100 ? 0 : 2, v >= 100 ? 0 : v < .1 ? 3 : 2) : "—"), i);
    li.append(caja, crear("span", "", String(a))); li.setAttribute("aria-label", `${a}: ${v ? `${monto(v, m)} en ${n} ${n === 1 ? "pago" : "pagos"}` : "no pagó"}`); cols.append(li);
  }
  izq.append(cols, p((d.seguidos > 1 ? `Pagó todos los años desde ${primero <= d.desde ? `que hay datos, en ${d.desde}` : primero}. ` : "") + (d.anios.at(-1)[2] ? `${este} puede no estar completo. ` : "") + `En ${MONEDA[m] || m}, corregido por las divisiones de acciones.`, "aviso"));
  der.append(conTermino("h3", "", "Últimos pagos", "corte-dividendo"), tabla([["Fecha de corte", "corte-dividendo"], ["Por acción"]], d.lista.slice(0, 8).map(([f, v]) => [dia(f), monto(v, m)])));
  if (max) dos.append(izq, der); else dos.append(der);
  h.replaceChildren(...partes, dos, p("Los montos son antes de impuestos y comisiones. Una empresa puede bajar el dividendo o dejar de pagarlo. Un porcentaje muy alto a veces aparece porque el precio se derrumbó. Fuente: Yahoo Finance.", "aviso"));
}
return {pintar};
})();
