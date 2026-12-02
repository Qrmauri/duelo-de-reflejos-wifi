"""Máquina de estados: el marcador se deriva solo de cierres válidos."""
from dataclasses import dataclass, field
import uuid


@dataclass
class Duelo:
    partida: str = field(default_factory=lambda: uuid.uuid4().hex)
    ronda: int = 1
    secuencia: int = 0
    fase: str = "preparado"
    puntos: list = field(default_factory=lambda: [0, 0])
    resultados: list = field(default_factory=list)

    def aplicar(self, evento: dict) -> bool:
        if (self.fase not in ("preparado", "en_ronda") or evento["partida"] != self.partida
                or evento["ronda"] != self.ronda or evento["secuencia"] != self.secuencia + 1):
            return False
        tipo = evento["tipo"]
        if tipo == "preparada":
            if self.fase != "preparado" or evento["falsa_salida"] or evento["tiempo1"] is not None or evento["tiempo2"] is not None:
                return False
            self.fase = "en_ronda"
        elif tipo == "cierre":
            if self.fase != "en_ronda":
                return False
            t1, t2, falsa = evento["tiempo1"], evento["tiempo2"], evento["falsa_salida"]
            if falsa and (t1 is not None or t2 is not None):
                return False
            ganador = (2 if falsa == 1 else 1 if falsa == 2 else 0) if falsa else (
                0 if t1 == t2 else 2 if t1 is None else 1 if t2 is None else 1 if t1 < t2 else 2)
            if ganador:
                self.puntos[ganador - 1] += 1
            self.resultados.append({"ronda": self.ronda, "tiempo1": t1, "tiempo2": t2,
                                    "falsa_salida": falsa, "ganador": ganador})
            if self.ronda == 3:
                self.fase = "resultados"
            else:
                self.ronda += 1
                self.fase = "preparado"
        else:
            return False
        self.secuencia = evento["secuencia"]
        return True

    def invalidar(self):
        self.fase = "invalidado"

    def vista(self):
        return {"partida": self.partida, "ronda": self.ronda, "secuencia": self.secuencia,
                "fase": self.fase, "puntos": list(self.puntos), "resultados": list(self.resultados)}
