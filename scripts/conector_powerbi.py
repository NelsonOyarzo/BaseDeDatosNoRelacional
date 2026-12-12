r"""Conector de Power BI Desktop para QuickTrack (Obtener datos > Script de Python).

Cada DataFrame de este script aparece en Power BI como una tabla. Los datos salen de:
  1. Las colecciones BI de MongoDB Atlas (las publica `etl_quicktrack.py --publicar`), si hay MONGO_URI.
  2. Si no hay URI o Atlas no responde: los CSV que deja el ETL en datos_bi/.

Los números y fechas se entregan ya tipados. Así se evita el error de la EP3: al importar el CSV
con configuración regional es-CL, Power BI leía 134152.77 como 13 415 277 y la facturación
aparecía multiplicada por 100 (962 mill. en vez de 10,9 mill.).

Ubicación del repositorio: variable de entorno QUICKTRACK_REPO, o la carpeta padre de este script
cuando se ejecuta fuera de Power BI. Dentro de Power BI se puede fijar REPO_POR_DEFECTO.
"""
import os
from pathlib import Path

import pandas as pd

REPO_POR_DEFECTO = r"C:\Users\nelca\Desktop\db3\BaseDeDatosNoRelacional"

try:
    REPO = Path(__file__).resolve().parent.parent
except NameError:  # Power BI ejecuta el script sin __file__
    REPO = Path(os.getenv("QUICKTRACK_REPO", REPO_POR_DEFECTO))

TABLAS = [
    "fact_ordenes_bi",
    "bridge_seguimiento_historial",
    "dim_clientes",
    "dim_rutas",
    "clientes_cosmos_etl",
    "rice_atributos",
    "kpi_mensual",
    "kpi_zona",
    "kpi_medio_pago",
    "kpi_clientes",
    "kpi_rutas",
]
FECHAS = {"fecha_envio", "fecha_registro", "fecha_evento", "primera_orden"}
TEXTO = {"_id", "ruta_id", "orden_id", "seguimiento_id", "mes", "mes_primera_orden"}


def leer_env():
    valores = {}
    archivo = REPO / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                clave, valor = linea.split("=", 1)
                valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def desde_atlas():
    env = leer_env()
    uri = os.getenv("MONGO_URI") or env.get("MONGO_URI", "")
    if not uri or "USUARIO" in uri:
        return None
    try:
        from pymongo import MongoClient

        with MongoClient(uri, serverSelectionTimeoutMS=5000) as cliente:
            db = cliente[os.getenv("MONGO_DB") or env.get("MONGO_DB", "QuickTrack")]
            tablas = {t: pd.DataFrame(list(db[t].find({}))) for t in TABLAS}
        if any(df.empty for df in tablas.values()):
            print("Aviso: faltan colecciones BI en Atlas (ejecutar etl_quicktrack.py --publicar). Se usan los CSV.")
            return None
        return tablas
    except Exception as error:  # sin red, IP no autorizada, etc.
        print(f"Aviso: Atlas no disponible ({type(error).__name__}). Se usan los CSV de datos_bi.")
        return None


def desde_csv():
    return {t: pd.read_csv(REPO / "datos_bi" / f"{t}.csv", encoding="utf-8-sig") for t in TABLAS}


def tipar(df):
    for col in df.columns:
        if col in FECHAS:
            df[col] = pd.to_datetime(df[col], errors="coerce")
        elif col in TEXTO:
            df[col] = df[col].astype(str)
        elif col.startswith("flag_") or col in {"entregado", "cancelado", "abierta", "frecuente", "cliente_activo_cosmos"}:
            df[col] = df[col].astype(str).str.lower().eq("true")
        elif df[col].dtype == object:
            convertido = pd.to_numeric(df[col], errors="coerce")
            if convertido.notna().sum() == df[col].notna().sum() and df[col].notna().any():
                df[col] = convertido
    return df


datos = desde_atlas() or desde_csv()
datos = {nombre: tipar(df) for nombre, df in datos.items()}

# Power BI toma estas variables como tablas
fact_ordenes_bi = datos["fact_ordenes_bi"]
bridge_seguimiento_historial = datos["bridge_seguimiento_historial"]
dim_clientes = datos["dim_clientes"]
dim_rutas = datos["dim_rutas"]
clientes_cosmos_etl = datos["clientes_cosmos_etl"]
rice_atributos = datos["rice_atributos"]
kpi_mensual = datos["kpi_mensual"]
kpi_zona = datos["kpi_zona"]
kpi_medio_pago = datos["kpi_medio_pago"]
kpi_clientes = datos["kpi_clientes"]
kpi_rutas = datos["kpi_rutas"]

if __name__ == "__main__":
    for nombre, df in datos.items():
        print(f"{nombre}: {len(df)} filas")
    print(f"Facturación total: {fact_ordenes_bi['total'].sum():,.2f}")
