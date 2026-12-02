import ipaddress
import secrets
import shutil
from pathlib import Path
from cryptography import x509
from configuracion import BASE, cargar_config
from crear_certificado import crear_certificado, ip_local
from exportar_tablero import exportar


def preparar():
    if not (BASE / "config.py").exists():
        shutil.copyfile(BASE / "config_ejemplo.py", BASE / "config.py")
    config = cargar_config()
    if not config.TOKEN_TARJETA:
        with (BASE / "config.py").open("a", encoding="utf-8") as archivo:
            archivo.write("\nTOKEN_TARJETA = " + repr(secrets.token_urlsafe(32)) + "\n")
    propuesta = ip_local()
    ip = input(f"IP del PC en la red de práctica [{propuesta}]: ").strip() or propuesta
    direccion = ipaddress.IPv4Address(ip)
    renovar = not (BASE / "cert.pem").exists() or not (BASE / "key.pem").exists()
    if not renovar:
        cert = x509.load_pem_x509_certificate((BASE / "cert.pem").read_bytes())
        ips = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress)
        renovar = direccion not in ips
    if renovar:
        crear_certificado(ip, reemplazar=True)
    else:
        destino = cargar_config().RUTA_CERT_APP
        if destino:
            Path(destino).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BASE / "cert.pem", Path(destino) / "intermediario_cert.pem")
    exportar(ip)
    print("Listo. Inicia primero INICIAR_SERVIDOR.cmd y después INICIAR_SIMULADOR.cmd.")
    print("Ya no se necesitan usuarios/contraseñas: la vinculación exige código físico de un solo uso.")


if __name__ == "__main__":
    preparar()
