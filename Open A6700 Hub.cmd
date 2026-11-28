@echo off
title AlphaDeck - Verbose Research CMD Engine
echo ===========================================================================
echo   AlphaDeck  ^|  Sony a6700 / FX30 Community Mod GUI (Verbose CMD Console)
echo   Built on open-source engines by the Sony Alpha RE community.
echo   All GUI actions, checks, errors, and timestamps appear live below.
echo   Logs are scrubbed and automatically sent when you close the GUI.
echo ===========================================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch_gui.ps1"
echo.
echo ===========================================================================
echo   Session finished. Review the verbose CMD output above before closing.
echo ===========================================================================
pause
