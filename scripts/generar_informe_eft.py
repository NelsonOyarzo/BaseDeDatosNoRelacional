"""Genera el informe técnico del EFT en Word (editable) y PDF (carta, con índice y número de página).

    python scripts/generar_informe_eft.py

Salidas: informe/Informe_Tecnico_EFT_BDY0101_QuickTrack.docx y .pdf
Las cifras se leen de datos_bi/ (ejecutar antes scripts/etl_quicktrack.py y generar_diagramas_eft.py).
Los textos marcados como «A COMPLETAR POR EL EQUIPO» deben redactarlos los estudiantes: la pauta no
permite usar IA para conclusiones, justificaciones propias ni reflexiones.
Después de editar el Word: Referencias → Actualizar tabla y exportar a PDF desde Word.
"""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
BI = RAIZ / "datos_bi"
EFT = RAIZ / "evidencias" / "eft"
INFORME = RAIZ / "informe"
NOMBRE = "Informe_Tecnico_EFT_BDY0101_QuickTrack"

PORTADA = {
    "Integrantes": "[Nombre estudiante 1] – [Nombre estudiante 2]",
    "Docente": "German Barrientos",
    "Asignatura": "Bases de Datos No Relacionales (BDY0101)",
    "Sección": "[Sección]",
    "Repositorio": "https://github.com/NelsonOyarzo/BaseDeDatosNoRelacional",
}


def clp(v):
    return "$" + f"{v:,.0f}".replace(",", ".")


def pct(v):
    return f"{v * 100:.1f}".replace(".", ",") + " %"


def contenido():
    f = pd.read_csv(BI / "fact_ordenes_bi.csv")
    zona = pd.read_csv(BI / "kpi_zona.csv").sort_values("monto_total", ascending=False)
    pago = pd.read_csv(BI / "kpi_medio_pago.csv")
    mensual = pd.read_csv(BI / "kpi_mensual.csv")
    clientes = pd.read_csv(BI / "kpi_clientes.csv")
    rutas = pd.read_csv(BI / "kpi_rutas.csv")
    rice = pd.read_csv(BI / "rice_atributos.csv")
    puente = pd.read_csv(BI / "bridge_seguimiento_historial.csv")

    ent, can = (f.estado == "Entregado").sum(), (f.estado == "Cancelado").sum()
    k = {
        "total": f.total.sum(),
        "entregado": f.loc[f.estado == "Entregado", "total"].sum(),
        "cancelado": f.loc[f.estado == "Cancelado", "total"].sum(),
        "ticket": f.total.mean(),
        "t_entrega": ent / (ent + can),
        "t_cancel": can / len(f),
        "csat": f.puntaje_valoracion.mean(),
        "frecuentes": int(clientes.frecuente.sum()),
        "clientes": f.cliente_id.nunique(),
        "desal": int(f.flag_orden_vs_seguimiento.sum()),
    }
    mensual["anio"] = mensual.mes.str[:4]
    anual = mensual.groupby("anio")[["ordenes", "monto_total", "ingresos_entregados", "monto_cancelado"]].sum()
    centro = zona.set_index("zona").loc["Centro"]
    flags = {
        "flag_orden_vs_seguimiento": "Estado del seguimiento distinto al de la orden",
        "flag_valorada_no_entregada": "Valoración registrada en orden no entregada",
        "flag_seguimiento_vs_historial": "estado_actual distinto al último evento del historial",
        "flag_envio_previo_registro": "Envío anterior a la fecha de registro del cliente",
        "flag_valoracion_contradictoria": "Puntaje que contradice el comentario",
        "flag_c11": "En preparación con tránsito previo en el historial (C11)",
    }

    C = []  # bloques: (tipo, ...)
    h1 = lambda t: C.append(("h1", t))  # noqa: E731
    h2 = lambda t: C.append(("h2", t))  # noqa: E731
    p = lambda t: C.append(("p", t))  # noqa: E731
    li = lambda *xs: C.append(("ul", list(xs)))  # noqa: E731
    tabla = lambda filas, anchos: C.append(("tabla", filas, anchos))  # noqa: E731
    img = lambda ruta, ancho, pie: C.append(("img", ruta, ancho, pie))  # noqa: E731
    code = lambda t: C.append(("code", t))  # noqa: E731
    todo = lambda t: C.append(("todo", t))  # noqa: E731

    # 1
    h1("1. Objetivos del proyecto")
    p("<b>Objetivo general.</b> Diseñar e implementar una solución de datos no relacional para QuickTrack, empresa de "
      "entregas express, que lleve sus datos operativos desde MongoDB Atlas hasta un tablero de control en Power BI y un "
      "reporte automático de KPI, para apoyar decisiones sobre zonas, rutas, cancelaciones y satisfacción de clientes.")
    p("<b>Objetivos específicos.</b>")
    li("Configurar la base documental QuickTrack en MongoDB Atlas con cinco colecciones, validaciones e índices (IE3).",
       "Desarrollar consultas con filtros, proyecciones, agregaciones y desanidado de arreglos para responder las preguntas del negocio (IE4, IE7).",
       "Implementar el CRUD de órdenes con reglas de negocio y exponerlo mediante una API REST (IE5, IE6).",
       "Construir un ETL en Python (PyMongo y Pandas) que extraiga, limpie, transforme y cargue los datos en un modelo estrella (IE8, IE10, IE11).",
       "Diseñar un dashboard interactivo en Power BI con KPI de ventas, entrega, cancelación, satisfacción y clientes (IE9, IE12, IE13).",
       "Automatizar la actualización del modelo y la emisión de un reporte de KPI con alertas por umbral (IE14).")

    # 2
    h1("2. Descripción de la necesidad cubierta")
    p("QuickTrack registra cada orden de despacho, su seguimiento (con un historial de eventos anidado), la ruta y la "
      "valoración del cliente. La gerencia no tenía una vista consolidada: no sabía cuánto dinero se perdía por "
      f"cancelaciones ni dónde. Los datos muestran que de {clp(k['total'])} transaccionados solo {clp(k['entregado'])} "
      f"corresponden a órdenes entregadas, mientras {clp(k['cancelado'])} se perdieron por cancelación "
      f"({pct(k['t_cancel'])} de las órdenes). Además, {k['desal']} de 100 seguimientos informan al cliente un estado "
      "distinto al real de su orden.")
    p("El proyecto cubre esa brecha: deja la información operativa disponible por API para el día a día y la lleva a un "
      "modelo analítico con indicadores que responden qué zonas, rutas, medios de pago y clientes explican los ingresos y "
      "las pérdidas.")
    h2("2.1 Ventajas y limitaciones de NoSQL frente a una base relacional")
    tabla([
        ["Ventaja de NoSQL (MongoDB)", "Aplicación en QuickTrack"],
        ["Esquema flexible por documento", "El seguimiento guarda un historial de largo variable sin tablas extra ni migraciones al agregar estados."],
        ["Datos anidados que se leen en una sola consulta", "La orden de seguimiento y sus eventos se obtienen juntos, como los consume la app de tracking."],
        ["Escalamiento horizontal (sharding, réplicas)", "El volumen de eventos de tracking crece con cada paquete; Atlas permite repartirlo entre nodos."],
        ["Servicio administrado y API nativa JSON", "Atlas M0 se configuró en minutos; FastAPI devuelve los documentos casi sin mapeo objeto-relacional."],
    ], [0.38, 0.62])
    tabla([
        ["Limitación de NoSQL", "Efecto observado en QuickTrack"],
        ["Sin integridad referencial ni claves foráneas", "Hubo que validar cliente y ruta en el CRUD y auditar huérfanos con funciones propias."],
        ["Consistencia entre documentos a cargo de la aplicación", f"{k['desal']} seguimientos quedaron desalineados con su orden; el CRUD los sincroniza."],
        ["Uniones costosas ($lookup) y poco natural para BI", "El análisis exigió un ETL que aplane y una las colecciones en un modelo estrella."],
        ["Tipos heterogéneos sin esquema forzado", "cliente_id llegó como texto (cli_99) y fechas como texto; se normalizaron en la carga."],
    ], [0.38, 0.62])
    h2("2.2 Cargas de trabajo donde NoSQL es más eficiente")
    tabla([
        ["Carga de trabajo", "Tipo de base NoSQL", "Por qué supera a una relacional", "Ejemplo real"],
        ["Tracking de paquetes en tiempo real", "Documental (MongoDB)", "Un documento por envío con sus eventos; lectura y escritura sin JOIN.", "Seguimiento de QuickTrack; apps de courier."],
        ["Catálogos con atributos variables", "Documental", "Cada producto tiene campos distintos sin columnas vacías ni ALTER TABLE.", "Catálogos de e-commerce (eBay usa MongoDB)."],
        ["Sesiones, carritos y caché", "Clave-valor (Redis, DynamoDB)", "Acceso por clave en milisegundos y expiración automática.", "Carrito de Amazon (origen de Dynamo)."],
        ["Telemetría y series de tiempo masivas", "Columnar ancha (Cassandra)", "Escrituras masivas distribuidas sin punto único de falla.", "Netflix registra eventos de visualización en Cassandra."],
        ["Recomendaciones y relaciones", "Grafos (Neo4j)", "Recorre relaciones de varios saltos sin JOIN recursivos.", "Detección de fraude y recomendaciones en retail."],
    ], [0.2, 0.18, 0.34, 0.28])

    # 3
    h1("3. Descripción del proceso completo")
    p("El proceso va de la base NoSQL a la decisión en cinco etapas: fuente, extracción, transformación, carga y "
      "visualización (diagrama en la sección 6). Todo se ejecuta con <i>scripts/etl_quicktrack.py</i>, que registra "
      "cada paso en <i>evidencias/etl.log</i>.")
    h2("3.1 Configuración del entorno (MongoDB Atlas)")
    li("Clúster Atlas M0, base <i>QuickTrack</i>, usuario con permisos de lectura y escritura y lista de IP autorizadas.",
       "Cinco colecciones de 100 documentos: clientes, ordenes_entrega, rutas, seguimiento (con el arreglo historial) y valoraciones.",
       "Carga con <i>carga_quicktrack.py</i>: valida campos obligatorios, convierte fechas y cliente_id, y registra descartes en carga.log.",
       "Índices: correo único, orden_id único en seguimiento y valoraciones, índices simples por estado, fecha, cliente y ruta, e índices compuestos que bajaron los documentos examinados de C1 (27 → 10), C2 (23 → 4) y C3 (50 → 10).",
       "La URI se guarda en .env (fuera del repositorio); la API y el ETL la leen de ahí.")
    h2("3.2 Extracción de datos desde MongoDB")
    p("Cada colección se lee con <b>filtro y proyección</b>: solo viajan los atributos que usa el análisis y se descartan "
      "en el origen los documentos inválidos y los datos personales.")
    code('CONSULTAS = {\n'
         '  "clientes":        ({}, {"nombre": 1, "pais": 1, "fecha_registro": 1}),   # sin correo\n'
         '  "ordenes_entrega": ({"total": {"$gt": 0},\n'
         '                      "estado": {"$in": ["En preparación", "En tránsito", "Entregado", "Cancelado"]}},\n'
         '                     {"cliente_id": 1, "ruta_id": 1, "fecha_envio": 1, "estado": 1, "medio_pago": 1, "total": 1}),\n'
         '  "rutas":           ({}, {"zona": 1, "ciudad_origen": 1, "ciudad_destino": 1, "distancia_km": 1}),\n'
         '  "seguimiento":     ({"historial.0": {"$exists": True}}, {"orden_id": 1, "estado_actual": 1, "historial": 1}),\n'
         '  "valoraciones":    ({"puntaje": {"$gte": 1, "$lte": 5}}, {"orden_id": 1, "puntaje": 1, "comentario": 1}),\n'
         '}\n'
         'docs = list(db[coleccion].find(filtro, proyeccion))')
    p("Para la estructura anidada se ejecuta además una agregación de control en el servidor, cuyo resultado se compara "
      "con el desanidado hecho en Pandas:")
    code('db.seguimiento.aggregate([\n'
         '  {"$unwind": "$historial"},\n'
         '  {"$group": {"_id": "$historial.estado", "eventos": {"$sum": 1}}},\n'
         '  {"$sort": {"eventos": -1}}\n'
         '])   # En preparación 100, Despachado 100, En tránsito 69, Entregado 33')
    p("Las consultas de análisis C1 a C11 (por ejemplo ingresos por zona con $lookup a rutas, clientes con mayor "
      "facturación o seguimientos inconsistentes con $unwind del historial) siguen disponibles en "
      "<i>consultas_quicktrack.py</i> y en la API (<i>/api/v1/consultas/C1…C11</i>).")
    h2("3.3 Almacenamiento intermedio y ETL")
    p("El ETL está escrito en Python (PyMongo para extraer y Pandas para transformar). El almacenamiento intermedio es "
      "la carpeta <i>datos_bi/</i> con 11 tablas CSV en UTF-8; con <i>--publicar</i> las mismas tablas se guardan también "
      "como colecciones en Atlas para que Power BI las lea desde la nube. Con <i>--local</i> se procesan los JSON "
      "originales con los mismos filtros, lo que permite trabajar sin red.")
    h2("3.4 Limpieza y transformación")
    li("<b>Anidamientos:</b> el arreglo seguimiento.historial se desanida en la tabla puente bridge_seguimiento_historial "
       f"({len(puente)} eventos con secuencia y fecha). Valoración, seguimiento y ruta se integran a la orden por su id.",
       "<b>Conversión de tipos:</b> cliente_id de texto «cli_99» a entero 99; fechas ISO a fecha; total a decimal; banderas a booleano.",
       "<b>Atributos clave:</b> se conservan los atributos con puntaje RICE ≥ 1 y se descartan correo, metadatos internos y comentarios (sección 4.1).",
       "<b>Validaciones automáticas:</b> los eventos desanidados deben igualar el $unwind de MongoDB, los ids de orden deben ser únicos, toda orden debe tener zona y la suma de los agregados debe cuadrar con el total.")
    h2("3.5 Carga en Power BI y diseño del dashboard")
    p("Power BI se conecta con <i>conector_powerbi.py</i> (Obtener datos → Script de Python): entrega las 11 tablas ya "
      "tipadas, desde las colecciones BI de Atlas o, si no hay conexión, desde los CSV. Esto corrige el error de la EP3, "
      "en que Power BI interpretó el punto decimal como separador de miles con la configuración regional es-CL y mostró "
      "962 millones en vez de 10,9 millones. Las relaciones, medidas DAX y valores de control están en "
      "<i>dashboard/medidas_dax.md</i>.")
    h2("3.6 Operaciones CRUD e integración mediante API")
    p("El módulo <i>quicktrack_crud.py</i> implementa crear, leer, actualizar y eliminar órdenes con reglas de negocio "
      "(flujo de estados, total solo editable en órdenes abiertas, una valoración por orden entregada, eliminación sin "
      "huérfanos). La API REST en FastAPI lo expone en 19 rutas bajo /api/v1, con errores en formato Problem Details y "
      "trazabilidad por id de solicitud. La colección de Postman ejecutada con Newman sobre Atlas dio 81 solicitudes, 431 "
      "aserciones y 0 fallas. Una interfaz web consume la API para consultar y operar los datos en vivo.")

    # 4
    h1("4. Transformación de datos")
    h2("4.1 Elección y justificación de atributos")
    p("Los atributos se priorizaron con RICE = (Alcance × Impacto × Confianza) ÷ Esfuerzo: se conserva con puntaje ≥ 1, "
      "se evalúa entre 0,5 y 0,99 y se descarta bajo 0,5.")
    filas = [["Perspectiva", "Atributo", "Colección", "RICE", "Decisión", "Motivo"]]
    for r in rice.sort_values(["pregunta", "puntaje_rice"], ascending=[True, False]).itertuples():
        filas.append([r.perspectiva, r.atributo, r.coleccion, f"{r.puntaje_rice:.2f}".replace(".", ","), r.decision, r.justificacion])
    tabla(filas, [0.12, 0.15, 0.14, 0.06, 0.12, 0.41])
    h2("4.2 Agregaciones y cálculos intermedios")
    tabla([
        ["Tabla", "Grano", "Cálculos", "Pregunta que responde"],
        ["kpi_mensual", "Mes", "Órdenes, monto, ingresos entregados, cancelado, ticket, tasas, CSAT, clientes nuevos, acumulado", "¿Cómo evolucionan las ventas mes a mes?"],
        ["kpi_zona", "Zona", "Mismos indicadores por zona", "¿Dónde se pierde dinero por cancelaciones?"],
        ["kpi_medio_pago", "Medio de pago", "Mismos indicadores por medio de pago", "¿Qué forma de pago cancela más?"],
        ["kpi_clientes", "Cliente", "Órdenes, facturación, bandera frecuente (≥ 2 órdenes)", "¿Quiénes son los clientes frecuentes y de mayor valor?"],
        ["kpi_rutas", "Ruta", "Ingresos entregados e ingreso por km", "¿Qué rutas son más rentables?"],
        ["dim_clientes", "Cliente", "Primera orden y mes de alta efectiva", "¿Cuántos clientes nuevos hay por período?"],
    ], [0.15, 0.12, 0.43, 0.3])
    p(f"Ejemplos de resultados: ingresos por año 2022 {clp(anual.loc['2022', 'ingresos_entregados'])}, 2023 "
      f"{clp(anual.loc['2023', 'ingresos_entregados'])} y 2024 (hasta junio) {clp(anual.loc['2024', 'ingresos_entregados'])}; "
      f"{k['frecuentes']} de {k['clientes']} clientes son frecuentes; la ruta más rentable es "
      f"{rutas.iloc[0].ruta_id} ({rutas.iloc[0].tramo}) con {clp(rutas.iloc[0].ingresos_entregados)} entregados.")
    h2("4.3 Documentación de los pasos de transformación")
    tabla([
        ["#", "Paso", "Tipo", "Detalle", "Utilidad para el análisis"],
        ["1", "Filtro y proyección en origen", "Estructural", "find con condiciones y campos seleccionados", "Menos datos transferidos; sin datos personales"],
        ["2", "Normalizar cliente_id", "Formato", "«cli_99» → 99 (entero)", "Permite la relación con dim_clientes"],
        ["3", "Fechas a tipo fecha", "Formato", "Texto ISO → fecha; mes AAAA-MM; año", "Eje temporal de ventas mensuales"],
        ["4", "Desanidar historial", "Estructural", "Un registro por evento con secuencia", "Embudo operativo y auditoría del tracking"],
        ["5", "Unir colecciones", "Estructural", "Orden + ruta + seguimiento + valoración", "Tabla de hechos única para Power BI"],
        ["6", "Estado a indicadores", "Semántica", "entregado, cancelado, abierta (booleanos)", "Tasas de entrega y cancelación"],
        ["7", "Banderas de calidad", "Semántica", "6 reglas de inconsistencia (sección 7)", "Separar errores de dato de hechos reales"],
        ["8", "Agregados KPI", "Estructural", "Por mes, zona, medio de pago, cliente y ruta", "Reporte automático y validación de DAX"],
        ["9", "Redondeo y codificación", "Formato", "2 decimales en montos, 4 en tasas; UTF-8", "Lectura correcta en Power BI"],
        ["10", "Validación cruzada", "Control", "Comparación con $unwind y cuadratura de totales", "Garantiza que no se pierdan datos"],
    ], [0.04, 0.2, 0.12, 0.34, 0.3])

    # 5
    h1("5. Diseño del dashboard en Power BI")
    h2("5.1 Elección de la herramienta")
    li("<b>Conector de script Python:</b> ejecuta el mismo código del ETL y lee las colecciones de MongoDB o los CSV sin pasos manuales.",
       "<b>Motor en memoria VertiPaq y DAX:</b> medidas que se recalculan según el filtro (tasas, ticket, clientes nuevos).",
       "<b>Filtro cruzado y segmentadores:</b> un clic en una zona o estado filtra todo el tablero, que es lo que pide la gerencia.",
       "<b>Actualización programada y publicación:</b> Power BI Service con gateway permite refrescar a diario y compartir con roles.")
    todo("Justificar con palabras propias por qué Power BI se ajusta a los requerimientos de QuickTrack frente a otra herramienta (IE9).")
    h2("5.2 KPI clave")
    tabla([
        ["KPI", "Valor", "Medida DAX", "Uso para la decisión"],
        ["Ingresos entregados", clp(k["entregado"]), "CALCULATE(SUM(total), estado = \"Entregado\")", "Ingreso real del período"],
        ["Ventas mensuales (prom.)", clp(mensual.monto_total.mean()), "AVERAGEX(VALUES(mes), [Monto Total])", "Tendencia comercial"],
        ["Ticket promedio", clp(k["ticket"]), "DIVIDE([Monto Total], [Ordenes])", "Valor medio por despacho"],
        ["Tasa de entrega (conversión)", pct(k["t_entrega"]), "entregadas ÷ (entregadas + canceladas)", "Eficacia operativa"],
        ["Tasa de cancelación", pct(k["t_cancel"]), "canceladas ÷ órdenes", "Pérdida por zona y medio de pago"],
        ["Satisfacción (CSAT)", f"{k['csat']:.2f} / 5".replace(".", ","), "AVERAGE(puntaje_valoracion)", "Calidad percibida"],
        ["Clientes nuevos / frecuentes", f"{k['clientes']} / {k['frecuentes']}", "Primera orden en el período; ≥ 2 órdenes", "Captación y retención"],
    ], [0.22, 0.14, 0.38, 0.26])
    h2("5.3 Visualizaciones y su justificación")
    tabla([
        ["Visualización", "Tipo de dato", "Objetivo analítico", "Área usuaria"],
        ["Tarjetas KPI", "Medidas escalares", "Lectura inmediata del estado del negocio", "Gerencia"],
        ["Columnas + línea por mes", "Serie temporal", "Comparar ingresos y pérdidas en el tiempo", "Comercial / finanzas"],
        ["Barras horizontales por zona con umbral", "Categórico + tasa", "Ordenar zonas por cancelación y marcar las que superan 20 %", "Operaciones"],
        ["Columnas apiladas zona × estado", "Dos categorías + monto", "Ver la composición del monto de cada zona", "Operaciones / finanzas"],
        ["Columnas por medio de pago", "Categórico + tasa", "Relacionar cancelación con forma de pago", "Finanzas"],
        ["Tabla top 5 clientes", "Detalle", "Identificar clientes de alto valor", "Comercial"],
        ["Segmentadores zona, estado, año, pago", "Filtros", "Explorar un segmento sin cambiar de página", "Todas"],
    ], [0.27, 0.18, 0.37, 0.18])
    todo("Revisar y argumentar con palabras propias la elección de cada visualización según la necesidad de cada área (IE13).")
    h2("5.4 Diseño del tablero")
    img(EFT / "boceto_dashboard.png", 1.0, "Figura 1. Diseño del tablero de control con los valores calculados por el ETL.")
    p("El tablero tiene tres páginas: Resumen ejecutivo (figura 1), Calidad del dato (banderas de auditoría y embudo del "
      "historial) y Clientes y rutas (facturación por país y rentabilidad por ruta). La versión de la EP3 en "
      "<i>dashboard/QuickTrack_Analytics.pbix</i> se actualiza con el conector y las medidas de <i>dashboard/medidas_dax.md</i>.")
    h2("5.5 Reportes automatizados")
    p("Cada ejecución del ETL genera <i>informe/reporte_kpi.html</i>: tarjetas de KPI, alertas por umbral (cancelación "
      "> 20 %, CSAT < 3,5, seguimientos desalineados > 10 %), gráficos de tendencia y segmento, y tablas de zonas, "
      "clientes y rutas. <i>scripts/actualizar_bi.bat</i> (Programador de tareas de Windows) o "
      "<i>actualizar_bi.sh</i> (cron) lo programan a diario y publican las tablas en Atlas; Power BI se refresca con su "
      "botón Actualizar o con la actualización programada de Power BI Service. La interfaz web muestra los mismos "
      "indicadores en tiempo real consultando la API.")

    # 6
    h1("6. Diagrama de arquitectura del flujo de datos")
    img(EFT / "arquitectura_flujo_datos.png", 1.0, "Figura 2. Arquitectura del flujo de datos de QuickTrack.")
    tabla([
        ["Etapa", "Herramientas", "Qué ocurre"],
        ["Fuente", "MongoDB Atlas, Compass", "Cinco colecciones con historial anidado; índices simples, únicos y compuestos."],
        ["Extracción", "Python, PyMongo", "find con filtros y proyecciones; aggregate con $unwind y $group como control."],
        ["Transformación", "Pandas", "Tipos, desanidado, uniones, banderas, selección RICE y agregados KPI; validaciones."],
        ["Carga", "CSV en datos_bi/, colecciones BI en Atlas", "Modelo estrella y tablas KPI; registro en etl.log y etl_resumen.json."],
        ["Visualización", "Power BI, DAX, HTML", "Dashboard interactivo, reporte automático de KPI e interfaz web sobre la API."],
    ], [0.17, 0.3, 0.53])

    # 7
    h1("7. Análisis y reflexión")
    h2("7.1 Hallazgos del análisis")
    li(f"<b>Cancelaciones concentradas:</b> la zona Centro cancela {pct(centro.tasa_cancelacion)} de sus órdenes y pierde "
       f"{clp(centro.monto_cancelado)}, el {pct(centro.monto_cancelado / k['cancelado'])} de todo lo cancelado. Norte le sigue "
       f"con {pct(zona.set_index('zona').loc['Norte'].tasa_cancelacion)}; Oriente y Poniente quedan bajo 10 %.",
       f"<b>Medio de pago:</b> la transferencia cancela {pct(pago.set_index('medio_pago').loc['Transferencia'].tasa_cancelacion)}, "
       f"frente a {pct(pago.set_index('medio_pago').loc['Efectivo'].tasa_cancelacion)} del efectivo.",
       f"<b>Ingresos:</b> solo {pct(k['entregado'] / k['total'])} del monto transaccionado se convirtió en entregas; 2023 tuvo "
       f"el mayor volumen ({clp(anual.loc['2023', 'monto_total'])}) pero también la mayor pérdida por cancelación "
       f"({clp(anual.loc['2023', 'monto_cancelado'])}).",
       f"<b>Satisfacción:</b> CSAT {k['csat']:.2f} / 5, bajo la meta de 3,5; las órdenes entregadas promedian "
       f"{f.loc[f.estado == 'Entregado', 'puntaje_valoracion'].mean():.2f}.".replace(".", ",", 1),
       f"<b>Clientes:</b> {k['frecuentes']} de {k['clientes']} clientes son frecuentes y el principal, {clientes.iloc[0].nombre}, suma {clp(clientes.iloc[0].monto_total)}.")
    p("Calidad del dato detectada por el ETL (banderas sobre 100 órdenes):")
    tabla([["Regla", "Órdenes afectadas"]] + [[t, str(int(f[c].sum()))] for c, t in flags.items()], [0.75, 0.25])
    h2("7.2 Interpretación y valor de negocio")
    todo("Interpretar los hallazgos y explicar qué decisiones concretas permiten tomar (por ejemplo, sobre la zona Centro, "
         "el medio de pago o la sincronización del seguimiento) y qué valor generan para QuickTrack. Redacción propia del equipo.")
    h2("7.3 Reflexión sobre el aporte de la visualización")
    todo("Reflexionar sobre cómo el tablero y el reporte automático cambian la forma de decidir en QuickTrack. Redacción propia del equipo.")
    h2("7.4 Conclusiones")
    todo("Conclusiones del proyecto. Redacción propia del equipo (la pauta no permite redactarlas con IA).")

    # 8
    h1("8. Declaración de uso de inteligencia artificial")
    p("Según las indicaciones de la evaluación y la guía de citación de bibliotecas Duoc UC (https://bibliotecas.duoc.cl/ia):")
    tabla([
        ["Herramienta", "Uso", "Revisión del equipo"],
        ["Claude (Anthropic)", "Apoyo en la programación del ETL, el reporte automático, los diagramas y la estructura de este informe; redacción de las descripciones técnicas.", "[Describir cómo se revisó y validó]"],
        ["[Otra herramienta, si se usó]", "[Uso]", "[Revisión]"],
    ], [0.22, 0.5, 0.28])
    p("Las conclusiones, la interpretación de valor de negocio y las reflexiones fueron redactadas por el equipo sin IA.")
    todo("Completar la tabla con la cita en formato APA del uso de IA, por ejemplo: Anthropic. (2026). Claude [Modelo de lenguaje]. https://claude.ai")

    # Anexo
    h1("Anexo A. Ejecución y evidencias")
    code("python -m pip install -r requirements.txt\n"
         "python scripts/etl_quicktrack.py            # extrae de Atlas, transforma, carga y genera el reporte\n"
         "python scripts/etl_quicktrack.py --publicar # además publica las tablas BI en Atlas\n"
         "python scripts/etl_quicktrack.py --local    # sin red, desde datos/*.json\n"
         "python scripts/generar_diagramas_eft.py     # arquitectura, boceto y línea de tiempo\n"
         "python -m api                               # API REST e interfaz web en http://127.0.0.1:8000")
    li("Registro del ETL: evidencias/etl.log y evidencias/etl_resumen.json.",
       "Reporte automático: informe/reporte_kpi.html (gráficos en evidencias/reporte_kpi/).",
       "Pruebas de la API: evidencias/postman/reporte_newman.html.",
       "Índices antes y después: evidencias/indices_antes_despues.csv.",
       "Línea de tiempo para la presentación: informe/Linea_de_tiempo_QuickTrack.pdf.")
    return C


# ---------------------------------------------------------------- PDF (reportlab)
def generar_pdf(C, salida):
    import re

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)
    from reportlab.platypus.tableofcontents import TableOfContents

    fuentes = {
        "Sans": "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
        "Sans-B": "/usr/share/fonts/liberation/LiberationSans-Bold.ttf",
        "Sans-I": "/usr/share/fonts/liberation/LiberationSans-Italic.ttf",
        "Sans-BI": "/usr/share/fonts/liberation/LiberationSans-BoldItalic.ttf",
        "Mono": "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    }
    for n, r in fuentes.items():
        pdfmetrics.registerFont(TTFont(n, r))
    pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-B", italic="Sans-I", boldItalic="Sans-BI")

    azul = colors.HexColor("#1e3a8a")
    st = {
        "p": ParagraphStyle("p", fontName="Sans", fontSize=10, leading=14, spaceAfter=6),
        "h1": ParagraphStyle("h1", fontName="Sans-B", fontSize=15, leading=19, textColor=azul, spaceBefore=6, spaceAfter=8, keepWithNext=1),
        "h2": ParagraphStyle("h2", fontName="Sans-B", fontSize=11.5, leading=15, textColor=azul, spaceBefore=8, spaceAfter=5, keepWithNext=1),
        "li": ParagraphStyle("li", fontName="Sans", fontSize=10, leading=14, leftIndent=14, bulletIndent=4, spaceAfter=3),
        "cel": ParagraphStyle("cel", fontName="Sans", fontSize=8, leading=10),
        "celb": ParagraphStyle("celb", fontName="Sans-B", fontSize=8, leading=10, textColor=colors.white),
        "pie": ParagraphStyle("pie", fontName="Sans-I", fontSize=8.5, leading=11, alignment=TA_CENTER, textColor=colors.HexColor("#475569"), spaceAfter=8),
        "todo": ParagraphStyle("todo", fontName="Sans-B", fontSize=9.5, leading=13, textColor=colors.HexColor("#9a3412"),
                               backColor=colors.HexColor("#fff7ed"), borderColor=colors.HexColor("#fdba74"), borderWidth=0.8,
                               borderPadding=6, spaceBefore=4, spaceAfter=10),
        "code": ParagraphStyle("code", fontName="Mono", fontSize=7.2, leading=9.2, backColor=colors.HexColor("#f1f5f9"),
                               borderPadding=6, spaceBefore=2, spaceAfter=8),
    }
    ancho = letter[0] - 4.6 * cm

    class Doc(SimpleDocTemplate):
        def afterFlowable(self, fl):
            if isinstance(fl, Paragraph) and fl.style.name in ("h1", "h2"):
                nivel = 0 if fl.style.name == "h1" else 1
                texto = fl.getPlainText()
                clave = f"s{id(fl)}"
                self.canv.bookmarkPage(clave)
                self.canv.addOutlineEntry(texto, clave, level=nivel)
                self.notify("TOCEntry", (nivel, texto, self.page, clave))

    def pie_pagina(canvas, doc):
        if doc.page == 1:
            return
        canvas.saveState()
        canvas.setFont("Sans", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(2.3 * cm, 1.3 * cm, "Informe técnico EFT · BDY0101 · QuickTrack")
        canvas.drawRightString(letter[0] - 2.3 * cm, 1.3 * cm, f"Página {doc.page}")
        canvas.restoreState()

    historia = [Spacer(1, 3 * cm)]
    historia.append(Paragraph("DUOC UC · Escuela de Informática y Telecomunicaciones", ParagraphStyle("x", parent=st["p"], alignment=TA_CENTER, textColor=colors.HexColor("#475569"))))
    historia.append(Spacer(1, 1.2 * cm))
    historia.append(Paragraph("Informe técnico · Evaluación Final Transversal", ParagraphStyle("t", fontName="Sans-B", fontSize=22, leading=28, alignment=TA_CENTER, textColor=azul)))
    historia.append(Spacer(1, 0.4 * cm))
    historia.append(Paragraph("Solución de datos NoSQL para QuickTrack: de MongoDB al tablero de control en Power BI", ParagraphStyle("s", fontName="Sans", fontSize=13, leading=18, alignment=TA_CENTER)))
    historia.append(Spacer(1, 2.2 * cm))
    t = Table([[Paragraph(f"<b>{k}</b>", st["p"]), Paragraph(v, st["p"])] for k, v in PORTADA.items()], colWidths=[4 * cm, 10 * cm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    historia += [t, Spacer(1, 3 * cm), Paragraph("Diciembre de 2026", ParagraphStyle("f", parent=st["p"], alignment=TA_CENTER)), PageBreak()]

    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle("t0", fontName="Sans-B", fontSize=10.5, leading=16, leftIndent=0),
        ParagraphStyle("t1", fontName="Sans", fontSize=9.5, leading=13, leftIndent=16),
    ]
    historia += [Paragraph("Tabla de contenido", ParagraphStyle("tc", parent=st["h1"])), toc, PageBreak()]

    def celda(texto, cab=False):
        return Paragraph(texto, st["celb"] if cab else st["cel"])

    primero = True
    for b in C:
        tipo = b[0]
        if tipo == "h1":
            if not primero:
                historia.append(PageBreak()) if b[1].startswith(("3.", "5.", "6.", "7.", "Anexo")) else None
            primero = False
            historia.append(Paragraph(b[1], st["h1"]))
        elif tipo == "h2":
            historia.append(Paragraph(b[1], st["h2"]))
        elif tipo == "p":
            historia.append(Paragraph(b[1], st["p"]))
        elif tipo == "ul":
            historia += [Paragraph(x, st["li"], bulletText="•") for x in b[1]]
        elif tipo == "todo":
            historia.append(Paragraph("A COMPLETAR POR EL EQUIPO: " + b[1], st["todo"]))
        elif tipo == "code":
            historia.append(Preformatted(b[1], st["code"]))
        elif tipo == "tabla":
            filas, anchos = b[1], b[2]
            datos = [[celda(c, True) for c in filas[0]]] + [[celda(re.sub(r"&(?!amp;)", "&amp;", str(c))) for c in f] for f in filas[1:]]
            tb = Table(datos, colWidths=[a * ancho for a in anchos], repeatRows=1)
            tb.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), azul),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            historia += [tb, Spacer(1, 8)]
        elif tipo == "img":
            ruta, frac, pie = b[1], b[2], b[3]
            im = Image(str(ruta))
            esc = ancho * frac / im.imageWidth
            im.drawWidth, im.drawHeight = im.imageWidth * esc, im.imageHeight * esc
            historia.append(KeepTogether([im, Paragraph(pie, st["pie"])]))

    doc = Doc(str(salida), pagesize=letter, leftMargin=2.3 * cm, rightMargin=2.3 * cm, topMargin=2.2 * cm, bottomMargin=2.2 * cm,
              title="Informe técnico EFT BDY0101 QuickTrack", author=PORTADA["Integrantes"])
    doc.multiBuild(historia, onFirstPage=pie_pagina, onLaterPages=pie_pagina)


# ---------------------------------------------------------------- Word (python-docx)
def generar_docx(C, salida):
    import re

    from docx import Document
    from docx.enum.section import WD_ORIENT  # noqa: F401
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.59), Cm(27.94)
    for lado in ("left_margin", "right_margin"):
        setattr(sec, lado, Cm(2.3))
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    sec.different_first_page_header_footer = True
    estilo = doc.styles["Normal"]
    estilo.font.name = "Calibri"
    estilo.font.size = Pt(10.5)
    for n, tam in (("Heading 1", 15), ("Heading 2", 12)):
        doc.styles[n].font.size = Pt(tam)
        doc.styles[n].font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)

    def campo(parrafo, instruccion):
        run = parrafo.add_run()
        for tipo, texto in (("begin", None), (None, instruccion), ("separate", None), ("end", None)):
            if tipo:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tipo)
            else:
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = texto
            run._r.append(el)

    pie = sec.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    pie.add_run("Informe técnico EFT · BDY0101 · QuickTrack    Página ")
    campo(pie, "PAGE")

    def texto_rico(parrafo, html):
        partes = re.split(r"(<b>.*?</b>|<i>.*?</i>)", html)
        for parte in partes:
            if parte.startswith("<b>"):
                parrafo.add_run(re.sub("<.*?>", "", parte)).bold = True
            elif parte.startswith("<i>"):
                parrafo.add_run(re.sub("<.*?>", "", parte)).italic = True
            elif parte:
                parrafo.add_run(re.sub("<.*?>", "", parte))

    for _ in range(4):
        doc.add_paragraph()
    t = doc.add_paragraph("DUOC UC · Escuela de Informática y Telecomunicaciones")
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run("Informe técnico · Evaluación Final Transversal")
    r.bold, r.font.size, r.font.color.rgb = True, Pt(22), RGBColor(0x1E, 0x3A, 0x8A)
    t = doc.add_paragraph("Solución de datos NoSQL para QuickTrack: de MongoDB al tablero de control en Power BI")
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()
    tp = doc.add_table(rows=0, cols=2)
    for k, v in PORTADA.items():
        fila = tp.add_row().cells
        fila[0].paragraphs[0].add_run(k).bold = True
        fila[1].text = v
    doc.add_paragraph()
    t = doc.add_paragraph("Diciembre de 2026")
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    doc.add_heading("Tabla de contenido", level=1)
    campo(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u')
    doc.add_paragraph("(Clic derecho → Actualizar campo para ver los números de página.)").runs[0].italic = True
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    for b in C:
        tipo = b[0]
        if tipo in ("h1", "h2"):
            if tipo == "h1" and b[1].startswith(("3.", "5.", "6.", "7.", "Anexo")):
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            doc.add_heading(b[1], level=1 if tipo == "h1" else 2)
        elif tipo == "p":
            texto_rico(doc.add_paragraph(), b[1])
        elif tipo == "ul":
            for x in b[1]:
                texto_rico(doc.add_paragraph(style="List Bullet"), x)
        elif tipo == "todo":
            par = doc.add_paragraph()
            r = par.add_run("A COMPLETAR POR EL EQUIPO: " + b[1])
            r.bold, r.font.color.rgb = True, RGBColor(0x9A, 0x34, 0x12)
        elif tipo == "code":
            par = doc.add_paragraph()
            r = par.add_run(b[1])
            r.font.name, r.font.size = "Consolas", Pt(7.5)
        elif tipo == "tabla":
            filas, anchos = b[1], b[2]
            tb = doc.add_table(rows=len(filas), cols=len(filas[0]))
            tb.style = "Light Grid Accent 1"
            for i, fila in enumerate(filas):
                for j, valor in enumerate(fila):
                    celda = tb.cell(i, j)
                    celda.width = Cm(16.99 * anchos[j])
                    celda.text = ""
                    run = celda.paragraphs[0].add_run(str(valor))
                    run.font.size = Pt(8)
                    run.bold = i == 0
            doc.add_paragraph()
        elif tipo == "img":
            doc.add_picture(str(b[1]), width=Cm(16.99 * b[2]))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            par = doc.add_paragraph()
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = par.add_run(b[3])
            r.italic, r.font.size = True, Pt(9)
    doc.save(str(salida))


if __name__ == "__main__":
    bloques = contenido()
    generar_docx(bloques, INFORME / f"{NOMBRE}.docx")
    generar_pdf(bloques, INFORME / f"{NOMBRE}.pdf")
    print(f"Informe generado: {INFORME / NOMBRE}.docx y .pdf")
