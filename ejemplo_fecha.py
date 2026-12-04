"""Ejemplo resuelto: de gasto diario a fecha de agotamiento (estudiante de prueba, modelo final)."""
import io, contextlib, sys
import numpy as np, pandas as pd
import modelo_final as M
c = pd.read_csv("dataset_sintetico_metrosaldo.csv", parse_dates=["fecha"])
d = M.variables(c); tr_i, va_i, te_i = M.particion_estratificada(d, 42)
tr, va = (d[d.id_estudiante.isin(s)] for s in (tr_i, va_i))
mods, _ = M.entrenar(tr, va, 42); de = mods["dos_etapas"]
uid = sys.argv[1] if len(sys.argv) > 1 else "E015"
h = c[c.id_estudiante == uid].sort_values("fecha").reset_index(drop=True); ini = h.fecha.iloc[63]; t = h.tarifa_troncal.iloc[0]
X, p7 = M.X_futuro(h[h.fecha < ini], ini, t, 14)
p, g = de.prob(X), de.gasto_si_viaja(X); e = p * g; s = 20 - np.cumsum(e)
print(uid, h.tipo_tarifa.iloc[0], "inicio", ini.date(), "p7 %.2f" % p7, "v7", X.dias_con_viaje_7d.iloc[0])
for k in range(14):
    f = ini + pd.Timedelta(days=k)
    print(k, f.strftime("%a %d/%m"), "mismo4 %.2f" % X.prom_mismo_dia_4sem.iloc[k], "p %.2f" % p[k], "g %.2f" % g[k], "esp %.2f" % e[k], "saldo %.2f" % s[k], "REAL %.2f" % h.gasto_dia.iloc[63 + k])
    if s[k] < t: break
k = M.dias_agotar(e, t, 20.0); lo, hi = M.rango(np.array([k]), 0.6749, 1.3500)
real = M.dias_agotar(h.gasto_dia.iloc[63:].values, t, 20.0)
print("dias", k, "rango", lo, hi, "real", real)
