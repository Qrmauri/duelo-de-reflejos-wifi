import importlib
import json
import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
from duelo import Duelo


def evento(duelo, tipo, **valores):
    return dict(partida=duelo.partida, ronda=duelo.ronda, secuencia=duelo.secuencia + 1,
                tipo=tipo, tiempo1=None, tiempo2=None, falsa_salida=0, **valores)


class Maquina(unittest.TestCase):
    def test_flujo_tres_rondas_y_marcador(self):
        d = Duelo()
        for tiempos in ((200, 300), (400, 250), (210, 290)):
            self.assertTrue(d.aplicar(evento(d, "preparada")))
            cierre = evento(d, "cierre")
            cierre.update(tiempo1=tiempos[0], tiempo2=tiempos[1])
            self.assertTrue(d.aplicar(cierre))
            self.assertFalse(d.aplicar(cierre))
        self.assertEqual(d.puntos, [2, 1])
        self.assertEqual(d.fase, "resultados")
        self.assertEqual(d.secuencia, 6)

    def test_ignora_eventos_ajenos_y_fuera_de_orden(self):
        d = Duelo()
        for cambios in ({"partida": "f" * 32}, {"ronda": 2}, {"secuencia": 3}, {"tipo": "cierre"}):
            e = evento(d, "preparada"); e.update(cambios)
            self.assertFalse(d.aplicar(e))
        self.assertEqual(d.secuencia, 0)
        self.assertEqual(d.puntos, [0, 0])

    def test_falsa_salida_y_empates(self):
        d = Duelo()
        for falsa in (1, 2, 3):
            d.aplicar(evento(d, "preparada"))
            cierre = evento(d, "cierre"); cierre["falsa_salida"] = falsa
            self.assertTrue(d.aplicar(cierre))
        self.assertEqual(d.puntos, [1, 1])

    def test_no_suma_en_invalidado(self):
        d = Duelo()
        d.aplicar(evento(d, "preparada")); d.invalidar()
        self.assertFalse(d.aplicar(evento(d, "cierre")))
        self.assertEqual(d.puntos, [0, 0])


class API(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ruta = Path(cls.tmp.name)
        (cls.ruta / "config.py").write_text("TOKEN_TARJETA = 'secreto-de-prueba'\nMODO_SIMULADO = True\n", encoding="utf-8")
        cls.entorno = patch.dict(os.environ, {"APP_SEGURA_CONFIG": str(cls.ruta / "config.py")})
        cls.entorno.start()
        import configuracion
        cls.base_patch = patch.object(configuracion, "BASE", cls.ruta); cls.base_patch.start()
        cls.modulo = importlib.import_module("servidor_duelo")
        cls.socket = socket.socket(); cls.socket.bind(("127.0.0.1", 0))
        cls.base = f"http://127.0.0.1:{cls.socket.getsockname()[1]}"
        cls.servidor = uvicorn.Server(uvicorn.Config(cls.modulo.app, log_level="error", access_log=False))
        cls.hilo = threading.Thread(target=cls.servidor.run, kwargs={"sockets": [cls.socket]}, daemon=True)
        cls.hilo.start()
        for _ in range(200):
            if cls.servidor.started: break
            time.sleep(.01)
        assert cls.servidor.started

    @classmethod
    def tearDownClass(cls):
        cls.servidor.should_exit = True; cls.hilo.join(5)
        for handler in list(cls.modulo.registro.handlers):
            handler.close(); cls.modulo.registro.removeHandler(handler)
        cls.base_patch.stop(); cls.entorno.stop(); cls.tmp.cleanup()

    def setUp(self):
        self.modulo.estado.update(latido=None, alta=None, sesion=None, duelo=None)

    def pedir(self, metodo, ruta, datos=None, token=None, tablero=False):
        cabeceras = {"Content-Type": "application/json"}
        if token: cabeceras["Authorization"] = "Bearer " + token
        if tablero: cabeceras["X-Tablero"] = "secreto-de-prueba"
        req = urllib.request.Request(self.base + ruta, data=json.dumps(datos).encode() if datos is not None else None,
                                     method=metodo, headers=cabeceras)
        try: respuesta = urllib.request.urlopen(req, timeout=5)
        except urllib.error.HTTPError as error: respuesta = error
        with respuesta:
            cuerpo = respuesta.read().decode()
            return respuesta.status, json.loads(cuerpo) if respuesta.headers.get_content_type() == "application/json" else cuerpo

    def vincular(self):
        codigo = self.pedir("POST", "/tablero/alta", tablero=True)[1]
        codigo_http, datos = self.pedir("POST", "/vincular", {"codigo": codigo})
        self.assertEqual(codigo_http, 200)
        return datos["token"]

    def test_sin_sesion_y_sin_clave_del_tablero(self):
        for ruta in ("/duelos", "/logout", "/cancelar"):
            self.assertEqual(self.pedir("POST", ruta)[0], 401)
        self.assertEqual(self.pedir("GET", "/estado")[0], 401)
        self.assertEqual(self.pedir("POST", "/tablero/alta")[0], 401)
        self.assertEqual(self.pedir("GET", "/tablero/comando")[0], 401)
        self.assertEqual(self.pedir("POST", "/vincular", {"codigo": "123456"})[0], 409)

    def test_codigo_un_solo_uso(self):
        codigo = self.pedir("POST", "/tablero/alta", tablero=True)[1]
        self.assertEqual(self.pedir("POST", "/vincular", {"codigo": codigo})[0], 200)
        self.assertEqual(self.pedir("POST", "/vincular", {"codigo": codigo})[0], 401)

    def test_caducidad_y_limite_intentos(self):
        self.pedir("POST", "/tablero/alta", tablero=True)
        with patch.object(self.modulo.hmac, "compare_digest", return_value=False):
            for _ in range(5): self.assertEqual(self.pedir("POST", "/vincular", {"codigo": "000000"})[0], 401)
        self.assertEqual(self.pedir("POST", "/vincular", {"codigo": "000000"})[0], 429)
        self.modulo.estado["alta"]["vence"] = 0
        self.assertEqual(self.pedir("POST", "/vincular", {"codigo": "000000"})[0], 401)

    def test_login_descarta_alias_y_tipo_invalido(self):
        for datos in ({"codigo": 123456}, {"codigo": "123456", "alias": "Ana"}, [], {"codigo": "12\n345"}):
            self.assertEqual(self.pedir("POST", "/vincular", datos)[0], 422)

    def test_tres_rondas_duplicados_y_datos_invalidos(self):
        token = self.vincular()
        codigo, d = self.pedir("POST", "/duelos", token=token)
        self.assertEqual(codigo, 200)
        self.assertEqual(self.pedir("GET", "/tablero/comando", tablero=True)[1], d["partida"])
        sec = 0
        for ronda in range(1, 4):
            sec += 1
            e = dict(partida=d["partida"], ronda=ronda, secuencia=sec, tipo="preparada", tiempo1=None, tiempo2=None, falsa_salida=0)
            self.assertEqual(self.pedir("POST", "/tablero/evento", e, tablero=True)[1], {"aceptado": True})
            self.assertEqual(self.pedir("POST", "/tablero/evento", e, tablero=True)[1], {"aceptado": False})
            sec += 1; e.update(tipo="cierre", secuencia=sec, tiempo1=200, tiempo2=300)
            self.assertTrue(self.pedir("POST", "/tablero/evento", e, tablero=True)[1]["aceptado"])
            self.assertFalse(self.pedir("POST", "/tablero/evento", e, tablero=True)[1]["aceptado"])
        vista = self.pedir("GET", "/estado", token=token)[1]["duelo"]
        self.assertEqual(vista["puntos"], [3, 0]); self.assertEqual(vista["fase"], "resultados")

    def test_evento_estricto(self):
        token = self.vincular(); d = self.pedir("POST", "/duelos", token=token)[1]
        e = dict(partida=d["partida"], ronda=1, secuencia=1, tipo="preparada")
        for clave, valor in (("ronda", True), ("tiempo1", "200"), ("tiempo1", -1), ("ganador", 1), ("secuencia", 7)):
            dato = dict(e); dato[clave] = valor
            self.assertEqual(self.pedir("POST", "/tablero/evento", dato, tablero=True)[0], 422)

    def test_alias_no_se_transmiten_al_servidor(self):
        token = self.vincular()
        self.assertEqual(self.pedir("POST", "/duelos", {"alias1": "Ana"}, token)[0], 422)

    def test_logout_y_caducidad(self):
        token = self.vincular()
        self.assertEqual(self.pedir("POST", "/logout", token=token)[0], 200)
        self.assertEqual(self.pedir("GET", "/estado", token=token)[0], 401)

    def test_caida_tablero_invalida_duelo(self):
        token = self.vincular(); self.pedir("POST", "/duelos", token=token)
        self.modulo.estado["latido"] = time.monotonic() - 31
        self.assertEqual(self.pedir("GET", "/estado", token=token)[0], 409)
        self.assertEqual(self.modulo.estado["duelo"].fase, "invalidado")
        self.assertEqual(self.pedir("GET", "/tablero/comando", tablero=True)[1], "-")
        self.assertEqual(self.pedir("GET", "/estado", token=token)[0], 401)

    def test_reinicio_requiere_vincular_de_nuevo(self):
        token = self.vincular(); self.pedir("POST", "/duelos", token=token)
        self.pedir("POST", "/tablero/reiniciar", tablero=True)
        self.assertEqual(self.pedir("GET", "/estado", token=token)[0], 401)
        self.assertEqual(self.modulo.estado["duelo"].fase, "invalidado")

    def test_sesion_vencida(self):
        token = self.vincular(); self.modulo.estado["sesion"]["vence"] = 0
        self.assertEqual(self.pedir("GET", "/estado", token=token)[0], 401)

    def test_cancelar_no_reanuda_partida(self):
        token = self.vincular(); d = self.pedir("POST", "/duelos", token=token)[1]
        self.pedir("POST", "/cancelar", token=token)
        e = dict(partida=d["partida"], ronda=1, secuencia=1, tipo="preparada")
        self.assertFalse(self.pedir("POST", "/tablero/evento", e, tablero=True)[1]["aceptado"])
        nuevo = self.pedir("POST", "/duelos", token=token)[1]
        self.assertNotEqual(d["partida"], nuevo["partida"])

    def test_reconexion_descarta_cierres_pendientes(self):
        token = self.vincular(); d = self.pedir("POST", "/duelos", token=token)[1]
        e = dict(partida=d["partida"], ronda=1, secuencia=1, tipo="preparada")
        self.pedir("POST", "/tablero/evento", e, tablero=True)
        self.pedir("POST", "/tablero/reiniciar", tablero=True)
        e.update(secuencia=2, tipo="cierre", tiempo1=200, tiempo2=300)
        self.assertFalse(self.pedir("POST", "/tablero/evento", e, tablero=True)[1]["aceptado"])
        self.assertEqual(self.modulo.estado["duelo"].puntos, [0, 0])

    def test_https_identidad_y_confianza(self):
        import crear_certificado
        with patch.object(crear_certificado, "BASE", self.ruta), patch.object(crear_certificado, "cargar_config", return_value=SimpleNamespace(RUTA_CERT_APP="")):
            crear_certificado.crear_certificado("127.0.0.1")
        escucha = socket.socket(); escucha.bind(("127.0.0.1", 0))
        puerto = escucha.getsockname()[1]
        servidor = uvicorn.Server(uvicorn.Config(self.modulo.app, log_level="error", access_log=False,
            ssl_keyfile=str(self.ruta / "key.pem"), ssl_certfile=str(self.ruta / "cert.pem")))
        hilo = threading.Thread(target=servidor.run, kwargs={"sockets": [escucha]}, daemon=True); hilo.start()
        for _ in range(200):
            if servidor.started: break
            time.sleep(.01)
        contexto = ssl.create_default_context(cafile=str(self.ruta / "cert.pem"))
        try:
            req = urllib.request.Request(f"https://127.0.0.1:{puerto}/tablero/comando", headers={"X-Tablero": "secreto-de-prueba"})
            with urllib.request.urlopen(req, context=contexto, timeout=5) as respuesta:
                self.assertEqual(respuesta.status, 200)
            with self.assertRaises(urllib.error.URLError):
                urllib.request.urlopen(req, context=ssl.create_default_context(), timeout=5)
            equivocado = urllib.request.Request(f"https://localhost:{puerto}/tablero/comando", headers={"X-Tablero": "secreto-de-prueba"})
            with self.assertRaises(urllib.error.URLError):
                urllib.request.urlopen(equivocado, context=contexto, timeout=5)
        finally:
            servidor.should_exit=True; hilo.join(5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
