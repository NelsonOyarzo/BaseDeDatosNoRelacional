"""Figuras del Examen Final Transversal (EFT).

Genera en evidencias/eft/:
  arquitectura_flujo_datos.png  diagrama de arquitectura: MongoDB -> extracción -> transformación -> carga -> Power BI
  boceto_dashboard.png          diseño del tablero de control con los KPI reales que calcula el ETL
y en informe/:
  Linea_de_tiempo_QuickTrack.pdf  línea de tiempo del proyecto (apoyo visual de la presentación)

Requiere haber ejecutado antes scripts/etl_quicktrack.py.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
BI = RAIZ / "datos_bi"
SALIDA = RAIZ / "evidencias" / "eft"
INFORME = RAIZ / "informe"

AZUL, VERDE, NARANJA, MORADO, ROJO = "#2563eb", "#16a34a", "#ea580c", "#7c3aed", "#dc2626"
TINTA, SUAVE, BORDE = "#0f172a", "#475569", "#cbd5e1"


def caja(ax, x, y, w, h, titulo, lineas, color, fondo="#ffffff", tam=8.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.012", fc=fondo, ec=color, lw=1.6))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.055), w, 0.055, boxstyle="round,pad=0.008,rounding_size=0.012", fc=color, ec=color, lw=1.6))
    ax.text(x + w / 2, y + h - 0.028, titulo, ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    ax.text(x + 0.012, y + h - 0.075, "\n".join(lineas), ha="left", va="top", color=TINTA, fontsize=tam, linespacing=1.45)


def flecha(ax, x1, y1, x2, y2, texto=None, color=SUAVE):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, color=color, lw=1.6))
    if texto:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.018, texto, ha="center", va="bottom", fontsize=7, color=SUAVE, style="italic")


def arquitectura():
    fig, ax = plt.subplots(figsize=(15, 8.2))
    ax.set_xlim(-0.01, 1.01)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.0, 0.985, "QuickTrack · Arquitectura del flujo de datos", fontsize=15, fontweight="bold", color=TINTA, va="top")
    ax.text(0.0, 0.945, "De la base NoSQL a los indicadores de decisión: fuente → extracción → transformación → carga → visualización",
            fontsize=9.5, color=SUAVE, va="top")

    w, h, y = 0.178, 0.52, 0.33
    xs = [0.0, 0.205, 0.41, 0.615, 0.82]
    caja(ax, xs[0], y, w, h, "1 · FUENTE NoSQL", [
        "MongoDB Atlas (M0)", "Base QuickTrack", "", "Colecciones (100 docs c/u):",
        " • clientes", " • ordenes_entrega", " • rutas", " • seguimiento", "   └ historial [ ] anidado", " • valoraciones",
        "", "Índices simples, únicos", "y compuestos (IE6)", "", "Clientes activos desde", "Azure Cosmos DB (4)"], VERDE)
    caja(ax, xs[1], y, w, h, "2 · EXTRACCIÓN", [
        "Python 3 + PyMongo", "etl_quicktrack.py", "", "find(filtro, proyección):",
        " • total > 0, estado válido", " • puntaje entre 1 y 5", " • historial no vacío",
        " • sin correo (dato personal)", "", "aggregate de control:", " $unwind historial", " $group por estado",
        "", "Modo --local: mismos", "filtros sobre datos/*.json"], AZUL)
    caja(ax, xs[2], y, w, h, "3 · TRANSFORMACIÓN", [
        "Pandas", "", "• cli_99 → 99 (entero)", "• texto ISO → fecha", "• fecha → mes AAAA-MM",
        "• desanidado historial", "  (302 eventos)", "• unión órdenes-rutas-", "  seguimiento-valoración",
        "• 6 banderas de calidad", "• selección RICE", "• agregados: mes, zona,", "  cliente, ruta, medio pago",
        "• validación cruzada", "  contra $unwind"], NARANJA)
    caja(ax, xs[3], y, w, h, "4 · CARGA / STAGING", [
        "datos_bi/ (11 CSV)", "", "Modelo estrella:", " • fact_ordenes_bi", " • dim_clientes, dim_rutas",
        " • bridge_seguimiento_", "   historial", "", "Tablas KPI:", " • kpi_mensual, kpi_zona", " • kpi_clientes, kpi_rutas",
        " • kpi_medio_pago", "", "--publicar: colecciones", "BI en Atlas"], MORADO)
    caja(ax, xs[4], y, w, h, "5 · VISUALIZACIÓN", [
        "Power BI Desktop", "conector_powerbi.py", "(datos ya tipados)", "", "• Relaciones 1:N", "• Medidas DAX",
        "• 6 KPI + segmentadores", "  zona / estado / mes", "", "Reporte automático:", "reporte_kpi.html", "(alertas por umbral)",
        "", "Interfaz web + API", "FastAPI (tiempo real)"], ROJO)
    for a, b in zip(xs[:-1], xs[1:]):
        flecha(ax, a + w + 0.002, y + h / 2, b - 0.002, y + h / 2)

    # Banda inferior: operación y automatización
    ax.add_patch(FancyBboxPatch((0.0, 0.05), 1.0, 0.2, boxstyle="round,pad=0.008,rounding_size=0.012", fc="#f8fafc", ec=BORDE))
    ax.text(0.012, 0.225, "Operación y automatización", fontsize=10, fontweight="bold", color=TINTA, va="top")
    ax.text(0.012, 0.185, "\n".join([
        "• API REST FastAPI (/api/v1): CRUD de órdenes con validación, 11 consultas C1–C11 e integridad. Probada con Postman/Newman: 81 solicitudes, 431 aserciones, 0 fallas.",
        "• actualizar_bi.bat / actualizar_bi.sh: ejecuta el ETL y regenera el reporte; se programa a diario con el Programador de tareas de Windows o cron.",
        "• Power BI: botón Actualizar (o actualización programada en Power BI Service con gateway personal) vuelve a correr el conector sobre los datos nuevos.",
        "• Trazabilidad: evidencias/etl.log (cada paso con conteos), evidencias/etl_resumen.json y evidencias/api.log.",
    ]), fontsize=8.4, color=TINTA, va="top", linespacing=1.6)
    flecha(ax, xs[4] + w / 2, y, xs[4] + w / 2, 0.255, color=ROJO)
    flecha(ax, xs[1] + w / 2, 0.255, xs[1] + w / 2, y, color=AZUL)
    fig.savefig(SALIDA / "arquitectura_flujo_datos.png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def clp_m(v):
    return f"${v / 1e6:,.1f} M".replace(".", ",")


def boceto():
    f = pd.read_csv(BI / "fact_ordenes_bi.csv")
    mensual = pd.read_csv(BI / "kpi_mensual.csv")
    zona = pd.read_csv(BI / "kpi_zona.csv")
    clientes = pd.read_csv(BI / "kpi_clientes.csv")
    pago = pd.read_csv(BI / "kpi_medio_pago.csv")
    entregadas, canceladas = (f.estado == "Entregado").sum(), (f.estado == "Cancelado").sum()

    fig = plt.figure(figsize=(16, 9.6), facecolor="#f1f5f9")
    fig.text(0.02, 0.965, "QuickTrack · Tablero de control logístico", fontsize=17, fontweight="bold", color=TINTA)
    fig.text(0.02, 0.938, "Página 1: Resumen ejecutivo  ·  Fuente: MongoDB Atlas vía ETL Python  ·  Período 2022-01 a 2024-06",
             fontsize=9.5, color=SUAVE)
    # Segmentadores
    for i, (t, v) in enumerate([("Zona", "Todas ▾"), ("Estado", "Todos ▾"), ("Año", "2022 · 2023 · 2024"), ("Medio de pago", "Todos ▾")]):
        x = 0.56 + i * 0.108
        fig.patches.append(FancyBboxPatch((x, 0.935), 0.1, 0.04, boxstyle="round,pad=0.003", fc="white", ec=BORDE, transform=fig.transFigure))
        fig.text(x + 0.006, 0.962, t, fontsize=7, color=SUAVE)
        fig.text(x + 0.006, 0.942, v, fontsize=8.5, color=TINTA)

    kpis = [
        ("Ingresos entregados", clp_m(f.loc[f.estado == "Entregado", "total"].sum()), f"de {clp_m(f.total.sum())} transaccionados", AZUL),
        ("Ventas mensuales (prom.)", clp_m(mensual.monto_total.mean()), "monto medio por mes", AZUL),
        ("Ticket promedio", f"${f.total.mean():,.0f}".replace(",", "."), "por orden", AZUL),
        ("Tasa de entrega", f"{entregadas / (entregadas + canceladas) * 100:.0f} %", "entregadas / cerradas", NARANJA),
        ("Tasa de cancelación", f"{canceladas / len(f) * 100:.0f} %", f"{clp_m(f.loc[f.estado == 'Cancelado', 'total'].sum())} perdidos", ROJO),
        ("Satisfacción (CSAT)", f"{f.puntaje_valoracion.mean():.2f} / 5".replace(".", ","), "meta ≥ 3,5", ROJO),
        ("Clientes nuevos", f"{int(mensual.clientes_nuevos.sum())}", f"{int(clientes.frecuente.sum())} frecuentes (≥ 2 órdenes)", AZUL),
    ]
    for i, (t, v, s, c) in enumerate(kpis):
        x = 0.02 + i * 0.137
        fig.patches.append(FancyBboxPatch((x, 0.8), 0.128, 0.105, boxstyle="round,pad=0.004", fc="white", ec=BORDE, transform=fig.transFigure))
        fig.patches.append(FancyBboxPatch((x, 0.8), 0.004, 0.105, boxstyle="square,pad=0", fc=c, ec=c, transform=fig.transFigure))
        fig.text(x + 0.012, 0.88, t, fontsize=8.5, color=SUAVE)
        fig.text(x + 0.012, 0.837, v, fontsize=17, fontweight="bold", color=c if c == ROJO else TINTA)
        fig.text(x + 0.012, 0.81, s, fontsize=7.3, color="#94a3b8")

    def panel(rect, titulo):
        ax = fig.add_axes(rect)
        ax.set_title(titulo, loc="left", fontsize=10.5, fontweight="bold", color=TINTA, pad=8)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
        for lado in ("left", "bottom"):
            ax.spines[lado].set_color(BORDE)
        ax.tick_params(colors=SUAVE, labelsize=7.5)
        ax.set_facecolor("white")
        return ax

    ax = panel([0.04, 0.44, 0.55, 0.29], "① Ventas mensuales: ingresos entregados vs. monto cancelado (M CLP)")
    xs = range(len(mensual))
    ax.bar(xs, mensual.ingresos_entregados / 1e6, color=AZUL, width=0.7, label="Entregado")
    ax.plot(xs, mensual.monto_cancelado / 1e6, color=ROJO, marker="o", ms=3, lw=1.3, label="Cancelado")
    ax.set_xticks(list(xs)[::3], mensual.mes[::3], rotation=0)
    ax.legend(fontsize=7.5, frameon=False, loc="upper right")
    ax.grid(axis="y", color="#e2e8f0", lw=0.6)

    ax = panel([0.66, 0.44, 0.31, 0.29], "② Tasa de cancelación por zona (umbral 20 %)")
    z = zona.sort_values("tasa_cancelacion")
    ax.barh(z.zona, z.tasa_cancelacion * 100, color=[ROJO if v > 0.2 else AZUL for v in z.tasa_cancelacion])
    ax.axvline(20, color="#94a3b8", ls="--", lw=1)
    for i, v in enumerate(z.tasa_cancelacion):
        ax.text(v * 100 + 1, i, f"{v * 100:.1f} %".replace(".", ","), va="center", fontsize=7.5)

    ax = panel([0.04, 0.07, 0.27, 0.28], "③ Monto por zona y estado (M CLP)")
    piv = f.pivot_table(index="zona", columns="estado", values="total", aggfunc="sum", fill_value=0) / 1e6
    piv = piv.loc[zona.sort_values("monto_total", ascending=False).zona]
    colores = {"Entregado": AZUL, "En tránsito": "#60a5fa", "En preparación": "#cbd5e1", "Cancelado": ROJO}
    base = 0
    for est in ["Entregado", "En tránsito", "En preparación", "Cancelado"]:
        ax.bar(piv.index, piv[est], bottom=base, color=colores[est], label=est, width=0.65)
        base = base + piv[est]
    ax.legend(fontsize=6.5, frameon=False, ncol=2, loc="upper right")

    ax = panel([0.37, 0.07, 0.25, 0.28], "④ Tasa de cancelación por medio de pago")
    ax.bar(pago.medio_pago, pago.tasa_cancelacion * 100, color=[ROJO if v > 0.2 else AZUL for v in pago.tasa_cancelacion], width=0.6)
    for i, v in enumerate(pago.tasa_cancelacion):
        ax.text(i, v * 100 + 0.8, f"{v * 100:.1f} %".replace(".", ","), ha="center", fontsize=8)
    ax.set_ylim(0, 40)

    ax = fig.add_axes([0.66, 0.07, 0.31, 0.28])
    ax.axis("off")
    ax.set_title("⑤ Top 5 clientes por facturación", loc="left", fontsize=10.5, fontweight="bold", color=TINTA, pad=8)
    top = clientes.head(5)
    filas = [[r.nombre[:22], r.pais[:20], int(r.ordenes), f"${r.monto_total:,.0f}".replace(",", ".")] for r in top.itertuples()]
    t = ax.table(cellText=filas, colLabels=["Cliente", "País", "Órd.", "Monto"], loc="upper left", cellLoc="left", colWidths=[0.38, 0.34, 0.08, 0.2])
    t.auto_set_font_size(False)
    t.set_fontsize(8)
    t.scale(1, 1.55)
    for (r, _), celda in t.get_celld().items():
        celda.set_edgecolor("#e2e8f0")
        if r == 0:
            celda.set_facecolor("#f1f5f9")
            celda.set_text_props(fontweight="bold")
    fig.text(0.02, 0.015, "Interacción: los segmentadores y el clic en cualquier barra filtran todas las visualizaciones (filtro cruzado). "
             "Página 2: Calidad del dato (banderas de auditoría). Página 3: Clientes y rutas (detalle por obtención de detalles).",
             fontsize=8, color=SUAVE)
    fig.savefig(SALIDA / "boceto_dashboard.png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def linea_de_tiempo():
    hitos = [
        ("Inicio", "Contexto del problema", "QuickTrack sin visibilidad de\ncancelaciones, rutas y satisfacción.\nDatos JSON anidados → NoSQL.", VERDE),
        ("EP1", "Fundamentos NoSQL", "Ventajas y límites frente a SQL.\nElección de MongoDB (documentos\nflexibles, historial anidado).", VERDE),
        ("EP2", "Base y consultas", "Atlas M0, carga y limpieza de\n5 colecciones, índices, consultas\nC1–C11 y CRUD con validación.", AZUL),
        ("EP2", "Integración API", "API REST FastAPI + interfaz web.\nPostman/Newman: 81 solicitudes,\n431 aserciones, 0 fallas.", AZUL),
        ("EP3", "Modelo analítico", "Selección RICE de atributos,\ndesanidado de historial, banderas\nde calidad, modelo estrella.", NARANJA),
        ("EFT", "ETL automatizado", "etl_quicktrack.py: extracción con\nfiltros, transformación, 11 tablas,\nvalidación y reporte de KPI.", MORADO),
        ("EFT", "Visualización y decisión", "Dashboard Power BI con 6 KPI y\nsegmentadores. Hallazgo: zona\nCentro cancela 47 % de órdenes.", ROJO),
    ]
    fig, ax = plt.subplots(figsize=(11, 8.5))  # carta horizontal
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.02, 0.96, "Línea de tiempo del proyecto QuickTrack", fontsize=18, fontweight="bold", color=TINTA)
    ax.text(0.02, 0.925, "BDY0101 Bases de Datos No Relacionales · De la contextualización del problema a la visualización",
            fontsize=10, color=SUAVE)
    y0 = 0.52
    ax.plot([0.04, 0.96], [y0, y0], color=BORDE, lw=4, solid_capstyle="round", zorder=1)
    n = len(hitos)
    for i, (fase, titulo, texto, color) in enumerate(hitos):
        x = 0.07 + i * (0.86 / (n - 1))
        arriba = i % 2 == 0
        ax.scatter([x], [y0], s=220, color=color, zorder=3, edgecolors="white", linewidths=2)
        ax.text(x, y0, str(i + 1), ha="center", va="center", color="white", fontsize=9, fontweight="bold", zorder=4)
        ty = y0 + 0.07 if arriba else y0 - 0.07
        ax.plot([x, x], [y0 + (0.025 if arriba else -0.025), ty + (-0.01 if arriba else 0.01)], color=color, lw=1.2)
        va = "bottom" if arriba else "top"
        ax.text(x, ty, fase, ha="center", va=va, fontsize=8.5, color=color, fontweight="bold")
        ax.text(x, ty + (0.035 if arriba else -0.035), titulo, ha="center", va=va, fontsize=10, color=TINTA, fontweight="bold")
        ax.text(x, ty + (0.08 if arriba else -0.08), texto, ha="center", va=va, fontsize=7.6, color=SUAVE, linespacing=1.4)
    ax.text(0.02, 0.05, "Herramientas: MongoDB Atlas · Compass · Python (PyMongo, Pandas) · FastAPI · Postman/Newman · Power BI (DAX) · GitHub",
            fontsize=8.5, color=SUAVE)
    fig.savefig(INFORME / "Linea_de_tiempo_QuickTrack.pdf", facecolor="white")
    fig.savefig(SALIDA / "linea_de_tiempo.png", dpi=130, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    arquitectura()
    boceto()
    linea_de_tiempo()
    print(f"Figuras en {SALIDA} y {INFORME / 'Linea_de_tiempo_QuickTrack.pdf'}")
