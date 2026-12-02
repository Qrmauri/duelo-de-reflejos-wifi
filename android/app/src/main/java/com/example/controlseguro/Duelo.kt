package com.example.controlseguro

import java.text.Normalizer

fun aliasNormalizado(valor: String): String? {
    val limpio = Normalizer.normalize(valor.trim(' '), Normalizer.Form.NFC)
    val caracteres = limpio.codePoints().toArray()
    return limpio.takeIf { caracteres.size in 1..20 &&
        caracteres.all { Character.isLetterOrDigit(it) || it == 32 || it == 39 || it == 45 || it == 0x2019 } }
}

data class Ronda(val ronda: Int, val tiempo1: Int?, val tiempo2: Int?, val falsaSalida: Int, val ganador: Int) {
    fun ganadorCalculado(): Int {
        require(ronda in 1..3 && falsaSalida in 0..3)
        require(tiempo1 == null || tiempo1 in 1..10000)
        require(tiempo2 == null || tiempo2 in 1..10000)
        require(falsaSalida == 0 || (tiempo1 == null && tiempo2 == null))
        return if (falsaSalida != 0) when (falsaSalida) { 1 -> 2; 2 -> 1; else -> 0 }
        else when { tiempo1 == tiempo2 -> 0; tiempo1 == null -> 2; tiempo2 == null -> 1; tiempo1 < tiempo2 -> 1; else -> 2 }
    }
}

data class EstadoDuelo(val partida: String, val ronda: Int, val secuencia: Int, val fase: String,
    val puntos1: Int, val puntos2: Int, val resultados: List<Ronda>) {
    fun verificar(): EstadoDuelo {
        require(partida.matches(Regex("[a-f0-9]{32}")))
        require(secuencia in 0..6 && ronda in 1..3 && resultados.size in 0..3)
        require(fase in setOf("preparado", "en_ronda", "resultados", "invalidado"))
        resultados.forEachIndexed { indice, dato ->
            require(dato.ronda == indice + 1 && dato.ganador == dato.ganadorCalculado())
        }
        require(puntos1 == resultados.count { it.ganador == 1 } && puntos2 == resultados.count { it.ganador == 2 })
        if (fase != "invalidado") {
            require(resultados.size == secuencia / 2)
            require(ronda == (resultados.size + 1).coerceAtMost(3))
            require(fase == when { secuencia == 6 -> "resultados"; secuencia % 2 == 1 -> "en_ronda"; else -> "preparado" })
        }
        return this
    }
}

/** Ignora instantáneas viejas, ajenas o duplicadas sin volver a sumar puntos. */
fun aceptarEstado(actual: EstadoDuelo, recibido: EstadoDuelo): EstadoDuelo {
    recibido.verificar()
    if (recibido.partida != actual.partida || recibido.secuencia < actual.secuencia) return actual
    if (actual.fase == "invalidado" || actual.fase == "resultados") return actual
    if (recibido.fase == "invalidado") return recibido
    require(recibido.resultados.take(actual.resultados.size) == actual.resultados)
    if (recibido.secuencia == actual.secuencia) {
        require(recibido == actual)
        return actual
    }
    return recibido
}
