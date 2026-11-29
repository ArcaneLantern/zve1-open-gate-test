@echo off
rem ZV-E1 (firmware 2.02), stills: RAW continuous shooting at 80 ms instead of 100 ms for the Hi+ speed (the contributed design in contrib/zv-e1/burst). One PAL ZV-E1 measured 12.49 fps over 42 RAW shots.
rem WRITES into the camera's memory (a 3-word table in the coprocessor RAM; not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock. Put back with burst80_putback.
rem Independent of the open-gate states. Long bursts, heat, AF and image quality were not tested. Cold boot with the battery out before running, stills mode.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\zv_apply.py" burst80 %*
echo.
pause
