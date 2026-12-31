// Ratios de una empresa: cómo se escriben, qué significa cada uno y la solapa de la ficha. La lista está en ratios.json y los números salen de ratios.py.
const hojaRatios = (() => {
let lista = null;
const traer = async url => { const r = await fetch(url), d = await r.json(); if (!r.ok) throw new Error(d.error || "No se pudo cargar"); return d; };
const catalogo = async () => lista ??= await traer("/ratios.json");
const menos = (n, dec) => (n < 0 && Math.abs(n) >= .5 / 10 ** dec ? "−" : "") + num(Math.abs(n), dec, dec);

function escribir(r, v, moneda) {
  const a = Math.abs(v);
  if (r.f === "%") return menos(v, a >= 1000 ? 0 : 1) + "%";
  if (r.f === "x") return menos(v, a >= 100 ? 0 : a >= 10 ? 1 : 2);
  if (r.f === "d") return menos(v, 0) + (Math.round(a) === 1 ? " día" : " días");
  if (r.f === "p") return (MONEDA[moneda] || moneda) + " " + menos(v, a >= 1000 ? 0 : 2);
  return r.k === "piotroski" ? num(v, 0, 1) + " de 9" : menos(v, 1);
}
const MOTIVO = {falta: ["—", "Falta algún dato para calcularlo"], perdida: ["Pierde", "Hay una pérdida de por medio y el número no significaría nada"], negativo: ["Negativo", "El patrimonio es negativo: la empresa debe más de lo que tiene en sus libros"],
  inflacion: ["Inflación", "Yahoo mezcla años ajustados por inflación con otros que no"], banco: ["No se usa", "En los bancos y aseguradoras no se mide así"], no: ["—", "Es un ratio propio de los bancos"], sin_deuda: ["Sin deuda", "No tiene deuda, o casi"],
  raro: ["—", "La cuenta da un número sin sentido en esta empresa"], salto: ["—", "La ganancia esperada sale de una base casi nula y el número engaña"], baja: ["Baja", "Se espera que gane menos, y sin crecimiento no hay PEG"],
  valor: ["—", "El valor de mercado de Yahoo no corresponde a toda la empresa"], moneda: ["—", "Las cifras no cierran con el valor de la acción"]};
function celda(r, x, moneda, etiqueta = "td") { // el número o, si no hay, por qué
  const e = crear(etiqueta);
  if (x?.v != null) e.textContent = escribir(r, x.v, moneda);
  else { const [t, ayuda] = MOTIVO[x?.por] || MOTIVO.falta; e.className = "sin-numero"; if (GLOSARIO["no-" + x?.por]) e.append(termino(t, "no-" + x.por)); else { e.textContent = t; e.title = ayuda; e.setAttribute("aria-label", ayuda); } }
  return e;
}
const PIEZA = {ventas: "ingresos", bruta: "ganancia-bruta", operativa: "ganancia-operativa", nopat: "ganancia-operativa", ebitda: "ebitda", neta: "ganancia-neta", caja_operativa: "caja-negocio", libre: "caja-libre", inversion: "inversion", dividendos: "dividendos-pagados", devuelto: "recompra",
  activo: "activo", activo_prom: "activo", empleado: "activo", corriente: "activo-corriente", rapido: "activo-corriente", trabajo: "activo-corriente", pasivo_corriente: "pasivo-corriente", efectivo: "caja", pasivo: "pasivo", deuda: "deuda", deuda_neta: "deuda", intereses: "deuda",
  patrimonio: "patrimonio", patrimonio_prom: "patrimonio", tangible: "patrimonio", capital_prom: "patrimonio", inventario_prom: "inventarios", neto_intereses: "intereses-netos", valor: "valor-mercado", empresa: "valor-mercado"}; // cada parte de la cuenta, en glosario.js
const OTRAS = {pe_futuro: ["estimacion"], peg: ["estimacion"], altman: ["activo", "pasivo"], piotroski: ["ganancia-neta", "deuda"], ciclo: ["inventarios"], c_ventas: ["ingresos"], c_ventas_t: ["ingresos", "trimestre"], c_ventas_3: ["ingresos"], c_neta: ["ganancia-neta"], c_neta_t: ["ganancia-neta", "trimestre"], c_libre: ["caja-libre"]};
const cuenta = (r, c) => r.num ? `${c[r.num]} ÷ ${r.den ? c[r.den] : "acciones"}${r.por > 1 ? ` × ${r.por}` : ""}` : null; // en palabras
const grande = n => { const a = Math.abs(n), s = n < 0 ? "−" : ""; return s + (a >= 1e12 ? num(a / 1e12) + " billones" : a >= 1e9 ? num(a / 1e6, 0, 0) + " millones" : a >= 1e6 ? num(a / 1e6, 1, 1) + " millones" : num(a, 0, 0)); };
function hecha(r, d) { // la cuenta con los datos de la empresa, o nada si falta alguno
  const c = lista.cantidades, q = d?.cantidades; if (!q || !r.num || !r.den || q[r.num] == null || q[r.den] == null) return null;
  const m = MONEDA[d.moneda] || d.moneda, v = d.valores[r.k];
  return `${c[r.num]}, ${m} ${grande(q[r.num])}, dividido ${c[r.den]}, ${m} ${grande(q[r.den])}` + (r.por > 1 ? `, por ${r.por}` : "") + (v?.v != null ? `: ${escribir(r, v.v, d.moneda)}.` : ".");
}
// lo que muestra la ventana de un ratio. `ds`: [nombre, datos] de cada empresa en pantalla
function entrada(r, ds) {
  const g = lista.grupos.find(g => g.ratios.includes(r)), una = ds.length === 1 && ds[0][1].valores[r.k], falta = una && una.v == null && MOTIVO[una.por];
  const cuentas = ds.map(([n, d]) => [n, hecha(r, d)]).filter(([, t]) => t).map(([n, t]) => `${n}: ${t}`);
  const fuente = r.k === "pe_futuro" || r.k === "peg" ? "" : "Las cifras son de los balances que publica Yahoo Finance" + (g.k === "valuacion" ? "; el valor de mercado, también de Yahoo Finance, es el de hoy." : ".");
  return {n: g.k === "accion" ? r.nombre + " por acción" : r.nombre, que: r.que, sirve: r.sirve, sale: [r.sale || `Lo calcula Noobinal: ${cuenta(r, lista.cantidades)}.`, fuente], cuenta: cuentas,
    valor: una ? `${ds[0][0]}: ${una.v != null ? escribir(r, una.v, ds[0][1].moneda) : "sin número. " + (falta || MOTIVO.falta)[1] + "."}` : "", ver: [...(OTRAS[r.k] || [PIEZA[r.num], PIEZA[r.den]].filter(Boolean)), "mediana"]};
}
const mayuscula = t => t[0].toUpperCase() + t.slice(1);

// fila de un ratio o de un dato; el nombre abre su explicación
function fila(nombre, celdas, clave, mas) { const tr = crear("tr", "ratio"), th = conTermino("th", "", nombre, clave, mas); th.scope = "row"; tr.append(th, ...celdas); return tr; }
function rotulo(g, columnas) { const tr = crear("tr", "grupo-t"), th = crear("th"); th.colSpan = columnas; th.scope = "colgroup"; th.append(crear("div", "", g.nombre), crear("small", "", g.que)); tr.append(th); return tr; }
const SIN_ANIOS = ["valuacion", "accion"];
const corta = f => new Date(f + "T12:00").toLocaleDateString("es-AR", {month: "short", year: "2-digit"});
const larga = f => new Date(f + "T12:00").toLocaleDateString("es-AR", {day: "numeric", month: "long", year: "numeric"});

function avisos(d, sector) {
  const r = [`«Hoy» usa lo que ganó y vendió en ${d.modo === "año" ? "el año fiscal que cerró" : "los doce meses hasta"} el ${larga(d.fecha)}` + (d.corte !== d.fecha ? ` y el balance del ${larga(d.corte)}` : "") + "."];
  if (Date.now() - new Date(d.fecha) > 400 * 864e5) r.push("Son datos viejos: Yahoo no tiene balances más nuevos de esta empresa.");
  if (d.de) r.push(`Los ratios son los de la empresa entera, con los datos de ${d.de}.`);
  if (d.inflacion) r.push("En los balances argentinos la inflación distorsiona las cuentas: suman pesos de meses distintos. No mostramos crecimiento, y los demás ratios son aproximados.");
  if (d.banco) r.push("Los bancos y las aseguradoras se miden distinto: no van los ratios de deuda, liquidez y caja de las demás empresas.");
  if (d.deuda_de) r.push(`El último balance no detalla la deuda: usamos la del ${larga(d.deuda_de)}.`);
  if (d.aviso === "dudosa") r.push("Atención: las cifras no cierran con el valor de la acción, así que no calculamos los ratios de precio.");
  if (Object.values(d.valores).some(x => x.por === "valor")) r.push("El valor de mercado que da Yahoo no corresponde a toda la empresa: faltan los ratios de precio que lo usan.");
  if (sector) r.push(sector);
  return r;
}

async function pintar(h, s, sigue) {
  h.append(crear("p", "cargando", "Calculando los ratios…"));
  let d; try { await catalogo(); d = await traer("/api/ratios?s=" + encodeURIComponent(s)); } catch (e) { d = e; }
  if (!sigue()) return;
  if (d instanceof Error) {
    const sin = /no tiene/.test(d.message), b = crear("button", "principal", "Reintentar"); b.onclick = () => { h.replaceChildren(); pintar(h, s, sigue); };
    h.replaceChildren(crear("p", "cargando", d instanceof TypeError ? SIN_HUD + "." : sin ? d.message + ", así que no hay ratios para calcular." : "No se pudieron traer los balances."), ...(sin ? [] : [b])); return;
  }
  const nombre = conocidas.get(s)?.[0] || s.replace(/\.BA$/, ""), izq = crear("div"), der = crear("div"), caja = crear("div", "dos hoja-ratios"), celdasSector = [], anios = [...d.anios].reverse(), nota = crear("div");
  const hacer = (titulo, grupos, conAnios) => {
    const t = crear("table"), th = crear("thead"), tr = crear("tr"), tb = crear("tbody"), cols = 3 + (conAnios ? anios.length : 0);
    const cabeza = ["Ratio", ["Hoy", "doce-meses"], ...(conAnios ? anios.map(a => corta(a.cierra)) : []), "Su sector"];
    cabeza.forEach((x, i) => { const e = conTermino("th", i === 1 ? "hoy" : "", ...[x].flat()); e.scope = "col"; tr.append(e); }); th.append(tr);
    for (const g of grupos) {
      const rs = g.ratios.filter(r => d.valores[r.k] && d.valores[r.k].por !== "banco"); if (!rs.length) continue;
      tb.append(rotulo(g, cols));
      for (const r of rs) {
        const hoy = celda(r, d.valores[r.k], d.moneda); hoy.classList.add("hoy"); const sec = crear("td", "su-sector"); celdasSector.push([r, sec]);
        tb.append(fila(r.nombre, [hoy, ...(conAnios ? anios.map(a => a.valores[r.k] == null ? crear("td", "sin-numero", "—") : crear("td", "", escribir(r, a.valores[r.k]))) : []), sec], () => { const e = entrada(r, [[nombre, d]]); if (r.k === "piotroski" && d.piotroski) e.cuenta = [senales(d.piotroski)]; return e; }));
      }
    }
    t.append(th, tb); const c = crear("div", "tabla"); c.append(t); return [crear("h3", "", titulo), c];
  };
  izq.append(...hacer("Cómo está la empresa", lista.grupos.filter(g => !SIN_ANIOS.includes(g.k)), true));
  der.append(...hacer("Cuánto se paga por ella", lista.grupos.filter(g => SIN_ANIOS.includes(g.k)), false), nota);
  caja.append(izq, der); h.replaceChildren(crear("p", "", "Tocá el nombre de cualquier ratio para ver qué es, para qué sirve y cómo se calculó."), caja);
  const sector = x => {
    const n = Math.max(0, ...Object.values(x.medianas).map(m => m[1])), rama = (SECTORES[x.nombre] || "").toLowerCase();
    for (const [r, td] of celdasSector) { const m = x.medianas[r.k]; td.textContent = m && r.f !== "p" ? escribir(r, m[0]) : r.f === "p" ? "" : x.corre && !x.listo ? "…" : "—"; }
    nota.replaceChildren(...avisos(d, n ? `«Su sector» es el valor del medio entre ${n} empresas de ${rama} del S&P 500: la mitad está por encima y la otra mitad, por debajo.` : x.corre ? `Calculando cómo es su sector: ${x.van} de ${x.total || "unas 500"} empresas. Tarda cerca de un minuto y después queda guardado.` : "Ahora no pudimos calcular los números de su sector.").map(t => crear("p", "aviso", t)),
      crear("p", "aviso", "Ningún ratio alcanza solo: conviene mirar varios, compararlos con empresas del mismo rubro y ver cómo cambiaron. Datos de Yahoo Finance; las cuentas las hace Noobinal y pueden diferir de las que ya vienen hechas en las otras solapas. Es información, no una recomendación de compra o venta."));
  };
  sector(d.sector);
  let x = d.sector; // las medianas se calculan aparte: se vuelve a preguntar hasta que estén
  while (x.corre && !x.listo) {
    await new Promise(r => setTimeout(r, 3000)); if (!sigue()) return;
    try { x = (await traer("/api/ratios?s=" + encodeURIComponent(s))).sector; } catch { break; }
    if (!sigue()) return; sector(x);
  }
}
function senales(p) { const ul = crear("ul", "senales"); for (const [t, si] of Object.entries(p)) { const l = crear("li"); l.append(crear("b", "", si ? "Sí" : "No"), t); ul.append(l); } return ul; }

return {pintar, catalogo, traer, escribir, celda, entrada, fila, rotulo, grande, larga, corta};
})();
