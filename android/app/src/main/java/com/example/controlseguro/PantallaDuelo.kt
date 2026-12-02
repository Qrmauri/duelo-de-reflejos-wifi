package com.example.controlseguro

import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.IOException
import javax.net.ssl.SSLException

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            MaterialTheme(colorScheme = lightColorScheme(primary = Color(0xFF3F44B5), background = Color(0xFFF8F8FF))) {
                Scaffold { padding -> PantallaDuelo(Modifier.padding(padding)) }
            }
        }
    }
}

private fun ipv4(valor: String): Boolean = valor.split('.').let { partes -> partes.size == 4 && partes.all {
    it.isNotEmpty() && it.length <= 3 && it.all { letra -> letra in '0'..'9' } &&
        (it.length == 1 || !it.startsWith('0')) && (it.toIntOrNull() ?: -1) in 0..255
} }

@Composable
fun PantallaDuelo(modifier: Modifier = Modifier) {
    val contexto = LocalContext.current
    val almacen = remember { UltimaPartida(contexto.applicationContext) }
    val alcance = rememberCoroutineScope()
    var ip by rememberSaveable { mutableStateOf("") }
    var codigo by remember { mutableStateOf("") }
    var sesion by remember { mutableStateOf<SesionDuelo?>(null) }
    var alias1 by remember { mutableStateOf("") }
    var alias2 by remember { mutableStateOf("") }
    var duelo by remember { mutableStateOf<EstadoDuelo?>(null) }
    var paso by remember { mutableStateOf("vincular") }
    var ocupado by remember { mutableStateOf(false) }
    var mensaje by remember { mutableStateOf("") }
    var dialogoGuardar by remember { mutableStateOf(false) }
    var dialogoBorrar by remember { mutableStateOf(false) }
    var pseudo1 by remember { mutableStateOf("") }
    var pseudo2 by remember { mutableStateOf("") }
    var hayGuardada by remember { mutableStateOf(almacen.existe()) }
    var guardadaActual by remember { mutableStateOf(false) }
    var vistaLocal by remember { mutableStateOf<PartidaGuardada?>(null) }

    fun fallo(error: Exception) {
        mensaje = when (error) {
            is SSLException -> "Certificado rechazado. Revisa la IP y el certificado incluido en la app."
            is ErrorDuelo -> when (error.codigo) {
                401 -> if (sesion == null) "Código incorrecto, usado o vencido. Pulsa ambos botones y vuelve a vincular." else "La sesión terminó. Vuelve a vincular."
                409 -> "El tablero perdió la conexión o ya hay un duelo activo. Vuelve a vincular."
                422 -> "Dato inválido. Revisa el código enviado."
                429 -> "Demasiados intentos. Abre una nueva alta con los dos botones."
                else -> "Error del intermediario (${error.codigo})."
            }
            is IOException -> "Conexión interrumpida. Revisa red, IP y servidor."
            else -> "Respuesta inválida. Se descartaron los datos recibidos."
        }
        if (sesion != null) {
            sesion = null
            duelo = duelo?.copy(fase = "invalidado")
            paso = if (duelo != null) "interrumpido" else "vincular"
        }
    }

    fun ejecutar(accion: suspend (ApiDuelo) -> Unit) {
        if (ocupado) return
        if (!ipv4(ip.trim())) { mensaje = "Escribe la IPv4 del PC intermediario, por ejemplo 192.168.43.20."; return }
        ocupado = true
        mensaje = ""
        alcance.launch {
            try { accion(ApiDuelo(ip.trim())) }
            catch (e: CancellationException) { throw e }
            catch (e: Exception) { fallo(e) }
            finally { ocupado = false }
        }
    }

    fun tareaLocal(accion: () -> Unit) {
        if (ocupado) return
        ocupado = true
        alcance.launch {
            try { withContext(Dispatchers.IO) { accion() }; mensaje = "Operación local completada" }
            catch (e: CancellationException) { throw e }
            catch (e: Exception) { mensaje = "No se pudo leer, guardar o borrar la partida. Puedes intentar borrarla de nuevo." }
            finally { hayGuardada = almacen.existe(); ocupado = false }
        }
    }

    val tokenObservado = sesion?.token
    LaunchedEffect(tokenObservado) {
        if (tokenObservado != null) {
            val api = ApiDuelo(ip.trim())
            while (sesion?.token == tokenObservado) {
                delay(800)
                try {
                    val recibido = withContext(Dispatchers.IO) { api.estado(tokenObservado) }
                    if (sesion?.token != tokenObservado) break
                    val actual = duelo
                    if (actual != null && recibido != null) {
                        val nuevo = aceptarEstado(actual, recibido)
                        duelo = nuevo
                        if (nuevo.fase == "resultados") paso = "resultados"
                        if (nuevo.fase == "invalidado") {
                            sesion = null
                            paso = "interrumpido"
                            mensaje = "El duelo se invalidó. Los eventos pendientes fueron descartados."
                        }
                    }
                } catch (e: CancellationException) { throw e }
                catch (e: Exception) { fallo(e); break }
            }
        }
    }

    Column(modifier.fillMaxSize().imePadding().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Text("Duelo de Reflejos", style = MaterialTheme.typography.headlineMedium)
        Text("Vincular → Preparar → Duelo → Resultados", style = MaterialTheme.typography.bodySmall)
        val vinculada = sesion
        val partida = duelo
        when (paso) {
            "vincular" -> {
                Text("Vincular", style = MaterialTheme.typography.titleLarge)
                Card { Column(Modifier.padding(16.dp)) {
                    Text("Red Wi-Fi de práctica")
                    Text("Conecta teléfono, PC y tablero a la misma red dedicada de 2,4 GHz.")
                    TextButton(onClick = { contexto.startActivity(Intent(Settings.ACTION_WIFI_SETTINGS)) }) { Text("Abrir Ajustes de Wi-Fi") }
                } }
                OutlinedTextField(ip, { ip = it.take(15) }, label = { Text("IP del PC intermediario") },
                    singleLine = true, enabled = !ocupado, modifier = Modifier.fillMaxWidth())
                Text("Pulsa ambos botones del tablero durante 2 segundos. Lee los 6 dígitos en su matriz. En el simulador, pulsa Enter en su terminal.")
                OutlinedTextField(codigo, { codigo = it.filter { c -> c in '0'..'9' }.take(6) },
                    label = { Text("Código de vinculación") }, singleLine = true, enabled = !ocupado,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword), modifier = Modifier.fillMaxWidth())
                Button(onClick = { ejecutar { api ->
                    val nueva = withContext(Dispatchers.IO) { api.vincular(codigo) }
                    codigo = ""; duelo = null; sesion = nueva; paso = "preparar"
                } }, enabled = !ocupado && codigo.length == 6, modifier = Modifier.fillMaxWidth()) { Text("Verificar y vincular") }
                Text("El alta dura 60 segundos, admite 5 intentos y su código sirve una sola vez.")
            }
            "preparar" -> {
                Text("Preparar", style = MaterialTheme.typography.titleLarge)
                Card { Column(Modifier.padding(16.dp)) {
                    Text("${vinculada?.tablero ?: "Tablero"} · Intermediario HTTPS verificado")
                    Text(if (vinculada?.simulado == true) "SIMULACIÓN: tiempos generados en el PC" else "Tablero físico · TLS hacia el PC")
                } }
                CampoAlias("Botón 1", alias1, { alias1 = it }, !ocupado)
                CampoAlias("Botón 2", alias2, { alias2 = it }, !ocupado)
                Button(onClick = { ejecutar { api ->
                    alias1 = requireNotNull(aliasNormalizado(alias1)); alias2 = requireNotNull(aliasNormalizado(alias2))
                    val nueva = withContext(Dispatchers.IO) { api.iniciar(requireNotNull(sesion).token) }
                    duelo = nueva; guardadaActual = false; paso = "duelo"
                } }, enabled = !ocupado && vinculada != null && aliasNormalizado(alias1) != null && aliasNormalizado(alias2) != null,
                    modifier = Modifier.fillMaxWidth()) { Text("Iniciar duelo de 3 rondas") }
                Text("Los alias solo se usan en este teléfono y no se envían al tablero ni al PC.")
            }
            "duelo" -> {
                Text("Ronda ${partida?.ronda ?: 1} de 3", style = MaterialTheme.typography.titleLarge)
                Text("$alias1 ${partida?.puntos1 ?: 0} · $alias2 ${partida?.puntos2 ?: 0}")
                Card { Text("Mira el LED del tablero y espera la señal. Pulsa tu botón físico al encenderse. Una pulsación anticipada pierde la ronda.", Modifier.padding(20.dp)) }
                Text("Los tiempos se miden en Arduino, sin llamadas de red durante la reacción.")
                OutlinedButton(onClick = { ejecutar { api ->
                    withContext(Dispatchers.IO) { api.cancelar(requireNotNull(sesion).token) }
                    duelo = null; paso = "preparar"
                } }, enabled = !ocupado) { Text("Cancelar duelo") }
            }
            "interrumpido" -> {
                Text("Conexión interrumpida", style = MaterialTheme.typography.titleLarge)
                Text("El duelo quedó invalidado. Se descartaron los eventos pendientes; no puede reanudarse ni guardarse.")
                Text("Marcador al interrumpir: $alias1 ${partida?.puntos1 ?: 0} · $alias2 ${partida?.puntos2 ?: 0}")
                Button(onClick = { duelo = null; paso = "vincular" }) { Text("Volver a vincular para preparar otro duelo") }
            }
            "resultados" -> if (partida != null) {
                MostrarResultados(alias1, alias2, partida)
                Text(if (guardadaActual) "Última partida guardada" else "Esta partida está sin guardar")
                Button(onClick = { pseudo1 = ""; pseudo2 = ""; dialogoGuardar = true }, enabled = !ocupado) { Text("Guardar con seudónimos") }
                Button(onClick = { duelo = null; guardadaActual = false; paso = if (sesion != null) "preparar" else "vincular" }, enabled = !ocupado) { Text("Jugar otra vez") }
            }
        }
        if (vinculada != null && paso != "duelo") TextButton(onClick = { ejecutar { api ->
            withContext(Dispatchers.IO) { api.cerrar(vinculada.token) }
            sesion = null; duelo = null; alias1 = ""; alias2 = ""; paso = "vincular"
        } }, enabled = !ocupado) { Text("Desvincular teléfono") }
        if (hayGuardada) {
            TextButton(onClick = { tareaLocal { val guardada = almacen.leer(); alcance.launch { vistaLocal = guardada } } }, enabled = !ocupado) { Text("Ver última partida guardada") }
            TextButton(onClick = { dialogoBorrar = true }, enabled = !ocupado) { Text("Borrar partida guardada") }
        }
        if (ocupado) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (mensaje.isNotEmpty()) Text(mensaje)
    }

    if (dialogoGuardar) AlertDialog(onDismissRequest = { dialogoGuardar = false }, title = { Text("Guardar solo esta partida") }, text = {
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Usa seudónimos. Reemplaza la partida anterior y se cifra en este teléfono.")
            CampoAlias("Seudónimo 1", pseudo1, { pseudo1 = it }, !ocupado)
            CampoAlias("Seudónimo 2", pseudo2, { pseudo2 = it }, !ocupado)
        }
    }, confirmButton = { TextButton(enabled = !ocupado && aliasNormalizado(pseudo1) != null && aliasNormalizado(pseudo2) != null, onClick = {
        val actual = duelo
        if (actual != null) {
            val a = requireNotNull(aliasNormalizado(pseudo1)); val b = requireNotNull(aliasNormalizado(pseudo2))
            dialogoGuardar = false
            tareaLocal { almacen.guardar(a, b, actual); alcance.launch { guardadaActual = true } }
        }
    }) { Text("Guardar cifrada") } }, dismissButton = { TextButton(onClick = { dialogoGuardar = false }) { Text("Cancelar") } })

    if (dialogoBorrar) AlertDialog(onDismissRequest = { dialogoBorrar = false }, title = { Text("¿Borrar la última partida?") },
        text = { Text("Se eliminarán el archivo local y sus claves de cifrado.") },
        confirmButton = { TextButton(onClick = { dialogoBorrar = false; tareaLocal { almacen.borrar(); alcance.launch { guardadaActual = false; vistaLocal = null } } }) { Text("Borrar") } },
        dismissButton = { TextButton(onClick = { dialogoBorrar = false }) { Text("Cancelar") } })

    vistaLocal?.let { guardada -> AlertDialog(onDismissRequest = { vistaLocal = null }, title = { Text("Última partida local") },
        text = { Column { MostrarResultados(guardada.alias1, guardada.alias2, guardada.estado) } },
        confirmButton = { TextButton(onClick = { vistaLocal = null }) { Text("Cerrar") } }) }
}

@Composable
private fun CampoAlias(etiqueta: String, valor: String, cambiar: (String) -> Unit, habilitado: Boolean) {
    val invalido = valor.isNotEmpty() && aliasNormalizado(valor) == null
    OutlinedTextField(valor, { cambiar(it.take(80)) }, label = { Text(etiqueta) }, enabled = habilitado,
        singleLine = true, isError = invalido, modifier = Modifier.fillMaxWidth(),
        supportingText = { Text("1 a 20 caracteres: letras, números, espacios, apóstrofos y guiones. Sin saltos ni controles.") })
}

@Composable
private fun MostrarResultados(a: String, b: String, estado: EstadoDuelo) {
    Text(if (estado.puntos1 == estado.puntos2) "Empate" else "Ganador: ${if (estado.puntos1 > estado.puntos2) a else b}", style = MaterialTheme.typography.titleLarge)
    Text("$a ${estado.puntos1} · $b ${estado.puntos2}")
    estado.resultados.forEach { r ->
        val t1 = if (r.falsaSalida == 1 || r.falsaSalida == 3) "Falsa salida" else r.tiempo1?.let { "$it ms" } ?: "Sin registro"
        val t2 = if (r.falsaSalida == 2 || r.falsaSalida == 3) "Falsa salida" else r.tiempo2?.let { "$it ms" } ?: "Sin registro"
        Text("${r.ronda} · $t1 / $t2")
    }
}
