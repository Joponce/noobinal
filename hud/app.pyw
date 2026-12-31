"""La app de escritorio: abre Noobinal sin la ventana negra y lo apaga al cerrar la suya. Lo que antes salía en la ventana negra queda en hud-mercado.log, en la carpeta temporal."""
import ctypes
import os
import sys
import tempfile
import traceback
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REGISTRO = Path(tempfile.gettempdir()) / "hud-mercado.log"

if __name__ == "__main__":
    os.chdir(AQUI)
    sys.path.insert(0, str(AQUI))
    try:
        modo = "w" if REGISTRO.exists() and REGISTRO.stat().st_size > 500_000 else "a"
        sys.stdout = sys.stderr = open(REGISTRO, modo, encoding="utf-8", buffering=1)
    except OSError:
        pass  # sin registro anda igual
    import versiones  # solo hace algo en las copias instaladas desde GitHub
    if versiones.al_abrir():
        versiones.reabrir()  # con el programa nuevo, incluida esta parte
    try:
        import servidor
        versiones.confirmar_en(10)
        servidor.main(app=True)
    except Exception:
        traceback.print_exc()
        if versiones.volver_atras():
            versiones.reabrir()
        ctypes.windll.user32.MessageBoxW(None, f"No se pudo abrir Noobinal.\n\nEl detalle quedó en:\n{REGISTRO}\n\nMientras tanto, probá con «Abrir Noobinal», en la carpeta hud.", "Noobinal", 0x10)
