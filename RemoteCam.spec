# PyInstaller spec — RemoteCam tek exe
# Kullanım: pyinstaller RemoteCam.spec  (proje kökünden)

block_cipher = None

# Gizli importlar
hidden_imports = [
    'app',
    'app.main',
    'app.core',
    'app.core.actions',
    'app.core.camera',
    'app.core.config',
    'app.core.gestures',
    'app.core.hand_tracker',
    'app.core.preprocess',
    'app.core.profiles',
    'app.core.state_machine',
    'app.ui',
    'app.ui.window',
    'numpy',
    'cv2',
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'mediapipe',
    'mediapipe.tasks',
    'mediapipe.tasks.c',
    'mediapipe.tasks.python',
    'mediapipe.tasks.python.vision',
    'mediapipe.tasks.python.vision.hand_landmarker',
    'mediapipe.tasks.python.core',
    'mediapipe.tasks.python.core.base_options',
    'mediapipe.tasks.python.vision.core',
    'mediapipe.tasks.python.vision.core.vision_task_running_mode',
    'mediapipe.tasks.python.vision.core.image',
    'pynput',
    'pynput.keyboard',
    'pynput.mouse',
    'pycaw',
    'pycaw.constants',
    'pycaw.pycaw',
    'comtypes',
    'comtypes.client',
]

a = Analysis(
    ['app/main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
# MediaPipe paketinin tamamı (mediapipe.tasks.c vb.) exe'ye dahil — "no module named mediapipe.tasks.c" önlenir
import mediapipe
from PyInstaller.building.datastruct import Tree
a.datas += Tree(mediapipe.__path__[0], prefix='mediapipe', excludes=['*.pyc', '__pycache__'])

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='RemoteCam',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,   # Pencere uygulaması — konsol açılmasın
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
