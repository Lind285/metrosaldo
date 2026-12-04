/**
 * Carga la lógica de App.js (sección entre "=== INICIO MODELO ===" y "=== FIN MODELO ===")
 * y el modelo generado por Python (modelo.js) para probarla con Node.js, sin celular.
 */
const fs = require('fs');
module.exports = function cargarApp() {
  const src = fs.readFileSync(__dirname + '/App.js', 'utf8');
  const seccion = src.slice(src.indexOf('// === INICIO MODELO ==='), src.indexOf('// === FIN MODELO ==='));
  const modeloSrc = fs.readFileSync(__dirname + '/modelo.js', 'utf8').replace('export default MODELO;', '');
  const pre = "const TARIFAS = { universitaria: { troncal: 1.6, integrada: 1.75 }, general: { troncal: 3.2, integrada: 3.5 } };\n";
  const m = {};
  new Function('exports', pre + modeloSrc + seccion +
    '\nObject.assign(exports,{MODELO,calcularSaldo,calcularPrediccion,probViajar,predecirGastoDia,variablesDia,rangoDias,generarCSV});')(m);
  return m;
};
