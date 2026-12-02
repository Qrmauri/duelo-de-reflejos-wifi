package com.example.controlseguro

import org.json.JSONObject
import java.net.URL
import javax.net.ssl.HttpsURLConnection

class ErrorDuelo(val codigo: Int) : Exception("HTTP $codigo")
data class SesionDuelo(val token: String, val tablero: String, val simulado: Boolean)

fun estadoDesdeJson(objeto: JSONObject): EstadoDuelo {
    fun entero(obj: JSONObject, clave: String): Int {
        val valor = obj.get(clave)
        require(valor is Int) { "Tipo de número inválido" }
        return valor
    }
    fun opcional(obj: JSONObject, clave: String) = if (obj.isNull(clave)) null else entero(obj, clave)
    val lista = objeto.getJSONArray("resultados")
    val puntos = objeto.getJSONArray("puntos")
    require(puntos.length() == 2 && lista.length() <= 3)
    val rondas = (0 until lista.length()).map { i -> lista.getJSONObject(i).let {
        Ronda(entero(it, "ronda"), opcional(it, "tiempo1"), opcional(it, "tiempo2"), entero(it, "falsa_salida"), entero(it, "ganador"))
    } }
    require(puntos.get(0) is Int && puntos.get(1) is Int)
    return EstadoDuelo(objeto.getString("partida"), entero(objeto, "ronda"), entero(objeto, "secuencia"),
        objeto.getString("fase"), puntos.getInt(0), puntos.getInt(1), rondas).verificar()
}

fun estadoAJson(estado: EstadoDuelo): JSONObject {
    val lista = org.json.JSONArray()
    estado.resultados.forEach { r -> lista.put(JSONObject().put("ronda", r.ronda)
        .put("tiempo1", r.tiempo1 ?: JSONObject.NULL).put("tiempo2", r.tiempo2 ?: JSONObject.NULL)
        .put("falsa_salida", r.falsaSalida).put("ganador", r.ganador)) }
    return JSONObject().put("partida", estado.partida).put("ronda", estado.ronda).put("secuencia", estado.secuencia)
        .put("fase", estado.fase).put("puntos", org.json.JSONArray(listOf(estado.puntos1, estado.puntos2))).put("resultados", lista)
}

class ApiDuelo(ip: String) {
    private val base = "https://$ip:8443"
    fun vincular(codigo: String): SesionDuelo = pedir("POST", "/vincular", cuerpo = JSONObject().put("codigo", codigo)).let {
        SesionDuelo(it.getString("token"), it.getString("tablero"), it.getBoolean("simulado"))
    }
    fun iniciar(token: String): EstadoDuelo = estadoDesdeJson(pedir("POST", "/duelos", token))
    fun estado(token: String): EstadoDuelo? = pedir("GET", "/estado", token).let {
        if (it.isNull("duelo")) null else estadoDesdeJson(it.getJSONObject("duelo"))
    }
    fun cancelar(token: String) { pedir("POST", "/cancelar", token) }
    fun cerrar(token: String) { pedir("POST", "/logout", token) }

    private fun pedir(metodo: String, ruta: String, token: String? = null, cuerpo: JSONObject? = null): JSONObject {
        val conexion = URL(base + ruta).openConnection() as HttpsURLConnection
        try {
            conexion.requestMethod = metodo
            conexion.instanceFollowRedirects = false
            conexion.connectTimeout = 4000
            conexion.readTimeout = 5000
            conexion.setRequestProperty("Accept", "application/json")
            if (token != null) conexion.setRequestProperty("Authorization", "Bearer $token")
            if (cuerpo != null) {
                conexion.doOutput = true
                conexion.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                conexion.outputStream.use { it.write(cuerpo.toString().toByteArray(Charsets.UTF_8)) }
            }
            if (conexion.responseCode !in 200..299) throw ErrorDuelo(conexion.responseCode)
            val texto = conexion.inputStream.bufferedReader().use { it.readText() }
            require(texto.length <= 16384)
            return JSONObject(texto)
        } finally { conexion.disconnect() }
    }
}
