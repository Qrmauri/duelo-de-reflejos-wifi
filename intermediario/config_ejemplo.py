from pathlib import Path

# La tarjeta y Android son clientes HTTPS del PC. No se utiliza ARDUINO_URL.
TOKEN_TARJETA = ""
MODO_SIMULADO = True  # False cuando cargues el sketch y uses botones físicos.
RUTA_CERT_APP = Path(__file__).resolve().parents[1] / "android/app/src/main/res/raw"
