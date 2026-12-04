// ARCHIVO GENERADO AUTOMÁTICAMENTE por exportar_modelo.py. No editar a mano.
// Versión 2.0-final · generado 2026-12-03 · datos: SINTÉTICOS (generar_dataset.py)
const MODELO = {
  "version": "2.0-final",
  "generado": "2026-12-03",
  "semilla": 42,
  "datos": "SINTÉTICOS (generar_dataset.py)",
  "variables": [
    "dia_mar",
    "dia_mie",
    "dia_jue",
    "dia_vie",
    "dia_sab",
    "dia_dom",
    "es_feriado",
    "tarifa_troncal",
    "prom_gasto_7d",
    "prom_mismo_dia_4sem",
    "dias_con_viaje_7d"
  ],
  "modelo_principal": "dos_etapas",
  "lineal": {
    "intercepto": -0.33188626434081625,
    "coeficientes": {
      "dia_mar": -0.02630292014489136,
      "dia_mie": 0.09633255514785849,
      "dia_jue": 0.08095689345046325,
      "dia_vie": -0.035589393589945735,
      "dia_sab": 0.1381865950511557,
      "dia_dom": -0.4841073261841871,
      "es_feriado": -1.5502777528299458,
      "tarifa_troncal": 0.46209774324348973,
      "prom_gasto_7d": -0.10708763865160396,
      "prom_mismo_dia_4sem": 0.7384793426667889,
      "dias_con_viaje_7d": 0.09359349641952952
    }
  },
  "dos_etapas": {
    "logistica": {
      "intercepto": -0.8043675764758403,
      "coeficientes": {
        "dia_mar": 0.01012163411489354,
        "dia_mie": 0.18132915935314634,
        "dia_jue": 0.18345398493371784,
        "dia_vie": 0.028395177349918477,
        "dia_sab": 0.33064507926311193,
        "dia_dom": -1.059487133156737,
        "es_feriado": -3.142643405519254,
        "tarifa_troncal": -0.6782578650634314,
        "prom_gasto_7d": -0.415436000612667,
        "prom_mismo_dia_4sem": 1.0404453364645558,
        "dias_con_viaje_7d": 0.30818034057988686
      }
    },
    "gasto_si_viaja": {
      "intercepto": 0.3332897294055015,
      "coeficientes": {
        "dia_mar": 0.043456928205166286,
        "dia_mie": -0.020411553925947762,
        "dia_jue": -0.08043540339404186,
        "dia_vie": -0.05231247738445445,
        "dia_sab": -0.07758343557231952,
        "dia_dom": -0.10746680235635098,
        "es_feriado": -0.1914147869741038,
        "tarifa_troncal": 1.905576858123758,
        "prom_gasto_7d": 0.11600538965301586,
        "prom_mismo_dia_4sem": 0.005294965098920753,
        "dias_con_viaje_7d": -0.07003119972033126
      }
    }
  },
  "rango_fecha": {
    "factor_min": 0.6753,
    "factor_max": 1.3504,
    "cobertura_objetivo": 0.8
  },
  "nota": "Gasto esperado = P(viaja) x gasto_si_viaja (recortado a 0). Rango calibrado en validación."
};
export default MODELO;
