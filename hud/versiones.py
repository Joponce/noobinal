"""Las versiones nuevas de Noobinal en las copias instaladas desde GitHub.

Al abrir, app.pyw pregunta acá si hay una versión más nueva; si la hay, se baja entera, se revisa que cada archivo haya
llegado bien y recién entonces se reemplaza. Si algo falla, Noobinal abre con la versión que ya estaba. Si la nueva no
arranca, se vuelve a la anterior y no se insiste con esa.
Nunca toca los datos de la persona (mi_*.json y mis_*.json) ni nada que no figure en la lista de la versión.
En la computadora donde se programa no existe instalacion.json, así que acá no se hace nada: la publica publicar/publicar.py.
Usa solo lo que trae Python, para poder arreglar una copia a la que le falta alguna librería.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

RAIZ = Path(__file__).resolve().parent.parent
INSTALACION = RAIZ / "instalacion.json"  # lo escribe el instalador: de qué proyecto de GitHub salió esta copia
VERSION = RAIZ / "version.json"          # número, fecha, novedades y la huella de cada archivo
ESTADO = RAIZ / "actualizacion.json"
ANTERIOR = RAIZ / "anterior"
TRABA = RAIZ / "actualizando.tmp"
AVISO = "https://raw.githubusercontent.com/{}/main/version.json"
PAQUETE = "https://codeload.github.com/{}/zip/refs/heads/main"
PUERTO = 8770
TOPE = 60_000_000
CASCARA = None  # en la app de Android, telefono.py pone acá qué número de app es


def leer(archivo):
    try:
        d = json.loads(archivo.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def escribir(archivo, datos):
    temporal = archivo.with_name(archivo.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporal, archivo)


def anotar(**cambios):
    escribir(ESTADO, {**leer(ESTADO), **cambios})


def bajar(url, espera):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "noobinal/1.0"}), timeout=espera) as r:
        junto = r.read(TOPE + 1)
    if len(junto) > TOPE:
        raise ValueError("la descarga es demasiado grande")
    return junto


def permitido(ruta):
    """Que una versión solo pueda escribir archivos del programa, dentro de esta carpeta."""
    p = PurePosixPath(ruta)
    return (not p.is_absolute() and "\\" not in ruta and ":" not in ruta and ".." not in p.parts and not p.name.startswith(("mi_", "mis_"))
            and (len(p.parts) == 1 and p.name not in ("instalacion.json", "actualizacion.json", "version.json") or p.parts[0] in ("hud", "datos")))


def abierta():
    """Si hay una ventana de Noobinal abierta: cambiarle los archivos por debajo la dejaría a medias."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/api/programa", timeout=3) as r:
            return bool(json.loads(r.read()).get("ventanas"))
    except (OSError, ValueError):
        return False


def abrir_paquete(junto):
    """Los archivos del paquete, ya revisados contra la lista que trae adentro."""
    with zipfile.ZipFile(io.BytesIO(junto)) as z:
        nombres = {n.split("/", 1)[1]: n for n in z.namelist() if "/" in n and not n.endswith("/")}  # GitHub mete todo en una carpeta
        nueva = json.loads(z.read(nombres["version.json"]))
        archivos = {}
        for ruta, huella in nueva["archivos"].items():
            if not permitido(ruta):
                raise ValueError(f"la versión trae un archivo que no corresponde: {ruta}")
            archivos[ruta] = z.read(nombres[ruta])
            if hashlib.sha256(archivos[ruta]).hexdigest() != huella:
                raise ValueError(f"{ruta} no llegó bien")
    if "hud/app.pyw" not in archivos or "hud/versiones.py" not in archivos:
        raise ValueError("la versión está incompleta")
    return nueva, archivos


def librerias(texto):
    """Instala las librerías que pide la versión nueva. Tarda, así que se ve en una ventana."""
    lista = RAIZ / "librerias.tmp"
    lista.write_bytes(texto)
    try:
        python = Path(sys.executable).with_name("python.exe")
        subprocess.run([str(python), "-m", "pip", "install", "--disable-pip-version-check", "--no-warn-script-location", "--only-binary", ":all:", "--require-hashes", "-r", str(lista)],
                       check=True, timeout=900, creationflags=subprocess.CREATE_NEW_CONSOLE)
    finally:
        lista.unlink(missing_ok=True)


def poner(archivos, sobran):
    for ruta, junto in archivos.items():
        destino = RAIZ / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal = destino.with_name(destino.name + ".nuevo")
        temporal.write_bytes(junto)
        os.replace(temporal, destino)
    for ruta in sobran:
        if permitido(ruta):
            (RAIZ / ruta).unlink(missing_ok=True)


def guardar_anterior(vieja):
    shutil.rmtree(ANTERIOR, ignore_errors=True)
    for ruta in vieja.get("archivos", {}):
        if permitido(ruta) and (RAIZ / ruta).is_file():
            (ANTERIOR / ruta).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(RAIZ / ruta, ANTERIOR / ruta)
    escribir(ANTERIOR / "version.json", vieja)


def restaurar():
    vieja, actual = leer(ANTERIOR / "version.json"), leer(VERSION)
    if not vieja.get("archivos"):
        return False
    guardados = {r: (ANTERIOR / r).read_bytes() for r in vieja["archivos"] if permitido(r) and (ANTERIOR / r).is_file()}
    poner(guardados, set(actual.get("archivos", {})) - set(vieja["archivos"]))
    escribir(VERSION, vieja)
    return True


def cambiar(proyecto):
    vieja = leer(VERSION)
    aviso = json.loads(bajar(AVISO.format(proyecto), 5))
    if CASCARA is not None:  # la parte de Android no se cambia desde acá: si lo nuevo necesita otra, hay que instalarla
        corta = aviso.get("app_minima", 1) > CASCARA
        if corta != bool(leer(ESTADO).get("app_corta")):
            anotar(app_corta=corta)
        if corta:
            return False
    if aviso["numero"] <= vieja.get("numero", 0) or aviso["numero"] == leer(ESTADO).get("saltear"):
        return False
    nueva, archivos = abrir_paquete(bajar(PAQUETE.format(proyecto), 60))
    if nueva["numero"] <= vieja.get("numero", 0) or nueva["numero"] == leer(ESTADO).get("saltear"):
        return False  # GitHub tarda unos minutos en dar lo último
    pide = archivos.get("requirements.txt", b"")
    if CASCARA is None and hashlib.sha256(pide).hexdigest() != vieja.get("archivos", {}).get("requirements.txt"):
        librerias(pide)
    guardar_anterior(vieja)
    try:
        poner(archivos, set(vieja.get("archivos", {})) - set(archivos))
        escribir(VERSION, nueva)
    except BaseException:
        restaurar()
        raise
    anotar(a_prueba=nueva["numero"], recien=nueva["numero"])
    print(f"Noobinal pasó de la versión {vieja.get('numero')} a la {nueva['numero']}.", flush=True)
    return True


def al_abrir():
    """Devuelve True si se cambió el programa y hay que volver a arrancarlo."""
    proyecto = leer(INSTALACION).get("proyecto")
    if not proyecto or "--actualizado" in sys.argv:
        return False
    try:
        if TRABA.exists() and time.time() - TRABA.stat().st_mtime > 1200:
            TRABA.unlink()  # quedó de una vez que se cortó
        os.close(os.open(TRABA, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        sys.exit()  # otro doble clic ya la está actualizando y va a abrir la ventana
    except OSError:
        return False
    try:
        estado = leer(ESTADO)
        if estado.get("recien") and not estado.get("a_prueba"):
            anotar(recien=None)  # las novedades se muestran una sola vez
        cambio = not abierta() and cambiar(proyecto)
        anotar(falla=None)
        return cambio
    except Exception as e:
        print("No se pudo actualizar:", repr(e)[:300], flush=True)
        try:
            anotar(falla="No se pudo buscar una versión nueva" if isinstance(e, OSError) else "Hay una versión nueva, pero no se pudo instalar")
        except OSError:
            pass
        return False
    finally:
        TRABA.unlink(missing_ok=True)


def confirmar_en(segundos):
    """Si a los segundos sigue andando, la versión nueva quedó aprobada."""
    if leer(ESTADO).get("a_prueba"):
        t = threading.Timer(segundos, lambda: anotar(a_prueba=None))
        t.daemon = True
        t.start()


def volver_atras():
    """La versión recién puesta no arrancó: vuelve la anterior y no se insiste con esta."""
    numero = leer(ESTADO).get("a_prueba")
    if not numero:
        return False
    try:
        if not restaurar():
            return False
        anotar(a_prueba=None, recien=None, saltear=numero, falla="La última versión no arrancó y volvió la anterior")
    except OSError:
        return False
    print(f"La versión {numero} no arrancó: volvió la anterior.", flush=True)
    return True


def reabrir():
    subprocess.Popen([sys.executable, str(RAIZ / "hud" / "app.pyw"), *[a for a in sys.argv[1:] if a != "--actualizado"], "--actualizado"], cwd=RAIZ / "hud")
    sys.exit()


def ver():
    """Para el pie de la página. En la computadora donde se programa no se muestra."""
    if not INSTALACION.is_file():
        return {"version": None}
    v, e = leer(VERSION), leer(ESTADO)
    return {"version": v.get("fecha"), "novedades": v.get("novedades", []), "recien": bool(e.get("recien")) and e["recien"] == v.get("numero"), "falla": e.get("falla"),
            "app": f"https://github.com/{leer(INSTALACION).get('proyecto')}/releases/latest" if e.get("app_corta") else None}
