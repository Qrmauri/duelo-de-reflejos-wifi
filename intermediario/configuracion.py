import importlib.util
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent


def cargar_config():
    ruta = Path(os.environ.get("APP_SEGURA_CONFIG", str(BASE / "config.py")))
    if not ruta.is_file():
        raise RuntimeError("Falta config.py. Ejecuta: python preparar.py")
    spec = importlib.util.spec_from_file_location("config_local", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo
