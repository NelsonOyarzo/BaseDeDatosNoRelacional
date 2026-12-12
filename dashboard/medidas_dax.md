# Dashboard Power BI: conexión, modelo y medidas DAX (EFT)

Guía para dejar `QuickTrack_Analytics.pbix` alineado con el ETL del EFT. El diseño objetivo está en
`evidencias/eft/boceto_dashboard.png`.

## 1. Conexión (y corrección del error de la EP3)

En la EP3 la tarjeta "Suma de total" mostraba **962 mill.** cuando la facturación real es **$10,9 M**.
Power BI importó el CSV con configuración regional es-CL y leyó el punto decimal como separador de miles
(`134152.77` → `13 415 277`). Hay dos formas de corregirlo:

- **Recomendada:** Obtener datos → *Script de Python* → pegar `scripts/conector_powerbi.py` (fijar
  `REPO_POR_DEFECTO` con la ruta del repositorio). Entrega las 11 tablas ya tipadas y, si hay `MONGO_URI`
  en `.env`, lee las colecciones BI directamente desde Atlas.
- Si se mantienen los CSV: Power Query → *Transformar datos* → columna `total` → *Cambiar tipo* →
  *Usar configuración regional…* → Decimal, **Inglés (Estados Unidos)**. Lo mismo para las columnas
  `tasa_*`, `csat`, `ticket_promedio` y `distancia_km`.

Antes, ejecutar `python scripts/etl_quicktrack.py` (o `--publicar`) para generar las tablas.

## 2. Relaciones del modelo estrella

| Desde (varios) | Hacia (uno) | Columna |
|---|---|---|
| `fact_ordenes_bi[cliente_id]` | `dim_clientes[cliente_id]` | cliente |
| `fact_ordenes_bi[ruta_id]` | `dim_rutas[ruta_id]` | ruta |
| `bridge_seguimiento_historial[orden_id]` | `fact_ordenes_bi[_id]` | orden |

Las tablas `kpi_*` son agregados precalculados por el ETL (para el reporte automático y para validar
las medidas); no necesitan relaciones.

## 3. Medidas DAX

```DAX
Ingresos Entregados = CALCULATE ( SUM ( fact_ordenes_bi[total] ), fact_ordenes_bi[estado] = "Entregado" )

Monto Total = SUM ( fact_ordenes_bi[total] )

Monto Cancelado = CALCULATE ( SUM ( fact_ordenes_bi[total] ), fact_ordenes_bi[estado] = "Cancelado" )

Ordenes = COUNTROWS ( fact_ordenes_bi )

Ticket Promedio = DIVIDE ( [Monto Total], [Ordenes] )

Tasa Entrega =
VAR entregadas = CALCULATE ( [Ordenes], fact_ordenes_bi[estado] = "Entregado" )
VAR cerradas = CALCULATE ( [Ordenes], fact_ordenes_bi[estado] IN { "Entregado", "Cancelado" } )
RETURN DIVIDE ( entregadas, cerradas )

Tasa Cancelacion = DIVIDE ( CALCULATE ( [Ordenes], fact_ordenes_bi[estado] = "Cancelado" ), [Ordenes] )

CSAT = AVERAGE ( fact_ordenes_bi[puntaje_valoracion] )

Ventas Mensuales Promedio = AVERAGEX ( VALUES ( fact_ordenes_bi[mes] ), [Monto Total] )

Clientes Nuevos =
COUNTROWS (
    FILTER ( dim_clientes, FORMAT ( dim_clientes[primera_orden], "YYYY-MM" ) IN VALUES ( fact_ordenes_bi[mes] ) )
)

Clientes Frecuentes =
COUNTROWS ( FILTER ( VALUES ( fact_ordenes_bi[cliente_id] ), CALCULATE ( [Ordenes] ) >= 2 ) )

Seguimientos Desalineados = CALCULATE ( [Ordenes], fact_ordenes_bi[flag_orden_vs_seguimiento] = TRUE () )

Alerta Cancelacion = IF ( [Tasa Cancelacion] > 0.20, "▲ Sobre umbral", "OK" )
```

Formato: montos como moneda CLP sin decimales; tasas como porcentaje con 1 decimal; CSAT con 2 decimales.
Formato condicional en rojo cuando `Tasa Cancelacion > 20 %` o `CSAT < 3,5`.

## 4. Valores de control (deben coincidir con el reporte automático)

| Medida | Valor |
|---|---|
| Monto Total | $10.939.613 |
| Ingresos Entregados | $2.896.830 |
| Monto Cancelado | $2.672.017 |
| Ordenes | 100 |
| Ticket Promedio | $109.396 |
| Tasa Entrega | 54,0 % |
| Tasa Cancelacion | 23,0 % |
| CSAT | 3,07 |
| Clientes Nuevos (todo el período) | 64 |
| Clientes Frecuentes | 26 |
| Seguimientos Desalineados | 82 |

## 5. Páginas y visualizaciones

| Página | Visual | Datos |
|---|---|---|
| Resumen ejecutivo | 7 tarjetas KPI | medidas de la sección 3 |
| | Columnas + línea por mes | `mes`, [Ingresos Entregados], [Monto Cancelado] |
| | Barras horizontales por zona | `zona`, [Tasa Cancelacion] (línea de referencia 20 %) |
| | Columnas apiladas zona × estado | `zona`, `estado`, [Monto Total] |
| | Columnas por medio de pago | `medio_pago`, [Tasa Cancelacion] |
| | Tabla top 5 clientes | `dim_clientes[nombre]`, `pais`, [Ordenes], [Monto Total] (Top N = 5) |
| | Segmentadores | zona, estado, año, medio de pago |
| Calidad del dato | Barras por bandera | columnas `flag_*` |
| | Embudo del historial | `bridge_seguimiento_historial[estado_historial]` |
| Clientes y rutas | Mapa coroplético / barras por país | `dim_clientes[pais]`, [Monto Total] |
| | Tabla de rutas | `dim_rutas[tramo]`, [Ingresos Entregados], ingreso por km |

## 6. Actualización

- Power BI Desktop: **Inicio → Actualizar** vuelve a ejecutar el conector.
- Power BI Service: publicar el informe, instalar el *gateway* en modo personal y programar la
  actualización diaria (el script de Python requiere el gateway personal).
- El ETL se programa con `scripts/actualizar_bi.bat` (Windows) o `scripts/actualizar_bi.sh` (cron) y
  regenera `informe/reporte_kpi.html` en cada ejecución.
