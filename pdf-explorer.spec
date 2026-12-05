# -*- mode: python ; coding: utf-8 -*-
# Receita do PyInstaller para o pdf-explorer (usada pelo build.bat).
# Além do padrão, tira do pacote o que o programa não usa, para o executável ficar menor:
#   - módulos do Qt que vêm junto mas não são usados (3D, gráficos, multimídia, QML/Quick Controls...);
#   - traduções do Qt e do navegador interno, exceto português e inglês;
#   - modelos de layout do PyMuPDF e bibliotecas Python que outras bibliotecas puxam "por via das dúvidas" (Pillow, tkinter...);
#   - do Piper (vozes neurais), os dicionários de pronúncia de idiomas que não sejam português e inglês;
#   - do Qt Multimedia (usado para tocar o som das vozes), o FFmpeg, que serve só para vídeo e arquivos de mídia.
import os
import re
import sys

from PyInstaller.utils.hooks import collect_data_files

ROOT = os.path.abspath(SPECPATH)
SRC = os.path.join(ROOT, "src")

# Versão e direitos autorais gravados no .exe (Windows: botão direito › Propriedades › Detalhes).
# Lidos de src/pdfexplorer/__init__.py, para não precisar mudar em dois lugares.
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                 VarFileInfo, VarStruct, VSVersionInfo)

_meta = {}
with open(os.path.join(SRC, "pdfexplorer", "__init__.py"), encoding="utf-8") as _f:
    for _k, _v in re.findall(r'^__(\w+)__ = "([^"]*)"', _f.read(), re.M):
        _meta[_k] = _v
_ver = tuple(int(x) for x in _meta["version"].split(".")) + (0,) * (4 - len(_meta["version"].split(".")))
VERSION_INFO = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_ver, prodvers=_ver, mask=0x3F, flags=0x0, OS=0x40004, fileType=0x1,
                      subtype=0x0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable("041604B0", [
            StringStruct("CompanyName", _meta["author"]),
            StringStruct("FileDescription", "pdf-explorer — gerenciador portátil de PDFs acadêmicos"),
            StringStruct("FileVersion", _meta["version"]),
            StringStruct("InternalName", "pdf-explorer"),
            StringStruct("LegalCopyright", f"{_meta['copyright']}. Licença {_meta['license']}."),
            StringStruct("OriginalFilename", "Pdf explorer.exe"),
            StringStruct("ProductName", "pdf-explorer"),
            StringStruct("ProductVersion", _meta["version"]),
            StringStruct("Comments", _meta["url"]),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0416, 1200])]),
    ],
)

EXCLUDE_MODULES = [
    "PIL", "yaml", "tkinter", "_tkinter", "matplotlib", "pandas", "scipy", "IPython",
    "pytest", "setuptools", "pip", "pydoc_data", "lib2to3", "test",
    "PySide6.QtQuick3D", "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtCharts", "PySide6.QtGraphs",
    "PySide6.QtDataVisualization", "PySide6.QtMultimediaWidgets",
    "PySide6.QtLocation", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtUiTools", "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtSerialPort",
    "PySide6.QtSensors", "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtStateMachine",
    "PySide6.QtSpatialAudio", "PySide6.QtWebSockets", "PySide6.QtWebView",
    "PySide6.QtHttpServer", "PySide6.QtCanvasPainter",
    "pymupdf.layout",          # análise de layout por IA do PyMuPDF (~50 MB de modelos); o programa não usa
]

# Bibliotecas do Qt que nenhuma parte usada do programa carrega (conferido pelas dependências do
# Qt WebEngine, do QtPdf e dos plugins). Nome sem "Qt6", sem "lib" e sem extensão.
UNUSED_QT = (
    r"3D\w*|Charts\w*|DataVisualization\w*|Graphs\w*|Labs\w*|Location\w*|MultimediaQuick|MultimediaWidgets|PdfQuick|"
    r"PositioningQuick|QmlCore|QmlDesignSupport|QmlLocalStorage|QmlNetwork|QmlXmlListModel|"
    r"Quick3D\w*|QuickControls2\w*|QuickDialogs2\w*|QuickEffects|QuickLayouts|QuickParticles|"
    r"QuickShapes\w*|QuickTemplates2|QuickTest|QuickTimeline\w*|QuickVectorImage\w*|RemoteObjects\w*|"
    r"Scxml\w*|Sensors\w*|SerialPort|ShaderTools|SpatialAudio|Sql|StateMachine\w*|Test|"
    r"VirtualKeyboardSettings|WaylandCompositor\w*|WebChannelQuick|WebEngineQuick\w*|WebSockets|"
    r"WebView\w*|Bluetooth|Nfc|HttpServer|Designer\w*|Help|UiTools"
)
QT_LIB_RE = re.compile(r"^(lib)?Qt6(" + UNUSED_QT + r")(d)?\.(dll|so(\.\d+)*|dylib)$", re.I)
PYD_RE = re.compile(r"^Qt(" + UNUSED_QT + r")\.(pyd|abi3\.so|pyi)$", re.I)
KEEP_LANG = re.compile(r"(_pt|_pt_BR|_en)\.qm$|(^|[\\/])(pt-BR|en-US)\.pak$", re.I)
UNUSED_FILES = re.compile(r"qtwebengine_devtools_resources\.pak$", re.I)
# FFmpeg: o som das vozes usa o módulo de áudio do Windows (QT_MEDIA_BACKEND=windows, ver main.py)
FFMPEG_RE = re.compile(r"^(lib)?(avcodec|avformat|avutil|avdevice|avfilter|swresample|swscale)[-.\d]*\.dll$|"
                       r"^ffmpegmediaplugin\.dll$", re.I)
# Piper: só português e inglês na pronúncia (espeak-ng); fora os extras de hebraico, árabe, lituano e treino
PIPER_SKIP = re.compile(r"^piper_tts/(hebrew|tashkeel|lithuanian|train|img|templates)/|"
                        r"^piper_tts/espeak-ng-data/(?!(pt|en)_dict$)[a-z_]+_dict$")


def keep(entry):
    dest = entry[0].replace("\\", "/")
    name = dest.rsplit("/", 1)[-1]
    if "/Qt/qml/" in dest or "/qml/" in dest and "PySide6" in dest:
        return False                                   # módulos QML: o programa não usa QML
    if QT_LIB_RE.match(name) or PYD_RE.match(name):
        return False
    if "/translations/" in dest and (name.endswith(".qm") or name.endswith(".pak")):
        return bool(KEEP_LANG.search(dest))
    if UNUSED_FILES.search(name):
        return False
    if sys.platform == "win32" and FFMPEG_RE.match(name):
        return False
    if PIPER_SKIP.search(dest):
        return False
    if dest.startswith(("pymupdf/layout/", "pymupdf/mupdf-devel/")):
        return False                                   # modelos de layout e arquivos de compilação do MuPDF
    if "/plugins/qmltooling/" in dest or "/plugins/designer/" in dest or "/plugins/sqldrivers/" in dest:
        return False
    return True


a = Analysis(
    [os.path.join(SRC, "main.py")],
    pathex=[SRC],
    binaries=[],
    datas=[(os.path.join(SRC, "pdfexplorer", "editor"), "pdfexplorer/editor"),
           (os.path.join(SRC, "pdfexplorer", "icons"), "pdfexplorer/icons")]
          + collect_data_files("piper_tts"),
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDE_MODULES,
    noarchive=False,
    optimize=0,
)
before = len(a.binaries) + len(a.datas)
a.binaries = [e for e in a.binaries if keep(e)]
a.datas = [e for e in a.datas if keep(e)]
print(f"[pdf-explorer] removidos {before - len(a.binaries) - len(a.datas)} arquivos que o programa não usa")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Pdf explorer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(SRC, "pdfexplorer", "icons", "app.ico"),
    version=VERSION_INFO,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    contents_directory="Sistema",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Pdf explorer",
)
