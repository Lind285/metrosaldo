"""
MetroSaldo - Modelo final (Proyecto Final).

Atiende las observaciones del APF3:
  O6  Partición ESTRATIFICADA por tipo de tarifa, para que el conjunto de prueba
      tenga estudiantes con tarifa general y universitaria.
  O8  Modelo en DOS ETAPAS: regresión logística (¿viajará ese día?) + regresión
      lineal del gasto cuando sí viaja. Se evalúa la clasificación con accuracy,
      precision, recall, F1 y matriz de confusión.
  O7  Conversión explícita gasto diario -> fecha de agotamiento y rango de fecha
      (factores calibrados en VALIDACIÓN y medidos en PRUEBA).
  O1  Robustez con 5 semillas y prueba de estrés con un comportamiento irregular
      que el modelo no vio al entrenar.
  O9  Exporta modelo.json automáticamente (la app lo lee; no se copian
      coeficientes a mano).

Datos: SINTÉTICOS (generar_dataset.py, semilla 42). Ejecutar:
    python generar_dataset.py
    python modelo_final.py
"""
import io, json, contextlib, importlib, datetime
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeRegressor
from sklearn.metrics import (mean_absolute_error, mean_squared_error, r2_score, accuracy_score,
                             precision_score, recall_score, f1_score, confusion_matrix)

SEMILLA = 42
SALDO0 = 20.0
DIAS = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]
VAR = [f"dia_{d}" for d in DIAS[1:]] + ["es_feriado", "tarifa_troncal", "prom_gasto_7d",
                                        "prom_mismo_dia_4sem", "dias_con_viaje_7d"]
COBERTURA = 0.80          # el rango de fecha debe contener la fecha real en ~80 % de los casos


# ----------------------------------------------------------------- preparación
def variables(df):
    """Variables de historial calculadas SOLO con días anteriores (sin fuga)."""
    out = []
    for _, g in df.groupby("id_estudiante"):
        g = g.sort_values("fecha").copy(); p = g.gasto_dia.shift(1)
        g["prom_gasto_7d"] = p.rolling(7).mean()
        g["dias_con_viaje_7d"] = (p > 0).astype(float).rolling(7).sum()
        g["prom_mismo_dia_4sem"] = g.groupby("dia_semana").gasto_dia.transform(lambda s: s.shift(1).rolling(4).mean())
        out.append(g)
    d = pd.concat(out).dropna(subset=["prom_gasto_7d", "dias_con_viaje_7d", "prom_mismo_dia_4sem"])
    for k in range(1, 7):
        d[f"dia_{DIAS[k]}"] = (d.dia_semana == k).astype(int)
    d["viaja"] = (d.gasto_dia > 0).astype(int)
    return d.reset_index(drop=True)


def particion_estratificada(d, semilla):
    """70/15/15 por estudiante, dentro de cada tipo de tarifa."""
    tr, va, te = [], [], []
    rng = np.random.default_rng(semilla)
    for _, g in d.drop_duplicates("id_estudiante").groupby("tipo_tarifa"):
        ids = np.array(sorted(g.id_estudiante)); rng.shuffle(ids); n = len(ids)
        a, b = int(round(.7 * n)), int(round(.85 * n))
        tr += list(ids[:a]); va += list(ids[a:b]); te += list(ids[b:])
    return tr, va, te


# ----------------------------------------------------------------- modelos
class DosEtapas:
    """Etapa 1: P(viaja) con regresión logística. Etapa 2: gasto si viaja (regresión lineal).
    Predicción del gasto esperado = P(viaja) x gasto_si_viaja."""
    def fit(self, X, y):
        v = (y > 0).astype(int)
        self.log = LogisticRegression(max_iter=2000).fit(X, v)
        self.reg = LinearRegression().fit(X[v == 1], y[v == 1])
        return self
    def prob(self, X):
        return self.log.predict_proba(X)[:, 1]
    def gasto_si_viaja(self, X):
        return np.clip(self.reg.predict(X), 0, None)
    def predict(self, X):
        return self.prob(X) * self.gasto_si_viaja(X)


class Recorte:
    def __init__(self, m): self.m = m
    def predict(self, X): return np.clip(self.m.predict(X), 0, None)


def entrenar(tr, va, semilla):
    mejor = None
    for dep in [2, 3, 4, 5, 6, 8]:
        for leaf in [5, 20, 50]:
            a = DecisionTreeRegressor(max_depth=dep, min_samples_leaf=leaf, random_state=semilla).fit(tr[VAR], tr.gasto_dia)
            m = mean_absolute_error(va.gasto_dia, a.predict(va[VAR]))
            if mejor is None or m < mejor[0]:
                mejor = (m, dep, leaf)
    tv = pd.concat([tr, va])
    return {
        "lineal": Recorte(LinearRegression().fit(tv[VAR], tv.gasto_dia)),
        "arbol": DecisionTreeRegressor(max_depth=mejor[1], min_samples_leaf=mejor[2], random_state=semilla).fit(tv[VAR], tv.gasto_dia),
        "dos_etapas": DosEtapas().fit(tv[VAR], tv.gasto_dia.values),
    }, mejor


def entrenar_solo_train(tr):
    """Modelos ajustados solo con entrenamiento (para medir en validación)."""
    return {"lineal": Recorte(LinearRegression().fit(tr[VAR], tr.gasto_dia)),
            "dos_etapas": DosEtapas().fit(tr[VAR], tr.gasto_dia.values)}


# ----------------------------------------------------------------- de gasto diario a fecha
def dias_agotar(gastos, tarifa, saldo0):
    """Resta el gasto estimado día a día; devuelve el primer día en que el saldo ya no cubre un pasaje troncal."""
    s = saldo0
    for k, x in enumerate(gastos):
        s -= x
        if s < tarifa:
            return k
    return None


def X_futuro(pas, ini, t, n=60):
    """Variables de los próximos n días, fijando el historial en el día de inicio (igual que la app)."""
    p7 = pas.gasto_dia.tail(7).mean(); v7 = (pas.gasto_dia.tail(7) > 0).sum(); X = []
    for k in range(n):
        f = ini + pd.Timedelta(days=k); dow = f.weekday()
        x = {f"dia_{DIAS[j]}": int(dow == j) for j in range(1, 7)}
        x.update(es_feriado=0, tarifa_troncal=t, prom_gasto_7d=p7,
                 prom_mismo_dia_4sem=pas[pas.dia_semana == dow].gasto_dia.tail(4).mean(), dias_con_viaje_7d=v7)
        X.append(x)
    return pd.DataFrame(X)[VAR], p7


def eval_fecha(completo, ids, modelos, saldo0=SALDO0):
    filas = []
    for uid in ids:
        h = completo[completo.id_estudiante == uid].sort_values("fecha").reset_index(drop=True)
        t = h.tarifa_troncal.iloc[0]
        for i in range(35, len(h) - 30, 7):
            ini = h.fecha.iloc[i]
            real = dias_agotar(h.gasto_dia.iloc[i:].values, t, saldo0)
            if real is None or real > 30:
                continue
            X, p7 = X_futuro(h[h.fecha < ini], ini, t)
            fila = {"uid": uid, "tarifa": h.tipo_tarifa.iloc[0], "real": real}
            for nom, m in modelos.items():
                g = np.full(60, p7) if m == "base" else m.predict(X)
                pr = dias_agotar(g, t, saldo0); fila[nom] = 60 if pr is None else pr
            filas.append(fila)
    return pd.DataFrame(filas)


def factores_rango(fe, col):
    """Factores del rango: real/predicho en percentiles 10 y 90 (calibrados en validación)."""
    r = (fe.real + 0.5) / (fe[col] + 0.5)
    return float(np.quantile(r, (1 - COBERTURA) / 2)), float(np.quantile(r, 1 - (1 - COBERTURA) / 2))


def rango(pred, f_lo, f_hi):
    lo = np.floor((pred + 0.5) * f_lo - 0.5).clip(0); hi = np.ceil((pred + 0.5) * f_hi - 0.5)
    return lo, np.maximum(hi, pred)


# ----------------------------------------------------------------- simulación irregular (estrés)
def simular_irregular(gd, perfil, rng):
    """Mismo estudiante, pero con cambios que el modelo nunca vio: cambio de horario a mitad
    de ciclo, una semana de exámenes con menos viajes, días con más viajes y usos imprevistos."""
    filas = gd.simular(perfil)
    nuevo = sorted(rng.choice(6, size=len(perfil["dias_clase"]), replace=False).tolist())
    semana_ex = int(rng.integers(9, 15))
    tar = gd.TARIFAS[perfil["tipo_tarifa"]]
    for k, f in enumerate(filas):
        sem, dow = k // 7, f["dia_semana"]
        if sem >= 8 and (dow in nuevo) != (dow in perfil["dias_clase"]) and dow < 6:
            # cambio de horario: los días de clase nuevos se parecen a los antiguos
            va = rng.random() < (perfil["p_viaja_clase"] if dow in nuevo else perfil["p_viaja_otro_laborable"])
            f["viajes_troncal"], f["viajes_integrada"] = (2, 0) if va else (0, 0)
        if sem == semana_ex and rng.random() < 0.6:
            f["viajes_troncal"] = f["viajes_integrada"] = 0          # semana de exámenes / virtual
        if rng.random() < 0.08:
            f["viajes_troncal"] += 1                                  # viaje imprevisto
        f["gasto_dia"] = round(f["viajes_troncal"] * tar["troncal"] + f["viajes_integrada"] * tar["integrada"], 2)
    return filas


def generar(semilla, irregular=False):
    gd = importlib.import_module("generar_dataset"); gd.rng = np.random.default_rng(semilla)
    perfiles = [gd.crear_perfil(i) for i in range(1, gd.N_ESTUDIANTES + 1)]
    filas = []
    r2 = np.random.default_rng(semilla + 999)
    for p in perfiles:
        filas.extend(simular_irregular(gd, p, r2) if irregular else gd.simular(p))
    c = pd.DataFrame(filas); c["fecha"] = pd.to_datetime(c.fecha)
    return c


def met(y, p):
    return {"MAE": mean_absolute_error(y, p), "RMSE": mean_squared_error(y, p) ** 0.5, "R2": r2_score(y, p)}


# ================================================================= principal
if __name__ == "__main__":
    log = []
    def P(*a):
        s = " ".join(str(x) for x in a); print(s); log.append(s)

    completo = pd.read_csv("dataset_sintetico_metrosaldo.csv", parse_dates=["fecha"])
    d = variables(completo)
    tr_i, va_i, te_i = particion_estratificada(d, SEMILLA)
    tr, va, te = (d[d.id_estudiante.isin(s)].copy() for s in (tr_i, va_i, te_i))
    cuenta = lambda ids: d[d.id_estudiante.isin(ids)].drop_duplicates("id_estudiante").tipo_tarifa.value_counts().to_dict()
    P("=== 1. Partición estratificada por tarifa (semilla 42) ===")
    for n, ids, s in [("train", tr_i, tr), ("val", va_i, va), ("test", te_i, te)]:
        P(f"{n}: {len(ids)} estudiantes {cuenta(ids)} | {len(s)} filas")
    P("Estudiantes compartidos entre conjuntos:", len(set(tr_i) & set(te_i)) + len(set(va_i) & set(te_i)) + len(set(tr_i) & set(va_i)))

    # --- selección en VALIDACIÓN (la prueba no se toca para elegir)
    m_tr = entrenar_solo_train(tr)
    fe_va = eval_fecha(completo, va_i, {"base": "base", **m_tr})
    P("\n=== 2. Validación ===")
    P("MAE gasto val | base %.3f | lineal %.3f | dos etapas %.3f" % (
        mean_absolute_error(va.gasto_dia, va.prom_gasto_7d), mean_absolute_error(va.gasto_dia, m_tr["lineal"].predict(va[VAR])),
        mean_absolute_error(va.gasto_dia, m_tr["dos_etapas"].predict(va[VAR]))))
    for k in ["base", "lineal", "dos_etapas"]:
        P(f"MAE fecha val ({len(fe_va)} casos) {k}: {(fe_va[k] - fe_va.real).abs().mean():.2f} días")
    sel = min(["lineal", "dos_etapas"], key=lambda k: (fe_va[k] - fe_va.real).abs().mean())
    P("Modelo elegido en validación (menor error de fecha):", sel)
    f_lo, f_hi = factores_rango(fe_va, sel)
    P("Factores del rango (validación, p10 y p90 de real/predicho): %.3f y %.3f" % (f_lo, f_hi))

    # --- modelos finales (train+val) y PRUEBA única
    mods, mejor = entrenar(tr, va, SEMILLA)
    P("Árbol elegido en validación: max_depth=%d, min_samples_leaf=%d" % (mejor[1], mejor[2]))
    pred = {"base": te.prom_gasto_7d.values, **{k: m.predict(te[VAR]) for k, m in mods.items()}}
    P("\n=== 3. Prueba: gasto diario (S/) ===")
    filas = []
    for k, p in pred.items():
        r = met(te.gasto_dia, p); r.update(modelo=k); filas.append(r)
        P(f"{k:11s} MAE {r['MAE']:.3f} | RMSE {r['RMSE']:.3f} | R2 {r['R2']:.3f}")
    pd.DataFrame(filas).round(4).to_csv("final_resultados_gasto.csv", index=False)

    P("\nPor tarifa (prueba):")
    for tar, g in te.groupby("tipo_tarifa"):
        idx = te.tipo_tarifa == tar
        P(f"  {tar}: {g.id_estudiante.nunique()} est., gasto medio {g.gasto_dia.mean():.2f} | " +
          " | ".join(f"{k} {mean_absolute_error(g.gasto_dia, p[idx.values]):.3f}" for k, p in pred.items()))

    # --- clasificación (etapa 1)
    P("\n=== 4. Etapa 1: ¿viajará ese día? (regresión logística, prueba) ===")
    pv = mods["dos_etapas"].prob(te[VAR]); yv = te.viaja.values; yhat = (pv >= 0.5).astype(int)
    heur = (te.prom_mismo_dia_4sem.values > 0).astype(int)        # línea base: viajó ese día alguna de las 4 semanas
    clas = []
    for nom, yy in [("Siempre viaja (clase mayoritaria)", np.ones_like(yv)), ("Heurística: viajó ese día en las 4 semanas previas", heur), ("Regresión logística (umbral 0.5)", yhat)]:
        r = {"modelo": nom, "accuracy": accuracy_score(yv, yy), "precision": precision_score(yv, yy, zero_division=0),
             "recall": recall_score(yv, yy), "F1": f1_score(yv, yy)}
        clas.append(r); P(f"{nom}: acc {r['accuracy']:.3f} | prec {r['precision']:.3f} | rec {r['recall']:.3f} | F1 {r['F1']:.3f}")
    cm = confusion_matrix(yv, yhat); P("Matriz de confusión [[VN, FP],[FN, VP]]:", cm.tolist())
    P("Proporción de días con viaje en prueba: %.3f" % yv.mean())
    pd.DataFrame(clas).round(4).to_csv("final_resultados_clasificacion.csv", index=False)
    # días sin viaje: ¿mejora el problema detectado en APF3?
    sin = te.gasto_dia.values == 0
    for k in ["lineal", "dos_etapas"]:
        P(f"Días sin viaje con predicción > S/ 1 ({k}): {100*(pred[k][sin] > 1).mean():.1f} % | MAE días sin viaje {pred[k][sin].mean():.3f} | MAE días con viaje {mean_absolute_error(te.gasto_dia[~sin], pred[k][~sin]):.3f}")

    # --- fecha de agotamiento (prueba)
    P("\n=== 5. Prueba: fecha de agotamiento (saldo S/ 20) ===")
    fe = eval_fecha(completo, te_i, {"base": "base", **mods})
    for k in ["base", "lineal", "arbol", "dos_etapas"]:
        e = fe[k] - fe.real
        P(f"{k:11s} MAE {e.abs().mean():.2f} días | ≤1 día {100*(e.abs()<=1).mean():.1f} % | ≤2 días {100*(e.abs()<=2).mean():.1f} % | más tarde {100*(e>0).mean():.1f} % | máx {e.abs().max()}")
    P(f"Casos: {len(fe)} | estudiantes {fe.uid.nunique()} | días reales: media {fe.real.mean():.2f}, rango {fe.real.min()}–{fe.real.max()}")
    for tar, g in fe.groupby("tarifa"):
        P(f"  {tar}: {len(g)} casos | " + " | ".join(f"{k} {(g[k]-g.real).abs().mean():.2f}" for k in ["base", "lineal", "arbol", "dos_etapas"]))
    lo, hi = rango(fe[sel].values, f_lo, f_hi)
    cubre = ((fe.real >= lo) & (fe.real <= hi)).mean()
    P(f"Rango de fecha ({sel}): cubre la fecha real en {100*cubre:.1f} % de los casos de prueba | ancho medio {np.mean(hi-lo):.2f} días")
    P(f"Con el rango, casos en que la fecha real es ANTERIOR al inicio del rango: {100*(fe.real < lo).mean():.1f} %")
    fe.to_csv("final_resultados_fecha.csv", index=False)

    # --- significancia (bootstrap por estudiante)
    rng = np.random.default_rng(2026); uids = fe.uid.unique(); dif = {"base": [], "lineal": []}
    for _ in range(5000):
        s = rng.choice(uids, len(uids)); b = pd.concat([fe[fe.uid == u] for u in s])
        e_sel = (b[sel] - b.real).abs().mean()
        dif["base"].append((b.base - b.real).abs().mean() - e_sel)
        dif["lineal"].append((b.lineal - b.real).abs().mean() - e_sel)
    for k, v in dif.items():
        P(f"Bootstrap (5000) {k} − {sel}: {np.mean(v):.2f} días, IC95 [{np.percentile(v,2.5):.2f}, {np.percentile(v,97.5):.2f}]")

    # --- robustez: 5 semillas y estrés
    P("\n=== 6. Robustez: 5 semillas (partición estratificada) ===")
    rob = []; FF = []
    for s in [42, 1, 7, 123, 2026]:
        with contextlib.redirect_stdout(io.StringIO()):
            c = generar(s); dd = variables(c); a, b, t_ = particion_estratificada(dd, s)
            TR, VA, TE = (dd[dd.id_estudiante.isin(x)] for x in (a, b, t_))
            M, _ = entrenar(TR, VA, s); F = eval_fecha(c, t_, {"base": "base", **M})
        r = {"semilla": s, "general_en_prueba": TE.drop_duplicates("id_estudiante").tipo_tarifa.eq("general").sum(),
             **{f"MAE_{k}": mean_absolute_error(TE.gasto_dia, TE.prom_gasto_7d if k == "base" else M[k].predict(TE[VAR])) for k in ["base", "lineal", "arbol", "dos_etapas"]},
             **{f"dias_{k}": (F[k] - F.real).abs().mean() for k in ["base", "lineal", "arbol", "dos_etapas"]}}
        F["semilla"] = s; FF.append(F)
        rob.append(r); P(" | ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}" for k, v in r.items()))
    R = pd.DataFrame(rob)
    P("Media ± desv. días: " + " | ".join(f"{k} {R['dias_'+k].mean():.2f} ± {R['dias_'+k].std():.2f}" for k in ["base", "lineal", "arbol", "dos_etapas"]))
    R.round(4).to_csv("final_resultados_robustez.csv", index=False)
    FF = pd.concat(FF)
    P("Fecha por tarifa, 5 semillas juntas:")
    for tar, g in FF.groupby("tarifa"):
        P(f"  {tar}: {g.groupby('semilla').uid.nunique().sum()} est., {len(g)} casos, días reales medios {g.real.mean():.2f} | " +
          " | ".join(f"{k} {(g[k]-g.real).abs().mean():.2f}" for k in ["base", "lineal", "arbol", "dos_etapas"]))

    P("\n=== 7. Estrés: comportamiento irregular no visto (modelos de la semilla 42, sin reentrenar) ===")
    ci = generar(42, irregular=True); di = variables(ci); TEi = di[di.id_estudiante.isin(te_i)]
    Fi = eval_fecha(ci, te_i, {"base": "base", **mods})
    for k in ["base", "lineal", "arbol", "dos_etapas"]:
        pg = TEi.prom_gasto_7d if k == "base" else mods[k].predict(TEi[VAR])
        P(f"{k:11s} MAE gasto {mean_absolute_error(TEi.gasto_dia, pg):.3f} | MAE fecha {(Fi[k]-Fi.real).abs().mean():.2f} días ({len(Fi)} casos)")
    loi, hii = rango(Fi[sel].values, f_lo, f_hi)
    P(f"Cobertura del rango en estrés: {100*((Fi.real>=loi)&(Fi.real<=hii)).mean():.1f} %")

    # --- figuras
    res = te.copy(); fig, ax = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    for a_, k, tt in [(ax[0], "lineal", "a) Regresión lineal"), (ax[1], "dos_etapas", "b) Dos etapas")]:
        a_.scatter(pred[k], te.gasto_dia - pred[k], s=5, alpha=.35, color="#1F4E79" if k == "dos_etapas" else "#C8102E")
        a_.axhline(0, color="k", lw=.8); a_.set_title(tt, fontsize=11); a_.set_xlabel("Gasto estimado (S/)")
        a_.spines[["top", "right"]].set_visible(False)
    ax[0].set_ylabel("Residuo: real − estimado (S/)")
    plt.tight_layout(); plt.savefig("fig_final_residuos.png", dpi=170); plt.close()

    fig, ax = plt.subplots(figsize=(3.6, 3.2))
    ax.imshow(cm, cmap="Blues")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=13, color="white" if cm[i, j] > cm.max() / 2 else "black")
    ax.set_xticks([0, 1], ["No viaja", "Viaja"]); ax.set_yticks([0, 1], ["No viaja", "Viaja"])
    ax.set_xlabel("Predicho"); ax.set_ylabel("Real"); plt.tight_layout(); plt.savefig("fig_final_matriz_confusion.png", dpi=170); plt.close()

    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    noms = {"base": "Promedio 7 días", "lineal": "Regresión lineal", "arbol": "Árbol", "dos_etapas": "Dos etapas"}
    cols = {"base": "#8C8C8C", "lineal": "#C8102E", "arbol": "#BFA27A", "dos_etapas": "#1F4E79"}
    x = np.arange(2); w = .2
    for i, k in enumerate(noms):
        vals = [(fe[k] - fe.real).abs().mean(), (Fi[k] - Fi.real).abs().mean()]
        ax.bar(x + (i - 1.5) * w, vals, w, label=noms[k], color=cols[k])
        for j, v in enumerate(vals): ax.text(x[j] + (i - 1.5) * w, v + .05, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x, ["Prueba (patrón normal)", "Estrés (patrón irregular)"]); ax.set_ylabel("Error de la fecha (días)")
    ax.legend(fontsize=8, frameon=False, ncol=2); ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout(); plt.savefig("fig_final_fecha_estres.png", dpi=170); plt.close()

    # --- exportación automática para la app (O9)
    de = mods["dos_etapas"]; li = mods["lineal"].m
    modelo = {
        "version": "2.0-final", "generado": datetime.date.today().isoformat(), "semilla": SEMILLA,
        "datos": "SINTÉTICOS (generar_dataset.py)", "variables": VAR, "modelo_principal": sel,
        "lineal": {"intercepto": float(li.intercept_), "coeficientes": dict(zip(VAR, map(float, li.coef_)))},
        "dos_etapas": {
            "logistica": {"intercepto": float(de.log.intercept_[0]), "coeficientes": dict(zip(VAR, map(float, de.log.coef_[0])))},
            "gasto_si_viaja": {"intercepto": float(de.reg.intercept_), "coeficientes": dict(zip(VAR, map(float, de.reg.coef_)))}},
        "rango_fecha": {"factor_min": round(f_lo, 4), "factor_max": round(f_hi, 4), "cobertura_objetivo": COBERTURA},
        "nota": "Gasto esperado = P(viaja) x gasto_si_viaja (recortado a 0). Rango calibrado en validación.",
    }
    json.dump(modelo, open("modelo.json", "w"), indent=2, ensure_ascii=False)
    import exportar_modelo; exportar_modelo.exportar()
    P("\nModelo exportado en modelo.json y app/modelo.js (exportar_modelo.py).")
    # casos de control para comprobar la app (Python vs JS)
    ctrl = []
    for uid in te_i[:6]:
        h = completo[completo.id_estudiante == uid].sort_values("fecha").reset_index(drop=True)
        ini = h.fecha.iloc[63]; X, _ = X_futuro(h[h.fecha < ini], ini, h.tarifa_troncal.iloc[0], 7)
        ctrl.append({"uid": uid, "inicio": ini.date().isoformat(), "tarifa": float(h.tarifa_troncal.iloc[0]),
                     "historial": [{"fecha": f.date().isoformat(), "gasto": float(g)} for f, g in zip(h.fecha[:63], h.gasto_dia[:63])],
                     "prob_7d": [round(float(x), 6) for x in de.prob(X)],
                     "gasto_7d": [round(float(x), 6) for x in mods[sel].predict(X)],
                     "dias_agotar_s20": dias_agotar(mods[sel].predict(X_futuro(h[h.fecha < ini], ini, h.tarifa_troncal.iloc[0])[0]), h.tarifa_troncal.iloc[0], SALDO0)})
    json.dump(ctrl, open("casos_control.json", "w"), ensure_ascii=False)
    open("log_modelo_final.txt", "w").write("\n".join(log) + "\n")
