@echo off
rem ============================================================
rem  Gera o executavel portatil do pdf-explorer (Windows)
rem  Resultado: dist\Pdf explorer\Pdf explorer.exe
rem  Requisito: Python 3.11 ou mais novo (python.org)
rem ============================================================
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)

if not exist .venv (
    echo Criando ambiente Python...
    %PY% -m venv .venv || goto :erro
)
call .venv\Scripts\activate.bat || goto :erro

echo Instalando dependencias...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt || goto :erro

echo Gerando o executavel...
rem O PyInstaller apaga a pasta de saida inteira. Por isso ele gera em build\saida e depois
rem copiamos SO o .exe e a pasta Sistema para dist\Pdf explorer, preservando Notas, PDFS e Sqlite.
rem A receita fica em pdf-explorer.spec: ela tambem tira do pacote o que o programa nao usa (exe menor).
pyinstaller --noconfirm --clean --distpath "build\saida" --workpath "build\temp" pdf-explorer.spec || goto :erro

if not exist "dist\Pdf explorer" mkdir "dist\Pdf explorer"
copy /y "build\saida\Pdf explorer\Pdf explorer.exe" "dist\Pdf explorer\" >nul || goto :erro
robocopy "build\saida\Pdf explorer\Sistema" "dist\Pdf explorer\Sistema" /MIR /NFL /NDL /NJH /NJS /NP
if %errorlevel% geq 8 goto :erro

rem Idiomas do OCR (so copia os que ainda nao existem; os seus continuam la)
robocopy "ocr\tessdata" "dist\Pdf explorer\OCR\tessdata" /E /XC /XN /XO /NFL /NDL /NJH /NJS /NP
if %errorlevel% geq 8 goto :erro

rem A pasta build so tem arquivos temporarios (o .exe dela NAO funciona). Apagando para evitar confusao.
if exist build rmdir /s /q build
if exist "Pdf explorer.spec" del "Pdf explorer.spec"

echo.
echo Pronto! O programa esta em "dist\Pdf explorer". Suas notas, PDFs e banco foram preservados.
echo As pastas Notas, PDFS, Sqlite e OCR sao criadas ao lado do .exe na primeira execucao.
start "" explorer "dist\Pdf explorer"
pause
exit /b 0

:erro
echo.
echo Ocorreu um erro. Veja as mensagens acima.
pause
exit /b 1
