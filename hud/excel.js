// Bajar a Excel: junta las tablas de la pantalla que se está viendo y arma un archivo .xlsx, una hoja por tabla. Se arma acá, en la página: no se manda nada a ningún lado.
// Los números, las fechas, los porcentajes y las monedas van como números, para poder hacer cuentas. La cuenta de IOL no se baja.
const tablasCompletas = {}; // id de la sección -> función que da las tablas enteras cuando la pantalla muestra solo las primeras
const excel = (() => {
const lugar = $("#bajar"), boton = crear("button", "enlace", "Bajar a Excel las tablas de esta pantalla"), dice = crear("span"); boton.type = "button"; dice.setAttribute("role", "status"); lugar.append(boton, dice);
const seccion = () => document.querySelector("article:not([hidden])"), enMercados = () => !seccion() && Object.keys(regiones).length > 0;
const tablas = a => tablasCompletas[a.id]?.() || [...a.querySelectorAll("table:not(.calendario)")].filter(t => t.offsetParent);
function mirar() { const a = seccion(), hay = a ? a.id !== "cuenta" && !!a.querySelector("table:not(.calendario)") : enMercados(); if (lugar.hidden === hay) lugar.hidden = !hay; }
setInterval(mirar, 700); addEventListener("hashchange", () => { dice.textContent = ""; setTimeout(mirar); });

// ---------- de lo que se ve a un valor ----------
const FUERA = ".duda,button:not(.termino),svg,input,select,[aria-hidden=true],[hidden]";
function texto(e, sin) { // el texto de una celda, sin adornos; `sin`: lo que va aparte
  let t = ""; for (const n of e.childNodes) {
    if (n.nodeType === 3) { t += n.data; continue; } if (n.nodeType !== 1 || n.matches(FUERA) || sin && n.matches(sin)) continue;
    const d = n.isConnected ? getComputedStyle(n).display : ""; if (d === "none") continue;
    t += (d.startsWith("inline") ? "" : " ") + texto(n, sin) + (d.startsWith("inline") ? "" : " ");
  } return t.replace(/[\u00a0\s]+/g, " ").trim();
}
const MULT = {millones: 1e6, billones: 1e12, M: 1e6}, NUMERO = /^([+−-]?)\s?(\D{0,4}?)\s?([+−-]?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?\s?(%|millones|billones|M|puntos)?$/;
function valor(t) { // "US$ 1.234,5 millones" -> {v: 1234500000, f: '"US$" #,##0'}
  t = t.replace(/^[▲▼]\s*/, ""); if (!t || t === "—") return null;
  const f = t.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/); if (f) return {v: Math.round(Date.UTC(f[3], f[2] - 1, f[1]) / 864e5) + 25569, f: "dd/mm/yyyy"};
  const m = t.match(NUMERO); if (!m || /^0\d/.test(m[4])) return t; const [, s1, pre, s2, ent, dec = "", fin] = m; if (pre && !Object.values(MONEDA).includes(pre)) return t;
  const n = Number(ent.replace(/\./g, "") + "." + dec) * (/[−-]/.test(s1 + s2) ? -1 : 1), base = (ent.includes(".") || pre || fin ? "#,##0" : n > 9999 ? "#,##0" : "0");
  if (fin === "%") return {v: +(n / 100).toPrecision(12), f: "#,##0" + (dec ? "." + "0".repeat(dec.length) : "") + "%"};
  const k = MULT[fin] || 1; return {v: +(n * k).toPrecision(15), f: (pre ? `"${pre}" ` : "") + base + (dec && k === 1 ? "." + "0".repeat(dec.length) : "") + (fin === "puntos" ? ' "puntos"' : "")};
}
function chica(e) { // lo de abajo: si es una sola cosa y es plata, porcentaje o fecha, va como número; un símbolo como 0700, no
  const l = [...e.querySelectorAll("small:not([data-columna])")].map(s => texto(s)).filter(Boolean), v = l.length === 1 ? valor(l[0]) : null; return v?.v != null && !/^[\d.]+$/.test(l[0]) ? v : l.join(", ") || null;
}
function leerTabla(t) { // {cabeza, filas}. Lo que va en letra chica debajo de un dato pasa a una columna propia
  const filas = [], celdas = r => { const l = []; for (const c of r.cells) { l.push(c); for (let i = 1; i < c.colSpan; i++) l.push(null); } return l; }, todas = [...t.rows].map(r => ({r, cab: r.parentNode.tagName === "THEAD", l: celdas(r)}));
  const ancho = Math.max(...todas.map(x => x.l.length)), conChica = Array.from({length: ancho}, (_, i) => todas.some(x => !x.cab && x.l[i] && [...x.l[i].querySelectorAll("small:not([data-columna])")].some(s => texto(s)))),
    propia = Array.from({length: ancho}, (_, i) => todas.map(x => !x.cab && x.l[i]?.querySelector("[data-columna]")?.dataset.columna).find(Boolean)); // un dato con columna y valor propios, como lo que pagó un bono
  for (const {cab, l} of todas) {
    const f = []; for (let i = 0; i < ancho; i++) {
      const c = l[i], sin = (conChica[i] || propia[i]) && !cab ? "small" : "", n = !c ? "" : texto(c, sin) || (i ? "" : texto(c.querySelector("button:not(.duda)") || crear("i"), sin)); // en Derivados el nombre es un botón
      f.push(cab ? n || null : valor(n));
      if (conChica[i]) f.push(c && !cab ? chica(c) : cab && n ? n + ": detalle" : null);
      if (propia[i]) f.push(cab ? propia[i] : valor(c?.querySelector("[data-columna]")?.dataset.valor || ""));
    } if (f.some(x => x != null)) filas.push({cab, f});
  }
  const sirve = Array.from({length: Math.max(0, ...filas.map(x => x.f.length))}, (_, i) => filas.some(x => !x.cab && x.f[i] != null)); // las columnas de botones quedan vacías
  return filas.map(x => ({...x, f: x.f.filter((_, i) => sirve[i])}));
}
function nombre(t) { // el título que la tabla tiene encima
  for (let e = t; e && e.tagName !== "BODY"; e = e.parentElement) { for (let h = e.previousElementSibling; h; h = h.previousElementSibling) { const x = h.matches("h2,h3,h4") ? h : [...h.querySelectorAll("h2,h3,h4")].at(-1); if (x) return texto(x); } if (e.tagName === "ARTICLE") break; }
  return t.getAttribute("aria-label") || "Tabla";
}
function mercados() {
  const cab = ["Empresa", "Símbolo", "Precio", "Moneda", "En el día"], fila = (s, n) => { const d = datos[s]; return {f: [n, s.replace(/\.BA$/, ""), d?.p == null ? null : {v: d.p, f: SIN_CENTAVOS.includes(d.moneda) && d.p >= 100 ? "#,##0" : "#,##0.00"}, d?.moneda || null, d?.pct == null ? null : {v: +(d.pct / 100).toFixed(6), f: "0.00%"}]}; };
  const h = Object.entries(regiones).filter(([, l]) => l.length).map(([r, l]) => ({nombre: NOMBRES[r], filas: [{cab: true, f: cab}, ...l.map(([s, n]) => fila(s, n))]}));
  if (dolares.length) h.push({nombre: "Dólar", filas: [{cab: true, f: ["Dólar", "Compra", "Venta"]}, ...dolares.filter(d => DOLARES[d.casa]).map(d => ({f: [DOLARES[d.casa][0], d.compra ? {v: d.compra, f: '"$" #,##0.00'} : null, {v: d.venta, f: '"$" #,##0.00'}]}))]});
  return h;
}

// ---------- el archivo: un .xlsx es un zip con hojas en XML ----------
const X = t => String(t).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, ""), ENC = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n', NS = "http://schemas.openxmlformats.org/";
const letra = i => (i > 25 ? letra(Math.floor(i / 26) - 1) : "") + String.fromCharCode(65 + i % 26);
function armar(hojas) {
  const formatos = [], usados = new Set(), estilo = f => { let i = formatos.indexOf(f); if (i < 0) i = formatos.push(f) - 1; return i + 2; }; // 0: texto; 1: título de columna
  const pie = `Bajado de Noobinal el ${new Date().toLocaleDateString("es-AR")} a las ${hora(new Date())}. Es informativo, no una recomendación de compra o venta.`, xml = hojas.map(({filas}) => {
    const celda = (v, i, j, cab) => { const r = `r="${letra(j)}${i}"`; return v == null || v === "" ? "" : typeof v === "object" ? `<c ${r} s="${estilo(v.f)}"><v>${v.v}</v></c>` : `<c ${r}${cab ? ' s="1"' : ""} t="inlineStr"><is><t xml:space="preserve">${X(v)}</t></is></c>`; };
    const cuerpo = filas.map(({cab, f}, k) => `<row r="${k + 1}">${f.map((v, j) => celda(v, k + 1, j, cab)).join("")}</row>`).join("") + `<row r="${filas.length + 2}">${celda(pie, filas.length + 2, 0)}</row>`;
    const largo = v => v == null ? 0 : typeof v === "object" ? String(Math.round(v.v)).length * 1.3 + 5 : v.length, n = Math.max(...filas.map(x => x.f.length)), fijas = filas.findIndex(x => !x.cab);
    const cols = Array.from({length: n}, (_, j) => `<col min="${j + 1}" max="${j + 1}" width="${Math.min(48, Math.max(9, ...filas.map(x => largo(x.f[j]) + 2)))}" customWidth="1"/>`).join("");
    return `${ENC}<worksheet xmlns="${NS}spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0">${fijas > 0 ? `<pane ySplit="${fijas}" topLeftCell="A${fijas + 1}" activePane="bottomLeft" state="frozen"/>` : ""}</sheetView></sheetViews><cols>${cols}</cols><sheetData>${cuerpo}</sheetData></worksheet>`;
  });
  const nombres = hojas.map(h => { const b = (h.nombre.replace(/[\[\]:*?\/\\]/g, " ").replace(/^'+|'+$/g, "").replace(/\s+/g, " ").trim() || "Tabla").slice(0, 31); let n = b, k = 2; while (usados.has(n.toLowerCase())) { const c = ` (${k++})`; n = b.slice(0, 31 - c.length) + c; } usados.add(n.toLowerCase()); return n; });
  const rel = (i, tipo, a) => `<Relationship Id="rId${i}" Type="${NS}officeDocument/2006/relationships/${tipo}" Target="${a}"/>`, RELS = `<Relationships xmlns="${NS}package/2006/relationships">`, CT = "application/vnd.openxmlformats-officedocument.spreadsheetml.";
  return zip([["[Content_Types].xml", `${ENC}<Types xmlns="${NS}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="${CT}sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="${CT}styles+xml"/>${xml.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="${CT}worksheet+xml"/>`).join("")}</Types>`],
    ["_rels/.rels", `${ENC}${RELS}${rel(1, "officeDocument", "xl/workbook.xml")}</Relationships>`],
    ["xl/workbook.xml", `${ENC}<workbook xmlns="${NS}spreadsheetml/2006/main" xmlns:r="${NS}officeDocument/2006/relationships"><sheets>${nombres.map((n, i) => `<sheet name="${X(n)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join("")}</sheets></workbook>`],
    ["xl/_rels/workbook.xml.rels", `${ENC}${RELS}${xml.map((_, i) => rel(i + 1, "worksheet", `worksheets/sheet${i + 1}.xml`)).join("")}${rel(xml.length + 1, "styles", "styles.xml")}</Relationships>`],
    ["xl/styles.xml", `${ENC}<styleSheet xmlns="${NS}spreadsheetml/2006/main">${formatos.length ? `<numFmts count="${formatos.length}">${formatos.map((f, i) => `<numFmt numFmtId="${164 + i}" formatCode="${X(f)}"/>`).join("")}</numFmts>` : ""}<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="${formatos.length + 2}"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>${formatos.map((_, i) => `<xf numFmtId="${164 + i}" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>`).join("")}</cellXfs></styleSheet>`],
    ...xml.map((x, i) => [`xl/worksheets/sheet${i + 1}.xml`, x])]);
}
const CRC = Uint32Array.from({length: 256}, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n; });
function zip(archivos) { // sin comprimir: son unos pocos kilobytes
  const t = new TextEncoder(), partes = [], indice = []; let lugar = 0, a = new Date(), h = a.getHours() << 11 | a.getMinutes() << 5 | a.getSeconds() >> 1, f = a.getFullYear() - 1980 << 9 | a.getMonth() + 1 << 5 | a.getDate();
  const datos = (firma, l) => { const b = new DataView(new ArrayBuffer(4 + l.reduce((s, x) => s + x[1], 0))); b.setUint32(0, firma, true); let o = 4; for (const [v, n] of l) { n === 4 ? b.setUint32(o, v, true) : b.setUint16(o, v, true); o += n; } return new Uint8Array(b.buffer); };
  for (const [n, c] of archivos) {
    const nom = t.encode(n), cu = t.encode(c); let crc = -1; for (const b of cu) crc = CRC[(crc ^ b) & 255] ^ crc >>> 8; crc = ~crc >>> 0;
    const comun = [[20, 2], [2048, 2], [0, 2], [h, 2], [f, 2], [crc, 4], [cu.length, 4], [cu.length, 4], [nom.length, 2], [0, 2]], cab = datos(0x04034b50, comun);
    partes.push(cab, nom, cu); indice.push(datos(0x02014b50, [[20, 2], ...comun, [0, 2], [0, 2], [0, 2], [0, 4], [lugar, 4]]), nom); lugar += cab.length + nom.length + cu.length;
  }
  const largo = indice.reduce((s, x) => s + x.length, 0); return new Blob([...partes, ...indice, datos(0x06054b50, [[0, 2], [0, 2], [archivos.length, 2], [archivos.length, 2], [largo, 4], [lugar, 4], [0, 2]])], {type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"});
}
const hojas = () => {
  const a = seccion(); if (!a) return mercados(); const l = tablas(a).map(t => ({t, nombre: t.dataset.hoja || nombre(t), filas: leerTabla(t)})).filter(h => h.filas.length);
  return l.map(h => ({...h, nombre: l.filter(x => x.nombre === h.nombre).length > 1 && h.t.rows[0].cells[0] && texto(h.t.rows[0].cells[0]) || h.nombre})); // varias tablas bajo el mismo título: la primera columna dice cuál es
};
boton.onclick = () => {
  try {
    const l = hojas(); if (!l.length) { dice.textContent = "Todavía no hay ninguna tabla para bajar."; return; }
    const libro = armar(l), titulo = seccion() ? document.title.replace(" | Noobinal", "") : "Mercados", archivo = `Noobinal, ${titulo.replace(/[<>:"\/\\|?*¿]/g, "").trim()}, ${new Date().toLocaleDateString("en-CA")}.xlsx`;
    if (window.NoobinalApp?.guardar) { // en la app de Android no hay descargas: la persona elige dónde guardarlo
      const r = new FileReader(); r.onload = () => { NoobinalApp.guardar(archivo, r.result.split(",")[1]); dice.textContent = "Elegí dónde guardarlo."; }; r.onerror = () => { dice.textContent = "No se pudo armar el archivo."; };
      r.readAsDataURL(libro); return;
    }
    const a = crear("a"); a.href = URL.createObjectURL(libro); a.download = archivo; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); dice.textContent = `Listo: ${l.length === 1 ? "una hoja" : l.length + " hojas"}. Buscalo en tus descargas.`;
  } catch (e) { console.error(e); dice.textContent = "No se pudo armar el archivo."; }
};
return {hojas, armar};
})();
