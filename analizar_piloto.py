"""
MetroSaldo - Análisis de los datos REALES del piloto.

Cada participante exporta sus datos desde la app (Ajustes -> "Exportar mis datos (piloto)")
y los envía al equipo. Guardar cada archivo como piloto/P01.csv, piloto/P02.csv, ...
(no contienen nombres). Ejecutar:
    python analizar_piloto.py
Compara el comportamiento real con el dataset sintético y mide:
  - error del saldo estimado (con las correcciones que hace el usuario frente al torniquete),
  - error de la fecha de agotamiento (predicciones guardadas tras cada recarga).
"""
import glob, os, sys
import numpy as np, pandas as pd

TARIFA = {"universitaria": 1.60, "general": 3.20}
CARPETA = sys.argv[1] if len(sys.argv) > 1 else "piloto"


def leer(ruta):
    d = pd.read_csv(ruta, dtype=str)
    d["fecha"] = pd.to_datetime(d.fecha, utc=True).dt.tz_convert("America/Lima")
    d["monto"] = d.monto.astype(float)
    d["participante"] = os.path.splitext(os.path.basename(ruta))[0]
    return d


def fecha_real_agotamiento(movs, desde, tarifa):
    """Primer día, después de la predicción, en que el saldo registrado ya no cubre un pasaje.
    Si antes hubo otra recarga o el registro termina sin agotarse, el caso queda censurado (None)."""
    saldo = movs[movs.fecha <= desde].pipe(lambda m: (m.monto * np.where(m.tipo == "viaje", -1, 1)).sum())
    for _, r in movs[movs.fecha > desde].sort_values("fecha").iterrows():
        if r.tipo == "recarga":
            return None
        saldo += -r.monto if r.tipo == "viaje" else r.monto
        if saldo < tarifa:
            return r.fecha.date()
    return None


if __name__ == "__main__":
    archivos = sorted(glob.glob(os.path.join(CARPETA, "*.csv")))
    if not archivos:
        sys.exit(f"No hay archivos en {CARPETA}/. Guarda ahí los CSV exportados por los participantes.")
    todo = pd.concat([leer(a) for a in archivos])
    movs = todo[todo.tipo != "prediccion"].copy()
    preds = todo[todo.tipo == "prediccion"].copy()
    print(f"Participantes: {todo.participante.nunique()} | movimientos: {len(movs)} | predicciones guardadas: {len(preds)}")

    # --- 1. Comportamiento real vs sintético
    filas = []
    for pid, g in movs.groupby("participante"):
        v = g[g.tipo == "viaje"]
        dias = pd.date_range(g.fecha.min().date(), g.fecha.max().date())
        gasto = v.groupby(v.fecha.dt.date).monto.sum().reindex(dias.date, fill_value=0)
        filas.append({"participante": pid, "tarifa": g.tarifa.iloc[0], "dias": len(dias), "viajes": len(v),
                      "gasto_medio_dia": gasto.mean(), "pct_dias_sin_viaje": 100 * (gasto == 0).mean(),
                      "viajes_por_dia_con_viaje": len(v) / max((gasto > 0).sum(), 1),
                      "pct_integrada": 100 * (v.subtipo == "integrada").mean() if len(v) else 0,
                      "correcciones": (g.tipo == "ajuste").sum(),
                      "error_saldo_medio": g[g.tipo == "ajuste"].monto.abs().mean()})
    real = pd.DataFrame(filas)
    print("\n=== 1. Uso real por participante ===")
    print(real.round(2).to_string(index=False))
    sint = pd.read_csv("dataset_sintetico_metrosaldo.csv")
    print("\nComparación (real vs sintético):")
    print(f"  Gasto medio por día:      real S/ {real.gasto_medio_dia.mean():.2f} | sintético S/ {sint.gasto_dia.mean():.2f}")
    print(f"  % de días sin viaje:      real {real.pct_dias_sin_viaje.mean():.1f} % | sintético {100*(sint.gasto_dia==0).mean():.1f} %")
    vs = (sint.viajes_troncal + sint.viajes_integrada)[sint.gasto_dia > 0].mean()
    print(f"  Viajes por día con viaje: real {real.viajes_por_dia_con_viaje.mean():.2f} | sintético {vs:.2f}")

    # --- 2. Error del saldo estimado (correcciones = diferencia entre saldo real y estimado)
    aj = movs[movs.tipo == "ajuste"]
    print("\n=== 2. Error del saldo estimado ===")
    if len(aj):
        print(f"Correcciones: {len(aj)} | diferencia absoluta media S/ {aj.monto.abs().mean():.2f} | máx S/ {aj.monto.abs().max():.2f}")
    else:
        print("Ningún participante corrigió su saldo (no hubo diferencias registradas).")

    # --- 3. Error de la fecha de agotamiento
    print("\n=== 3. Error de la fecha de agotamiento (predicciones tras cada recarga) ===")
    res = []
    for _, p in preds.iterrows():
        g = movs[movs.participante == p.participante]
        pred, desde, hasta = (p.dato_extra.split("|") + ["", "", ""])[:3]
        real_f = fecha_real_agotamiento(g, p.fecha, TARIFA[p.tarifa])
        if real_f is None or not pred:
            continue
        e = (pd.Timestamp(pred).date() - real_f).days
        dentro = bool(desde and hasta and pd.Timestamp(desde).date() <= real_f <= pd.Timestamp(hasta).date())
        res.append({"participante": p.participante, "prediccion": pred, "real": real_f, "error_dias": e, "dentro_rango": dentro})
    if res:
        r = pd.DataFrame(res); print(r.to_string(index=False))
        print(f"MAE: {r.error_dias.abs().mean():.2f} días | fecha más tardía que la real: {100*(r.error_dias>0).mean():.1f} % | dentro del rango: {100*r.dentro_rango.mean():.1f} % | casos: {len(r)}")
    else:
        print("Aún no hay casos completos (se necesita que el saldo se agote antes de la siguiente recarga).")
    real.round(3).to_csv("resultados_piloto.csv", index=False)
