package com.example.controlseguro

import org.junit.Assert.*
import org.junit.Test

class DueloTest {
    private val id = "a".repeat(32)
    private val inicial = EstadoDuelo(id, 1, 0, "preparado", 0, 0, emptyList())

    @Test fun aliasValidos() {
        assertEquals("José O’Neil", aliasNormalizado("  José O’Neil  "))
        assertEquals("Ana-2", aliasNormalizado("Ana-2"))
        assertNotNull(aliasNormalizado("a".repeat(20)))
        assertEquals("---", aliasNormalizado("---"))
    }
    @Test fun aliasInvalidos() {
        listOf("", "   ", "a".repeat(21), "Ana\nLeo", "\nAna", "Ana\tLeo", "Ana\u0000", "Ana😀", "<Ana>", "Ana\u202E").forEach {
            assertNull(it, aliasNormalizado(it))
        }
    }
    @Test fun duplicadoNoSuma() {
        val r = Ronda(1, 200, 300, 0, 1)
        val recibido = EstadoDuelo(id, 2, 2, "preparado", 1, 0, listOf(r))
        val aceptado = aceptarEstado(inicial, recibido)
        assertEquals(aceptado, aceptarEstado(aceptado, recibido))
        assertEquals(1, aceptado.puntos1)
    }
    @Test fun partidaAjenaYAntiguaSeIgnoran() {
        val preparado = inicial.copy(secuencia = 1, fase = "en_ronda")
        assertEquals(preparado, aceptarEstado(preparado, inicial))
        assertEquals(inicial, aceptarEstado(inicial, inicial.copy(partida = "b".repeat(32))))
    }
    @Test fun marcadorManipuladoSeRechaza() {
        assertThrows(IllegalArgumentException::class.java) { inicial.copy(puntos1 = 3).verificar() }
        assertThrows(IllegalArgumentException::class.java) {
            EstadoDuelo(id, 2, 2, "preparado", 1, 0, listOf(Ronda(1, 400, 200, 0, 1))).verificar()
        }
    }
    @Test fun cierreFueraDeEstadoSeRechaza() {
        assertThrows(IllegalArgumentException::class.java) { inicial.copy(fase = "resultados").verificar() }
        assertThrows(IllegalArgumentException::class.java) { inicial.copy(secuencia = 3).verificar() }
    }
    @Test fun invalidadoNoSeReanuda() {
        val invalidado = inicial.copy(fase = "invalidado")
        assertEquals(invalidado, aceptarEstado(invalidado, inicial.copy(secuencia = 1, fase = "en_ronda")))
    }
    @Test fun falseStartYEmpate() {
        assertEquals(2, Ronda(1, null, null, 1, 2).ganadorCalculado())
        assertEquals(0, Ronda(1, null, null, 3, 0).ganadorCalculado())
        assertEquals(0, Ronda(1, 200, 200, 0, 0).ganadorCalculado())
        assertThrows(IllegalArgumentException::class.java) { Ronda(1, 200, null, 1, 2).ganadorCalculado() }
    }
}
