# PyInstaller recipe for the TobyMap desktop application (AD-20).
# Built by packaging/build.ps1:  pyinstaller packaging/tobymap.spec
# One folder, not one file: it starts faster and the installer copies it whole.
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

datas = []
for pattern in ("*.yaml", "data/*.json"):
    for path in (ROOT / "mapcore").rglob(pattern):
        datas.append((str(path), str(path.parent.relative_to(ROOT))))
datas.append((str(ROOT / "version.txt"), "."))
# The Help pages (P6-T114), made by tools/make_help_pages.py and kept in git.
for path in (ROOT / "web" / "help").glob("*.html"):
    datas.append((str(path), "web/help"))
for name in ("nvdaControllerClient.dll", "nvdaControllerClient-license.txt"):
    path = ROOT / "desktop" / "vendor" / name
    if not path.is_file():
        raise SystemExit(f"{path} is missing. Run: python tools/fetch_vendor.py --nvda")
    datas.append((str(path), "desktop/vendor"))
# The KEMAR responses for the HRTF sound mode (P2-T6b). Without them, HRTF falls back to stereo.
if (ROOT / "desktop" / "vendor" / "mit_kemar_compact.zip").is_file():
    datas.append((str(ROOT / "desktop" / "vendor" / "mit_kemar_compact.zip"), "desktop/vendor"))
# The spatial voice (P2-T7d): the Alba voice, fetched by tools/fetch_vendor.py --voice, which build.ps1 runs.
for name in ("en_GB-alba-medium.onnx", "en_GB-alba-medium.onnx.json", "MODEL_CARD", "NOTICE.txt"):
    path = ROOT / "desktop" / "vendor" / "piper" / name
    if not path.is_file():
        raise SystemExit(f"{path} is missing. Run: python tools/fetch_vendor.py --voice")
    datas.append((str(path), "desktop/vendor/piper"))
# Piper itself: its eSpeak NG data and its compiled part, which PyInstaller does not find alone.
from PyInstaller.utils.hooks import collect_all  # noqa: E402

piper_datas, piper_binaries, piper_hidden = collect_all("piper")
datas += piper_datas
# The earcons (P1-T12). They are made by tools/make_placeholder_sounds.py, which build.ps1 runs first.
# Only the files named in the earcon list ship: other sounds in the folder may not be ours to share (DP127).
import yaml  # noqa: E402

for earcon in yaml.safe_load((ROOT / "mapcore" / "describe" / "earcons.yaml").read_text(encoding="utf-8")):
    wav = ROOT / "sounds" / earcon["file"]
    if wav.is_file():
        datas.append((str(wav), "sounds"))
datas.append((str(ROOT / "sounds" / "CREDITS.md"), "sounds"))
datas.append((str(ROOT / "LICENSE"), "."))
datas.append((str(ROOT / "packaging" / "THIRD_PARTY_NOTICES.txt"), "."))

# Qt modules the desktop shell never uses, left out to keep the download small.
# QtNetwork must stay: QtMultimedia, which plays the earcons, imports it.
excludes = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtWebChannel",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQuick3D", "PySide6.Qt3DCore",
    "PySide6.QtMultimediaWidgets", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtGraphs",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtSvg", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSerialPort",
    "tkinter", "unittest", "pydoc", "playwright", "pytest", "pytestqt", "mapdata",
]

a = Analysis(
    [str(ROOT / "packaging" / "launch.py")],
    pathex=[str(ROOT)],
    datas=datas,
    binaries=piper_binaries,
    hiddenimports=piper_hidden,
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TobyMap",
    console=False,
    version=str(ROOT / "packaging" / "version_info.txt"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="TobyMap")
