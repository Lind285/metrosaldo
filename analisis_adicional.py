"""
MetroSaldo - Análisis adicional para el APF3:
  1) Estadísticas descriptivas del dataset.
  2) Análisis de errores de la regresión lineal (por día y por tipo de tarifa; sesgo de la fecha).
  3) Robustez: se repite todo el experimento con 5 semillas distintas.
  4) Sensibilidad: error de la fecha con saldos iniciales de S/ 10, 20 y 30.
Requiere haber ejecutado antes generar_dataset.py y entrenar_modelo.py (usa sus funciones).
"""
import numpy as np, pandas as pd, json, importlib, sys, io, contextlib
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeRegressor
from sklearn.metrics import mean_absolute_error

DIAS = ["lun","mar","mie","jue","vie","sab","dom"]
FER = {"2026-08-30","2026-10-08","2026-11-01","2026-12-08"}

def variables(df):
    out=[]
    for _,g in df.groupby("id_estudiante"):
        g=g.sort_values("fecha").copy(); p=g.gasto_dia.shift(1)
        g["prom_gasto_7d"]=p.rolling(7).mean(); g["dias_con_viaje_7d"]=(p>0).astype(float).rolling(7).sum()
        g["prom_mismo_dia_4sem"]=g.groupby("dia_semana").gasto_dia.transform(lambda s:s.shift(1).rolling(4).mean())
        out.append(g)
    d=pd.concat(out).dropna(subset=["prom_gasto_7d","dias_con_viaje_7d","prom_mismo_dia_4sem"])
    for k in range(1,7): d[f"dia_{DIAS[k]}"]=(d.dia_semana==k).astype(int)
    return d
VAR=[f"dia_{d}" for d in DIAS[1:]]+["es_feriado","tarifa_troncal","prom_gasto_7d","prom_mismo_dia_4sem","dias_con_viaje_7d"]

def particion(d,semilla):
    ids=np.array(sorted(d.id_estudiante.unique())); np.random.default_rng(semilla).shuffle(ids); n=len(ids)
    return ids[:int(.7*n)],ids[int(.7*n):int(.85*n)],ids[int(.85*n):]

def dias_agotar(g,tarifa,saldo0):
    s=saldo0
    for k,x in enumerate(g):
        s-=x
        if s<tarifa: return k
    return None

def eval_fecha(completo,ids_test,modelos,saldo0):
    err={k:[] for k in modelos}; signo={k:[] for k in modelos}
    for uid in ids_test:
        h=completo[completo.id_estudiante==uid].sort_values("fecha").reset_index(drop=True); t=h.tarifa_troncal.iloc[0]
        for i in range(35,len(h)-30,7):
            ini=h.fecha.iloc[i]; real=dias_agotar(h.gasto_dia.iloc[i:].values,t,saldo0)
            if real is None or real>30: continue
            pas=h[h.fecha<ini]; p7=pas.gasto_dia.tail(7).mean(); v7=(pas.gasto_dia.tail(7)>0).sum()
            X=[]
            for k in range(60):
                f=ini+pd.Timedelta(days=k); dow=f.weekday()
                x={f"dia_{DIAS[j]}":int(dow==j) for j in range(1,7)}
                x.update(es_feriado=0,tarifa_troncal=t,prom_gasto_7d=p7,prom_mismo_dia_4sem=pas[pas.dia_semana==dow].gasto_dia.tail(4).mean(),dias_con_viaje_7d=v7)
                X.append(x)
            X=pd.DataFrame(X)[VAR]
            for nom,m in modelos.items():
                pg=np.full(60,p7) if m=="base" else np.clip(m.predict(X),0,None)
                pr=dias_agotar(pg,t,saldo0); pr=60 if pr is None else pr
                err[nom].append(abs(pr-real)); signo[nom].append(pr-real)
    return err,signo

def experimento(semilla,saldos=(20.0,)):
    gd=importlib.import_module("generar_dataset")
    gd.rng=np.random.default_rng(semilla)
    filas=[]
    for p in [gd.crear_perfil(i) for i in range(1,gd.N_ESTUDIANTES+1)]: filas.extend(gd.simular(p))
    completo=pd.DataFrame(filas); completo["fecha"]=pd.to_datetime(completo.fecha)
    d=variables(completo); tr_i,va_i,te_i=particion(d,semilla)
    tr,va,te=(d[d.id_estudiante.isin(s)] for s in (tr_i,va_i,te_i))
    mejor=None
    for dep in [2,3,4,5,6,8]:
        for leaf in [5,20,50]:
            a=DecisionTreeRegressor(max_depth=dep,min_samples_leaf=leaf,random_state=semilla).fit(tr[VAR],tr.gasto_dia)
            m=mean_absolute_error(va.gasto_dia,a.predict(va[VAR]))
            if mejor is None or m<mejor[0]: mejor=(m,dep,leaf)
    tv=pd.concat([tr,va])
    lin=LinearRegression().fit(tv[VAR],tv.gasto_dia)
    arb=DecisionTreeRegressor(max_depth=mejor[1],min_samples_leaf=mejor[2],random_state=semilla).fit(tv[VAR],tv.gasto_dia)
    res={"semilla":semilla,
         "MAE_base":mean_absolute_error(te.gasto_dia,te.prom_gasto_7d),
         "MAE_lineal":mean_absolute_error(te.gasto_dia,np.clip(lin.predict(te[VAR]),0,None)),
         "MAE_arbol":mean_absolute_error(te.gasto_dia,arb.predict(te[VAR]))}
    fechas={}
    for s0 in saldos:
        e,sg=eval_fecha(completo,te_i,{"base":"base","lineal":lin,"arbol":arb},s0)
        fechas[s0]=(e,sg)
    return res,fechas,(completo,d,te,lin)

if __name__=="__main__":
    with contextlib.redirect_stdout(io.StringIO()):
        res42,fechas42,(completo,d,te,lin)=experimento(42,saldos=(10.0,20.0,30.0))
    print("=== 1. Estadísticas del dataset (semilla 42) ===")
    print("Registros:",len(completo),"| variables originales:",completo.shape[1],"| utilizables:",len(d))
    perf=completo.drop_duplicates("id_estudiante")
    print("Estudiantes por tarifa:",perf.tipo_tarifa.value_counts().to_dict())
    usa=completo.groupby("id_estudiante").viajes_integrada.sum()>0
    print("Estudiantes con viajes integrados:",int(usa.sum()),"de",len(usa))
    print("Días sin viaje: %.1f %%"%(100*(completo.gasto_dia==0).mean()))
    print("Gasto diario: media %.2f | mediana %.2f | máx %.2f"%(completo.gasto_dia.mean(),completo.gasto_dia.median(),completo.gasto_dia.max()))
    print("Gasto promedio por tipo de día:",completo.groupby("es_fin_de_semana").gasto_dia.mean().round(2).to_dict())
    print("Viajes por día con viaje:",((completo.viajes_troncal+completo.viajes_integrada)[completo.gasto_dia>0]).value_counts().sort_index().to_dict())

    print("\n=== 2. Análisis de errores (regresión lineal, prueba, semilla 42) ===")
    te=te.copy(); te["pred"]=np.clip(lin.predict(te[VAR]),0,None); te["err"]=te.gasto_dia-te.pred
    print("MAE por día de la semana:",te.groupby("dia_semana").apply(lambda g:round(mean_absolute_error(g.gasto_dia,g.pred),2)).rename(index=dict(enumerate(DIAS))).to_dict())
    print("MAE por tipo de tarifa:",te.groupby("tipo_tarifa").apply(lambda g:round(mean_absolute_error(g.gasto_dia,g.pred),2)).to_dict())
    print("MAE días con viaje real: %.2f | días sin viaje real: %.2f"%(mean_absolute_error(te[te.gasto_dia>0].gasto_dia,te[te.gasto_dia>0].pred),mean_absolute_error(te[te.gasto_dia==0].gasto_dia,te[te.gasto_dia==0].pred)))
    print("Días sin viaje en que el modelo predijo > S/ 1: %.1f %%"%(100*(te[te.gasto_dia==0].pred>1).mean()))
    e,sg=fechas42[20.0]; sl=np.array(sg["lineal"])
    print("Fecha (saldo S/20): predijo MÁS TARDE que la real en %.1f %% de casos, MÁS TEMPRANO en %.1f %%, exacto en %.1f %%"%(100*(sl>0).mean(),100*(sl<0).mean(),100*(sl==0).mean()))
    print("Error máximo en días (lineal): %d"%np.max(np.abs(sl)))
    fig,ax=plt.subplots(figsize=(7,4))
    vals,cnt=np.unique(sl,return_counts=True); ax.bar(vals,cnt,color="#C8102E")
    ax.set_xlabel("Error en días (predicha − real). Positivo = la app anuncia una fecha más tardía"); ax.set_ylabel("Casos")
    ax.set_title("Distribución del error de la fecha de agotamiento (regresión lineal)")
    plt.tight_layout(); plt.savefig("fig7_error_fecha.png",dpi=150); plt.close()

    print("\n=== 3. Sensibilidad al saldo inicial (semilla 42, prueba) ===")
    for s0,(e,_) in fechas42.items():
        print("Saldo S/ %.0f: casos %d | MAE días base %.2f | lineal %.2f | árbol %.2f"%(s0,len(e["lineal"]),np.mean(e["base"]),np.mean(e["lineal"]),np.mean(e["arbol"])))

    print("\n=== 4. Robustez: 5 semillas (dataset y partición distintos) ===")
    filas=[res42|{"MAEdias_lineal":np.mean(fechas42[20.0][0]["lineal"]),"MAEdias_base":np.mean(fechas42[20.0][0]["base"])}]
    for s in [1,7,123,2026]:
        with contextlib.redirect_stdout(io.StringIO()):
            r,f,_=experimento(s)
        filas.append(r|{"MAEdias_lineal":np.mean(f[20.0][0]["lineal"]),"MAEdias_base":np.mean(f[20.0][0]["base"])})
    rob=pd.DataFrame(filas).round(3); print(rob.to_string(index=False))
    print("Media ± desv. MAE lineal (S/): %.3f ± %.3f | MAE días lineal: %.2f ± %.2f | MAE días base: %.2f ± %.2f"%(
        rob.MAE_lineal.mean(),rob.MAE_lineal.std(),rob.MAEdias_lineal.mean(),rob.MAEdias_lineal.std(),rob.MAEdias_base.mean(),rob.MAEdias_base.std()))
    rob.to_csv("resultados_robustez.csv",index=False)
