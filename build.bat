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

rem Voz Piper em portugues (pt_BR-faber-medium, ~63 MB). Baixa uma vez para a pasta "vozes" do projeto
rem e copia para "dist\Pdf explorer\Vozes". Outras vozes (.onnx + .onnx.json) podem ser postas la a mao.
set VOZ_URL=https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx
if not exist vozes mkdir vozes
if not exist "vozes\pt_BR-faber-medium.onnx.json" (
    echo Baixando a voz Piper em portugues ^(cerca de 63 MB, so na primeira vez^)...
    curl -L --fail -o "vozes\pt_BR-faber-medium.onnx" "%VOZ_URL%?download=true" && curl -L --fail -o "vozes\pt_BR-faber-medium.onnx.json" "%VOZ_URL%.json?download=true"
    if errorlevel 1 (
        echo AVISO: nao consegui baixar a voz Piper. A leitura vai usar as vozes do Windows.
        if exist "vozes\pt_BR-faber-medium.onnx.json" del "vozes\pt_BR-faber-medium.onnx.json"
    )
)
robocopy "vozes" "dist\Pdf explorer\Vozes" *.onnx *.onnx.json /XC /XN /XO /NFL /NDL /NJH /NJS /NP
if %errorlevel% geq 8 goto :erro

rem A pasta build so tem arquivos temporarios (o .exe dela NAO funciona). Apagando para evitar confusao.
if exist build rmdir /s /q build
if exist "Pdf explorer.spec" del "Pdf explorer.spec"

echo.
echo Pronto! O programa esta em "dist\Pdf explorer". Suas notas, PDFs e banco foram preservados.
echo As pastas Notas, PDFS, Sqlite, OCR e Vozes sao criadas ao lado do .exe na primeira execucao.
start "" explorer "dist\Pdf explorer"
pause
exit /b 0

:erro
echo.
echo Ocorreu um erro. Veja as mensagens acima.
pause
exit /b 1
