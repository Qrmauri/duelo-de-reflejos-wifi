package com.example.controlseguro

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import android.util.Base64
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

data class PartidaGuardada(val alias1: String, val alias2: String, val estado: EstadoDuelo)

/** Una sola partida, cifrada con AES-GCM. Clave no exportable en Android Keystore. */
class UltimaPartida(contexto: Context, espacio: String = "ultima_partida") {
    init { require(espacio.matches(Regex("[a-z_]+"))) }
    private val prefijoClave = "duelo-$espacio-"
    private val archivo = AtomicFile(File(contexto.noBackupFilesDir, "$espacio.enc"))
    private val llavero get() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    fun existe(): Boolean = archivo.baseFile.exists()
    private fun b64(datos: ByteArray) = Base64.encodeToString(datos, Base64.NO_WRAP)
    private fun decodificar(texto: String) = Base64.decode(texto, Base64.NO_WRAP)
    private fun sobre() = archivo.openRead().bufferedReader().use { JSONObject(it.readText()) }

    fun guardar(alias1: String, alias2: String, estado: EstadoDuelo) {
        val a = requireNotNull(aliasNormalizado(alias1))
        val b = requireNotNull(aliasNormalizado(alias2))
        require(estado.verificar().fase == "resultados")
        val anterior = if (existe()) sobre().getString("clave") else null
        val aliasClave = prefijoClave + UUID.randomUUID()
        val generador = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generador.init(KeyGenParameterSpec.Builder(aliasClave, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build())
        val clave = generador.generateKey()
        try {
            val cifrador = Cipher.getInstance("AES/GCM/NoPadding")
            cifrador.init(Cipher.ENCRYPT_MODE, clave)
            cifrador.updateAAD("duelo-ultima-v1".toByteArray())
            val contenido = JSONObject().put("alias1", a).put("alias2", b).put("estado", estadoAJson(estado))
            val cifrado = cifrador.doFinal(contenido.toString().toByteArray(Charsets.UTF_8))
            val envoltorio = JSONObject().put("clave", aliasClave).put("iv", b64(cifrador.iv)).put("datos", b64(cifrado))
            val flujo = archivo.startWrite()
            try {
                flujo.write(envoltorio.toString().toByteArray(Charsets.UTF_8))
                archivo.finishWrite(flujo)
            } catch (e: Exception) { archivo.failWrite(flujo); throw e }
        } catch (e: Exception) { llavero.deleteEntry(aliasClave); throw e }
        if (anterior != null) llavero.deleteEntry(anterior)
    }

    fun leer(): PartidaGuardada {
        val datos = sobre()
        val clave = llavero.getKey(datos.getString("clave"), null) as SecretKey
        val cifrador = Cipher.getInstance("AES/GCM/NoPadding")
        cifrador.init(Cipher.DECRYPT_MODE, clave, GCMParameterSpec(128, decodificar(datos.getString("iv"))))
        cifrador.updateAAD("duelo-ultima-v1".toByteArray())
        val claro = JSONObject(String(cifrador.doFinal(decodificar(datos.getString("datos"))), Charsets.UTF_8))
        val estado = estadoDesdeJson(claro.getJSONObject("estado"))
        require(estado.fase == "resultados")
        return PartidaGuardada(requireNotNull(aliasNormalizado(claro.getString("alias1"))),
            requireNotNull(aliasNormalizado(claro.getString("alias2"))), estado)
    }

    fun borrar() {
        // Destruir todas las claves propias permite borrar también si el archivo está corrupto.
        val almacen = llavero
        almacen.aliases().toList().filter { it.startsWith(prefijoClave) }.forEach { almacen.deleteEntry(it) }
        archivo.delete()
        check(!existe()) { "No se pudo eliminar el archivo" }
    }
}
