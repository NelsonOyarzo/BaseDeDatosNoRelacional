@echo off
REM Actualización automática del modelo BI de QuickTrack (Programador de tareas de Windows).
REM Programar: schtasks /create /tn "QuickTrack BI" /sc daily /st 07:00 /tr "%~f0"
REM Toma MONGO_URI del archivo .env de la raíz del repositorio.
cd /d "%~dp0.."
python scripts\etl_quicktrack.py --publicar >> evidencias\actualizacion_bi.log 2>&1
if errorlevel 1 (
  echo %date% %time% ETL con error, se revisa evidencias\etl.log >> evidencias\actualizacion_bi.log
  exit /b 1
)
echo %date% %time% ETL y reporte de KPI actualizados >> evidencias\actualizacion_bi.log
