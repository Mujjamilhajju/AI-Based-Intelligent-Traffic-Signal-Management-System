@echo off
title Smart Traffic Signal Control System — CPS Platform
color 0A

:: Check and activate virtual environment if present
if exist venv\Scripts\activate.bat call venv\Scripts\activate.bat
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat

:: Detect best available Python executable
set PY_CMD=python
python3.12 --version >nul 2>&1 && set PY_CMD=python3.12
py -3.12 --version >nul 2>&1 && set PY_CMD=py -3.12

:MENU
cls
echo =====================================================================
echo    SMART TRAFFIC SIGNAL CONTROL SYSTEM — CPS PLATFORM
echo    Student : Mujjamil Hajju
echo    Course  : B.Tech Computer Science and Information Technology
echo    Subject : Cyber-Physical Systems (CPS)
echo =====================================================================
echo.
echo   [1] Launch Enterprise Web Command Center (app.py)
echo   [2] Launch Native Pygame Command Center (main.py)
echo   [3] Run Multi-Seed Research Validation & Generate CSV (research_validator.py)
echo   [4] Run Multi-Intersection Arterial Corridor Benchmark (network_manager.py)
echo   [5] Run Real-World Camera Validation Suite (test_real_camera_validation.py)
echo   [6] Run Sensor Fusion & Confidence Scoring Benchmark (fusion_evaluator.py)
echo   [7] Run Stage 7 City Traffic Intelligence Suite (test_stage7_integration.py)
echo   [8] Run Master Automated Test & Certification Suite (run_master_validation.py)
echo   [9] Verify Syntax Across All Modules (check_syntax.py)
echo   [10] Safe Project Cleanup & Cache Purge (project_cleanup.py)
echo   [11] Exit
echo.
echo =====================================================================
set /p choice="Select an option (1-11): "

if "%choice%"=="1" goto RUN_WEB
if "%choice%"=="2" goto RUN_DESKTOP
if "%choice%"=="3" goto RUN_RESEARCH
if "%choice%"=="4" goto RUN_CORRIDOR
if "%choice%"=="5" goto RUN_CAM_VAL
if "%choice%"=="6" goto RUN_FUSION
if "%choice%"=="7" goto RUN_CITY
if "%choice%"=="8" goto RUN_TESTS
if "%choice%"=="9" goto RUN_SYNTAX
if "%choice%"=="10" goto RUN_CLEANUP
if "%choice%"=="11" goto EXIT_PROG

echo Invalid selection. Please choose 1-9.
pause
goto MENU

:RUN_WEB
cls
echo =====================================================================
echo   SMART TRAFFIC CONTROL SYSTEM — WEB COMMAND CENTER
echo =====================================================================
echo.

:: Check if server is already active on port 8050
curl -s -m 1 http://127.0.0.1:8050/api/health >nul 2>&1
if %errorlevel% equ 0 (
    echo [+] Server is ALREADY active on port 8050!
    echo [+] Opening live portal in default browser...
    start http://127.0.0.1:8050/dashboard.html
    echo.
    echo Server is streaming live. Press any key to return to menu...
    pause >nul
    goto MENU
)

:: If not already active, launch app.py in this console
echo [*] Starting Web Gateway & Telemetry Server on http://127.0.0.1:8050...
echo [*] The browser dashboard will open automatically when the server is ready!
echo.
%PY_CMD% -u app.py
echo.
echo Server stopped.
pause
goto MENU

:RUN_DESKTOP
cls
echo Starting Native Pygame Command Center (1520 x 880)...
%PY_CMD% main.py
if %errorlevel% neq 0 (
    echo.
    echo [!] Could not run main.py. Make sure pygame is installed.
    pause
)
goto MENU

:RUN_RESEARCH
cls
echo Running Multi-Seed Research Statistical Benchmark...
%PY_CMD% research_validator.py
echo.
pause
goto MENU

:RUN_CORRIDOR
cls
echo Running Multi-Intersection Arterial Coordination Benchmark...
%PY_CMD% -c "from network_manager import ArterialNetworkManager; net = ArterialNetworkManager(); net.export_comparative_csv()"
echo.
pause
goto MENU

:RUN_CAM_VAL
cls
echo Running Stage 1 Real-World Camera Validation Suite...
%PY_CMD% test_real_camera_validation.py
echo.
pause
goto MENU

:RUN_FUSION
cls
echo Running Stage 2 Sensor Fusion & Confidence Scoring Benchmark...
%PY_CMD% -c "from fusion_evaluator import get_fusion_evaluator; ev = get_fusion_evaluator(); c, j = ev.export_results(); print(f'Reports generated:\n- CSV: {c}\n- JSON: {j}')"
echo.
pause
goto MENU

:RUN_CITY
cls
echo Running Stage 7 Real-World City Traffic Intelligence Suites...
%PY_CMD% -m unittest test_google_maps_client test_places_search test_routes_traffic test_congestion_analysis test_signal_state_provider test_stage7_integration
echo.
pause
goto MENU

:RUN_TESTS
cls
echo Running Full Automated Master Test & Certification Suite...
%PY_CMD% run_master_validation.py
echo.
pause
goto MENU

:RUN_SYNTAX
cls
echo Checking AST syntax across all Python source modules...
%PY_CMD% check_syntax.py
echo.
pause
goto MENU

:RUN_CLEANUP
cls
echo =====================================================================
echo    PROJECT CLEANUP & SAFE CACHE PURGE UTILITY
echo =====================================================================
echo.
%PY_CMD% project_cleanup.py --clean
echo.
pause
goto MENU

:EXIT_PROG
cls
echo Exiting Smart Traffic Signal Control Platform. Goodbye!
timeout /t 2 >nul
exit
