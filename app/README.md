# MetroSaldo – App móvil (React Native + Expo)

## Cómo ver la app (sin instalar nada en la computadora)

**Opción 1 – Expo Snack (recomendada)**

1. Instale **Expo Go** desde Play Store en un celular Android.
2. Abra en la computadora: **https://snack.expo.dev/@lendap5/metrosaldo**
3. En el panel derecho elija **My Device**.
4. Abra Expo Go en el celular y escanee el código QR.

**Opción 2 – Copiar los archivos en un Snack nuevo**

1. Entre a https://snack.expo.dev
2. Reemplace el contenido de `App.js` por el `App.js` de esta carpeta.
3. Cree un archivo nuevo llamado `modelo.js` (botón «+») y pegue el contenido de `modelo.js`.
4. Si Snack lo pide, agregue la dependencia `@react-native-async-storage/async-storage` con **Add dependency**.
5. Escanee el QR con Expo Go como en la opción 1.

## Recorrido sugerido (2 minutos)

1. **Configuración:** escriba un nombre, elija la tarifa e ingrese un saldo (por ejemplo, S/ 20).
2. **Inicio → Registrar viaje → Confirmar:** el saldo baja S/ 1.60 con medio pasaje.
3. **Registrar recarga:** elija un monto y confirme.
4. **Ajustes → Cargar datos de demostración:** carga 21 días simulados para ver la predicción.
5. **Inicio:** fecha aproximada de agotamiento, **rango de fechas**, nivel de confianza y recarga sugerida.
6. **Estadísticas:** gasto de los últimos 7 días y **probabilidad de viajar** en los próximos 7 días.
7. **Ajustes → Corregir saldo** y **Exportar mis datos (piloto)**: este último genera un CSV sin el nombre del usuario.

En Ajustes, al final, debe verse: «versión final · modelo 2.0-final».

## Archivos

| Archivo | Contenido |
|---|---|
| `App.js` | La app: pantallas, saldo, historial, alertas y predicción |
| `modelo.js` | Coeficientes del modelo. **Lo genera Python** (`exportar_modelo.py`); no se edita a mano |
| `cargar_app.js` | Carga la lógica de `App.js` para probarla con Node.js |
| `pruebas_logica.js` | 16 pruebas automáticas (saldo, confianza, rango, probabilidad, exportación) |
| `prueba_modelo_js_vs_python.js` | Comprueba que la app calcula igual que Python (6 casos) |
| `resultado_pruebas_logica.txt`, `prueba_modelo_js_vs_python.txt` | Resultados de esas pruebas |

## Modelo de Machine Learning

**Modelo de dos etapas**, entrenado en Python con scikit-learn sobre un dataset **sintético**:

1. Una **regresión logística** calcula la probabilidad de que el estudiante viaje ese día.
2. Una **regresión lineal** estima cuánto gastará si viaja.

El gasto esperado del día es la probabilidad multiplicada por el gasto si viaja. La app resta ese gasto al saldo día por día. La fecha de agotamiento es el primer día en que el saldo ya no cubre un pasaje troncal.

| Días de historial | Método | Confianza |
|---|---|---|
| Menos de 7 | Promedio diario | Baja |
| De 7 a 13 | Modelo de dos etapas | Media |
| 14 o más | Modelo de dos etapas | Alta |


## Tarifas usadas (2026)

| Tarifa | Troncal | Integrada |
|---|---|---|
| Medio pasaje | S/ 1.60 | S/ 1.75 |
| General | S/ 3.20 | S/ 3.50 |

Los datos se guardan solo en el celular (AsyncStorage).
