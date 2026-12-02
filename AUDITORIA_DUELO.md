# Aplicación de la auditoría: Duelo de Reflejos

Fuente: auditoría PDF de Mauricio Rubén Quiroga Molina, 24 de noviembre de 2026. Implementación revisada el 1 de diciembre de 2026.

## Alcance acordado

El usuario eligió transformar `app-segura` en el juego conservando FastAPI. Por ello, el tablero y Android son clientes HTTPS del PC. Esto sustituye la propuesta de servidor HTTPS directo en el tablero del PDF. La biblioteca WiFiS3 instalada dispone de `WiFiSSLClient.setCACert`; no se afirmó disponer de un servidor TLS en `WiFiServer`.

El certificado verificado identifica al intermediario. La credencial privada `X-Tablero` identifica al tablero ante ese intermediario. La presencia física se exige en el firmware antes de pedir una ventana de alta; el simulador reproduce esa acción con Enter y se identifica como simulación.

## Controles por hallazgo

| Hallazgo | Implementación | Evidencia disponible | Falta para cerrar en hardware |
|---|---|---|---|
| 2. Identidad y autorización | Confianza exclusiva en certificado propio en Android, cliente TLS del tablero, token privado del tablero, alta al mantener ambos botones 2 s, código aleatorio de 6 dígitos por 60 s/5 intentos/un uso, sesión de 15 min, revocación y control de latido | Tests de API, pruebas TLS de confianza/identidad, flujo real del simulador HTTPS, compilación del firmware | Certificado incorrecto, token incorrecto, código físico y reconexión en UNO R4 real |
| 4. Alias | Normalización Unicode NFC, recorte de espacios de bordes, 1–20 caracteres y conjunto permitido, validación de UI/inicio/guardado, alias solo en Android | Tests JVM con longitudes, acentos, apóstrofos, saltos, controles y símbolos | Capturas en dispositivo |
| 6. Datos locales | Sin guardado por defecto, guardado voluntario de la última con seudónimos, AES-GCM y clave nueva de Keystore, rotación/destrucción de clave, noBackupFilesDir, reglas de copia, confirmación de borrado | Compilación Android/lint y cuatro pruebas instrumentadas compiladas | Ejecutar las cuatro pruebas de Keystore en emulador/dispositivo y comprobar la UI de guardado/borrado |
| 9. Vigencia de rondas | UUID nuevo, 3 rondas, preparación/cierre por ronda, secuencia estricta, un único cierre, cálculo del ganador, rechazo de repetidos/ajenos/fuera de orden, comprobación independiente en Android, invalidación al perder sesión | Tests de máquina/API/JVM y repetición de evento en el flujo HTTPS simulado | Desconectar/reconectar placa durante una ronda y capturar el estado invalidado |

## Revisión complementaria de la pauta

| Punto | Estado del código |
|---|---|
| 1. HTTP sin cifrar | Retirado del flujo del juego: ambas conexiones usan HTTPS; no hay servidor HTTP en el sketch nuevo |
| 3. Credenciales Wi-Fi | Header local `arduino_secrets.h`, excluido de Git/ZIP; ejemplo sin credenciales reales |
| 5. Permisos | Solo permiso INTERNET; el acceso a Ajustes de Wi-Fi usa una intención del sistema |
| 7. Red compartida | Instrucciones para red dedicada protegida de 2,4 GHz; configuración física pendiente |
| 8. Actualizaciones | Versiones de dependencias fijadas y recompilación/verificación del firmware documentadas; no se implementó OTA |

Estos estados describen código y pruebas locales, no una certificación de cumplimiento MASVS, ISO o IEC. Las referencias del PDF fundamentan los controles; no sustituyen la evidencia de la implementación real.

## Verificaciones realizadas

- 18 tests Python aprobados: vinculación, un solo uso, vencimiento, límite de intentos, autorización, tipos estrictos, eventos, marcador, cancelación, logout, reconexión, identidad/confianza TLS.
- 8 tests JVM Android aprobados: alias y protección del marcador frente a duplicados, estados antiguos, partidas ajenas y datos inconsistentes.
- Flujo completo de los dos procesos reales por HTTPS: simulador, apertura local, código, vínculo, tres rondas, resultado, repetición descartada y logout.
- Preparación desde cero y renovación de IP comprobadas: exportación del certificado a Android y del token/certificado al header local del tablero.
- APK de depuración y APK de pruebas instrumentadas compilados. Lint sin errores; quedan avisos de versiones más nuevas disponibles de dependencias.
- Firmware UNO R4 WiFi compilado; no cargado en una placa.

## Limitación del entorno de pruebas Android

ADB enumera un emulador anterior offline. El AVD Pixel_8 configurado apunta a una imagen inexistente; la revisión del SDK no encontró ninguna `system.img` instalada. No se descargó una imagen grande ni se cambió un AVD del usuario. Las pruebas instrumentadas de Keystore están disponibles y compiladas, pero no se presentaron como ejecutadas.

## Evidencia pendiente

Para cerrar la auditoría, documenta en tus propios equipos: rechazo de certificado distinto, vinculación mediante ambos botones, alias inválido, interrupción de sesión y rechazo de eventos pendientes, guardado opcional y borrado. Añade foto/video de la matriz, LED y botones. Las mediciones del simulador son ficticias.
