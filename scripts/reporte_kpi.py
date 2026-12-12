"""Reporte automático de KPI de QuickTrack.

Lee las tablas que deja el ETL en datos_bi/ y genera informe/reporte_kpi.html: tarjetas de KPI,
alertas según umbrales de negocio, gráficos y tablas de apoyo. Se ejecuta solo al final de
scripts/etl_quicktrack.py, o a mano con:  python scripts/reporte_kpi.py
Programado (Programador de tareas de Windows o cron), el reporte se renueva sin intervención.
"""
import base64
import io
from datetime import datetime
from html import escape
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
BI_DIR = RAIZ / "datos_bi"
SALIDA = RAIZ / "informe" / "reporte_kpi.html"
GRAFICOS = RAIZ / "evidencias" / "reporte_kpi"

# Umbrales de alerta acordados para el negocio
UMBRALES = {
    "tasa_cancelacion": 0.20,  # más de 20 % de órdenes canceladas
    "csat": 3.5,  # satisfacción media bajo 3,5 / 5
    "desalineacion": 0.10,  # más de 10 % de seguimientos distintos al estado de la orden
}

ACENTO = "#2563eb"
ALERTA = "#dc2626"
GRIS = "#94a3b8"


def clp(valor, compacto=False):
    if compacto and abs(valor) >= 1_000_000:
        return "$" + f"{valor / 1_000_000:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " M"
    return "$" + f"{valor:,.0f}".replace(",", ".")


def pct(valor):
    return f"{valor * 100:.1f}".replace(".", ",") + " %"


def leer(nombre):
    return pd.read_csv(BI_DIR / f"{nombre}.csv", encoding="utf-8-sig")


def figura_a_html(fig, nombre):
    GRAFICOS.mkdir(parents=True, exist_ok=True)
    fig.savefig(GRAFICOS / f"{nombre}.png", dpi=160, bbox_inches="tight")
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return f'<img alt="{escape(nombre)}" src="data:image/png;base64,{base64.b64encode(buffer.getvalue()).decode()}">'


def estilo(ax, titulo):
    ax.set_title(titulo, loc="left", fontsize=11, fontweight="bold", color="#0f172a")
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    ax.spines["left"].set_color("#cbd5e1")
    ax.spines["bottom"].set_color("#cbd5e1")
    ax.tick_params(colors="#475569", labelsize=8)
    ax.grid(axis="y", color="#e2e8f0", linewidth=0.6)
    ax.set_axisbelow(True)


def calcular_kpis(hechos):
    cerradas = hechos["entregado"].sum() + hechos["cancelado"].sum()
    return {
        "ordenes": len(hechos),
        "monto_total": hechos["total"].sum(),
        "ingresos_entregados": hechos.loc[hechos["entregado"], "total"].sum(),
        "monto_cancelado": hechos.loc[hechos["cancelado"], "total"].sum(),
        "ticket_promedio": hechos["total"].mean(),
        "tasa_entrega": hechos["entregado"].sum() / cerradas,
        "tasa_cancelacion": hechos["cancelado"].mean(),
        "csat": hechos["puntaje_valoracion"].mean(),
        "csat_entregadas": hechos.loc[hechos["entregado"], "puntaje_valoracion"].mean(),
        "desalineacion": hechos["flag_orden_vs_seguimiento"].mean(),
        "clientes": hechos["cliente_id"].nunique(),
    }


def generar(fuente="datos_bi/"):
    hechos = leer("fact_ordenes_bi")
    mensual = leer("kpi_mensual")
    zona = leer("kpi_zona").sort_values("monto_total", ascending=False)
    clientes = leer("kpi_clientes")
    rutas = leer("kpi_rutas")
    k = calcular_kpis(hechos)

    alertas = []
    if k["tasa_cancelacion"] > UMBRALES["tasa_cancelacion"]:
        peor = zona.sort_values("tasa_cancelacion", ascending=False).iloc[0]
        alertas.append(
            f"Cancelaciones en {pct(k['tasa_cancelacion'])} de las órdenes (umbral {pct(UMBRALES['tasa_cancelacion'])}); "
            f"la zona más afectada es {peor['zona']} con {pct(peor['tasa_cancelacion'])} y {clp(peor['monto_cancelado'])} perdidos."
        )
    if k["csat"] < UMBRALES["csat"]:
        alertas.append(f"Satisfacción media {k['csat']:.2f} / 5, bajo el umbral de {UMBRALES['csat']}.".replace(".", ",", 1))
    if k["desalineacion"] > UMBRALES["desalineacion"]:
        alertas.append(
            f"{pct(k['desalineacion'])} de los seguimientos no coinciden con el estado de su orden: "
            "el cliente ve un estado de despacho distinto al real."
        )

    # Gráficos
    fig, ax = plt.subplots(figsize=(7.5, 3))
    x = range(len(mensual))
    ax.bar(x, mensual["ingresos_entregados"] / 1e6, color=ACENTO, width=0.7, label="Ingresos entregados")
    ax.plot(x, mensual["monto_cancelado"] / 1e6, color=ALERTA, marker="o", markersize=3, linewidth=1.2, label="Monto cancelado")
    paso = max(1, len(mensual) // 12)
    ax.set_xticks(list(x)[::paso], mensual["mes"][::paso], rotation=45, ha="right")
    ax.set_ylabel("Millones CLP", fontsize=8, color="#475569")
    ax.legend(fontsize=8, frameon=False)
    estilo(ax, "Ingresos entregados vs. monto cancelado por mes")
    g_mensual = figura_a_html(fig, "ingresos_mensuales")

    fig, ax = plt.subplots(figsize=(4.6, 3))
    orden = zona.sort_values("tasa_cancelacion")
    colores = [ALERTA if v > UMBRALES["tasa_cancelacion"] else ACENTO for v in orden["tasa_cancelacion"]]
    ax.barh(orden["zona"], orden["tasa_cancelacion"] * 100, color=colores)
    ax.axvline(UMBRALES["tasa_cancelacion"] * 100, color=GRIS, linestyle="--", linewidth=1)
    for i, v in enumerate(orden["tasa_cancelacion"]):
        ax.text(v * 100 + 0.8, i, pct(v), va="center", fontsize=8)
    ax.set_xlabel("% de órdenes canceladas", fontsize=8, color="#475569")
    ax.grid(axis="x", color="#e2e8f0", linewidth=0.6)
    estilo(ax, "Tasa de cancelación por zona")
    g_zona = figura_a_html(fig, "cancelacion_por_zona")

    fig, ax = plt.subplots(figsize=(4.6, 3))
    csat = hechos.groupby("estado")["puntaje_valoracion"].mean().sort_values()
    ax.barh(csat.index, csat.values, color=[ALERTA if v < UMBRALES["csat"] else ACENTO for v in csat.values])
    ax.axvline(UMBRALES["csat"], color=GRIS, linestyle="--", linewidth=1)
    ax.set_xlim(0, 5)
    for i, v in enumerate(csat.values):
        ax.text(v + 0.05, i, f"{v:.2f}".replace(".", ","), va="center", fontsize=8)
    estilo(ax, "Satisfacción media (1–5) por estado de la orden")
    g_csat = figura_a_html(fig, "satisfaccion_por_estado")

    def tabla(df, columnas):
        cab = "".join(f"<th>{escape(t)}</th>" for t, _, _ in columnas)
        filas = "".join(
            "<tr>" + "".join(f"<td>{escape(str(f(r[c])))}</td>" for _, c, f in columnas) + "</tr>" for _, r in df.iterrows()
        )
        return f"<table><thead><tr>{cab}</tr></thead><tbody>{filas}</tbody></table>"

    t_zona = tabla(
        zona,
        [
            ("Zona", "zona", str),
            ("Órdenes", "ordenes", lambda v: int(v)),
            ("Monto total", "monto_total", clp),
            ("Entregado", "ingresos_entregados", clp),
            ("Cancelado", "monto_cancelado", clp),
            ("Ticket prom.", "ticket_promedio", clp),
            ("Cancelación", "tasa_cancelacion", pct),
        ],
    )
    t_clientes = tabla(
        clientes.head(5),
        [
            ("Cliente", "nombre", str),
            ("País", "pais", str),
            ("Órdenes", "ordenes", lambda v: int(v)),
            ("Monto total", "monto_total", clp),
            ("Entregado", "ingresos_entregados", clp),
        ],
    )
    t_rutas = tabla(
        rutas.head(5),
        [
            ("Ruta", "ruta_id", str),
            ("Tramo", "tramo", str),
            ("Zona", "zona", str),
            ("Ingresos entregados", "ingresos_entregados", clp),
            ("Ingreso por km", "ingreso_por_km", clp),
        ],
    )

    tarjetas = [
        ("Ingresos entregados", clp(k["ingresos_entregados"], True), f"de {clp(k['monto_total'], True)} transaccionados", False),
        ("Órdenes", str(k["ordenes"]), f"{k['clientes']} clientes distintos", False),
        ("Ticket promedio", clp(k["ticket_promedio"]), "monto medio por orden", False),
        ("Tasa de entrega", pct(k["tasa_entrega"]), "entregadas / órdenes cerradas", False),
        ("Tasa de cancelación", pct(k["tasa_cancelacion"]), f"{clp(k['monto_cancelado'], True)} perdidos", k["tasa_cancelacion"] > UMBRALES["tasa_cancelacion"]),
        ("Satisfacción (CSAT)", f"{k['csat']:.2f}".replace(".", ",") + " / 5", "promedio de valoraciones", k["csat"] < UMBRALES["csat"]),
    ]
    html_tarjetas = "".join(
        f'<div class="kpi{" alerta" if a else ""}"><span>{escape(t)}</span><strong>{escape(v)}</strong><small>{escape(s)}</small></div>'
        for t, v, s, a in tarjetas
    )
    html_alertas = "".join(f"<li>{escape(a)}</li>" for a in alertas) or "<li>Sin alertas: todos los KPI dentro de umbral.</li>"
    generado = datetime.now().strftime("%d-%m-%Y %H:%M")

    html = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reporte de KPI · QuickTrack</title>
<style>
body{{font-family:system-ui,Segoe UI,sans-serif;margin:0;background:#f8fafc;color:#0f172a}}
main{{max-width:1040px;margin:auto;padding:28px}}
h1{{margin:0;font-size:24px}} h2{{font-size:16px;margin:28px 0 10px}}
.meta{{color:#64748b;font-size:13px;margin:4px 0 20px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
.kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px;display:flex;flex-direction:column;gap:4px}}
.kpi span{{font-size:12px;color:#64748b}} .kpi strong{{font-size:22px}} .kpi small{{font-size:11px;color:#94a3b8}}
.kpi.alerta{{border-color:#fecaca;background:#fef2f2}} .kpi.alerta strong{{color:{ALERTA}}}
.alertas{{background:#fff7ed;border:1px solid #fed7aa;border-radius:10px;padding:10px 18px 10px 34px;font-size:14px}}
.graficos{{display:grid;grid-template-columns:1fr 1fr;gap:12px}} .graficos .ancho{{grid-column:1/-1}}
.panel{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:12px}} img{{width:100%;height:auto}}
table{{width:100%;border-collapse:collapse;background:#fff;font-size:13px}}
th,td{{padding:7px 10px;border-bottom:1px solid #e2e8f0;text-align:left}} th{{background:#f1f5f9;font-weight:600}}
td:nth-child(n+3){{font-variant-numeric:tabular-nums}}
footer{{color:#94a3b8;font-size:12px;margin-top:28px}}
@media(max-width:720px){{.graficos{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>Reporte de KPI · QuickTrack</h1>
<p class="meta">Generado automáticamente el {generado} · Fuente: {escape(fuente)} · Período {escape(mensual['mes'].min())} a {escape(mensual['mes'].max())}</p>
<div class="kpis">{html_tarjetas}</div>
<h2>Alertas</h2><ul class="alertas">{html_alertas}</ul>
<h2>Tendencias y segmentos</h2>
<div class="graficos"><div class="panel ancho">{g_mensual}</div><div class="panel">{g_zona}</div><div class="panel">{g_csat}</div></div>
<h2>Resultado por zona</h2>{t_zona}
<h2>Clientes con mayor facturación</h2>{t_clientes}
<h2>Rutas más rentables (ingresos entregados)</h2>{t_rutas}
<footer>Umbrales: cancelación &gt; {pct(UMBRALES['tasa_cancelacion'])}, CSAT &lt; {UMBRALES['csat']}, desalineación de seguimiento &gt; {pct(UMBRALES['desalineacion'])}.
Se regenera en cada ejecución de scripts/etl_quicktrack.py.</footer>
</main></body></html>"""
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(html, encoding="utf-8")
    return SALIDA


if __name__ == "__main__":
    print(f"Reporte generado: {generar()}")
