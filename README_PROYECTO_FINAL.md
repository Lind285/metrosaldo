# MetroSaldo – Proyecto Final

App móvil (React Native + Expo) que estima el saldo de la tarjeta del Metropolitano y predice con Machine Learning la fecha aproximada en que dejará de cubrir un pasaje.

> **Aviso:** el modelo se entrenó con un dataset **sintético** (simulado). Los resultados valen para esos datos y deben confirmarse con datos reales del piloto.

## Qué cambió respecto del APF3

| Observación del APF3 | Cambio | Archivo |
|---|---|---|
| La prueba no tenía estudiantes con tarifa general | Partición por estudiante **estratificada por tarifa** | `modelo_final.py` |
| Probar un modelo en dos etapas | **Regresión logística** (¿viajará?) + **regresión lineal** (gasto si viaja) | `modelo_final.py` |
| Los coeficientes se copiaban a mano | `exportar_modelo.py` genera `app/modelo.js`, que la app importa | `exportar_modelo.py` |
| La fecha debe verse como aproximada | Rango de fechas calibrado en validación | `app/App.js` (`rangoDias`) |
| Recoger datos reales con consentimiento | Botón «Exportar mis datos» (CSV sin nombre) y script de análisis | `app/App.js`, `analizar_piloto.py` |

## Cómo reproducir (Python 3.10+ y Node.js 18+)

```bash
pip install scikit-learn pandas numpy scipy matplotlib
python generar_dataset.py          # dataset sintético, semilla 42
python modelo_final.py             # entrena, evalúa, figuras, modelo.json y app/modelo.js
cd app
node pruebas_logica.js             # 16 pruebas de lógica
node prueba_modelo_js_vs_python.js # 6 casos: la app calcula igual que Python
cd ..
python ejemplo_fecha.py E015       # ejemplo resuelto de gasto diario -> fecha
python analizar_piloto.py          # con los CSV del piloto en la carpeta piloto/
```

Versiones usadas: Python 3.13, scikit-learn 1.9.1, pandas 3.0.5, numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2 y Node.js 22.

## Resultados principales (prueba, semilla 42)

| Modelo | MAE gasto (S/) | Error de la fecha (días) |
|---|---|---|
| Promedio 7 días (línea base) | 1.821 | 2.05 |
| Regresión lineal | 1.157 | 1.34 |
| Árbol de decisión | 1.044 | 1.36 |
| **Dos etapas (modelo de la app)** | **1.077** | **1.32** |

- Etapa 1 (regresión logística): F1 = 0.897.
- El rango de fechas contuvo la fecha real en el 91.7 % de los casos.

El registro completo está en `log_modelo_final.txt`.

## Usar la app en Expo Snack

1. Abrir https://snack.expo.dev/@lendap5/metrosaldo
2. Reemplazar el contenido de `App.js` por `app/App.js`.
3. Crear un archivo nuevo llamado `modelo.js` (botón «+») y pegar el contenido de `app/modelo.js`.
4. Guardar y escanear el QR con Expo Go (SDK 55).

## Piloto

Cada participante exporta sus datos desde Ajustes → «Exportar mis datos (piloto)». Guarda cada archivo como `piloto/P01.csv`, `piloto/P02.csv`, etc., y ejecuta `python analizar_piloto.py`.

Los archivos no contienen nombres.
