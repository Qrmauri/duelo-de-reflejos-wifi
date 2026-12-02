import ipaddress
import uvicorn
from cryptography import x509
from configuracion import BASE
from crear_certificado import ip_local


def iniciar():
    if not all((BASE / nombre).exists() for nombre in ("key.pem", "cert.pem")):
        raise SystemExit("Ejecuta PREPARAR.cmd primero")
    cert = x509.load_pem_x509_certificate((BASE / "cert.pem").read_bytes())
    ips = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress)
    ip = ip_local()
    print(f"Duelo de Reflejos · HTTPS\nIP del PC: {ip}\nDocs: https://127.0.0.1:8443/docs")
    if ipaddress.ip_address(ip) not in ips:
        print("ATENCIÓN: cambió la IP. Ejecuta PREPARAR.cmd, recompila Android y vuelve a cargar el tablero.")
    from main import app
    uvicorn.run(app, host="0.0.0.0", port=8443, workers=1, proxy_headers=False,
        ssl_keyfile=str(BASE / "key.pem"), ssl_certfile=str(BASE / "cert.pem"))


if __name__ == "__main__":
    iniciar()
