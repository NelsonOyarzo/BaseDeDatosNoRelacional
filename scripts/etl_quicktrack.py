"""ETL de QuickTrack: MongoDB -> transformación (pandas) -> datos_bi/ -> Power BI.

Uso:
    python scripts/etl_quicktrack.py              extrae desde MongoDB Atlas (MONGO_URI, .env o la pide)
    python scripts/etl_quicktrack.py --local      extrae desde datos/*.json (sin red, mismas transformaciones)
    python scripts/etl_quicktrack.py --publicar   además guarda las tablas BI como colecciones en Atlas

Al terminar genera el reporte automático de KPI (scripts/reporte_kpi.py), salvo con --sin-reporte.
Registro de cada paso: evidencias/etl.log. Resumen de la ejecución: evidencias/etl_resumen.json.
"""
import argparse
import getpass
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

from cargar_modelo_bi import INDICES, construir_modelo  # noqa: E402

DATOS_DIR = RAIZ / "datos"
BI_DIR = RAIZ / "datos_bi"
EVIDENCIAS = RAIZ / "evidencias"
DB_NAME = os.getenv("MONGO_DB", "QuickTrack")

log = logging.getLogger("etl_quicktrack")

# ---------------------------------------------------------------- 1. Extracción
# Cada colección se lee con un filtro y una proyección: solo viajan los atributos que usa el análisis
# (selección RICE) y se descartan en origen el correo (dato personal) y los documentos inválidos.
CONSULTAS = {
    "clientes": ({}, {"nombre": 1, "pais": 1, "fecha_registro": 1}),
    "ordenes_entrega": (
        {"total": {"$gt": 0}, "estado": {"$in": ["En preparación", "En tránsito", "Entregado", "Cancelado"]}},
        {"cliente_id": 1, "ruta_id": 1, "fecha_envio": 1, "estado": 1, "medio_pago": 1, "total": 1},
    ),
    "rutas": ({}, {"zona": 1, "ciudad_origen": 1, "ciudad_destino": 1, "distancia_km": 1}),
    "seguimiento": ({"historial.0": {"$exists": True}}, {"orden_id": 1, "estado_actual": 1, "historial": 1}),
    "valoraciones": ({"puntaje": {"$gte": 1, "$lte": 5}}, {"orden_id": 1, "puntaje": 1, "comentario": 1}),
}

# Consulta de control sobre la estructura anidada: cuenta los eventos del historial por estado
# directamente en MongoDB, para comprobar que el desanidado en pandas no pierde ni duplica filas.
PIPELINE_HISTORIAL = [
    {"$unwind": "$historial"},
    {"$group": {"_id": "$historial.estado", "eventos": {"$sum": 1}}},
    {"$sort": {"eventos": -1}},
]


def leer_env():
    archivo = RAIZ / ".env"
    if not archivo.exists():
        return {}
    valores = {}
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def extraer_atlas():
    from pymongo import MongoClient

    env = leer_env()
    uri = os.getenv("MONGO_URI") or env.get("MONGO_URI") or getpass.getpass("URI de conexión de MongoDB Atlas: ")
    nombre_db = os.getenv("MONGO_DB") or env.get("MONGO_DB") or DB_NAME
    cliente = MongoClient(uri, serverSelectionTimeoutMS=8000)
    try:
        cliente.admin.command("ping")
        db = cliente[nombre_db]
        origen = {}
        for coleccion, (filtro, proyeccion) in CONSULTAS.items():
            origen[coleccion] = list(db[coleccion].find(filtro, proyeccion))
            log.info("Extracción %s: filtro=%s -> %d documentos", coleccion, json.dumps(filtro, ensure_ascii=False), len(origen[coleccion]))
        control = {d["_id"]: d["eventos"] for d in db.seguimiento.aggregate(PIPELINE_HISTORIAL)}
        log.info("Control $unwind historial en MongoDB: %s", control)
        return origen, control, cliente, db
    except Exception:
        cliente.close()
        raise


def leer_json(nombre):
    texto = (DATOS_DIR / f"{nombre}.json").read_text(encoding="utf-8").strip()
    if texto.startswith("["):
        return json.loads(texto)
    return [json.loads(linea) for linea in texto.splitlines() if linea.strip()]


def extraer_local():
    """Misma extracción sobre los JSON originales: aplica los filtros y proyecciones de CONSULTAS en Python."""
    validos = {"En preparación", "En tránsito", "Entregado", "Cancelado"}
    filtros = {
        "clientes": lambda d: True,
        "ordenes_entrega": lambda d: float(d.get("total", 0)) > 0 and d.get("estado") in validos,
        "rutas": lambda d: True,
        "seguimiento": lambda d: bool(d.get("historial")),
        "valoraciones": lambda d: 1 <= d.get("puntaje", 0) <= 5,
    }
    origen = {}
    for coleccion, (_, proyeccion) in CONSULTAS.items():
        campos = ["_id", *proyeccion]
        origen[coleccion] = [{c: d[c] for c in campos if c in d} for d in leer_json(coleccion) if filtros[coleccion](d)]
        log.info("Extracción local %s: %d documentos", coleccion, len(origen[coleccion]))
    control = {}
    for s in origen["seguimiento"]:
        for evento in s["historial"]:
            control[evento["estado"]] = control.get(evento["estado"], 0) + 1
    log.info("Control historial (local): %s", control)
    return origen, control


# ------------------------------------------------------------ 2. Transformación
def construir_tablas(origen):
    """Modelo estrella (reutiliza cargar_modelo_bi) más dimensiones y tablas de KPI agregadas."""
    modelo = construir_modelo(
        origen["clientes"], origen["ordenes_entrega"], origen["rutas"], origen["seguimiento"], origen["valoraciones"]
    )
    hechos = pd.DataFrame(modelo["fact_ordenes_bi"])
    hechos["fecha_envio"] = pd.to_datetime(hechos["fecha_envio"])
    hechos["total"] = hechos["total"].astype(float).round(2)
    hechos["entregado"] = hechos["estado"].eq("Entregado")
    hechos["cancelado"] = hechos["estado"].eq("Cancelado")
    hechos["abierta"] = hechos["estado"].isin(["En preparación", "En tránsito"])
    hechos["anio"] = hechos["fecha_envio"].dt.year
    log.info("Transformación: %d órdenes en la tabla de hechos", len(hechos))

    clientes = pd.DataFrame(origen["clientes"]).rename(columns={"_id": "cliente_id"})
    clientes["cliente_id"] = clientes["cliente_id"].astype(int)
    clientes["fecha_registro"] = pd.to_datetime(clientes["fecha_registro"]).dt.tz_localize(None)
    primera = hechos.groupby("cliente_id")["fecha_envio"].min().rename("primera_orden")
    clientes = clientes.merge(primera, on="cliente_id", how="left")
    clientes["mes_primera_orden"] = clientes["primera_orden"].dt.strftime("%Y-%m")

    rutas = pd.DataFrame(origen["rutas"]).rename(columns={"_id": "ruta_id"})
    rutas["distancia_km"] = rutas["distancia_km"].astype(float)
    rutas["tramo"] = rutas["ciudad_origen"] + " → " + rutas["ciudad_destino"]
    hechos = hechos.merge(rutas[["ruta_id", "distancia_km"]], on="ruta_id", how="left")

    def resumen(grupo):
        cerradas = grupo["entregado"].sum() + grupo["cancelado"].sum()
        return pd.Series(
            {
                "ordenes": len(grupo),
                "monto_total": grupo["total"].sum(),
                "ingresos_entregados": grupo.loc[grupo["entregado"], "total"].sum(),
                "monto_cancelado": grupo.loc[grupo["cancelado"], "total"].sum(),
                "monto_abierto": grupo.loc[grupo["abierta"], "total"].sum(),
                "ticket_promedio": grupo["total"].mean(),
                "tasa_entrega": grupo["entregado"].sum() / cerradas if cerradas else None,
                "tasa_cancelacion": grupo["cancelado"].mean(),
                "csat": grupo["puntaje_valoracion"].mean(),
            }
        )

    kpi_mensual = hechos.groupby("mes").apply(resumen, include_groups=False).reset_index()
    nuevos = clientes.groupby("mes_primera_orden").size().rename("clientes_nuevos")
    kpi_mensual = kpi_mensual.merge(nuevos, left_on="mes", right_index=True, how="left").fillna({"clientes_nuevos": 0})
    kpi_mensual["ingresos_acumulados"] = kpi_mensual["ingresos_entregados"].cumsum()

    kpi_zona = hechos.groupby("zona").apply(resumen, include_groups=False).reset_index()
    kpi_medio_pago = hechos.groupby("medio_pago").apply(resumen, include_groups=False).reset_index()

    kpi_clientes = hechos.groupby("cliente_id").apply(resumen, include_groups=False).reset_index()
    kpi_clientes = kpi_clientes.merge(clientes[["cliente_id", "nombre", "pais"]], on="cliente_id", how="left")
    kpi_clientes["frecuente"] = kpi_clientes["ordenes"] >= 2
    kpi_clientes = kpi_clientes.sort_values("monto_total", ascending=False)

    kpi_rutas = hechos.groupby("ruta_id").apply(resumen, include_groups=False).reset_index()
    kpi_rutas = kpi_rutas.merge(rutas[["ruta_id", "tramo", "zona", "distancia_km"]], on="ruta_id", how="left")
    kpi_rutas["ingreso_por_km"] = kpi_rutas["ingresos_entregados"] / kpi_rutas["distancia_km"]
    kpi_rutas = kpi_rutas.sort_values("ingresos_entregados", ascending=False)

    tablas = {
        "fact_ordenes_bi": hechos.drop(columns=["distancia_km"]),
        "bridge_seguimiento_historial": pd.DataFrame(modelo["bridge_seguimiento_historial"]),
        "clientes_cosmos_etl": pd.DataFrame(modelo["clientes_cosmos_etl"]),
        "rice_atributos": pd.DataFrame(modelo["rice_atributos"]),
        "dim_clientes": clientes,
        "dim_rutas": rutas,
        "kpi_mensual": kpi_mensual,
        "kpi_zona": kpi_zona,
        "kpi_medio_pago": kpi_medio_pago,
        "kpi_clientes": kpi_clientes,
        "kpi_rutas": kpi_rutas,
    }
    for nombre, df in tablas.items():
        for col in ("ordenes", "clientes_nuevos"):
            if col in df:
                df[col] = df[col].astype(int)
        for col in df.select_dtypes("float").columns:
            df[col] = df[col].round(4 if col.startswith(("tasa", "csat")) else 2)
        log.info("Tabla %s: %d filas, %d columnas", nombre, len(df), df.shape[1])
    return tablas


def validar(tablas, control):
    hechos = tablas["fact_ordenes_bi"]
    puente = tablas["bridge_seguimiento_historial"]
    desanidado = puente["estado_historial"].value_counts().to_dict()
    assert desanidado == control, f"El desanidado no coincide con MongoDB: {desanidado} != {control}"
    assert hechos["_id"].is_unique, "Órdenes duplicadas en la tabla de hechos"
    assert hechos["zona"].notna().all(), "Órdenes sin ruta"
    assert abs(tablas["kpi_mensual"]["monto_total"].sum() - hechos["total"].sum()) < 0.01, "Los agregados no cuadran"
    log.info("Validaciones OK: desanidado = conteo de control del historial, ids únicos, todas con zona, agregados cuadran")


# ------------------------------------------------------------------ 3. Carga
def cargar_csv(tablas):
    BI_DIR.mkdir(exist_ok=True)
    for nombre, df in tablas.items():
        salida = df.copy()
        for col in salida.select_dtypes("datetime").columns:
            salida[col] = salida[col].dt.strftime("%Y-%m-%d")
        salida.to_csv(BI_DIR / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    log.info("Carga: %d archivos CSV en %s", len(tablas), BI_DIR.relative_to(RAIZ))


def publicar_atlas(db, tablas):
    from pymongo import ASCENDING

    for nombre, df in tablas.items():
        docs = json.loads(df.to_json(orient="records", date_format="iso"))
        db[nombre].drop()
        if docs:
            db[nombre].insert_many(docs)
        for campo in INDICES.get(nombre, []):
            db[nombre].create_index([(campo, ASCENDING)])
        log.info("Publicado en Atlas: %s (%d documentos)", nombre, len(docs))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--local", action="store_true", help="extraer desde datos/*.json en vez de Atlas")
    parser.add_argument("--publicar", action="store_true", help="guardar las tablas BI como colecciones en Atlas")
    parser.add_argument("--sin-reporte", action="store_true", help="no generar el reporte automático de KPI")
    args = parser.parse_args()

    EVIDENCIAS.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[logging.FileHandler(EVIDENCIAS / "etl.log", encoding="utf-8"), logging.StreamHandler()],
        force=True,
    )
    inicio = datetime.now(timezone.utc)
    fuente = "datos/*.json (local)" if args.local else f"MongoDB Atlas ({DB_NAME})"
    log.info("=== ETL QuickTrack: inicio, fuente %s ===", fuente)

    cliente = db = None
    try:
        if args.local:
            if args.publicar:
                raise SystemExit("--publicar requiere extraer desde Atlas (sin --local)")
            origen, control = extraer_local()
        else:
            origen, control, cliente, db = extraer_atlas()
        tablas = construir_tablas(origen)
        validar(tablas, control)
        cargar_csv(tablas)
        if args.publicar:
            publicar_atlas(db, tablas)
    finally:
        if cliente is not None:
            cliente.close()

    duracion = (datetime.now(timezone.utc) - inicio).total_seconds()
    resumen = {
        "ejecucion": inicio.isoformat(timespec="seconds"),
        "fuente": fuente,
        "duracion_s": round(duracion, 2),
        "documentos_extraidos": {k: len(v) for k, v in origen.items()},
        "tablas_generadas": {k: len(v) for k, v in tablas.items()},
    }
    (EVIDENCIAS / "etl_resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("=== ETL terminado en %.2f s ===", duracion)

    if not args.sin_reporte:
        from reporte_kpi import generar

        salida = generar(fuente=fuente)
        log.info("Reporte de KPI generado: %s", salida.relative_to(RAIZ))


if __name__ == "__main__":
    main()
