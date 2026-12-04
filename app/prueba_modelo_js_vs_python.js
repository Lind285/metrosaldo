/**
 * Prueba de integración: la app (JavaScript) debe dar las mismas predicciones que Python.
 * Usa casos_control.json (generado por modelo_final.py con estudiantes del conjunto de prueba).
 * Ejecutar dentro de app:  node prueba_modelo_js_vs_python.js
 */
const fs = require('fs');
const m = require('./cargar_app')();
const casos = JSON.parse(fs.readFileSync(__dirname + '/../casos_control.json', 'utf8'));
const out = ['Caso | Inicio | Máx. dif. gasto 7d (S/) | Máx. dif. probabilidad | Días agotar Py | Días agotar JS | Resultado'];
let ok = 0;
casos.forEach((c) => {
  const f = (s, h) => { const [y, mo, d] = s.split('-').map(Number); return new Date(y, mo - 1, d, h, 0, 0); };
  const tarifa = c.tarifa > 2 ? 'general' : 'universitaria';
  const gastoTotal = c.historial.reduce((a, x) => a + x.gasto, 0);
  const movs = [{ tipo: 'inicial', monto: 20 + gastoTotal, fecha: f(c.historial[0].fecha, 5).toISOString() }];
  c.historial.forEach((x) => { if (x.gasto > 0) movs.push({ tipo: 'viaje', monto: x.gasto, fecha: f(x.fecha, 8).toISOString() }); });
  const p = m.calcularPrediccion(movs, { tipoTarifa: tarifa }, f(c.inicio, 12));
  const dg = Math.max(...p.proximos.map((x, i) => Math.abs(x.gasto - c.gasto_7d[i])));
  const dp = Math.max(...p.proximos.map((x, i) => Math.abs(x.prob - c.prob_7d[i])));
  const igual = dg < 1e-5 && dp < 1e-5 && p.diasAgota === c.dias_agotar_s20;
  if (igual) ok++;
  out.push(`${c.uid} | ${c.inicio} | ${dg.toExponential(1)} | ${dp.toExponential(1)} | ${c.dias_agotar_s20} | ${p.diasAgota} | ${igual ? 'Coincide' : 'Difiere'}`);
});
out.push(`\nResumen: ${ok}/${casos.length} casos coinciden (tolerancia 0.00001; saldo inicial S/ 20)`);
console.log(out.join('\n'));
fs.writeFileSync(__dirname + '/prueba_modelo_js_vs_python.txt', out.join('\n') + '\n');
