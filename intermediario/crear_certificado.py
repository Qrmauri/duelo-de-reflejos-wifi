import argparse
import datetime
import ipaddress
import shutil
import socket
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from configuracion import BASE, cargar_config


def ip_local():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as conexion:
            conexion.connect(("192.0.2.1", 80))
            return conexion.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def crear_certificado(ip: str, reemplazar=False):
    direccion = ipaddress.IPv4Address(ip)
    clave_ruta, cert_ruta = BASE / "key.pem", BASE / "cert.pem"
    if not reemplazar and (clave_ruta.exists() or cert_ruta.exists()):
        raise ValueError("Ya hay un certificado. Usa --reemplazar para renovarlo y recompila Android.")
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Luz Segura")])
    ahora = datetime.datetime.now(datetime.timezone.utc)
    ips = {direccion, ipaddress.IPv4Address("127.0.0.1")}
    certificado = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre)
        .public_key(clave.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(ahora - datetime.timedelta(minutes=5))
        .not_valid_after(ahora + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(i) for i in sorted(ips)]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(clave, hashes.SHA256()))
    clave_ruta.write_bytes(clave.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    try:
        clave_ruta.chmod(0o600)
    except OSError:
        pass
    cert_ruta.write_bytes(certificado.public_bytes(serialization.Encoding.PEM))
    destino = cargar_config().RUTA_CERT_APP
    if destino:
        destino = Path(destino)
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cert_ruta, destino / "intermediario_cert.pem")
        print("Certificado público copiado a Android. Recompila e instala la app.")
    print(f"Certificado creado para {direccion} y 127.0.0.1. key.pem queda solo en este PC.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ip", nargs="?")
    parser.add_argument("--reemplazar", action="store_true")
    args = parser.parse_args()
    propuesta = ip_local()
    ip = args.ip or input(f"IP del PC en el hotspot [{propuesta}]: ").strip() or propuesta
    crear_certificado(ip, args.reemplazar)
