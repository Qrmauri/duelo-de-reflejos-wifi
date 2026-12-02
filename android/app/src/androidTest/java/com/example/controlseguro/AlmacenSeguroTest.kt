package com.example.controlseguro

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.json.JSONObject
import android.util.Base64
import java.io.File
import java.security.KeyStore
import javax.crypto.AEADBadTagException

@RunWith(AndroidJUnit4::class)
class AlmacenSeguroTest {
    private val contexto get() = InstrumentationRegistry.getInstrumentation().targetContext
    private lateinit var almacen: UltimaPartida
    private val archivo get() = File(contexto.noBackupFilesDir, "prueba.enc")
    private val resultado = EstadoDuelo("a".repeat(32), 3, 6, "resultados", 2, 1,
        listOf(Ronda(1, 200, 300, 0, 1), Ronda(2, 400, 250, 0, 2), Ronda(3, 210, 290, 0, 1)))

    @Before fun preparar() { almacen = UltimaPartida(contexto, "prueba"); almacen.borrar() }
    @After fun limpiar() { almacen.borrar() }

    @Test fun cifraYRecuperaSinGuardarAliasEnClaro() {
        almacen.guardar("Cometa", "Lince", resultado)
        val texto = archivo.readText()
        assertFalse(texto.contains("Cometa")); assertFalse(texto.contains("Lince"))
        assertEquals(PartidaGuardada("Cometa", "Lince", resultado), almacen.leer())
        assertTrue(archivo.canonicalPath.startsWith(contexto.noBackupFilesDir.canonicalPath))
    }

    @Test fun reemplazoDestruyeClaveAnterior() {
        almacen.guardar("Cometa", "Lince", resultado)
        val anterior = JSONObject(archivo.readText()).getString("clave")
        almacen.guardar("Sol", "Luna", resultado)
        val actual = JSONObject(archivo.readText()).getString("clave")
        assertNotEquals(anterior, actual)
        val llavero = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        assertFalse(llavero.containsAlias(anterior)); assertTrue(llavero.containsAlias(actual))
        assertEquals("Sol", almacen.leer().alias1)
    }

    @Test fun detectaCifradoManipulado() {
        almacen.guardar("Cometa", "Lince", resultado)
        val objeto = JSONObject(archivo.readText())
        val cifrado = Base64.decode(objeto.getString("datos"), Base64.NO_WRAP)
        cifrado[cifrado.lastIndex] = (cifrado.last().toInt() xor 1).toByte()
        objeto.put("datos", Base64.encodeToString(cifrado, Base64.NO_WRAP))
        archivo.writeText(objeto.toString())
        assertThrows(AEADBadTagException::class.java) { almacen.leer() }
    }

    @Test fun borraArchivoYClavesInclusoSiEstaCorrupto() {
        almacen.guardar("Cometa", "Lince", resultado)
        val clave = JSONObject(archivo.readText()).getString("clave")
        archivo.writeText("corrupto")
        almacen.borrar()
        assertFalse(archivo.exists()); assertFalse(almacen.existe())
        val llavero = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        assertFalse(llavero.containsAlias(clave))
    }
}
