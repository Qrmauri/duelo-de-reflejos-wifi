"""Tablero simulado: cliente HTTPS. Enter equivale a pulsar ambos botones físicos."""
import json
import os
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.request

from configuracion import BASE, cargar_config


def ejecutar():
    config = cargar_config()
    if not getattr(config, "MODO_SIMULADO", True):
        raise SystemExit("MODO_SIMULADO está desactivado; usa el tablero físico o cámbialo en config.py")
    contexto = ssl.create_default_context(cafile=str(BASE / "cert.pem"))
    base = os.environ.get("SIMULADOR_URL", "https://127.0.0.1:8443").rstrip("/")
    if not base.startswith("https://"):
        raise SystemExit("El simulador exige HTTPS")
    class SinRedirecciones(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    cliente = urllib.request.build_opener(urllib.request.HTTPSHandler(context=contexto),
        urllib.request.ProxyHandler({}), SinRedirecciones())
    apertura = threading.Event()

    def pedir(metodo, ruta, datos=None):
        req = urllib.request.Request(base + ruta,
            data=json.dumps(datos).encode() if datos is not None else (b"" if metodo == "POST" else None),
            headers={"X-Tablero": config.TOKEN_TARJETA, "Content-Type": "application/json"}, method=metodo)
        with cliente.open(req, timeout=5) as respuesta:
            return respuesta.read().decode()

    def botones():
        while True:
            try:
                input("SIMULADOR: pulsa Enter para abrir el alta (equivale a los dos botones).\n")
                apertura.set()
            except EOFError:
                return

    threading.Thread(target=botones, daemon=True).start()
    ultima = None
    reiniciar = True
    while True:
        try:
            if reiniciar:
                pedir("POST", "/tablero/reiniciar")
                reiniciar = False
            if apertura.is_set():
                apertura.clear()
                codigo = pedir("POST", "/tablero/alta")
                print(f"CÓDIGO SIMULADO: {codigo} (60 segundos; un solo uso)", flush=True)
            partida = pedir("GET", "/tablero/comando").strip()
            if partida != "-" and partida != ultima:
                ultima = partida
                secuencia = 0
                for ronda in range(1, 4):
                    if pedir("GET", "/tablero/comando").strip() != partida:
                        break
                    secuencia += 1
                    evento = {"partida": partida, "ronda": ronda, "secuencia": secuencia,
                              "tipo": "preparada", "tiempo1": None, "tiempo2": None, "falsa_salida": 0}
                    if not json.loads(pedir("POST", "/tablero/evento", evento))["aceptado"]:
                        break
                    time.sleep(2)
                    secuencia += 1
                    evento.update(tipo="cierre", secuencia=secuencia, tiempo1=150 + secrets.randbelow(400), tiempo2=150 + secrets.randbelow(400))
                    resultado = json.loads(pedir("POST", "/tablero/evento", evento))
                    print(f"SIMULACIÓN ronda {ronda}: {evento['tiempo1']} / {evento['tiempo2']} ms; aceptada={resultado['aceptado']}")
                    if not resultado["aceptado"]:
                        break
            time.sleep(.5)
        except (OSError, urllib.error.URLError, ValueError) as error:
            reiniciar = True
            if isinstance(error, urllib.error.HTTPError):
                error.close()
            print(f"Sin conexión TLS con el intermediario ({type(error).__name__}). Inicia el servidor y revisa el certificado.", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    try:
        ejecutar()
    except KeyboardInterrupt:
        pass
