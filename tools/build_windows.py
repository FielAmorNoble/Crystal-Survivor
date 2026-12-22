"""Genera CrystalSurvivor.exe sin descargas con Python 3.14 x64 y .NET Framework."""

import importlib.metadata
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.base_prefix)


def pack_runtime(bundle, work):
    pygame = importlib.metadata.distribution("pygame-ce")
    if pygame.version != "2.5.8":
        raise RuntimeError("Instala la versión de pygame-ce indicada en requirements.txt.")
    for name in ("pythonw.exe", "python314.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        bundle.write(PYTHON / name, name)
    bundle.write(PYTHON / "LICENSE.txt", "licenses/Python.txt")
    bundle.write(pygame.locate_file("pygame/docs/generated/LGPL.txt"), "licenses/pygame-ce-LGPL.txt")
    bundle.writestr("licenses/pygame-ce.txt", pygame.read_text("METADATA"))
    for name in ("_ctypes.pyd", "libffi-8.dll", "_decimal.pyd", "_queue.pyd", "_wmi.pyd",
                 "select.pyd", "unicodedata.pyd", "_socket.pyd", "zlib1.dll"):
        bundle.write(PYTHON / "DLLs" / name, name)
    # El intérprete solo busca módulos en esta distribución.
    bundle.writestr("python314._pth", "python314.zip\n.\n")
    lib = PYTHON / "Lib"
    packages = ("collections", "compression", "ctypes", "email", "encodings", "importlib",
                "json", "logging", "pathlib", "re", "string", "sysconfig", "urllib", "zipfile")
    with ZipFile(work / "python314.zip", "w") as stdlib:
        for source in lib.glob("*.py"):
            stdlib.write(source, source.name)
        for package in packages:
            for source in (lib / package).rglob("*.py"):
                stdlib.write(source, source.relative_to(lib))
    bundle.write(work / "python314.zip", "python314.zip")
    for item in pygame.files:
        if item.parts[0] != "pygame" or (len(item.parts) != 2 and item.parts[1] != "_sdl2"):
            continue
        if item.suffix in {".py", ".pyd", ".dll", ".bmp", ".ttf"}:
            bundle.write(item.locate(), item.as_posix())


def build():
    if sys.platform != "win32" or sys.version_info[:2] != (3, 14) or sys.maxsize <= 2**32:
        raise RuntimeError("Se requiere Windows con Python 3.14 x64.")
    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with TemporaryDirectory(dir=ROOT) as tmp:
        work = Path(tmp)
        data = work / "game.zip"
        with ZipFile(data, "w", ZIP_DEFLATED) as bundle:
            pack_runtime(bundle, work)
            for name in ("main.py", "game.py", "audio.py", "view.py"):
                bundle.write(ROOT / name, name)
            for pattern in ("assets/images/*.png", "assets/audio/*.wav"):
                for item in ROOT.glob(pattern):
                    bundle.write(item, item.relative_to(ROOT))
        # El PNG original de 16 x 16 se incluye directamente en un contenedor ICO.
        png = (ROOT / "assets/images/explorador_quieto.png").read_bytes()
        icon = work / "game.ico"
        icon.write_bytes(struct.pack("<HHHBBBBHHII", 0, 1, 1, 16, 16, 0, 0, 1, 32, len(png), 22) + png)
        exe = work / "CrystalSurvivor.exe"
        subprocess.run([str(csc), "/nologo", "/target:winexe", "/platform:x64", "/codepage:65001",
                        "/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
                        "/reference:System.Windows.Forms.dll", f"/win32icon:{icon}", f"/out:{exe}",
                        f"/resource:{data},game.zip", str(ROOT / "tools/Launcher.cs")], check=True)
        destination = ROOT / exe.name
        exe.replace(destination)
        print(destination, destination.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
