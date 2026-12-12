#!/usr/bin/env sh
# Actualización automática del modelo BI de QuickTrack (cron).
# Programar a diario a las 07:00:  crontab -e  y agregar
#   0 7 * * * /ruta/al/repo/scripts/actualizar_bi.sh
# Toma MONGO_URI del archivo .env de la raíz del repositorio.
cd "$(dirname "$0")/.." || exit 1
if python3 scripts/etl_quicktrack.py --publicar >> evidencias/actualizacion_bi.log 2>&1; then
  echo "$(date '+%F %T') ETL y reporte de KPI actualizados" >> evidencias/actualizacion_bi.log
else
  echo "$(date '+%F %T') ETL con error, se revisa evidencias/etl.log" >> evidencias/actualizacion_bi.log
  exit 1
fi
