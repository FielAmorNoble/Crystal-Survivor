# Crystal Survivor

Recoge cristales en una caverna y sobrevive a las sombras. Cada cristal vale **10 puntos**. Empiezas con dos sombras y aparece una más cada 15 segundos, sin límite. Un solo contacto termina la partida.

![Partida de Crystal Survivor con el explorador, tres sombras y el marcador](docs/partida.png)

## Jugar en Windows

1. Descarga el ZIP para Windows x64 desde [Versiones](https://github.com/FielAmorNoble/Crystal-Survivor/releases).
2. Extrae el archivo y abre **CrystalSurvivor.exe** con doble clic.
3. Pulsa **Enter** para empezar. Guía al explorador de capucha marfil hacia los cristales turquesa y evita las criaturas de ojos coral.

La versión portátil incluye Python, Pygame, los gráficos y la música. Funciona sin conexión. Requiere Windows de 64 bits, .NET Framework 4.5 o posterior y acceso de escritura a la carpeta temporal. El ZIP de código fuente se ejecuta siguiendo la guía de desarrollo.

## Controles

| Tecla | Acción |
| --- | --- |
| Enter | Empezar desde la portada |
| WASD o flechas | Moverse en ocho direcciones |
| Esc | Pausar o reanudar durante la partida. Salir desde la portada o el resultado final |
| M | Silenciar o reactivar música y efectos |
| R | Reiniciar tras perder |
| Q | Salir desde la pausa |

La pausa detiene también el reloj, las apariciones y la música. Al reiniciar conservas tu preferencia de sonido. Puedes cerrar la ventana con la X desde cualquier pantalla.

## Ejecutar desde el código fuente

Configuración probada en Windows x64 con Python 3.14.5 y pygame-ce 2.5.8. Abre PowerShell en la raíz del proyecto. La instalación inicial necesita acceso a PyPI o una copia local del paquete.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

En las siguientes partidas basta con el último comando. Los PNG y WAV vienen incluidos.

## Pruebas y compilación

Ejecuta las pruebas desde la raíz. Usan `unittest` y controladores virtuales de SDL para validar reglas, ventanas, gráficos y audio.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Para generar el ejecutable, cierra cualquier copia abierta y ejecuta el siguiente comando.

```powershell
.\.venv\Scripts\python.exe tools\build_windows.py
```

El proceso usa la instalación completa de Python 3.14 x64 y el compilador de .NET Framework de Windows. Reemplaza `CrystalSurvivor.exe` en la raíz. Al abrirlo, el lanzador extrae los recursos en una carpeta temporal exclusiva y la elimina al cerrar el juego.

## Desarrollo

Este proyecto se creó para una presentación sobre desarrollo de videojuegos con IA. El prototipo inicial limitaba las sombras a seis. Las pruebas de juego llevaron a quitar ese límite y a convertir Esc en una pausa para poder explicar la partida durante la demostración.

| Componente | Responsabilidad |
| --- | --- |
| [main.py](main.py) | Ventana de 960 × 540, entradas y bucle con objetivo de 60 FPS |
| [game.py](game.py) | Movimiento, colisiones, puntuación y dificultad |
| [view.py](view.py) | Pantallas, pixel art, marcador y animaciones |
| [audio.py](audio.py) | Mezcla, pausa, silencio y modo sin dispositivo de audio |
| [tools](tools/) | Generación de recursos y compilación para Windows |
| [tests](tests/) | Pruebas automatizadas |

## Arte

Todo el arte es original y se genera con `tools/generar_assets.py` a partir de cuadrículas de píxeles escritas en el propio script. El resultado es determinista. Para regenerar los PNG de `assets/images/`:

```powershell
.\.venv\Scripts\python.exe tools\generar_assets.py
```

| Archivo | Tamaño nativo | Uso |
| --- | --- | --- |
| `explorador_quieto.png`, `explorador_paso_1.png`, `explorador_paso_2.png` | 16 × 16 | Explorador parado y sus dos pasos de marcha. |
| `sombra_1.png`, `sombra_2.png` | 15 × 15 | Sombra con las púas extendidas y recogidas. |
| `cristal.png` | 11 × 13 | Cristal facetado. |
| `destello.png` | 4 × (15 × 15) | Destello de recolección en cuatro fotogramas. |
| `reloj.png` | 7 × 9 | Icono del tiempo en el marcador. |
| `fuente_pixel.png` | 51 × (6 × 9) | Fuente bitmap en mayúsculas con acentos. |
| `suelo_caverna.png` | 480 × 270 | Suelo de la arena y losa del marcador. |
| `portada_fondo.png` | 240 × 135 | Fondo de la portada. |

El juego escala los sprites ×2 y la portada ×4, por vecino más cercano y sin suavizado. Las imágenes se cargan y se escalan una sola vez al abrir la ventana. El ancho visible de cada sprite coincide con el diámetro de su zona de colisión: 28 px el explorador, 22 px el cristal y 30 px la sombra.

## Música y efectos

Los WAV de `assets/audio/` ya vienen en el proyecto. Son estéreo, PCM de 16 bits a 44 100 Hz. El tema «Vetas de luz» suena en un canal reservado. Al pulsar M se pausa la música y se descartan los efectos en curso. Al reactivar el sonido, la pista continúa donde quedó.

| Archivo | Duración | Uso |
| --- | --- | --- |
| `background.wav` | 32 s | Tema en bucle de 16 compases a 120 BPM. |
| `collect.wav` | 0,34 s | Arpegio ascendente al recoger un cristal. |
| `gameover.wav` | 0,93 s | Caída de tono al perder. Se corta al reiniciar. |

Para regenerar las tres pistas originales, ejecuta `.\.venv\Scripts\python.exe tools\generar_audio.py`. Este comando sobrescribe los WAV. El generador utiliza la biblioteca estándar de Python. El control `MASTER_VOLUME` de `audio.py` está en 0,70. La música y los efectos se reproducen al 70 % de la mezcla original.

### Si no escuchas sonido

- Si el indicador dice **M: ACTIVAR**, pulsa M. Si dice **M: SILENCIAR**, comprueba la salida seleccionada y el mezclador de volumen de Windows.
- Si aparece **SIN AUDIO**, ejecuta el juego desde el código fuente para leer el aviso de la consola. Comprueba que el dispositivo esté disponible y que existan los tres WAV. Corrige la causa y vuelve a abrir el juego para reinicializar el mezclador. Puedes seguir jugando en silencio.

## Ajustar la dificultad

Los parámetros están al principio de `game.py`. Los valores actuales se eligieron para dar tiempo a explicar el objetivo durante una demo.

| Parámetro | Valor | Efecto |
| --- | --- | --- |
| `PLAYER_SPEED` | 240 px/s | Velocidad del jugador. |
| `ENEMY_BASE_SPEED` | 80 px/s | Velocidad de las sombras al empezar, un tercio de la del jugador. |
| `ENEMY_SPEED_GAIN` | 1 px/s por segundo | Aceleración progresiva de las sombras. |
| `ENEMY_MAX_SPEED` | 140 px/s | Tope alcanzado a los 60 s. Con la variación individual de ±10 % nunca superan al jugador. |
| `ENEMY_INTERVAL` | 15 s | Intervalo entre apariciones durante toda la partida. |
| `ENEMY_SAFE_DISTANCE` | 300 px | Distancia mínima al jugador cuando aparece una sombra. |
| `CRYSTAL_CLEARANCE` | 40 px | Hueco libre alrededor de un cristal nuevo. |
| `MAX_STEP` | 0,05 s | Paso máximo por fotograma. Si la ventana se bloquea, el juego no da saltos. |
