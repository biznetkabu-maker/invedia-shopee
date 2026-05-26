@echo off
setlocal
chcp 65001 > nul
set PYTHONIOENCODING=utf-8
set ROOT=%~dp0
set PY_DIR=%ROOT%scripts
cd /d %ROOT%

:menu
cls
echo ==================================================
echo   Shopee  ^|  Invedia.engine
echo ==================================================
echo   日常: [A] Step1-3 一括  ^-^>  Go確認後 [4] Export
echo --------------------------------------------------
echo   [1] Intake    [2] Research    [3] Profit
echo   [4] Shopee CSV    [5] eBay API
echo --------------------------------------------------
echo   [V] 稼働確認    [R] 失敗リサーチ再実行
echo   [L] シート一覧  [Q] 終了
echo ==================================================
set /p cmd="Choice: "

if "%cmd%"=="1" python "%PY_DIR%\step01_intake.py" & pause & goto menu
if "%cmd%"=="2" python "%PY_DIR%\step02_research.py" & pause & goto menu
if "%cmd%"=="3" python "%PY_DIR%\step03_profit.py" & pause & goto menu
if "%cmd%"=="4" python "%PY_DIR%\step04_export.py" & pause & goto menu
if "%cmd%"=="5" python "%PY_DIR%\step05_ebay_export.py" & pause & goto menu
if /i "%cmd%"=="A" (
    python "%PY_DIR%\step01_intake.py"
    python "%PY_DIR%\step02_research.py"
    python "%PY_DIR%\step03_profit.py"
    echo.
    echo Step3 完了。Listing_Ready の Go を確認して [4] を実行。
    pause
    goto menu
)
if /i "%cmd%"=="V" python "%PY_DIR%\verify_pipeline.py" & pause & goto menu
if /i "%cmd%"=="R" (
    python "%PY_DIR%\retry_failed_only.py"
    echo.
    echo 部分 Step3 後は [4] へ。
    pause
    goto menu
)
if /i "%cmd%"=="L" python "%PY_DIR%\list_spreadsheets.py" & pause & goto menu
if /i "%cmd%"=="Q" exit
goto menu
