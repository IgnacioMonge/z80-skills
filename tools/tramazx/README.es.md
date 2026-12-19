# TramaZX para PC y ZX Spectrum

[English](README.md) · **Español**

TramaZX comprime en el PC. En el ZX solo necesitas un descompresor en
ensamblador Z80 de **68 a 73 bytes**. El modo predeterminado produce ZX0
Classic v1 hacia delante. **Compact usa otro final de bloque** y requiere su
propio lector. Ningún modo añade cabecera.

[Descargar TramaZX para Windows con fuentes Z80 y pruebas](https://github.com/IgnacioMonge/z80-skills/releases/download/v0.11.0/TramaZX-PC-Z80.zip)

## Cuándo utilizarlo frente a ZX0

| Situación | Primera prueba | Qué decide |
|---|---|---|
| El programa ya usa ZX0, funciona y cabe | Conserva el ZX0 original como referencia | Con igual resultado práctico, evita cambiar la cadena de compilación. |
| Quieres ahorrar sin modificar el ASM | Prueba TramaZX Classic o `--v2` sin diccionario | Identifica la versión del lector y la dirección. Compara los mismos originales, el margen de solapamiento y los ciclos. |
| El cargador lee hacia atrás, acepta archivos externos ZX0 o exige una salida idéntica | Mantén el compresor y el contrato actuales | TramaZX solo emite hacia delante. Dos flujos compatibles pueden diferir en sus bytes. |
| Tienes muchos bloques pequeños y controlas el lector | Prueba `--compact 2` | El ahorro del marcador se repite por bloque. Cuenta una vez cada lector adicional. |
| Hay copias lejanas o páginas grandes | Compara también `--compact 16` y el ZX0 original | Elige un valor por lector según el total. Un marcador más corto puede encarecer las copias lejanas. |
| Muchos sprites, fuentes o fotogramas comparten patrones y búfer | Prueba `--train` y `--dict`, con y sin Compact | Los bloques siguen siendo independientes. Hace falta mantener el diccionario justo antes de la salida. |
| El recurso cambia durante cada fotograma | Mide el peor tiempo de lectura, paginación y descompresión | Conserva el lector anterior si el candidato rebasa el tiempo disponible. |

Para comparar, mide el tamaño de los datos **más** diccionario, tablas,
lectores, llamadas y relleno. Cuenta cada copia una vez. Anota por separado
el pico de RAM, la pila y los T-estados. Reconstruye el TAP, NEX o conjunto de
bancos antes de anunciar el ahorro final. Un bloque puede crecer y un NEX
puede conservar el mismo número de bancos aunque sus bloques ocupen menos.

En Z80 Skills, pide «Usa `shrink-z80` en modo `compress` para comparar ZX0
y TramaZX en estos recursos». Usa `optimize-z80` si además hay un límite
de tiempo por fotograma o si la paginación afecta al rendimiento.

## Comprimir en el PC

Con el paquete de Windows, abre PowerShell junto a `tramazx.exe`. No requiere
Python, z88dk ni DLL de MinGW. Si partes de los fuentes, sigue la sección de
compilación y usa `.\build\tramazx.exe` en los ejemplos.

```powershell
.\tramazx.exe pantalla.scr
.\tramazx.exe -f banco.bin banco.zx0
.\tramazx.exe --v2 musica.bin musica.zx0
.\tramazx.exe --compact 2 pieza.bin pieza.tzc
.\tramazx.exe --compact 16 pagina.bin pagina.tzc
```

La entrada debe medir de 1 a 65.535 bytes. Sin salida explícita se añade
`.zx0` o `.tzc`. `-f` permite reemplazar una salida existente. Una llamada
`z88dk-zx0 -f entrada salida` que use Classic hacia delante admite la misma
sintaxis. Comprueba el modo real del proyecto. La extensión no identifica
la versión, el marcador ni el diccionario. El programa informa del tamaño
y del margen de solapamiento `(delta N)`.

Si migras desde el prototipo Compact, los flujos existentes siguen sirviendo
con el mismo marcador y diccionario. Puedes indicar la extensión anterior
`.fz` de forma explícita. Al actualizar el ASM cambia `FZ_END`, `FZ_SHORT`
y `dzx0_compact` por `TRAMAZX_END`, `TRAMAZX_SHORT` y `tramazx_compact`.

## Lectores ASM

| Opción en el PC | Fuente para SjASMPlus | Entrada | Bytes |
|---|---|---|---:|
| Predeterminada | `z80/dzx0_classic.asm` | `dzx0_classic` | 69 |
| `--v2` | `z80/dzx0_v2.asm` | `dzx0_v2` | 68 |
| `--compact N` | `z80/dzx0_classic.asm` con `DEFINE TRAMAZX_END N` | `tramazx_compact` | 73 |
| `--compact N --short` | Igual, añadiendo `DEFINE TRAMAZX_SHORT` | `tramazx_compact` | 69 |

Ejemplo para una pantalla de 6.912 bytes comprimida con la primera orden.

```asm
    org $8000
    ld hl,datos
    ld de,$4000
    call dzx0_classic
    ret
    include "z80/dzx0_classic.asm"
datos:
    incbin "pantalla.scr.zx0"
```

Para Compact cambia la llamada a `call tramazx_compact` y define
`TRAMAZX_END` **antes** del mismo `include`. Mantén `compact.inc` junto al ASM.
Usa el mismo N de 2 a 255 en el PC y en el ZX. Para v2 cambia tanto la llamada
como el fichero incluido. Ensambla solo el lector elegido para cada grupo.

- **Entrada**. HL apunta al flujo y DE al destino. Al volver, ambos apuntan
  al primer byte después de su zona. Cambian AF y BC, además de AF' en
  Classic y Compact. Se conservan IX e IY. Reserva cuatro bytes de pila
  adicionales a la dirección de retorno.
- **Memoria**. Empieza con zonas separadas. Para solapar hacia delante,
  sitúa el flujo en `destino + tamaño_original + delta - tamaño_comprimido`.
  Usa el delta que informe el PC para ese flujo. Comprueba que las zonas
  siguen visibles, sin desbordamiento de dirección, y que código, pila y
  datos vivos quedan a salvo.
- **Datos de confianza**. Estos lectores carecen de validación de límites.
  Mantén las comprobaciones del cargador sobre tamaño de entrada, salida,
  tabla de bloques y bancos. Una combinación incorrecta puede sobrescribir memoria.

## Diccionario compartido y lector corto

Para piezas relacionadas, entrena una sola vez. Comprime cada pieza original
por separado con el mismo diccionario. Este ejemplo admite piezas de hasta
1.024 bytes **que pasen** `--short`.

```powershell
.\tramazx.exe --train 1000 piezas.dict rey.bin dama.bin torre.bin
.\tramazx.exe --compact 17 --short --dict piezas.dict rey.bin rey.tzc
.\tramazx.exe --compact 17 --short --dict piezas.dict dama.bin dama.tzc
```

```asm
    org $8000
    ld hl,rey
    ld de,pieza
    call tramazx_compact
    ret
    define TRAMAZX_END 17
    define TRAMAZX_SHORT
    include "z80/dzx0_classic.asm"
rey:
    incbin "rey.tzc"
diccionario:
    incbin "piezas.dict"
pieza:
    ds 1024
```

- `--train` recibe un límite de 4 a 32.512 bytes, la salida y al menos dos
  muestras. Selecciona fragmentos de hasta 96 bytes según las secuencias
  compartidas de cuatro bytes. Ignora las de un solo valor repetido.
  El resultado puede ser más corto. Sin coincidencias útiles la orden falla.
- `--dict` también acepta un archivo preparado a mano. Su límite es de 32.512
  bytes en Compact y 32.640 en Classic o v2. El total de diccionario y bloque
  debe caber en 65.535 bytes. En todos los modos el ZX necesita el mismo
  prefijo que el PC, incluso al usar un lector ZX0 estándar.
- El diccionario termina en `DE-1` y permanece intacto y visible en cada
  llamada. La salida puede reutilizarse en cualquier orden. Si cambia un
  byte del diccionario, vuelve a comprimir **todos** los bloques dependientes.
- `--short` comprueba cada valor Elias (máximo 255) y cada distancia
  (máximo `128 × (N − 1)`). No cambia los bytes del flujo. Si falla, detén la
  compilación. Retira `--short` y `TRAMAZX_SHORT` para ese lector y usa la
  variante de 73 bytes con el mismo N. El tamaño del bloque por sí solo
  no garantiza que el lector corto sirva.

### Ajustar el diccionario a la RAM disponible

Usa `--train` para iterar rápido. Si tienes poco espacio, indica las opciones
del lector **antes** de `--train-best`. Admite el mismo límite de 4 a 32.512
bytes, salida y muestras que `--train`. Incluye una vez cada bloque único
que vayas a almacenar. Si tienes 768 bytes justo antes del búfer, prueba
estas órdenes y repite la segunda para las demás piezas.

```powershell
.\tramazx.exe --compact 17 --short --train-best 768 small.dict rey.bin dama.bin torre.bin
.\tramazx.exe --compact 17 --short --dict small.dict rey.bin rey-small.tzc
```

El PC compara el diccionario rápido con alternativas que valoran los bits
que cuesta codificar cada secuencia compartida de cinco bytes. También prueba
a recortar un borrador mayor según las copias que ha elegido el compresor.
Recomprime las muestras y elige el menor **total de diccionario más datos
comprimidos** entre los candidatos válidos. En caso de empate prefiere el
diccionario menor. Con `--short`, un solo flujo incompatible descarta ese
candidato. Si ninguno sirve, el entrenamiento falla.

La búsqueda adicional consume tiempo en el PC. Se mantienen el ASM, la pila
y el búfer de salida. Compara los totales que imprime para varios límites.
La búsqueda es heurística y algún bloque puede crecer o tardar más. Mide
aparte el relleno de páginas y la peor latencia. Un prefijo menor ahorra
espacio donde está alojado. Comprueba el mapa antes de atribuir ese ahorro
a la RAM residente.

## Cómo comprime

El PC calcula costes desde el final del bloque. Compara tramos literales,
copias de distinta longitud y cadenas que reutilizan la última distancia,
incluso para un solo byte. En un empate de bits prefiere menos órdenes.
El tiempo puede crecer cuadráticamente en bloques muy repetitivos.
El ejecutable no invoca otro compresor.

Classic y v2 permiten distancias de hasta 32.640 bytes. Compact reserva el
código alto N para terminar el bloque en lugar de 256. Desplaza en uno los
códigos mayores o iguales a N. La distancia máxima queda en 32.512 bytes.

## Qué pasó en NetChess ZX

### Los mismos 293 bloques

Se recomprimieron los mismos 435.987 bytes de la compilación ZX0 de
`5ec7c0e6`, sin diccionario. La referencia fue `z88dk-zx0` v1.5 sin modo
rápido. Se probó N=2 en About y 3D y N=16 en las páginas de 8 KiB.

| Grupo | Bloques | ZX0 original | TramaZX Classic | TramaZX Compact | Ahorro Compact |
|---|---:|---:|---:|---:|---:|
| About | 13 | 2.832 | 2.832 | 2.813 | 19 |
| Paquete Next | 40 | 64.260 | 64.251 | 64.215 | 45 |
| Imágenes 3D | 240 | 51.019 | 51.019 | 50.650 | 369 |
| **Total en bytes** | **293** | **118.111** | **118.102** | **117.678** | **433** |

Classic gana en 9 bloques y empata en 284. Compact gana en 287 y empata en
6. Los deltas máximos son 3 y 2, respectivamente. El coste de descomprimir
una vez cada bloque pasa de 27.214.679 T-estados en ZX0 a 27.053.212 en
Classic y 27.348.085 en Compact, en emulación sin contención. El recuento
de bytes de esta tabla excluye lectores y relleno.

### Tres compilaciones completas

| Medida en bytes | ZX0 | Compact | Compact con diccionario |
|---|---:|---:|---:|
| 240 imágenes únicas | 51.019 | 50.650 | 41.387 |
| Recursos 3D con fondo, coordenadas y relleno | 75.039 | 74.422 | 64.998 |
| Núcleo 3D con tablas y diccionario si lo hay | 5.645 | 5.649 | 6.645 |
| 293 bloques ya enlazados | 118.111 | 117.686 | 108.960 |
| **NEX de Next** | **213.504** | **213.504** | **197.120** |
| Classic, TAP + OVL + DAT | 101.376 | 101.376 | 101.376 |

En el tercer montaje se usó Compact 17 con diccionario de 1.000 bytes y
lector de 69 bytes para las piezas. La página 37 aloja el diccionario y,
justo después, un búfer reutilizable de 1 KiB. Quedan 11 bytes hasta el
estado del núcleo y 538 al final del recurso 3D. El enlazado cambia una
página de arranque que ya incluye el coste del diccionario. Por eso las
sumas de bloques de ambas tablas difieren.

Se conservan las 288 referencias a 240 imágenes. Al pasar de 13 a 12 bancos
desaparece el banco 39 y el NEX ahorra **16.384 bytes**. El coste agregado
sube un 0,92 % a 27.465.850 T-estados. Es una medición de ese montaje en
emulación, sin E/S ni contención. No equivale al tiempo de una partida ni a
una prueba en hardware físico.

### Presupuesto de diccionario para las mismas 240 imágenes

La prueba del PC mantiene Compact 17 y el lector de 69 bytes. La distribución
incluye fondo, coordenadas y relleno de páginas. El diccionario se almacena
aparte. Los tiempos cuentan una descompresión por imagen en CPU emulada.

| Entrenamiento | Diccionario (B) | Flujos (B) | Distribución (B) | T-estados totales | Imagen más lenta |
|---|---:|---:|---:|---:|---:|
| `--train` | 1.000 | 41.387 | 64.998 | 8.791.773 | 51.234 |
| `--train-best` | 1.000 | 40.688 | 64.429 | 8.841.520 | 52.484 |
| `--train-best` | 768 | 41.303 | 64.986 | 8.828.699 | 51.419 |

Con 768 bytes, el prefijo ocupa **232 bytes menos** que en el tercer montaje.
El conjunto de flujos ahorra 84 bytes, aunque 99 crecen. Esta prueba mide
la compresión y el encaje en páginas. Para conocer el efecto en la RAM
residente, la página de arranque y el NEX final hay que volver a enlazar.

## Compilar y comprobar

Desde esta carpeta con GCC y C++17 en Windows. Solo las pruebas de emulación
necesitan SjASMPlus, Python 3.11 y el paquete `z80`.

```powershell
New-Item -ItemType Directory -Force build | Out-Null
g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -static -s tramazx.cpp -o build/tramazx.exe
g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -static -s tests/optimal.cpp -o build/optimal.exe
.\build\optimal.exe
& 'C:/Program Files/Python311/python.exe' -B tests/asm.py --compressor build/tramazx.exe
```

En un sistema con shell POSIX y GCC, puedes compilar el ejecutable con
`g++ -std=c++17 -O3 tramazx.cpp -o tramazx`. Usa `./tramazx` en los ejemplos.

`tests/optimal.cpp` compara la cuenta de bits con una enumeración independiente
de órdenes legales para entradas pequeñas. `tests/asm.py` ensambla y ejecuta
los lectores, comprueba los límites de `--short`, el diccionario, la pila,
los punteros, las escrituras y el solapamiento.

La prueba opcional de 293 bloques requiere una copia de confianza de
NetChess ZX con los fuentes y resultados del montaje ZX0 original de
`5ec7c0e6`. Debe contener `build/SHATRANJ.DAT`, `release/Next/SHATRANJ.nex`
y `build/nex/board3d/assets/`. Sustituye las rutas por las tuyas.

```powershell
& 'C:/Program Files/Python311/python.exe' -B tests/netchess.py C:/dev/NetChessZX --compressor build/tramazx.exe --reference C:/z88dk/bin/z88dk-zx0.exe --csv build/NetChess-293.csv
```

Sin `--reference` se usan solo los flujos ZX0 incluidos en la compilación.
La prueba adapta en memoria los tres lectores del juego, comprueba las
salidas y registra tamaños, ciclos y la huella SHA-256 de cada entrada.
Comprueba las 240 piezas con el lector corto y las tres configuraciones de
diccionario anteriores, incluido el límite de cuatro bancos. Las columnas
`piece_bytes_*` excluyen el diccionario.

El código del PC usa la licencia MIT del repositorio. Los lectores derivados
de ZX0 de Einar Saukas y Urusergi conservan la
[licencia BSD de tres cláusulas](z80/LICENSE-zx0).
