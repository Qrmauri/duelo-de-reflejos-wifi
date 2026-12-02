"""Intermediario HTTPS. Android y tablero son clientes TLS separados.

No hay ruta de simulación física expuesta por HTTP; el alta la abre solo el tablero.
"""
import hashlib
import hmac
import logging
import secrets
import threading
import time
from typing import Annotated, Literal

from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

from configuracion import BASE, cargar_config
from duelo import Duelo

config = cargar_config()
if not config.TOKEN_TARJETA:
    raise RuntimeError("Ejecuta preparar.py primero")
app = FastAPI(title="Duelo de Reflejos", version="2.0.0")
cerrojo = threading.RLock()
bearer = HTTPBearer(auto_error=False)
clave_tablero = APIKeyHeader(name="X-Tablero", auto_error=False)
registro = logging.getLogger("duelo_seguro")
registro.setLevel(logging.INFO)
if not registro.handlers:
    handler = logging.FileHandler(BASE / "registro.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    registro.addHandler(handler)

# Un tablero / un teléfono autorizado; estado efímero, un solo worker.
estado = {"latido": None, "alta": None, "sesion": None, "duelo": None}
LATIDO_MAX = 30


def iguales(a: str, b: str):
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


class Datos(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Vinculacion(Datos):
    codigo: str = Field(pattern=r"^[0-9]{6}$")


class Evento(Datos):
    partida: str = Field(pattern=r"^[a-f0-9]{32}$")
    ronda: int = Field(ge=1, le=3)
    secuencia: int = Field(ge=1, le=6)
    tipo: Literal["preparada", "cierre"]
    tiempo1: int | None = Field(default=None, ge=1, le=10000)
    tiempo2: int | None = Field(default=None, ge=1, le=10000)
    falsa_salida: int = Field(default=0, ge=0, le=3)


def invalidar():
    if estado["duelo"]:
        estado["duelo"].invalidar()
    estado["sesion"] = None


def tablero(token: Annotated[str | None, Depends(clave_tablero)]):
    if not token or not iguales(token, config.TOKEN_TARJETA):
        raise HTTPException(401, "Tablero no autorizado")


def actual(credencial: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    with cerrojo:
        sesion = estado["sesion"]
        ahora = time.monotonic()
        if not credencial or not sesion or not iguales(credencial.credentials, sesion["token"]):
            raise HTTPException(401, "Sesión ausente o inválida")
        if estado["latido"] is None or ahora - estado["latido"] > LATIDO_MAX:
            invalidar()
            raise HTTPException(409, "Tablero desconectado; vuelve a vincular")
        if sesion and sesion["vence"] <= ahora:
            invalidar()
            raise HTTPException(401, "La sesión terminó")
        return sesion["token"]


def confirmar(token):
    sesion = estado["sesion"]
    ahora = time.monotonic()
    if (not sesion or not iguales(token, sesion["token"]) or sesion["vence"] <= ahora
            or estado["latido"] is None or ahora - estado["latido"] > LATIDO_MAX):
        raise HTTPException(401, "La sesión cambió o terminó")


@app.middleware("http")
async def sin_cache(request: Request, siguiente):
    respuesta = await siguiente(request)
    respuesta.headers["Cache-Control"] = "no-store"
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    return respuesta


@app.post("/tablero/alta", response_class=PlainTextResponse, dependencies=[Depends(tablero)])
def abrir_alta():
    with cerrojo:
        ahora = time.monotonic()
        anterior = estado["alta"]
        if anterior and ahora - anterior["creada"] < 5:
            raise HTTPException(429, "Espera antes de abrir otra alta")
        invalidar()
        codigo = f"{secrets.randbelow(1_000_000):06d}"
        estado["latido"] = ahora
        estado["alta"] = {"hash": hashlib.sha256(codigo.encode()).digest(), "vence": ahora + 60,
                          "creada": ahora, "intentos": 0, "usada": False}
        registro.info("ALTA ABIERTA presencia_fisica=tablero")
        return codigo


@app.post("/tablero/reiniciar", dependencies=[Depends(tablero)])
def reinicio_tablero():
    with cerrojo:
        invalidar()
        estado["alta"] = None
        estado["latido"] = time.monotonic()
        registro.info("TABLERO REINICIADO sesion_invalidada=true")
        return {"ok": True}


@app.post("/vincular")
def vincular(datos: Vinculacion, request: Request):
    with cerrojo:
        alta = estado["alta"]
        ahora = time.monotonic()
        if estado["latido"] is None or ahora - estado["latido"] > LATIDO_MAX:
            raise HTTPException(409, "El tablero no está conectado")
        if not alta or alta["usada"] or ahora >= alta["vence"]:
            raise HTTPException(401, "Abre el alta con ambos botones y usa un código vigente")
        if alta["intentos"] >= 5:
            raise HTTPException(429, "Alta bloqueada; vuelve a pulsar ambos botones")
        alta["intentos"] += 1
        if not hmac.compare_digest(hashlib.sha256(datos.codigo.encode()).digest(), alta["hash"]):
            registro.info("VINCULACION FALLIDA ip=%s", request.client.host)
            raise HTTPException(401, "Código incorrecto o vencido")
        alta["usada"] = True
        invalidar()
        token = secrets.token_urlsafe(32)
        estado["sesion"] = {"token": token, "vence": ahora + 900}
        registro.info("VINCULACION OK ip=%s", request.client.host)
        return {"token": token, "tablero": "Duelo-01", "vence_en_segundos": 900,
                "simulado": getattr(config, "MODO_SIMULADO", True)}


@app.get("/tablero/comando", response_class=PlainTextResponse, dependencies=[Depends(tablero)])
def comando():
    with cerrojo:
        ahora = time.monotonic()
        if estado["latido"] is not None and ahora - estado["latido"] > LATIDO_MAX:
            invalidar()
        estado["latido"] = ahora
        if estado["sesion"] and estado["sesion"]["vence"] <= ahora:
            invalidar()
        duelo = estado["duelo"]
        return duelo.partida if estado["sesion"] and duelo and duelo.fase in ("preparado", "en_ronda") else "-"


@app.post("/duelos")
def iniciar_duelo(datos: Datos = Body(default_factory=Datos), token=Depends(actual)):
    with cerrojo:
        confirmar(token)
        # Comprobar de nuevo bajo el mismo cerrojo que protege la creación.
        sesion = estado["sesion"]
        if not sesion:
            raise HTTPException(401, "Sesión terminada")
        if estado["duelo"] and estado["duelo"].fase in ("preparado", "en_ronda"):
            raise HTTPException(409, "Ya hay un duelo activo")
        estado["duelo"] = Duelo()
        registro.info("DUELO INICIADO")
        return estado["duelo"].vista()


@app.get("/estado")
def consultar(token=Depends(actual)):
    with cerrojo:
        confirmar(token)
        return {"tablero": "Duelo-01", "duelo": estado["duelo"].vista() if estado["duelo"] else None}


@app.post("/tablero/evento", dependencies=[Depends(tablero)])
def recibir_evento(evento: Evento):
    with cerrojo:
        ahora = time.monotonic()
        if estado["latido"] is not None and ahora - estado["latido"] > LATIDO_MAX:
            invalidar()
        estado["latido"] = ahora
        if estado["sesion"] and estado["sesion"]["vence"] <= ahora:
            invalidar()
        duelo = estado["duelo"]
        aceptado = bool(estado["sesion"] and duelo and duelo.aplicar(evento.model_dump()))
        registro.info("EVENTO %s tipo=%s ronda=%s secuencia=%s", "ACEPTADO" if aceptado else "DESCARTADO", evento.tipo, evento.ronda, evento.secuencia)
        return {"aceptado": aceptado}


@app.post("/cancelar")
def cancelar(token=Depends(actual)):
    with cerrojo:
        confirmar(token)
        if estado["duelo"]:
            estado["duelo"].invalidar()
        return {"ok": True}


@app.post("/logout")
def logout(token=Depends(actual)):
    with cerrojo:
        confirmar(token)
        invalidar()
        return {"ok": True}
