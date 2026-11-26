"""Entrada do pacote portátil Windows: dependências distribuídas ao lado do executável."""
import os,sys,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.environ['TCL_LIBRARY']=str(root/'runtime/tcl/tcl8.6')
os.environ['TK_LIBRARY']=str(root/'runtime/tcl/tk8.6')
if hasattr(os,'add_dll_directory'):
    dlls=os.add_dll_directory(str(root/'runtime/DLLs'))
try:
    import importlib,tkinter as tk
    app=importlib.import_module('07_gerador_certificado')
    window=tk.Tk();app.Interface(window);window.mainloop()
except Exception:
    target=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'SchulzCalibracao'
    target.mkdir(parents=True,exist_ok=True)
    log=target/'erro_inicializacao.txt';log.write_text(traceback.format_exc(),encoding='utf-8')
    import ctypes
    ctypes.windll.user32.MessageBoxW(None,f'Não foi possível iniciar. Detalhes em {log}','Schulz Calibração',16)
