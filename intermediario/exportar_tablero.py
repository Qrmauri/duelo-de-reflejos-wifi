"""Exporta solo el certificado público y la credencial propia del tablero a un header local."""
import ipaddress
from pathlib import Path
from configuracion import BASE, cargar_config


def exportar(ip):
    ipaddress.IPv4Address(ip)
    config = cargar_config()
    certificado = (BASE / "cert.pem").read_text(encoding="ascii")
    # El token generado automáticamente usa alfabeto URL-safe; evitar inyección al header C++.
    if not config.TOKEN_TARJETA or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-" for c in config.TOKEN_TARJETA):
        raise ValueError("TOKEN_TARJETA debe usar únicamente letras, números, guion y guion bajo")
    destino = BASE.parent / "arduino/DueloReflejos/tablero_config.h"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(f'''#pragma once
#define SERVIDOR_HOST "{ip}"
#define SERVIDOR_PUERTO 8443
#define TOKEN_TABLERO "{config.TOKEN_TARJETA}"
static const char CERTIFICADO_PC[] = R"CERT({certificado})CERT";
''', encoding="ascii")
    print("tablero_config.h actualizado. Contiene el token del tablero: no lo compartas.")


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("Uso: python exportar_tablero.py IP_DEL_PC")
    exportar(sys.argv[1])
