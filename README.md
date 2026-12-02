# Duelo de Reflejos por Wi-Fi

Implementación de la auditoría del PDF, adaptada por solicitud del usuario para conservar el intermediario FastAPI.

**Android → HTTPS → PC/FastAPI ← HTTPS ← Arduino UNO R4 WiFi.**

Aplicación Android y simulación comprobadas por el autor. Incluye 18 pruebas Python, 8 pruebas JVM y pruebas instrumentadas de almacenamiento; la verificación con la placa física sigue pendiente.

El tablero es un cliente TLS, no un servidor HTTP. Android verifica el certificado del PC y el tablero también lo comprueba mediante `WiFiSSLClient.setCACert`. La IP del PC debe coincidir con su certificado. La variante de HTTPS directo al tablero del PDF queda sustituida por esta arquitectura con intermediario; no se afirma haber implementado TLS servidor en UNO R4.

## Probar el juego sin placa

1. Abre `PREPARAR.cmd`. Confirma la IP del PC en tu red. Se instala/reutiliza Python, se generan los secretos si faltan y se copia el certificado público a Android y al archivo de configuración del tablero. Ya no se crean cuentas: se usa vinculación física con código de un solo uso.
2. Abre `INICIAR_SERVIDOR.cmd` y deja su terminal abierta.
3. Abre `INICIAR_SIMULADOR.cmd`. Con el servidor ya funcionando, pulsa **Enter** en la terminal del simulador: equivale a pulsar ambos botones del tablero. Copia los 6 dígitos que imprime.
4. Abre `android/` en Android Studio, espera la sincronización y ejecuta `app` después de preparar el certificado.
5. En **Vincular**, escribe la IP del PC y el código de 6 dígitos. El código dura 60 segundos, admite 5 intentos y solo se puede usar una vez.
6. En **Preparar**, escribe los dos alias y pulsa **Iniciar duelo de 3 rondas**. El modo simulado aparece expresamente en pantalla.
7. En **Resultados**, revisa los tiempos y puntos. Puedes jugar de nuevo sin guardar, guardar solo la última con seudónimos o borrar la guardada con confirmación.

El simulador genera tiempos ficticios para probar el flujo; no mide reflejos. No confundas estas pruebas con evidencia de la placa física. No se ha dejado un servidor permanente iniciado.

La app y el intermediario conservan sesiones, alias y duelos en memoria. Al cerrar el proceso o perder la sesión, no se puede reanudar el duelo activo. Una sesión dura 15 minutos. Al pulsar de nuevo ambos botones o reiniciar/reconectar el tablero se invalida la sesión anterior.

## Certificado e instalación

El certificado se genera localmente mediante `PREPARAR.cmd`. Cada instalación debe compilar su propia app después de confirmar la IP del PC. El repositorio no incluye certificados, llaves privadas ni un APK ligado a otro equipo.

Si cambias de red/IP:

1. Detén servidor y simulador.
2. Ejecuta `PREPARAR.cmd` y confirma la nueva IP. Renueva el certificado si esa IP no está incluida y exporta la configuración del tablero.
3. Recompila e instala la app desde Android Studio. Con placa real, vuelve a cargar el sketch con el certificado actualizado.
4. Inicia de nuevo el servidor y el simulador/tablero.

Si regeneras manualmente el certificado, ejecuta también `intermediario/.venv/Scripts/python.exe intermediario/exportar_tablero.py IP_DEL_PC` desde la raíz. No omitas la verificación TLS ni uses HTTP para solucionar un certificado rechazado.

## Usar tu propia Arduino UNO R4 WiFi

Necesitas **dos pulsadores**. Conecta uno entre **D2 y GND** y el otro entre **D3 y GND**; el sketch usa `INPUT_PULLUP`.

Detén el simulador antes de usar la placa física: ambos representan un único tablero y no deben ejecutarse juntos.

1. Mantén PC, teléfono y placa en la misma red dedicada de 2,4 GHz.
2. En `intermediario/config.py`, establece `MODO_SIMULADO = False` y reinicia el servidor.
3. Ejecuta `PREPARAR.cmd` con la IP correcta. Genera `arduino/DueloReflejos/tablero_config.h` con host, token del tablero y certificado público del PC. Este header es secreto por su token y no debe compartirse ni subirse a Git.
4. Copia `arduino_secrets.example.h` a `arduino_secrets.h` dentro de `arduino/DueloReflejos/`, si falta. Completa SSID y clave de tu red.
5. Abre `arduino/DueloReflejos/DueloReflejos.ino`, selecciona UNO R4 WiFi y carga el sketch en **tu propia placa**. No cargues este juego en la tarjeta del profesor que controla la luz sin autorización de su dueño.
6. Abre el Monitor Serie a 115200. Inicia el servidor y mantén ambos pulsadores presionados durante 2 segundos. La matriz muestra los 6 dígitos de uno en uno; también aparecen por Serie. Escríbelos en Android antes de 60 segundos.
7. Prepara e inicia el duelo. Mira el LED integrado; pulsa tu botón cuando se encienda.

La espera aleatoria es de 1,5 a 3,5 segundos y el registro de pulsaciones dura hasta 10 segundos. No hay llamadas de red durante la espera o la medición. Una falsa salida pierde esa ronda; si ambos se anticipan o empatan, ninguno suma. Arduino registra los tiempos y el PC calcula el marcador.

Si el tablero pierde Wi-Fi/TLS, el siguiente contacto exige reiniciar la sesión. Si deja de comunicarse, el PC invalida la sesión al detectarlo, con un límite de latido de 30 segundos que permite medir una ronda sin tráfico de red.

**Pendiente en hardware:** verificar TLS con la versión real del firmware Wi-Fi, fecha/certificados, matriz, pulsadores y tiempos. El sketch compiló, pero no fue cargado ni probado en una placa física en esta sesión. No hay un fallback HTTP.

## Alias, privacidad y borrado

- Alias de 1 a 20 caracteres, tras quitar espacios de los extremos. Se admiten letras, números, espacios, apóstrofos y guiones; se rechazan saltos, controles y otros símbolos.
- La app valida al editar, al iniciar y antes de guardar. Los alias no se envían al PC ni al tablero.
- La partida está sin guardar por defecto. Guardar pide dos seudónimos y reemplaza la última partida local.
- Se cifra el contenido con **AES-256-GCM**, con una clave nueva no exportable de **Android Keystore** por guardado. Tras reemplazar la partida se destruye la clave anterior.
- El archivo vive en `noBackupFilesDir`; también están desactivadas las copias y transferencias del manifiesto/reglas Android. Ni el token de sesión ni el código se guardan en preferencias, historial o logs.
- **Borrar partida guardada** pide confirmación y elimina las claves de cifrado y el archivo, incluso si el archivo está corrupto.
- En un teléfono compartido, quien tenga acceso a la app podrá abrir voluntariamente la última partida guardada con sus seudónimos. No se añadió bloqueo biométrico.

## Integridad del juego

Cada duelo tiene un ID aleatorio nuevo. Cada ronda admite una preparación y un único cierre, en ese orden. Se comprueban ID, ronda, secuencia, estado, tipos estrictos y rangos; el marcador se deriva de los tiempos/falsas salidas y no de un ganador arbitrario enviado por el tablero. Los eventos antiguos, duplicados, ajenos o fuera de estado no modifican puntos.

Android también verifica las instantáneas, conserva el prefijo de resultados ya aceptados y descarta estados viejos o de otra partida. Ante caída de la sesión no acepta resultados pendientes ni permite guardar el duelo incompleto.

## Pruebas y evidencia

Desde la raíz del proyecto:

```powershell
.\intermediario\.venv\Scripts\python.exe -m unittest discover -s intermediario/tests -v
cd android
.\gradlew.bat testDebugUnitTest lintDebug assembleDebug
```

Para compilar, usa JDK 17/21 y el SDK Android 35. La app requiere API 24 o superior. Para las pruebas de Keystore en dispositivo/emulador:

```powershell
cd android
.\gradlew.bat connectedDebugAndroidTest
```

Las pruebas instrumentadas usan un espacio `prueba` separado del archivo de la partida real. Cubren cifrado/lectura, destrucción de la clave anterior, rechazo de cifrado manipulado y borrado de archivo corrupto. En esta sesión se compilaron; su ejecución quedó pendiente porque los AVD locales no tienen una imagen de sistema instalada.

Guarda capturas reales de vinculación correcta, alias rechazado, eventos duplicados descartados, interrupción, guardado y borrado. La foto/video de LED, matriz y botones requiere tu placa física. No se fabricaron capturas de funcionamiento en hardware.

## Archivos y secretos

`config.py`, `key.pem`, `tablero_config.h`, `arduino_secrets.h`, registros y entorno virtual están fuera de Git y del ZIP de código. El ZIP es una instalación nueva: necesita `PREPARAR.cmd` y recompilar Android con el certificado que genere. La llave privada nunca va a Android ni al tablero.

El servidor ejecuta una sola instancia/worker y un tablero/teléfono autorizado a la vez. Reiniciarlo termina todas las sesiones. `registro.log` registra acciones, rondas y secuencias, sin alias, códigos ni tokens.

Si el firewall pregunta por Python, permite la red privada de práctica. No se cambiaron reglas automáticamente. El proyecto es una demostración local; no se ha desplegado en Internet.

## Referencias técnicas

La adaptación sigue las cuatro brechas de `Auditoria_Duelo_de_Reflejos_WiFi (1).pdf`, páginas 3 a 7. Se conserva el intermediario por elección del usuario.

- [WiFiS3 y cliente SSL/TLS de Arduino](https://github.com/arduino/ArduinoCore-renesas/blob/main/libraries/WiFiS3/docs/api.md).
- [Confianza en certificados y bloqueo de HTTP en Android](https://developer.android.com/privacy-and-security/security-config).
- [Android Keystore](https://developer.android.com/privacy-and-security/keystore).
