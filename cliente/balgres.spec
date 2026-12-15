# -*- mode: python -*-
a = Analysis(['main.py'],
             pathex=['.'],
             hiddenimports=['pythoncom', 'pywintypes', 'win32com', 'win32com.client'],
             hookspath=[], runtime_hooks=[], excludes=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name='BalgresEtiquetas', console=False)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, name='BalgresEtiquetas')
