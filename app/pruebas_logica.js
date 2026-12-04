/**
 * MetroSaldo - Pruebas automáticas de la lógica de la app (saldo, predicción, rango, exportación).
 * Ejecutar con Node.js dentro de la carpeta app:   node pruebas_logica.js
 */
const fs = require('fs');
const m = require('./cargar_app')();

const hoy = new Date(2026, 10, 12, 12, 0, 0); // 12/11/2026
const d = (k, h = 8) => new Date(2026, 10, 12 + k, h, 0, 0).toISOString();
const perfil = { tipoTarifa: 'universitaria', nombre: 'Camila' };
function historia(dias, saldoInicial) {
  const movs = [{ tipo: 'inicial', monto: saldoInicial, fecha: d(-dias, 6) }];
  for (let k = -dias; k < 0; k++) {
    const dow = (new Date(2026, 10, 12 + k).getDay() + 6) % 7;
    if (dow <= 4) { movs.push({ tipo: 'viaje', subtipo: 'troncal', monto: 1.6, fecha: d(k, 7) }); movs.push({ tipo: 'viaje', subtipo: 'troncal', monto: 1.6, fecha: d(k, 18) }); }
  }
  return movs;
}
const casos = [];
const prueba = (id, nombre, esperado, obtenido, ok) => casos.push({ id, nombre, esperado, obtenido, estado: ok ? 'Pasa' : 'Falla' });

let s = m.calcularSaldo([{ tipo: 'inicial', monto: 20 }, { tipo: 'viaje', monto: 1.6 }]);
prueba('PL01', 'Viaje troncal (medio pasaje) descuenta S/ 1.60', '18.40', s.toFixed(2), s.toFixed(2) === '18.40');
s = m.calcularSaldo([{ tipo: 'inicial', monto: 20 }, { tipo: 'viaje', monto: 1.75 }]);
prueba('PL02', 'Viaje integrado (medio pasaje) descuenta S/ 1.75', '18.25', s.toFixed(2), s.toFixed(2) === '18.25');
s = m.calcularSaldo([{ tipo: 'inicial', monto: 5 }, { tipo: 'recarga', monto: 20 }]);
prueba('PL03', 'Recarga de S/ 20 suma al saldo', '25.00', s.toFixed(2), s.toFixed(2) === '25.00');
s = m.calcularSaldo([{ tipo: 'inicial', monto: 10 }, { tipo: 'viaje', monto: 1.6 }, { tipo: 'ajuste', monto: 12 - 8.4 }]);
prueba('PL04', 'Corregir saldo a S/ 12.00 deja el saldo en S/ 12.00', '12.00', s.toFixed(2), s.toFixed(2) === '12.00');
let p = m.calcularPrediccion([{ tipo: 'inicial', monto: 20, fecha: d(0, 7) }], perfil, hoy);
prueba('PL05', 'Sin viajes registrados no se muestra predicción', 'disponible = false', 'disponible = ' + p.disponible, p.disponible === false);
p = m.calcularPrediccion(historia(3, 30), perfil, hoy);
prueba('PL06', 'Con 3 días de historial usa promedio y confianza baja', 'promedio / baja', `${p.metodo} / ${p.confianza}`, p.metodo === 'promedio' && p.confianza === 'baja');
p = m.calcularPrediccion(historia(10, 40), perfil, hoy);
prueba('PL07', 'Con 10 días de historial usa el modelo y confianza media', 'regresion / media', `${p.metodo} / ${p.confianza}`, p.metodo === 'regresion' && p.confianza === 'media');
p = m.calcularPrediccion(historia(21, 60), perfil, hoy);
prueba('PL08', 'Con 21 días de historial usa el modelo y confianza alta', 'regresion / alta', `${p.metodo} / ${p.confianza}`, p.metodo === 'regresion' && p.confianza === 'alta');
const movsBajo = [{ tipo: 'inicial', monto: 3, fecha: d(-1, 6) }, { tipo: 'viaje', monto: 1.6, fecha: d(-1, 7) }];
p = m.calcularPrediccion(movsBajo, perfil, hoy);
prueba('PL09', 'Saldo menor que un pasaje (S/ 1.40) se marca como agotado', 'agotado = true', 'agotado = ' + p.agotado, p.agotado === true);
const h21 = historia(21, 60);
p = m.calcularPrediccion(h21, perfil, hoy);
const diasHasta = p.fecha ? Math.round((p.fecha - new Date(2026, 10, 12)) / 864e5) : null;
prueba('PL10', 'La fecha estimada es posterior a hoy y el gasto de 7 días es positivo', 'días > 0 y gasto7 > 0',
  `saldo S/ ${m.calcularSaldo(h21).toFixed(2)}, ${diasHasta} días, gasto7 S/ ${p.gasto7.toFixed(2)}`, diasHasta > 0 && p.gasto7 > 0);

// ---- nuevas pruebas del Proyecto Final
const probs = p.proximos.map((x) => x.prob);
const probDom = p.proximos.find((x) => x.fecha.getDay() === 0).prob;
const probLab = Math.min(...p.proximos.filter((x) => x.fecha.getDay() >= 1 && x.fecha.getDay() <= 5).map((x) => x.prob));
prueba('PL11', 'Probabilidad de viajar entre 0 y 1; domingo menor que días de clase (historial lun–vie)', '0 ≤ p ≤ 1 y p(dom) < p(lab)',
  `p(dom) ${probDom.toFixed(2)} · p(lab) mín ${probLab.toFixed(2)}`, probs.every((x) => x >= 0 && x <= 1) && probDom < probLab);
prueba('PL12', 'El rango de fechas contiene la fecha estimada', 'desde ≤ fecha ≤ hasta',
  `${p.rango.min} ≤ ${p.diasAgota} ≤ ${p.rango.max} días`, p.rango.desde <= p.fecha && p.fecha <= p.rango.hasta);
p = m.calcularPrediccion(historia(3, 30), perfil, hoy);
prueba('PL13', 'Con pocos datos (promedio) no se muestra rango ni probabilidad', 'rango = null', 'rango = ' + p.rango, p.rango === null && p.proximos.every((x) => x.prob === null));
const csv = m.generarCSV(h21, [{ fecha: d(0), saldo: 20, metodo: 'regresion', fechaAgota: '2026-11-20', desde: '2026-11-18', hasta: '2026-11-22' }], perfil);
const lineas = csv.split('\n');
prueba('PL14', 'La exportación CSV es anónima y tiene todos los registros', `sin "Camila"; ${h21.length + 2} líneas`,
  `${csv.includes('Camila') ? 'con nombre' : 'sin nombre'}; ${lineas.length} líneas`, !csv.includes('Camila') && lineas.length === h21.length + 2);
const json = JSON.parse(fs.readFileSync(__dirname + '/../modelo.json', 'utf8'));
const igual = JSON.stringify(json) === JSON.stringify(m.MODELO);
prueba('PL15', 'modelo.js (app) es idéntico a modelo.json (Python)', 'idénticos', igual ? `idénticos (v${json.version})` : 'distintos', igual);
const r0 = m.rangoDias(0);
prueba('PL16', 'Rango con agotamiento hoy (0 días) no da días negativos', 'min ≥ 0', `min ${r0.min}, max ${r0.max}`, r0.min >= 0 && r0.max >= 0);

const t0 = process.hrtime.bigint();
for (let i = 0; i < 1000; i++) m.calcularPrediccion(historia(60, 200), perfil, hoy);
const ms = Number(process.hrtime.bigint() - t0) / 1e6 / 1000;

const out = [];
out.push('ID   | Estado | Caso | Esperado | Obtenido');
casos.forEach((c) => out.push(`${c.id} | ${c.estado} | ${c.nombre} | ${c.esperado} | ${c.obtenido}`));
out.push(`\nResumen: ${casos.filter((c) => c.estado === 'Pasa').length}/${casos.length} pruebas pasan`);
out.push(`Tiempo promedio de cálculo de la predicción con 60 días de historial (Node.js ${process.version}, PC): ${ms.toFixed(3)} ms`);
console.log(out.join('\n'));
fs.writeFileSync(__dirname + '/resultado_pruebas_logica.txt', out.join('\n') + '\n');
