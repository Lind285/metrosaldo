"""
MetroSaldo - Exporta el modelo entrenado a la app (observación APF3: "la app no debe
requerir copiar coeficientes a mano").

Lee modelo.json (generado por modelo_final.py) y escribe app/modelo.js, que App.js
importa con:  import MODELO from './modelo';
Así, al reentrenar (por ejemplo con datos del piloto) basta ejecutar:
    python modelo_final.py      (entrena y llama a esta exportación)
y subir app/modelo.js al Snack / repositorio. No se edita App.js.
"""
import json, os, sys


def exportar(origen="modelo.json", destino=os.path.join("app", "modelo.js")):
    m = json.load(open(origen, encoding="utf-8"))
    for clave in ("variables", "modelo_principal", "lineal", "dos_etapas", "rango_fecha"):
        if clave not in m:
            sys.exit(f"modelo.json incompleto: falta '{clave}'")
    for bloque in (m["lineal"], m["dos_etapas"]["logistica"], m["dos_etapas"]["gasto_si_viaja"]):
        if set(bloque["coeficientes"]) != set(m["variables"]):
            sys.exit("Las variables de los coeficientes no coinciden con la lista de variables")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        f.write("// ARCHIVO GENERADO AUTOMÁTICAMENTE por exportar_modelo.py. No editar a mano.\n")
        f.write(f"// Versión {m['version']} · generado {m['generado']} · datos: {m['datos']}\n")
        f.write("const MODELO = " + json.dumps(m, indent=2, ensure_ascii=False) + ";\n")
        f.write("export default MODELO;\n")
    print(f"Modelo {m['version']} ({m['modelo_principal']}) exportado a {destino}")


if __name__ == "__main__":
    exportar()
