<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · **Español** · [Français](README.fr.md) · [日本語](README.ja.md)

**Guía del usuario con capturas de pantalla:** [PDF](<docs/Rom Cleanup Workbench - Guía del usuario.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guía del usuario.docx>)

**Tutorial para empezar** (once lecciones con una colección de práctica que crea `make_tutorial_collection.py`): [PDF](<docs/Rom Cleanup Workbench - Tutorial (Español).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Español).docx>)


Encuentra archivos ROM duplicados en una carpeta por el nombre del juego y pone todo lo que debe quedarse en una copia limpia, la copia maestra. Tu colección solo se lee.
Necesita Python 3.10 o posterior. La ventana no necesita paquetes adicionales; la versión para terminal para Linux necesita Textual (consulta [Versión para terminal (Linux)](#versión-para-terminal-linux)).
El programa habla inglés, alemán, italiano, español, francés y japonés (consulta [Idioma](#idioma)).

**Importante:** El programa solo lee tu colección; lo que escribe va al repositorio de juegos que está a su lado (base de datos, copia maestra). Unir (`j`), renombrar (`F2`) y unificar (`v`) solo se planifican y se llevan a cabo en la copia maestra; completar desde otras colecciones anota información y archivos multimedia en la base de datos. La exportación (`b`) lee la copia maestra. En la colección el programa no escribe nada.

## Instalación

No necesitas una cuenta de GitHub. Cada comando está en su propio recuadro; escríbelo así y pulsa Intro.

### Windows

**Lo más sencillo: el paquete de instalación.** En una release, junto al código fuente está `RomCleanupWorkbench-<versión>-Setup.exe`. Un doble clic instala la ventana sin Python y sin derechos de administrador en `%LOCALAPPDATA%\Programs`, con una entrada en el menú Inicio, si quieres un acceso directo en el escritorio y una entrada en “Aplicaciones instaladas”; el instalador habla los seis idiomas del programa. La configuración queda entonces en `%APPDATA%\Rom Cleanup Workbench`; al desinstalar se conservan ella y cada Game-Repository. Sin instalador también funciona con `RomCleanupWorkbench-<versión>.zip`: descomprímelo e inicia `RomCleanupWorkbench.exe`. En el primer inicio Windows avisa porque el programa no está firmado (“Windows protegió su PC”): Más información y luego Ejecutar de todas formas. La versión para terminal no está incluida; quien la quiera en Windows instala como se describe abajo.

Escribe todos los comandos en PowerShell.

1. **Comprobar si Python está instalado:**

   ```powershell
   python --version
   ```

   - **Aparece `Python 3.10` o superior:** Python está instalado, sigue con el paso 2.

   - **Aparece un error o una versión más antigua:** descarga Python 3.10 o posterior desde [python.org/downloads](https://www.python.org/downloads/) e instálalo. Si el instalador ofrece “Add python.exe to PATH”, marca esa opción. `tkinter` para la ventana viene incluido. Después abre una nueva ventana de PowerShell y repite la comprobación.

2. **Comprobar si Git está instalado:**

   ```powershell
   git --version
   ```

   - **Aparece un número de versión, por ejemplo `git version 2.47.0`:** descarga el programa con Git:

     ```powershell
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Aparece un error:** descarga el programa como archivo ZIP. En el navegador, en la [página de GitHub](https://github.com/arved9926/rom-cleanup-workbench), elige **Code** y luego **Download ZIP**; después descomprime el archivo con el botón derecho del ratón (**Extraer todo...**) y cambia el nombre de la carpeta `rom-cleanup-workbench-main` a `rom-cleanup-workbench`. O en PowerShell, comando a comando:

     ```powershell
     Invoke-WebRequest https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -OutFile rom-cleanup-workbench.zip
     ```

     ```powershell
     Expand-Archive rom-cleanup-workbench.zip -DestinationPath .
     ```

     ```powershell
     Rename-Item rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **Entrar en la carpeta del programa:**

   ```powershell
   cd "rom-cleanup-workbench\Rom Cleanup Workbench"
   ```

   La ventana no necesita más paquetes. Solo quien quiera usar la versión para terminal en Windows instala además Textual:

   ```powershell
   python -m pip install textual==8.2.8
   ```

### Linux

**Lo más sencillo: el paquete de instalación.** En una release, junto al código fuente hay dos paquetes para PC con x86_64 (los PC y portátiles habituales); funcionan en las distribuciones comunes desde aproximadamente 2022 (Ubuntu, Mint, Debian, Fedora, openSUSE, Arch …) y no necesitan ni Python ni Textual. Con pantalla gráfica el programa abre la ventana; por SSH o en la consola, la versión para terminal. La configuración queda en `~/.config/rom-cleanup-workbench`.
- `RomCleanupWorkbench-<versión>-x86_64.AppImage`: un único archivo. Hazlo ejecutable con `chmod +x RomCleanupWorkbench-*.AppImage` y luego inícialo. Si al sistema le falta FUSE (un mensaje con “libfuse.so.2”), instala el paquete `libfuse2` (en Ubuntu desde la 24.04 `libfuse2t64`) o inícialo con `--appimage-extract-and-run`.
- `rom-cleanup-workbench-<versión>-linux-x86_64.tar.gz`: descomprímelo con `tar -xzf rom-cleanup-workbench-*.tar.gz` y luego inicia `./rom-cleanup-workbench` en la carpeta descomprimida. `./install.sh` crea una entrada en el menú del escritorio y el comando `rom-cleanup-workbench`, solo para ti y sin sudo; `./install.sh --remove` quita ambos de nuevo.

Quien prefiera trabajar con el código fuente instala como sigue.

Escribe todos los comandos en un terminal. Los ejemplos son para Debian y Ubuntu.

1. **Comprobar si Python está instalado:**

   ```bash
   python3 --version
   ```

   - **Aparece `Python 3.10` o superior:** Python está instalado, sigue con el paso 2.

   - **Aparece un error o una versión más antigua:** instala Python:

     ```bash
     sudo apt install python3 python3-venv
     ```

   El paquete `python3-tk` solo hace falta si en Linux con pantalla gráfica quieres usar la ventana en lugar de la versión para terminal.

2. **Comprobar si Git está instalado:**

   ```bash
   git --version
   ```

   - **Aparece un número de versión:** descarga el programa con Git:

     ```bash
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Aparece un error:** descarga el programa como archivo ZIP y descomprímelo, comando a comando:

     ```bash
     sudo apt install wget unzip
     ```

     ```bash
     wget https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -O rom-cleanup-workbench.zip
     ```

     ```bash
     unzip rom-cleanup-workbench.zip
     ```

     ```bash
     mv rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **Entrar en la carpeta del programa:**

   ```bash
   cd "rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

4. **Instalar Textual en un entorno virtual:**

   ```bash
   python3 -m venv ~/venvs/rom-cleanup-workbench
   ```

   ```bash
   ~/venvs/rom-cleanup-workbench/bin/pip install textual==8.2.8
   ```

### Docker (por ejemplo en un Synology)

En un NAS con Docker, en Synology el Container Manager, la versión de terminal se ejecuta en un contenedor propio. Así no necesitas Python ni Textual en el NAS; el contenedor trae ambos y solo ve las carpetas que le das. Los comandos los escribes por SSH; allí Docker necesita `sudo`.

1. **Llevar el programa al NAS,** con `git clone` como en Linux o como archivo ZIP, descomprimido en Windows y copiado a una carpeta compartida. Después cambia a la carpeta del programa, por ejemplo:

   ```bash
   cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

2. **Construir la imagen** (una vez, y después de cada nueva versión del programa); más corto con `sh rebuild-container.sh`, que construye en la carpeta del programa desde cualquier lugar, pide `sudo` y después retira la imagen antigua:

   ```bash
   sudo docker build -t rom-cleanup-workbench .
   ```

3. **Iniciar** con el script `workbench-docker.sh` y la carpeta que el programa debe abrir (un Game-Repository o una colección). `-m` da al contenedor más carpetas, por ejemplo la carpeta en la que colecciones y Game-Repository están una junto a otra. Más corto: `sh start-container.sh` con los mismos argumentos; sin argumentos los toma de `start-container.conf` al lado (un argumento por línea, por ejemplo `-m` y debajo la carpeta), que está solo en el NAS y no va en el repositorio:

   ```bash
   sudo sh workbench-docker.sh -m /volume1/games/Test /volume1/games/Test/Game-Repository
   ```

El script monta cada carpeta bajo su propia ruta, porque la base de datos recuerda rutas que en el siguiente inicio deben volver a coincidir. Sin carpeta, el programa abre la última abierta; esta debe darse entonces con `-m`. Los ajustes y `redundanz_config.json` están en `~/.rom-cleanup-workbench` del usuario que llama a `sudo` (otro lugar con `WORKBENCH_CONFIG=…`), porque el programa mismo está en la imagen. El programa se ejecuta con el ID de usuario de ese usuario, así que la Golden Copy y las exportaciones le pertenecen a él y no a `root`. Sin script vale lo mismo: `docker run -it` con `--user`, una carpeta para `/config` y cada carpeta bajo su propia ruta.

Un Game-Repository creado en Windows no va en el contenedor: conoce la colección bajo una ruta de Windows (`O:\…`), y el programa no lo abre allí. Crea uno propio para el contenedor abriendo la colección en el contenedor.

## Uso

### Windows

Abre un terminal (por ejemplo PowerShell) en la carpeta `Rom Cleanup Workbench` e inicia el programa con la carpeta de tus juegos:

```powershell
cd "rom-cleanup-workbench\Rom Cleanup Workbench"
```

```powershell
python rom_cleanup_workbench.py "D:\Games"
```

Sin carpeta, el programa vuelve a abrir la última carpeta elegida, una carpeta `roms` con su vista general, cualquier otra directamente; la primera vez la ventana pide una. Para la versión de terminal se añade `--tui`.

### Linux

Entra en la carpeta `Rom Cleanup Workbench` e inicia el programa con el Python del entorno virtual y la carpeta de tus juegos:

```bash
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
```

```bash
~/venvs/rom-cleanup-workbench/bin/python rom_cleanup_workbench.py ~/roms
```

Sin pantalla gráfica, por ejemplo por SSH, la versión para terminal se inicia sola. Con pantalla gráfica se abre la ventana (necesita `python3-tk`); con `--tui` se inicia igualmente la versión para terminal. Más en [Versión para terminal (Linux)](#versión-para-terminal-linux).

### Qué ocurre después

El programa abre la ventana de análisis y lo muestra todo allí; no escribe nada en el terminal ni pregunta nada allí. Las preguntas, los mensajes y la elección de carpeta también aparecen dentro de la ventana, en el idioma del programa, nunca como ventanas emergentes de Windows; Intro elige el botón preseleccionado y Esc responde No. Sin carpeta, la ventana pide la carpeta. Los archivos solo se eliminan tras la confirmación en la ventana. **Los archivos eliminados no van a la Papelera de reciclaje.**

| Opción | Efecto |
| --- | --- |
| `--review all` | abre la ventana con `Para eliminar` en este inicio |
| `--priority USA Europe Japan none` | fija la prioridad para esta ejecución |
| `--delete-tag Hack Hacks Proto` | fija las palabras para eliminar para esta ejecución |
| `--config file.json` | usa otra configuración |
| `--report-only` | sin ventana: solo muestra el informe en el terminal |
| `--yes` | sin ventana: actualizar la copia maestra del repositorio de juegos sin preguntar; la colección solo se lee. Una carpeta sin repositorio de juegos recibe un mensaje |
| `--scan-all` | sin ventana: escanear todas las carpetas de plataforma de la colección en la base de datos de su repositorio de juegos (se indica el repositorio de juegos o la carpeta `roms`); no elimina nada |
| `--deep-scan` | con `--scan-all`: análisis profundo, vuelve a leer cada archivo en lugar de solo los nuevos y cambiados (`--full` sigue funcionando) |
| `--all` | con `--report-only`: muestra también los juegos sin archivos marcados |
| `--tui` | usa la versión para terminal en lugar de la ventana (automático en Linux sin pantalla gráfica) |
| `--ascii` | versión para terminal solo con caracteres ASCII (automático en la consola de Linux); implica `--tui` |

Las opciones de la línea de comandos y su ayuda (`--help`) están siempre en inglés.

Las pruebas se ejecutan con `python -m unittest`.

## La colección: muchas plataformas y la base de datos

Normalmente los juegos están en una carpeta común, separados por plataforma, como `roms/nes`, `roms/snes`, `roms/n64`. Si eliges esta carpeta `roms` o su repositorio de juegos (ver abajo), el programa muestra el **resumen** de todas las plataformas. Desde entonces arranca sin carpeta siempre con el resumen del último repositorio de juegos usado, aunque lo último abierto fuera una plataforma o hayas elegido directamente una carpeta de plataforma; se recuerda al elegir y en cada cierre. Una carpeta `roms` es una carpeta que ya tiene un repositorio de juegos o una base de datos de la versión 0.24, o que no contiene archivos ROM pero sí subcarpetas. Los archivos acompañantes como `info.txt`, imágenes o PDF no cuentan como archivos ROM. Una carpeta de plataforma el programa solo la abre como parte de su colección. Cualquier otra carpeta la rechaza con un mensaje: una carpeta suelta sin colección ya no la analiza.

**El repositorio de juegos.** El programa no escribe nada en tu colección. Todo lo que escribe está en una carpeta propia junto a ella, el repositorio de juegos:

```
Game-Repository/
+--- Originals/     tu colección (la carpeta roms); solo se lee, puede estar también en otro lugar
+--- Database/      repository.json (dónde está la colección) y la base de datos con escaneos, marcas y plan
+--- Golden Copy/   creada por el programa (F12): solo lo que se conserva, nombres estándar, un gamelist.xml nuevo
+--- Targets/       solo si se pide (b): Batocera/roms, Anbernic Linux/Roms, Anbernic Android/ROMs
```

**El plan.** Lo que decides queda como plan en la base de datos y solo actúa en la copia maestra: marcas (`x`, `k`), uniones (`j`, `v`), nombres (`F2`), sistemas (`t`), información de juego editada (`e`) y completada. Cada parte se puede deshacer: `x`/`k` otra vez, `j` sobre la carpeta que pasa a otra, `F2` con el campo vacío, `t` con el campo vacío, `Colecciones...` → `Quitar` con *Deshacer*. `F12` crea con ello la copia maestra, `b` las exportaciones a partir de ella.

Si eliges una carpeta `roms` que aún no tiene repositorio de juegos, el programa pregunta si debe crear uno y propone una carpeta junto a la colección: `Game-Repository` (o `Game-Repository <nombre>` si ya existe). Si la carpeta `roms` se llama `Originals`, es la carpeta que la contiene. `Crear` acepta la propuesta, `En otro lugar...` elige otra carpeta, `Cancelar` no crea nada. Después pide un nombre para el repositorio de juegos; se propone el nombre de la carpeta `roms` (o de la carpeta que la contiene, si se llama `roms` u `Originals`). El nombre se guarda en `repository.json` y aparece en la línea de título y en el menú para cambiar. El repositorio de juegos no puede estar dentro de la propia colección. Si la colección está en el repositorio de juegos, su ruta se guarda relativa en `repository.json`, si no, completa; así puede estar también en otra unidad. La línea de título del resumen nombra ambas carpetas: `Repositorio de juegos: …   Colección: …`.

**Un Game-Repository se queda en su sistema operativo.** `repository.json` anota si se creó en Windows o en Linux; en los más antiguos se deduce de la ruta de la colección (`O:\…` o `\\NAS\…` significa Windows, `/volume1/…` significa Linux). Las rutas que contiene solo valen en su propio sistema, y el programa no las traduce. Si abres un Game-Repository del otro sistema, el programa lo rechaza con un mensaje, en la ventana, en la versión de terminal y en la línea de comandos. Tampoco crea uno nuevo en su lugar, y `repository.json` no cambia. Si la colección está dentro del Game-Repository y por eso su ruta es relativa, funciona en ambos sistemas. Para probar en Linux, copia la colección y crea allí un Game-Repository propio.

**Varios repositorios de juegos.** El programa recuerda cada repositorio de juegos abierto. Si conoce al menos dos, `f` (o `Carpeta...`) en el resumen muestra primero un pequeño menú con sus nombres; un clic abre el elegido, `Otro...` elige una carpeta como antes. Un repositorio de juegos que ya no existe no aparece en el menú. En una plataforma `Esc` lleva primero al resumen; allí se cambia.

**Paso desde la 0.24.** Hasta la versión 0.24 la base de datos estaba en la carpeta oculta `.rom_cleanup_workbench` de la carpeta `roms`. Al crear el repositorio de juegos se copia entera a `Database`, con todos los escaneos, cambios a mano y ajustes propios; no hace falta un nuevo escaneo. La antigua se queda y ya no se usa; un mensaje dice que puedes eliminarla.

**La base de datos.** La base de datos SQLite de la carpeta `Database` guarda los resultados de cada escaneo: archivos, tamaños, fechas de modificación, el contenido de los ZIP con sumas de comprobación. A partir de ellos el programa recalcula las decisiones en un momento al abrir una plataforma. Los ajustes cambiados actúan, por tanto, enseguida, sin nuevo escaneo. Además guarda los cambios a mano (`k`/`x`), los ajustes propios de cada plataforma y el plan. Lo que cuenta es la carpeta: si una carpeta de plataforma ya no existe, el resumen borra al abrirse todo lo que la base de datos sabía de ella, también los ajustes propios y `sin juegos`. Una carpeta nueva con el mismo nombre empieza de cero. Una carpeta renombrada en el Explorador también empieza de cero; `F2` fija el nombre en la copia maestra sin renombrar la carpeta. Si la propia carpeta `roms` no está accesible, por ejemplo una unidad de red sin conexión, no se borra nada.

**La vista general** muestra por plataforma: archivos y juegos; bajo `Eliminar` las ROM adicionales marcadas para eliminar (`ROMs extra`) y los juegos de los que no quedaría ningún archivo (`juego entero`); bajo `Metadatos` lo completa que está la información de los juegos (`completos`) y las entradas del `gamelist.xml` que no se pasaron (`huérfanos`); luego el último análisis y el estado (`sin analizar`, `al día` o `cambiada` si desde entonces se añadieron, quitaron o cambiaron archivos), con el total debajo. Una línea separa el total de las plataformas; el estado `cambiada` aparece en amarillo (en la ventana toda la fila). Un clic en el encabezado `Plataforma`, `Archivos`, `Juegos`, `ROMs extra`, `juego entero`, `completos` o `huérfanos` ordena por él, un segundo clic al revés; una flecha muestra la dirección, el total queda abajo, las plataformas sin números van al final y la elección queda guardada. Las plataformas están agrupadas por fabricante: una fila de encabezado verde nombra al fabricante, por ejemplo Nintendo, Sega o Sony, con las sumas de sus plataformas, y debajo, sangradas, están sus plataformas. Los fabricantes siguen el orden alfabético; los emuladores arcade de varios fabricantes (MAME, FinalBurn), las consolas de fantasía, el PC y los motores y ports forman grupos propios, y las carpetas sin fabricante conocido van al final en `Otros`. Ordenadas por plataforma, las plataformas de un fabricante siguen el año de lanzamiento de su consola, la más antigua primero (`nes`, `gb`, `snes`, `n64`); un segundo clic lo invierte, y los motores y ports sin año siguen por nombre. Ordenadas por una columna numérica, el número vale dentro de cada fabricante. En la ventana un fabricante se pliega con la flecha delante de su nombre.

**Cada plataforma como grupo.** Cada plataforma aparece como fila de cabecera con el nombre que recibe en la copia maestra y sus números; debajo, sangradas, están sus carpetas, primero la propia con el nombre de su colección, luego las que entran en ella, por ejemplo `tg16cd`, debajo `BUDZ71: tg16cd  → tg16cd`, o `pcenginecd`, debajo `BUDZ71: pcenginecd  → pcenginecd` y `35XXPro: PCECD  → pcenginecd`. Una carpeta propia aparece con el nombre de la carpeta `roms`, una de una colección incluida con el nombre corto de esa colección. La fila de la carpeta propia muestra, como las carpetas que entran en la plataforma, sus propios archivos, su último escaneo y su estado; juegos, borrados y metadatos los deciden las reglas sobre todas las carpetas de la plataforma, están en la fila de cabecera, igual que la suma de los archivos. Teclas como `Intro`, `j`, `n` o `t` actúan en ella como en la fila de cabecera.

| Botón | Tecla | Efecto |
| --- | --- | --- |
| `Abrir` | `Intro` | abre la plataforma resaltada en la lista habitual (también doble clic) |
| `Analizar` | `r` o `F5` | analizar la plataforma marcada (con las carpetas que se integran en ella); el resumen sigue abierto, `Enter` abre la plataforma |
| `Analizar todo` | `a` | analiza todas las plataformas una tras otra; cada una se guarda enseguida y sus números aparecen de inmediato en el resumen; `Cancelar` conserva las terminadas; no elimina nada |
| `Análisis profundo` | `d` | interruptor (punto rojo) para Analizar y Analizar todo: vuelve a leer cada archivo en lugar de solo los nuevos y cambiados |
| `Copia maestra...` | `F12` | crear o actualizar la copia maestra de todas las plataformas analizadas, tras una sola pregunta (ver abajo) |
| `Unir...` | `j` | planificar que la plataforma resaltada pase a otra en la copia maestra: `j` sobre el origen, luego `j` sobre el destino; `Esc` cancela; `j` sobre una plataforma que pasa a otra lo deshace (ver abajo) |
| `Renombrar...` | `F2` | planificar el nombre que recibe en la copia maestra una carpeta sin sistema reconocido (ver abajo) |
| | `t` | fijar qué sistema contiene la plataforma resaltada (ver abajo) |
| | `v` | volver a integrar en una las carpetas de un sistema que `j` mantiene separadas, tras una pregunta (ver abajo) |
| `Exportar...` | `b` | copiar la copia maestra para un sistema de destino en `Targets` del repositorio de juegos (ver abajo); en gris mientras aún no haya copia maestra |
| `Ver copia maestra` | `g` | ver la copia maestra, en amarillo: una fila por carpeta (ver abajo); `Intro` muestra los juegos de una carpeta en columnas ordenables y en ella cada juego, `o` la abre en el Explorador; allí también los perfiles de destino (`p`, `+`, `e`, `Supr`, `b`) |
| `Colecciones...` | | incluir otra carpeta `roms` con sus juegos en la propia colección o volver a sacarla, solo en la base de datos (ver abajo) |
| `Ocultar vacías` | `h` | interruptor (punto rojo): oculta las carpetas sin archivo de juego, por ejemplo `bios` o una carpeta solo con `info.txt`; los archivos adjuntos no cuentan como archivos de juego; la elección se recuerda |
| `Carpeta...` | `f` | elegir otro repositorio de juegos u otra carpeta `roms`; si se conocen al menos dos repositorios de juegos, primero un menú con sus nombres |
| | `n` | marcar la carpeta resaltada como `sin juegos`, la segunda vez como `excluida`, la tercera de nuevo normal (ver abajo) |
| | `q` o `Esc` | cierra el programa |

Las teclas son las mismas en la ventana y en la versión para terminal. La línea sobre la tabla nombra las principales; `F1` o `?` las muestra todas.

**Analizar.** Un análisis suele ser rápido: solo lee los archivos nuevos y cambiados (reconocidos por nombre, tamaño y fecha de modificación) y toma todo lo demás de la base de datos. Con `Análisis profundo` se vuelve a leer cada archivo. `F5` en la lista analiza rápidamente la plataforma abierta. `Copia maestra...` registra enseguida los archivos eliminados y renombrados; después no hace falta un nuevo análisis.

**Volver al resumen**: en la lista `Esc`, `q` o el botón `Resumen`, en la versión para terminal también `o`. `Esc` o `q` en el resumen cierra el programa; para salir del todo se pulsa, pues, dos veces. Vale también si eliges directamente una carpeta de plataforma: pertenece a su colección, y `Esc` lleva a su resumen.

**El gamelist.xml.** Si una carpeta de plataforma contiene un `gamelist.xml` (EmulationStation, RetroPie, Batocera, ES-DE, ARRM), el análisis lo lee y pasa a la base de datos lo que se puede comprobar: nombre, descripción, valoración, fecha, desarrollador, editor, género, jugadores, región, favorito, tiempo de juego y las referencias a archivos multimedia como imágenes y vídeos, por categoría (`wheel` y `logo` siguen separados aunque apunten al mismo archivo). Todos los demás campos se conservan sin cambios. El número de `<genreid>` (por ejemplo `1538`) viene de la lista de géneros de Recalbox: género principal × 256 más subgénero, así que `1538` = `0x0602` = Deportes, subgénero 2 «Simulación deportiva»; herramientas como ARRM lo escriben al hacer scraping. La vista del juego muestra el número con su nombre, por ejemplo «1538 – Simulación deportiva (Deportes)». No tiene nada que ver con los números de género de ScreenScraper. Si una plataforma tiene números de género, la lista muestra una columna `Género`. Un clic en su encabezado ordena los juegos por género (en el orden de la lista de Recalbox, los juegos sin género al final, por nombre dentro de un género), un segundo clic o un clic en `Archivo` de nuevo por nombre; la elección queda guardada. En el formulario de edición, `Género (lista Recalbox)` elige el número entre todos los géneros de Recalbox; el campo de texto `Género` sigue libre al lado. Un número elegido a mano se mantiene en una nueva importación. No se pasan, y cuentan como problemas, las entradas cuya ROM no está en la carpeta de la plataforma y las referencias a archivos que no existen. Las rutas de otro ordenador como `/home/pi/RetroPie/roms/nes/…` se reescriben a la carpeta de la plataforma y cuentan como avisos. El archivo solo se lee si ha cambiado; un `gamelist.xml` cambiado pone el estado en `cambiada`. El archivo en sí no se modifica. El almacén es la base de datos, no el `gamelist.xml`: si se borra el archivo, la información se queda; si en cambio desaparece una ROM o un archivo multimedia de la carpeta, desaparece también de la base de datos, y una ROM eliminada se lleva su información. Bajo `Metadatos` la vista general muestra en `completos` lo completa que está la información de los juegos, y en `huérfanos` lo que no se pasó. Para `completos` cada juego recibe puntos: descripción e imagen 3 cada una, valoración, fecha, desarrollador, editor, género, jugadores, vídeo y boxart 1 cada uno, 14 en total. Como imagen cuentan `image`, `screenshot`, `snap`, `mix` y las imágenes de título, como boxart `boxart`, `box`, `cover`, `3dbox` y `thumbnail`. Cuenta el archivo del juego con más puntos; la plataforma muestra sus puntos en proporción a todos los posibles, redondeados hacia abajo, así que 100 % solo si cada juego lo tiene todo. Un juego con solo nombre e imagen llega a 3 de 14 puntos, el 21 %; tras el nombre de la plataforma, un texto gris dice cuántas entradas se pasaron. Si el archivo está dañado, no se pasa nada y se queda lo que había.

**gamelist.xml y archivos multimedia fuera de la carpeta de la plataforma.** Si la carpeta de la plataforma no tiene un `gamelist.xml` propio, el Workbench busca donde lo guardan los frontends, en este orden: `~/ES-DE/gamelists/<plataforma>/` (ES-DE), `~/.emulationstation/gamelists/<plataforma>/` (EmulationStation, RetroPie) y en Linux `/etc/emulationstation/gamelists/<plataforma>/`. El nombre de la carpeta de la plataforma cuenta como nombre del sistema. Rutas como `%ROMPATH%/nes/…` se refieren a la carpeta de la plataforma. La línea gris y el informe nombran el lugar. Los archivos multimedia el Workbench los busca además en `~/ES-DE/downloaded_media/<plataforma>/` (o en la carpeta de medios elegida en los ajustes de ES-DE) y en `~/.emulationstation/downloaded_media/` y `downloaded_images/`. Estos archivos fuera de la colección se muestran y se copian a la copia maestra, pero nunca se modifican.

**Medios en las subcarpetas.** En cada análisis el Workbench busca además en todas las subcarpetas de una plataforma imágenes, vídeos y manuales que el `gamelist.xml` no nombra ya. Solo se asigna lo que el nombre dice sin ambigüedad: una carpeta por categoría con el nombre de la ROM (`wheel/10yard.png`, `marquees/10yard.png`) o nombre de la ROM, separador (`-`, `.` o `_`) y categoría en cualquier carpeta (`downloaded_images/10yard-wheel.png`, `game.image.jpg`). También las carpetas de los sistemas de destino cuentan como carpeta por categoría: `Imgs` (el Linux propio de Anbernic, Onion) como imagen, `preview` (muOS) como captura; así también una carpeta sin `gamelist.xml`, por ejemplo una exportación a Anbernic Linux, trae sus imágenes al incluirla. Si encajan varias ROM, gana el nombre más largo (`sf2ce-image.png` pertenece a `sf2ce.zip`, no a `sf2.zip`); no hay asignación por parecido. Lo que no es inequívoco se queda sin ROM. Cada ROM de juego sin entrada en el `gamelist.xml` recibe una entrada vacía con el nombre antes del primer paréntesis; los archivos BIOS (`BIOS` en un paréntesis o nombres conocidos como `neogeo`, `pgm`, `skns`), los archivos auxiliares de los frontends (`Scan_for_new_games.alg` de Batocera y Knulli, `Scan_for_new_games.easyrpg` de ArkOS), los scripts de inicio de RetroPie (`+Start Amiberry.sh`, `+Start DOSBox.sh`: inician el emulador sin juego; a diferencia de los demás, tampoco ellos entran en la copia maestra), los archivos vacíos (0 bytes, como `menu.ldb` de ArkOS) y las partidas guardadas y ajustes de los emuladores (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` y similares; también los que antes contaban como juego, en el siguiente análisis) no cuentan como juego y no reciben medios. No entran en el `gamelist.xml` de la copia maestra, pero el archivo en sí sí, porque el frontend lo espera allí. Una carpeta que, aparte de tales archivos auxiliares y vacíos, no contiene ningún juego y archivos de un emulador (`easyrpg` con solo `Scan_for_new_games.easyrpg`, un `menu.ldb` vacío y un archivo de registro; `astrocde` con solo `mame/cfg/astrocde.cfg`) no cuenta como carpeta de juegos: no entra en la copia maestra, y lo que un `F12` anterior copió de ella lo quita el siguiente. Tras el nombre de la plataforma un texto gris dice cuántos medios están asignados y cuántos se quedaron sin ROM; los medios encontrados cuentan para `completos` igual que los del `gamelist.xml`.

**Medios por comparación de nombres.** Si ningún nombre de archivo encaja exactamente, el Workbench asigna un medio con la misma comparación de nombres que las ROM (regla 1): `images/PacMan (USA) (Namco)-image.png` pertenece a `Pac-Man (USA).nes`, `Bard's Tale, The (USA)-image.png` a `Bard's Tale  The (USA).nes`. Si un archivo del juego tiene exactamente los mismos paréntesis, el medio le pertenece a él, si no, a todos los archivos del juego. Una terminación como `-video` fija la categoría también en una carpeta de categoría. Estos medios nunca cuentan como sin usar al limpiar, y el informe `g` los enumera en `Medios asignados comparando nombres` para revisarlos.

**Crear la copia maestra.** `Copia maestra...` en el resumen o `F12` (en el resumen como en una plataforma) no elimina nada en tu colección. En su lugar pone todo lo que las reglas conservan en la carpeta `Golden Copy` del repositorio de juegos, como copias reales:

- Los archivos marcados no se copian; los conservados pierden el número delante del nombre (`057 Robocop (USA).nes` llega como `Robocop (USA).nes`, regla 10). Si el juego no tiene entrada en un `gamelist.xml` ni una de un donante, se llama como el archivo nuevo: «Robocop» en lugar de «057 Robocop». Un nombre que cambiaste con `e` se queda.
- Los archivos que solo tienen un número como nombre (`000501.chd`, como en algunos paquetes para consolas portátiles) reciben en la copia maestra el nombre de su juego del `gamelist.xml`, tal como figura allí, con la región si la tiene: `Speed Racer.chd`, `Spider-Man 2 - Enter - Electro (USA).chd`. `:` se convierte en ` -`, los demás caracteres que Windows no admite (`? * " < > | /`) desaparecen. Los archivos con el mismo número (`000501.cue` y `000501.bin`, una partida guardada `000501.srm`) reciben juntos el nuevo nombre, y un archivo `.cue` o `.m3u` nombra dentro los nuevos nombres de archivo. Si un archivo así no tiene nombre en el `gamelist.xml`, se queda como está; en las carpetas arcade (`mame`, `fbneo` …) el número se queda siempre, porque allí `1942.zip` es el nombre del juego para el emulador. Si dos archivos recibieran el mismo nombre, el segundo recibe además su procedencia, como se describe abajo.
- Las partidas guardadas y los ajustes de los emuladores (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` y similares) entran también en la copia maestra, pero no son juegos: no están en el `gamelist.xml` ni en la tabla de juegos, y la página de una carpeta los cuenta en «Otros archivos». Si la misma partida o el mismo ajuste (mismo nombre, misma subcarpeta) llega de varias carpetas de la colección, la copia maestra toma el más reciente en lugar de una segunda copia con `[carpeta]` al lado; el emulador lee de todos modos solo uno.
- Cada plataforma recibe el nombre estándar de su sistema como en Knulli y Batocera (`genesis` pasa a `megadrive`). Las carpetas del mismo sistema acaban en una; el mismo archivo entra una sola vez, el mismo nombre con otro contenido recibe añadida la carpeta de origen (`Sonic (USA) [md].gen`). Las carpetas sin sistema conocido conservan su nombre, las carpetas `sin juegos` (por ejemplo `bios`) se copian enteras.
- Cada plataforma recibe un `gamelist.xml` nuevo de la base de datos, con tus cambios (`e`), y un medio por juego y categoría. Todos los medios de una plataforma están en una única carpeta `Media`, estuvieran donde estuvieran en la colección (`images`, `downloaded_images`, `wheel`, `videos`, ES-DE …); si dos tienen el mismo nombre, el segundo recibe ` [2]`. Si el archivo conservado de un juego no tiene medio en una categoría, toma el de un archivo marcado del mismo juego.

Antes el programa planifica en segundo plano y pregunta una vez: adónde, cuántos archivos hay que escribir, cuántos ya están al día, cuántos propios ya no se necesitan, el espacio necesario y el libre, y qué plataformas se dejan fuera. Si no hay espacio suficiente, no se escribe nada. Las plataformas nunca analizadas o cambiadas desde el último análisis las analiza primero (rápido, solo lo cambiado, como `Analizar todo`); la línea de abajo muestra entonces `Escaneando …`. Esto vale también para `--yes` y para la actualización antes de una exportación.

**Actualizar.** La base de datos lleva una lista de todos los archivos que el programa escribió en la copia maestra. Otra pasada copia solo lo nuevo o cambiado; una marca nueva quita justo ese archivo de la copia maestra (y su entrada del `gamelist.xml`). Allí solo se elimina lo que está en la lista: los archivos que pusiste tú en la copia maestra quedan intactos, aunque el programa quisiera escribir en ese sitio; la pregunta los nombra. El resumen muestra en la columna `Copia maestra` para cada plataforma escaneada `falta`, `al día` o `desfasada` (desfasada significa: desde la última creación han cambiado archivos, marcas, ajustes o información de juego).

**Ver la copia maestra.** `g` en el resumen muestra en lugar del resumen toda la copia maestra, en amarillo: una fila por carpeta de la copia maestra con las carpetas de la colección de las que viene (`De`, por ejemplo `famicom, nes` o `35XXPro: A2600, atari2600`, escritas como en el resumen), el número de juegos, el tamaño, los medios en `Media`, lo completa que está la información de los juegos (`completos`, ver abajo), si tiene un `gamelist.xml`, y el estado (`al día`, `desfasada`, `ampliada`, ver abajo); abajo el total. Las carpetas están, como en el resumen, bajo su fabricante (un encabezado con los totales del grupo), dentro por el año de salida de la consola, la más antigua primero. La cabecera y la línea de estado son amarillas en vez de verdes en esta página; la línea de estado da el número de carpetas y juegos de la copia maestra. `completos` se calcula como en el resumen de la colección (descripción e imagen 3 puntos cada una, valoración, fecha, desarrollador, editor, género, jugadores, vídeo y caja 1 cada uno, 14 en total), pero a partir de lo que realmente hay en el `gamelist.xml` de la copia maestra, es decir con lo completado y los datos de scrapers; las filas de fabricante y el total muestran la parte de sus juegos en conjunto. Cuenta como juego lo que nombra el `gamelist.xml` de la carpeta, un archivo por juego; así el total coincide con los juegos que conserva la colección. Las pistas de un juego, los datos y ajustes de los emuladores, las partidas guardadas y los archivos BIOS se copian también a la copia maestra, pero no cuentan como juegos (ver abajo); las carpetas sin `gamelist.xml` como `themes`, `ports` o `bezels` no tienen juegos. `Intro` (o un doble clic) muestra los juegos de la carpeta resaltada: arriba, en una fila amarilla, juegos, otros archivos (pistas, datos, partidas, ajustes, BIOS), tamaño, medios, entradas del `gamelist.xml` y estado; debajo una tabla con las columnas `Nombre` (el nombre del `gamelist.xml` de la copia maestra, si no el archivo con su subcarpeta), `Medios` (cuántos), `Desc.` (✓ si hay una descripción), `Tamaño`, `Valoración` (estrellas), `Jugadores` y `Año`. Un clic en el encabezado de una columna ordena por ella (nombre y año ascendentes, las demás lo más o lo mejor primero; los juegos sin valor siempre van al final), un segundo clic al revés. Si una plataforma tiene varias carpetas en la copia maestra, sus juegos están bajo la carpeta. `Intro` o un doble clic en un juego lo abre como la vista de juego de una plataforma: el archivo en la copia maestra, de dónde viene (`snes/057 Game (USA).sfc`, también en archivos renombrados o de otra carpeta), su tamaño, todo lo que dice del juego el `gamelist.xml` de la copia maestra, y sus medios; `Intro`, `g` o `Esc` vuelven a los juegos. `x` bloquea un juego para todas las exportaciones, `k` lo libera (ver *Bloquear juegos*). `e` abre, en la lista de juegos y en la vista de juego, el formulario de la información del juego resaltado, lo mismo que `e` en la vista de juego de una plataforma. Se guarda en la base de datos, para el archivo en la carpeta de la colección de la que viene el juego; la colección misma no cambia, y lo cambiado a mano se mantiene también en importaciones posteriores. La página muestra el cambio enseguida, con `✎` en los campos cambiados; al `gamelist.xml` de la copia maestra llega con el siguiente `F12`. En la página con las carpetas de la copia maestra, `e` edita como antes el perfil elegido. `o` abre la carpeta resaltada en el Explorador (en Linux en el gestor de archivos); `g`, `q` o `Esc` vuelven un nivel atrás, hasta el resumen. El botón `A la colección` al pie de la página vuelve directamente al resumen de la colección, igual que `Ver copia maestra` en el resumen lleva a esta página. Si la copia maestra aún está vacía, lo dice la línea de estado. En la versión de terminal vale lo mismo.

**Scrapers en la copia maestra.** Tu colección no se toca; por eso las imágenes, vídeos y descripciones los descargas con un scraper como ARRM o Skraper en la copia maestra. El Workbench los recoge en vez de sobrescribirlos en la siguiente construcción: si el `gamelist.xml` de una carpeta de la copia maestra ha cambiado desde la construcción, la carpeta aparece como `ampliada` en su página. `F12` lee entonces primero ese `gamelist.xml` y anota en la base de datos lo que es nuevo, como el completado: solo campos vacíos, nunca lo que cambiaste a mano (`e`), ni favoritos, tiempos de juego o número de partidas, medios solo de una categoría que el juego aún no tiene. Además pone esos medios en la carpeta `Scraped` del repositorio de juegos, de modo que también una copia maestra construida desde cero los tenga. Después `F12` vuelve a escribir el `gamelist.xml`, con tu colección y lo añadido; las exportaciones también lo reciben. La pregunta de `F12` dice qué se recogió. En la vista de juego esos campos llevan un ⇐.

**Perfiles de destino.** En la página de la copia maestra (`g`) creas perfiles para un dispositivo, por ejemplo *Consolas anteriores a 2000 para la portátil* o *Solo juegos de carreras, como mucho 32 GB*. Un perfil dice lo que debe entrar; excluir no puede nada. Tiene un nombre (su carpeta bajo `Targets`), un dispositivo y estos datos, cada uno vacío para *todos*:

- **Plataformas:** carpetas marcadas de la copia maestra.
- **Año de la consola desde – hasta:** el año de salida de la consola, no del juego; toma por tanto plataformas enteras (la NES salió en 1983).
- **Géneros:** según la lista de Recalbox; un género principal incluye sus subgéneros. Cuenta el identificador del género en el `gamelist.xml`, si no el texto del género (también en otros idiomas y con sinónimos como *Shoot'em up* para *Shooter*). Los juegos sin género quedan fuera en cuanto se marca un género.
- **Solo juegos con:** descripción, imagen, vídeo, manual, valoración, jugadores; si está marcado, un juego debe tener cada uno de ellos en el `gamelist.xml` de la copia maestra. Si no hay nada marcado, no hay ninguna condición: cualquier juego vale, también uno sin descripción ni imagen. Como imagen cuentan las mismas categorías que en `completos` (`image`, `screenshot`, `snap`, `mix`, imágenes de título), como valoración solo una mayor que 0.
- **Estrellas como mínimo:** de 0,5 a 5 (también `3,5`); un juego necesita al menos tantas estrellas como muestra la vista de juego (la valoración de 0 a 1 del `gamelist.xml` por 5). Los juegos sin valoración se quedan fuera en cuanto aquí hay algo.
- **Tamaño máximo en GB:** se llena por turnos entre las plataformas: cada plataforma da por turno su siguiente mejor juego (por valoración, luego por nombre), hasta que a ninguna le quede ninguno; los juegos sin valoración (o con 0) van al final. Si un juego ya no cabe, se queda fuera, y su plataforma sigue con el siguiente. Así una plataforma con muchas notas altas no se lleva todo el límite. Solo cuenta lo que recibe el sistema de destino: con Knulli / Batocera todos los medios, con Anbernic Linux una imagen por juego, con Android una por carpeta de ES-DE.

**Adónde exporta un perfil.** En el formulario hay dos carpetas. `Carpeta para los juegos` recibe las carpetas de las plataformas, por ejemplo `E:\ROMs` en una tarjeta SD insertada; `Elegir...` detrás del campo abre la selección de carpetas propia del programa, en la ventana como en el terminal, en la carpeta escrita o en la más cercana que ya existe; escribir la ruta sigue funcionando. `Carpeta de ES-DE` vale solo para Anbernic Android y recibe `gamelists` y `downloaded_media`, por ejemplo la carpeta `ES-DE` de la tarjeta si ES-DE guarda allí sus datos. Si quedan vacías, todo sigue como antes: `Targets/<dispositivo>/<perfil>/<ROMs>` y `.../ES-DE` en el repositorio de juegos. El programa no busca una tarjeta por su cuenta. Siempre copia, y la colección solo se lee.

- En cada una de estas carpetas la exportación anota en `.rcw-export.json` lo que escribió. Solo eso lo retira una exportación posterior cuando el perfil ya no lo toma o un juego está bloqueado; los archivos ajenos de la tarjeta se quedan.
- **Juegos ajenos:** Si en las carpetas de plataforma en las que escribe el perfil ya hay juegos que ninguna exportación de este perfil puso allí, la prueba indica carpetas y cantidad. Un archivo que coincide exactamente con el de la exportación (mismo tamaño y misma hora, por ejemplo una copia a mano desde `Targets`) cuenta como suyo. Hay entonces tres botones: `Vaciar las carpetas...` borra, tras una segunda pregunta, todo lo que hay en esas carpetas de plataforma, también las partidas guardadas, y después exporta de nuevo (solo esas carpetas, nunca toda la tarjeta); `Copiar de todos modos` deja lo que hay y sobrescribe solo los archivos con el mismo nombre; `Cancelar`.
- **gamelist.xml:** La exportación mezcla sus entradas en un `gamelist.xml` existente en lugar de sustituirlo. Las entradas de juegos ajenos no cambian, las propias se sustituyen o se añaden, las propias de juegos que el perfil ya no toma desaparecen; con el mismo nombre de archivo gana la entrada de la exportación. Lo que el dispositivo escribió en una entrada (favorito, oculto, contador de partidas, última partida, tiempo de juego y otros campos de ES-DE y Batocera) se conserva. Antes de cada cambio la versión anterior queda al lado como `gamelist.xml.bak` (solo la última). Tras `Vaciar las carpetas` el `gamelist.xml` se escribe de nuevo. Si en un `gamelist.xml` no queda ninguna entrada, se borra.
- Las imágenes y los vídeos de la exportación van a su sitio; los ajenos se quedan.

La lista `Perfil:` sobre las filas (o `p`, que pasa al perfil siguiente) elige un perfil; las filas muestran entonces en la columna `En el perfil` cuántos juegos toma de cada carpeta (`2 de 5`), el tamaño cuenta solo esos, las carpetas sin un juego del perfil están en gris, y debajo está el total (`Perfil Hasta 1990 (Anbernic Linux): 412 juegos, 18.230 MB de 32.768 MB`). `Intro` en una carpeta muestra sus juegos; lo que el perfil no toma está en gris, y la vista de juego da el motivo (`no en el perfil: plataforma`, `año de la consola`, `género`, `faltan metadatos`, `muy pocas estrellas` o `ya no cabe en el tamaño`, para un juego bloqueado `bloqueado: no va a ninguna exportación`). Para elegir, el programa lee cada `gamelist.xml` de la copia maestra; con una colección grande eso tarda unos segundos, y mientras tanto arriba hay una fila roja `Eligiendo los juegos para <sistema de destino> según el perfil <nombre> ...`, y abajo la línea de estado cuenta las plataformas leídas (`Plataforma 12 de 119: nes`) con una barra, amarilla como la barra de la copia maestra; igual tras `Editar...` y al exportar con perfil; la lista `Perfil:` muestra enseguida el nuevo perfil, y la línea de estado nombra el trabajo en curso en vez del mensaje anterior. En el terminal el aviso aparece en rojo en la línea de estado. Al exportar, el programa lee solo las carpetas de las plataformas que toma el perfil; la línea de progreso cuenta solo esas. Mientras el programa trabaja (se elige un perfil, prueba o exportación), los controles de arriba están en gris, y `Esc`, `g`, `q` y `A la colección` no hacen nada; la página se queda hasta que el trabajo termina. Con un perfil se añade la columna `En el perfil`; para ello la columna `Origen` cede espacio, de modo que `gamelist` y `Estado` siguen visibles. `+` (o `Insert`, `Nuevo...`) crea un perfil, `e` (`Editar...`) cambia el elegido, `Supr` (`Borrar`) lo borra tras una pregunta; su carpeta bajo `Targets` se queda. En el formulario un clic o la barra espaciadora marcan plataformas, géneros y metadatos; las listas de plataformas y géneros están una junto a otra, cada una tan ancha como su entrada más larga. En el terminal cada etiqueta está en una fila con su campo, todos los campos empiezan en la misma columna; años, tamaño y estrellas son campos cortos, cada uno tan ancho como su contenido y, vacío, con una palabra gris dentro (`desde`, `hasta`, `GB`, `estrellas`), detrás en gris está lo que significa un campo vacío (en nombre y carpetas en gris dentro del campo vacío); líneas vacías separan nombre y dispositivo, las condiciones y las carpetas; las listas de abajo son más pequeñas, empiezan en la misma fila, y el formulario se desplaza cuando el terminal es bajo; `Ctrl+S` guarda, `Esc` cancela. `b` (`Exportar...`) exporta el perfil elegido a sus carpetas (si no, a `Targets/<dispositivo>/<perfil>`) como una exportación normal, con prueba y pregunta; sin perfil `b` pregunta por el sistema de destino como en el resumen. Otra exportación del mismo perfil quita allí lo que el perfil ya no toma, pero solo archivos que escribió ella misma.

**Bloquear juegos.** En la lista de juegos de una carpeta de la copia maestra (`Intro` en la carpeta, con o sin perfil elegido) `x` bloquea el juego resaltado y `k` lo libera de nuevo. Un juego bloqueado aparece en gris claro y en cursiva en la lista y se queda en la copia maestra, pero ninguna exportación lo toma ya: ningún perfil, y tampoco la exportación de toda la copia maestra (`b` en el resumen). Lo que una exportación anterior ya llevó al dispositivo lo quita la siguiente exportación allí (`b`); `F12` no cambia nada en los destinos. La columna `En el perfil` vuelve a contar al regresar. Los bloqueos están en la base de datos y valen para todos los perfiles. Los perfiles están en la base de datos. En la versión de terminal vale lo mismo; allí `b` exporta desde el resumen, que muestra el progreso. Debajo de la tabla tiene los mismos botones que la ventana: `Perfil: <nombre> (p)` (pasa al siguiente perfil), `Nuevo...`, `Editar...`, `Borrar`, `Exportar...` y `A la colección (g)`; en un terminal estrecho pasan a otra línea. Las teclas se mantienen.

**Vista del juego, nombre e informe.** El nombre del `gamelist.xml` vale para todo el juego, no para un archivo: el encabezado de un juego muestra el nombre del archivo conservado y nuestro título entre paréntesis detrás, por ejemplo `10-Yard Fight (10yard)`; si ambos son iguales o no hay ninguno, solo aparece nuestro título. En la fila con el nombre de un juego, columnas propias muestran la valoración como estrellas una junto a otra, en medios pasos (`★★★★½` para 4,5 de 5, con `--ascii` `****+`), los jugadores (`1-2`) y el año de lanzamiento, alineados a la derecha uno debajo de otro; una columna solo aparece si la plataforma tiene esos datos, y sin dato la celda queda vacía. Un clic en `Valoración`, `Jugadores` o `Año` ordena los juegos por ello (mejor valoración, más jugadores, año más antiguo primero; juegos sin dato al final, iguales por nombre), un segundo clic o un clic en `Archivo` de nuevo por nombre; la elección queda guardada, como con el género. «Por nombre» significa por el nombre que muestra la lista, no por el nombre del archivo: un archivo `000501.chd` que el `gamelist.xml` llama «Speed Racer» aparece bajo la S y no antes de `007 - …`. Los valores vienen del archivo conservado o, si este no los tiene, de otro archivo del juego; si hay archivos con el mismo nombre en varias carpetas de una plataforma (por ejemplo `Berzerk (USA).zip` en la carpeta propia, en Anbernic y en Batocera), la lista y la vista del juego muestran la información del archivo de su propia carpeta. Para un archivo conservado, la vista del juego dice además qué hace F12 con él: “Entra en la Golden Copy una sola vez: el mismo contenido que …” cuando también se conserva un archivo con el mismo nombre y contenido de otra carpeta (F12 lo copia una sola vez), y “En la Golden Copy la información y los medios vienen de …” cuando el archivo no tiene entrada propia y otro archivo del juego aporta una. Los archivos BIOS y los marcados con `n` muestran `no es un juego` en la columna `Nota`. `Enter` (en la ventana también un doble clic en un archivo) muestra en lugar de la lista todo lo que se sabe del juego: sus archivos con su decisión, los campos como descripción, valoración (como x / 5), fecha, desarrollador, tiempo de juego y favorito, los demás campos del `gamelist.xml` y los archivos multimedia por categoría; a propósito no hay vistas previas. `g` muestra el informe gamelist: lo que no se pasó y por qué, los avisos, las ROM sin información, los archivos multimedia sin ROM y los archivos que no son juegos. `n` marca los archivos seleccionados como `no es un juego` o lo deshace; un `gamelist.xml` posterior no lo cambia. Si un archivo se conserva o se elimina lo siguen decidiendo las reglas. El resumen de `gamelist.xml` y archivos multimedia aparece en gris en una línea propia bajo la línea de la plataforma.

**Archivos multimedia en la copia maestra.** Los archivos multimedia llegan a la copia maestra a través del `gamelist.xml` y de la base de datos: solo los de los juegos conservados, uno por categoría. Los archivos sin usar y duplicados se quedan así simplemente fuera, sin que se elimine nada en la colección.

**Editar la información del juego.** En la vista del juego, `e` abre un formulario para el archivo: nombre, nombre para ordenar, descripción, valoración (de 0 a 5 estrellas, también 3,5), fecha de lanzamiento (`AAAA`, `AAAA-MM` o `AAAA-MM-DD`), desarrollador, editor, género, jugadores, región, idiomas, además de favorito, oculto y para niños. El tiempo de juego, el número de partidas y el identificador quedan como los llevan el frontend y el scraper. `Ctrl+S` o `Guardar` guarda, `Esc` o `Cancelar` vuelve a la vista del juego sin guardar; un valor erróneo se indica y el formulario sigue abierto. Los campos cambiados llevan un `✎` en la vista del juego; una nueva importación del `gamelist.xml` los deja como están. Al editarla, una entrada vacía se convierte en una de verdad. Al escribir el `gamelist.xml`, los cambios entran en él.

**Renombrar archivos.** En la lista de juegos de la copia maestra (`g`, luego `Intro` sobre una carpeta) `F2` planifica el nombre que recibe en la copia maestra el archivo del juego resaltado, por ejemplo `Captain Saver` para `210 Captain Saver.nes`; la extensión puede faltar. Planificado significa: el nombre está en la base de datos, la colección se queda como está, y solo el siguiente `F12` renombra el archivo en la copia maestra, junto con su entrada en el `gamelist.xml`. Un nombre que la carpeta ya tiene se rechaza. Un nombre vacío deshace la planificación. Esto importa sobre todo para dispositivos sin `gamelist.xml` (Anbernic Linux, Onion), que muestran el nombre del archivo.

**El gamelist.xml de la copia maestra.** El `gamelist.xml` de cada plataforma de la copia maestra se rehace desde la base de datos en cada actualización; el `gamelist.xml` de tu colección se queda como está. Contiene todos los juegos conservados, también los de entrada vacía, pero ningún archivo BIOS ni otros no-juegos; además todos los campos conocidos con tus cambios (`e`) y lo completado, un archivo multimedia por categoría, el id y todos los demás campos tal como se leyeron. Los valores que coinciden con el predeterminado faltan, como en EmulationStation. En el bloque `<provider>` figura como software `RCW` (Rom Cleanup Workbench), con nuestra página de GitHub. Si varios juegos conservados de una plataforma llevan el mismo nombre, porque un scraper u otra colección dio un mismo nombre a archivos distintos (cuatro veces “Angry Birds 2” para `Angry Birds`, `Angry Bird 2`, `Angry bird 3` y `Angry Bird 4`; cinco veces “Destiny of an Emperor” para el original y sus hacks), cada uno cuyo nombre de archivo dice otra cosa recibe en la copia maestra el nombre de su nombre de archivo, por ejemplo “Destiny of an Emperor - Rise of Lu Bu V2”. Se mantienen: un nombre cambiado a mano (`e`), un nombre que solo difiere del nombre de archivo en la puntuación, nombres de archivo de solo cifras (`000592.chd`) y las carpetas arcade, donde el nombre de archivo es un nombre corto. Del mismo modo, un nombre formado solo por la inicial y el nombre de archivo pierde la letra: un `gamelist.xml` ordenado por letras (por ejemplo de `Combined_R1.1`) llama a `AETHER FIGHTER.NES` “A AETHER FIGHTER”, la copia maestra “AETHER FIGHTER”; un nombre cambiado a mano se mantiene, y “A Boy and His Blob” también, porque el nombre de archivo tiene la “A” por sí mismo. La base de datos conserva los nombres como están.

**Limpiar todas las plataformas.** `F12` en el resumen y `F12` en una plataforma hacen lo mismo: actualizan la copia maestra de todas las plataformas escaneadas. Valen los ajustes de cada plataforma y tus cambios a mano (`k`/`x`), que están enseguida en la base de datos. Un error con un archivo no detiene a los demás; al final el programa nombra lo que no funcionó.

**Nombre en la copia maestra.** En la copia maestra cada plataforma recibe el nombre estándar de su sistema, como lo esperan Batocera y Knulli (`SFC` → `snes`, `genesis` → `megadrive`); otro sistema lo asignas con `t`. Solo para carpetas sin sistema reconocido, por ejemplo `Mis juegos`, `F2` (o `Renombrar...`) fija el nombre: se propone el actual; `Intro` lo acepta, `Esc` cancela, un campo vacío hace que la carpeta vuelva a conservar su propio nombre. La carpeta de la colección conserva su nombre; el planificado aparece en el resumen tras una flecha, por ejemplo `Mis juegos  → handheld`, y vale en la siguiente actualización de la copia maestra.

- El nombre no puede contener ninguno de los caracteres `< > : " / \ | ? *`, ni terminar en punto o espacio, ni empezar por un punto o por `gamelist`.
- Si otra plataforma ya tiene ese nombre en la copia maestra, no se planifica nada; para reunirlas está `j`.
- Para una carpeta con sistema reconocido, `F2` solo indica el nombre que recibe.

**El sistema detrás del nombre de la carpeta.** La vista general reconoce por el nombre de la carpeta qué sistema contiene una plataforma. La referencia son los nombres de carpeta de Batocera, que también usa Knulli. Los demás nombres se reducen a estos nombres estándar: las mayúsculas del firmware de Anbernic y Miyoo (`FC` → `nes`, `SFC` → `snes`, `MD` → `megadrive`, `PS` → `psx`), otros frontends (`genesis` → `megadrive`, `sms` → `mastersystem`) y los nombres de MinUI con la abreviatura entre paréntesis (`Super Nintendo (SFC)` → `snes`). Mayúsculas y minúsculas no cuentan. Si el nombre de la carpeta difiere del nombre estándar, este aparece tras la carpeta después de una flecha, en gris en el terminal: `SFC  → snes`. Fabricante, año de lanzamiento y orden siguen al sistema reconocido, así que también `SFC` está con Nintendo en el año 1990.

- Los hacks y variantes como `snesh`, `gbh` o `megadrive-japan` son sistemas propios; no se asignan al sistema principal.
- `PICO` significa PICO-8 en Anbernic y Miyoo, y la Pico de Sega en EmulationStation. Decide la mayoría de las demás carpetas: si casi todas se llaman como en el firmware original (`FC`, `SFC`, `MD` …), vale PICO-8.
- `amiga` cuenta como `amiga500`, `msx` como `msx1`, `pspminis` como `psp` (en Sony) y `VARCADE` como `arcade`.
- `t` pregunta qué sistema contiene la plataforma resaltada, por ejemplo para una carpeta como `Mis juegos`. Vale cualquier nombre conocido, `SFC` igual que `snes`; un campo vacío hace que el sistema vuelva a reconocerse por el nombre de la carpeta. La asignación queda en la base de datos.
- Las carpetas no se renombran ni se mueven; en la copia maestra la plataforma recibe el nombre estándar del sistema.

**Carpetas de un sistema.** Si un sistema está en varias carpetas, como `ATOMISWAVE` y `atomiswave`, `sms` y `mastersystem` o `genesis` y `md`, se unen solas en una, como con `j`: el resumen muestra una fila con las demás carpetas sangradas debajo, y se analizan como una plataforma (duplicados entre las carpetas). En la copia maestra acaban en la carpeta con el nombre estándar. La carpeta con el nombre estándar acoge a las demás aunque ella misma no contenga juegos, por ejemplo solo un `gamelist.xml`: `PCECD` queda entonces bajo `pcenginecd`, y `pcenginecd` sigue visible pese a `Ocultar vacías`. Otras carpetas sin juegos (como `tg16cd` con solo un `gamelist.xml`) quedan como están. La colección queda como está. También `arcade` (y `varcade`) cuenta como `mame` y se integra sola en `mame`: en los dispositivos ambas funcionan con el mismo núcleo MAME, y la copia maestra tiene cada set una sola vez, cada archivo BIOS una sola vez. Si un set está en las dos carpetas con contenido distinto (versiones de MAME distintas), se queda el que mejor encaja con MAME 2003-Plus: el Workbench compara los archivos ROM del ZIP (nombre y tamaño) con el DAT que trae la colección (`mame2003-plus.dat` o `mame2003.dat` en una carpeta `clrmamepro`, `dat` o `dats` de `mame` o `arcade`, por ejemplo `mame/clrmamepro/mame2003/mame2003.dat`). Si ambos encajan igual de bien o no hay DAT, deciden las reglas como siempre; la vista de juego del otro nombra el set que encaja mejor. Un perfil de destino que nombra `arcade` toma `mame`.

- Las demás las acoge la carpeta que lleva el nombre estándar (también con otra grafía); si no hay ninguna, la primera por orden alfabético.
- Variantes como `snesh`, carpetas sin sistema reconocido, carpetas con nombre propio (`F2`) y carpetas que integraste a mano en otra quedan fuera. Donde el sistema reconocido no es correcto (como `amiga`, que cuenta como `amiga500`), asígnalo con `t`.
- Si una carpeta debe seguir siendo una plataforma propia, `j` sobre ella deshace la unión; queda guardado. `v` (o un nuevo `j`) la vuelve a integrar: una pregunta nombra cada carpeta mantenida aparte con una casilla.

**Copiar colecciones juntas: en Windows a través de Windows.** Si quieres reunir varias colecciones en el NAS en una (como la tuya y la de una tarjeta Anbernic), cópialas con el Explorador de Windows a través del recurso compartido de red, no en el propio NAS (Linux, File Station, SSH). El motivo: Windows trata `MAME` y `mame` como la misma carpeta y las une al copiar. Linux las considera dos carpetas y crea ambas una al lado de la otra. En el NAS hay entonces carpetas y archivos que solo difieren en mayúsculas y minúsculas, y Windows ya no puede distinguirlos (ver abajo). Si Windows pregunta al copiar si reemplazar un archivo existente, es justo uno de esos casos; en caso de duda elige `Permitirme decidir para cada archivo` y marca allí ambos lados. Así Windows conserva los dos (el copiado con un número en el nombre), y el programa decide después según sus reglas cuál se queda. Copiar por la red tarda más, pero ahorra la limpieza. Excepción: si el recurso compartido del NAS distingue mayúsculas y minúsculas (en Samba `case sensitive = yes`), los duplicados surgen también a través de Windows. Quien ya los tenga y sepa manejar una shell en el NAS puede resolverlos con `fix_case_twins.sh` de la carpeta del programa.

**Carpetas con otra grafía.** Si en el NAS hay dos carpetas que solo difieren en mayúsculas y minúsculas (como `mame` y `MAME`), Windows no las distingue en la unidad de red: muestra los archivos de una con el tamaño o la fecha de la otra. Por eso esas carpetas cuentan como cambiadas (amarillas) tras cada análisis, y juegos de una pueden aparecer en la otra. Lo mismo vale para archivos en una carpeta, como `Qix (USA).zip` y `QIX (USA).zip`: Windows lee uno en lugar del otro, así que su contenido no se distingue. El análisis toma tamaño y fecha de la lista de la carpeta, que nombra ambos correctamente; así esa plataforma no queda amarilla tras el análisis. En Windows el resumen lo avisa una vez por inicio del programa y nombra las carpetas y archivos; en Linux, donde esos nombres son dos, no. La copia maestra no contiene nombres que solo difieran en la grafía: las carpetas se integran en una, los archivos iguales se copian una vez, y un archivo con otro contenido recibe ` [2]` antes de la extensión (`Qix (USA) [2].nes`), con su propia información de juego e imágenes. Así la copia maestra y las exportaciones se pueden usar también en Windows y en tarjetas SD (FAT32, exFAT). Solo hay remedio en el NAS: renombrar o eliminar uno de cada par, o en las carpetas mover allí sus juegos a una. El programa no cambia la colección.

**Exportar.** `b` (o `Exportar...`) prepara la copia maestra para un sistema de destino, como copia en la carpeta `Targets` del repositorio de juegos. La copia maestra y la colección solo se leen. Solo eliges el sistema de destino; una prueba indica después qué se copia, cuánto espacio necesita y cuánto hay libre, y solo `Exportar` copia. Mientras la prueba calcula, el aviso rojo dice: `Simulación: todavía no se copia nada.` Con un perfil grande puede tardar minutos. Si el espacio no basta, no se copia nada. Desde allí copias la carpeta del sistema de destino a la tarjeta SD. Mientras aún no haya copia maestra, `Exportar...` está en gris, y `b` solo dice que primero hace falta la copia maestra.

| Sistema de destino | Carpeta en `Targets` | Carpetas de plataforma |
| --- | --- | --- |
| Knulli / Batocera | `Batocera/roms` | nombres estándar (`snes`, `megadrive`) |
| RetroPie | `RetroPie/roms` | como Knulli / Batocera, con los nombres del `platforms.cfg` de RetroPie (`amiga`, `pc`, `wonderswancolor`; CPS y HBMAME en `arcade`, PC Engine CD y SuperGrafx en `pcengine`) |
| Anbernic Linux | `Anbernic Linux/Roms` | mayúsculas del firmware de fábrica (`SFC`, `MD`, `PS`) |
| Onion (Miyoo Mini) | `Onion/Roms` | como Anbernic Linux (una imagen por juego en `Imgs`), con las carpetas de Onion (`FC`, `PS`, `SEVENTYEIGHTHUNDRED`); sin ports ni ScummVM, que necesitan accesos directos propios de Onion |
| Anbernic Android | `Anbernic Android/ROMs` y `Anbernic Android/ES-DE` | nombres de ES-DE (`snes`, `genesis`), que también usan Daijišhō y RGLauncher |
| muOS | `muOS/ROMS` y `muOS/MUOS/info/catalogue` | nombres a los que muOS mismo asigna un núcleo (`snes`, `wsc`); caja, vista previa, manual y descripción en el catálogo `<sistema>/box`, `preview`, `manual`, `text` |

- Si falta la copia maestra de una plataforma o no está al día, `b` pregunta primero: *Actualizar primero* (como `F12`, luego la exportación), *Exportar así* o *Cancelar*. Sin ninguna copia maestra no hay nada que exportar.
- RetroPie y Onion son variantes: toman la estructura, los medios y la información de juego de Knulli / Batocera o de Anbernic Linux y solo tienen nombres de carpeta propios. En la elección aparecen bajo su base.
- Los sistemas que el destino no conoce (por ejemplo `ps2` en Anbernic Linux) se omiten y se indican en la prueba, igual que las carpetas sin sistema reconocido.
- Para consultar: cómo llaman los sistemas de destino a sus carpetas y dónde guardan la información y los medios está en la [investigación sobre sistemas de destino](docs/target-systems-research.md) (en inglés); qué extensión pertenece a qué sistema, en la [tabla de extensiones](docs/extensions-table.md) (en inglés).
- Si el destino pone varios sistemas en una carpeta (Anbernic Linux: `nes` y `famicom` en `FC`, `ngp` y `ngpc` en `NGP`), allí se juntan. El mismo archivo entra una sola vez; el mismo nombre con otro contenido recibe además el nombre de la carpeta de origen, por ejemplo `A (USA) [famicom].nes`. La carpeta con el nombre estándar tiene prioridad.
- Se copian los juegos, es decir, los archivos y carpetas de juego de cada plataforma (por ejemplo `Game.pc` en DOS), y su información de juegos y medios de la base de datos, en la forma del destino:
  - **Knulli / Batocera:** `gamelist.xml` y medios en la carpeta de la plataforma, como en la copia maestra (medios en `Media`).
  - **Anbernic Linux:** ningún `gamelist.xml`, pero una imagen por juego como `Imgs/<nombre de la ROM>.png`, tal como las guardan el firmware original y su Tiny Scraper. Se toma la primera que exista entre box art, carátula, caja 3D, imagen, captura, miniatura, mix, pantalla de título, marquee y logo. El firmware solo muestra PNG; un JPG se convierte si Pillow está instalado (`pip install pillow`); si no, se omite y se cuenta en la prueba. El firmware original no muestra vídeos.
  - **Anbernic Android:** `ES-DE/gamelists/<sistema>/gamelist.xml` y los medios en `ES-DE/downloaded_media/<sistema>/covers`, `screenshots`, `titlescreens`, `marquees`, `videos`, `manuals`, etc., cada uno con el nombre de la ROM, como los busca ES-DE.
- Un `gamelist.xml` en el destino se sustituye cuando algo ha cambiado.
- También `snap`, `title` y `thumb` del `gamelist.xml` van como medios; el `gamelist.xml` del destino nunca nombra un archivo que falte allí.
- **Solo las subcarpetas que prevé el sistema de destino:** las subcarpetas en la carpeta de plataforma del destino las crea la propia exportación (`Media`, `Imgs`, el catálogo de muOS). Una colección en una subcarpeta que no tiene entrada en el `gamelist.xml` (por ejemplo `nes/HACKS` en una copia maestra más antigua) no se copia, con y sin perfil; la prueba la nombra. Un juego que es él mismo una carpeta (DOS `Game.pc`, varios discos) sí se copia. Un perfil tampoco cuenta esas subcarpetas como archivos acompañantes de su plataforma.
- No se copian las carpetas DAT de un gestor de ROM (`clrmamepro`, `dat`, `dats`) ni ningún `gamelist.xml` de subcarpetas; ES-DE no los lee allí y avisa en cada inicio.
- **Archivos de emuladores** (partidas guardadas como `.srm` y `.state`, `.nv`, `.hi`, `.cfg`, los `.fs` de FinalBurn, todo en carpetas como `cfg`, `hi`, `nvram`, `saves`, `ppsspp` o `SAVEDATA`) nunca se copian, con y sin perfil: vienen de una colección, no del dispositivo. Los del dispositivo se quedan en el destino; una exportación nunca los sobrescribe ni los borra.
- **Extensiones que el destino no inicia:** ES-DE (Anbernic Android) inicia por sistema solo ciertas extensiones y se salta los demás juegos con el mensaje `extension is not configured in es_systems.xml`; OpenBOR por ejemplo solo como `.openbor`, no como `.pak`. Esos juegos se quedan fuera de la exportación para Anbernic Android, con su entrada en el `gamelist.xml` y sus medios; la pregunta antes de exportar los nombra. La lista viene del `es_systems.xml` de ES-DE para Android. Para Knulli/Batocera y Anbernic Linux no se comprueba nada.
- **Archivos BIOS** como `neogeo.zip` o `pgm.zip` van siempre con un perfil de destino en cuanto toma un juego de su carpeta, pida lo que pida el perfil (metadatos, estrellas, género); no cuentan como juegos.
- **Los sets padre de clones arcade** también se copian: un clon como `mspacman.zip` no arranca sin su set padre (`puckman.zip`). Si un perfil toma un clon, se lleva su set padre de la misma carpeta, aunque las condiciones o el tamaño del perfil lo dejarían fuera; uno bloqueado con `x` sigue bloqueado. Qué set es clon de cuál está en los archivos DAT (clrmamepro, Logiqx XML) de las carpetas arcade de la copia maestra, por ejemplo `mame/clrmamepro/mame2003/mame2003.dat`; si distintas versiones de MAME nombran padres distintos, vale el que está en la carpeta. La pregunta antes de exportar dice cuántos sets padre se copian así, y nombra los clones tomados cuyo set padre no está en la copia maestra: probablemente no arrancan.
- Siempre copias reales, también en la misma unidad: un cambio en un archivo del destino nunca llega a la copia maestra.
- Otra exportación a la misma carpeta copia solo lo nuevo o lo que ha cambiado (tamaño u hora). Los archivos del destino que la exportación no nombra se quedan donde están.


**Unir plataformas.** Si la misma plataforma está en dos carpetas, por ejemplo `A2600` y `atari2600` o `famicom` y `nes`, `j` planifica que pasen a una en la copia maestra: `j` (o `Unir...`) sobre la plataforma que pasa a la otra, luego `j` sobre el destino; `Esc` cancela. En la colección no se mueve, elimina ni renombra nada; `j` sobre la plataforma que pasa a la otra deshace la unión.

- Desde entonces ambas son una plataforma: el resumen muestra una fila con los números de ambas carpetas y, sangrada debajo, la carpeta que pasa a la otra. `Intro` sobre cualquiera de las dos las abre juntas en una lista.
- Las reglas comparan ambas carpetas: si el mismo archivo está en las dos, se marca la copia de la carpeta que pasa a la otra. Si un archivo tiene el mismo nombre pero otro contenido, cuenta como `Zelda (USA) [famicom].nes` y empata con el otro. En la lista los archivos de la carpeta que pasa a la otra llevan su nombre entre corchetes detrás, por ejemplo `Zelda (USA).nes  [famicom]`.
- `k`, `x`, `e` y `n` valen para el archivo en su propia carpeta; se mantienen aunque deshagas la unión.
- En la copia maestra ambas acaban en una carpeta con el nombre estándar del destino y un `gamelist.xml` común. Un archivo que ambas carpetas conservan recibe, del lado de la carpeta que pasa a la otra, el nombre de la carpeta: `Zelda (USA) [famicom].nes`. De una copia marcada del mismo archivo la entrada toma la información y los archivos multimedia que faltan; de favorito, tiempo de juego y número de partidas vale el valor mayor.
- Valen los ajustes propios del destino.

**Números de lista.** Algunas colecciones numeran sus juegos de forma correlativa, también directamente en la carpeta de la plataforma: R36Ultra `nes` tiene de `001 Super Mario Bros.nes` a `500 Shatterhand.nes` entre unos 7.000 archivos sin número. Esos números desaparecen en la copia maestra, en la carpeta de la plataforma igual que en la subcarpeta, si se cumplen tres condiciones: al menos 15 archivos llevan delante un número con la misma cantidad de cifras (de `001` a `500`), ningún número aparece dos veces, y los números cubren al menos el 90 % de su intervalo; de vez en cuando puede faltar uno (R36Ultra `nes`: 497 de 500). Los demás números se quedan: `3-D WorldRunner`, `3 in 1 Supergun` o `1942` no forman parte de la serie. En las carpetas arcade se queda todo número, allí es el nombre del set. También el nombre en el `gamelist.xml` pierde un número que el nombre del archivo en la copia maestra ya no tiene: `001 Super Mario Bros` pasa a ser `Super Mario Bros`. Un nombre que cambiaste con `e` el programa lo deja como está. Las carpetas numeradas pequeñas (menos de 15 archivos) conservan sus números; si hace falta, renómbralos a mano (ver **Renombrar archivos**).

**Archivos de lista de juegos.** Un `.cue`, `.gdi` o `.m3u` nombra los demás archivos de un juego (`track01.bin`); el programa lo lee para que esos archivos vayan con el juego. Solo lo lee si tiene como mucho 1 MB y contiene texto. Uno mayor es una imagen con la extensión equivocada (por ejemplo un `Daytona USA (USA).gdi` de 770 MB): no nombra archivos y se copia como cualquier otro archivo.

**Colecciones en subcarpetas.** Algunas carpetas de plataforma contienen subcarpetas con una colección de juegos propia, como `famicom/# PT-BR #` (juegos traducidos) o `famicom/top100` (`001 - Super Mario Bros. 3 (USA).zip` …). Cuenta como tal una subcarpeta con al menos dos juegos distintos y solo ROM dentro, del tipo que sean: `gb/Featured Games` con archivos `.gb` lo es, aunque `gb` misma solo contenga ZIP. Las carpetas de medios como `images`, las carpetas de juego como `Game.pc`, un juego en varios discos, las carpetas con archivos de programa (`.exe`, `.dat`, `.hi`, `.nv` …) y las carpetas de un emulador como `hi`, `nvram`, `cfg`, `saves` o `snap` no cuentan; estas últimas tampoco entran en la copia maestra. Los ajustes de un emulador para toda la carpeta (`sfc.cfg` y `smc.cfg` en `sfc/Featured Games`) y las partidas guardadas junto a las ROM (`.srm`, `.rtc` en `gbc/Featured Games`, un `.srm` en `nes/HACKS`) no molestan: la subcarpeta cuenta igualmente como colección, y estos archivos no pasan a la plataforma al integrarla. Una subcarpeta que solo contiene carpetas por letra (de `A` a `Z`, `0-9`, `#`) cuenta como una colección con los juegos de todas las letras, por ejemplo `gb/GB official game ROM complete works/A/…`.

- El resumen las muestra sangradas bajo su plataforma, al principio con `(no integrada)`, en amarillo y cursiva para que se vean. Así se quedan fuera de la copia maestra hasta que las integres expresamente. Solo se analizan al integrarlas; pero la columna `Archivos` ya muestra antes cuántos archivos de juego contienen (`sfc/GAMES` con 3.406), e `Intro` muestra sus archivos de juego por nombre sin integrar nada: un `✓` delante de cada archivo cuyo nombre ya tiene la plataforma (en `mame/# MK #` los tres).
- `j` sobre una subcarpeta así la integra en su plataforma y la analiza enseguida; la fila muestra entonces `top100  → famicom`. Un segundo `j` la vuelve a dejar fuera. Integrada significa: sus juegos pasan a la plataforma, no a una subcarpeta propia de la copia maestra; las reglas conservan una versión por juego a través de todas las carpetas, así de una subcarpeta solo se añaden los juegos que la plataforma no tiene ya en mejor versión. Si la propia plataforma entra en otra (`sfc` en `snes`), la fila nombra también su carpeta: `sfc/Featured Games  → snes` junto a `Featured Games  → snes` de `snes`; ambas se pueden integrar por separado. `Intro` sobre una subcarpeta integrada abre la plataforma; `n`, `t` y `F2` no valen para subcarpetas.
- Una subcarpeta que lleva el nombre de un emulador (`fba`, `fbneo`, `mame2003-plus` y similares) entra sola en su plataforma si contiene ROM. Si solo contiene partidas guardadas, NVRAM y ajustes del emulador (`aburner.fs`, `sf2.nv`), se queda fuera; `j` decide como en cualquier otra subcarpeta.
- Una subcarpeta que se llama como su plataforma, solo escrita de otra forma (como `mame/MAME` o `gb/GB`, tras mover una carpeta dentro de la otra), no es una colección propia: se une sola a su plataforma. La plataforma muestra entonces `sin analizar` hasta que la abras o la analices con `r`. `j` la saca, y queda fuera hasta que un nuevo `j` la integre de nuevo.
- Una vez integrada, sus juegos se analizan junto con los de la plataforma, como con `j` entre dos plataformas: el mismo archivo en la subcarpeta y en la plataforma se marca en la subcarpeta. En la copia maestra acaban planos en la carpeta de la plataforma, sin la subcarpeta y sin carpetas por letra; si la plataforma misma se une a otra, sus subcarpetas van con ella. Las subcarpetas con solo archivos de acompañamiento como `backup/gamelist.xml` o registros no entran en la copia maestra.
- Si los archivos de una subcarpeta están numerados de forma correlativa, el número desaparece en la copia maestra: `001 - Super Mario Bros. 3 (USA).zip` pasa a ser `Super Mario Bros. 3 (USA).zip`, y al comparar no cuenta. Si no, se queda, como en `1943 - The Battle of Midway (U) (PT-BR).zip`. Cuándo una numeración cuenta como correlativa está en **Números de lista** más abajo.

**Completar desde otra colección.** Una colección que incluyes en `Colecciones...` como «Solo información y medios» (ver abajo), por ejemplo una segunda colección o un antiguo conjunto ya scrapeado, completa por sí sola en cada `F12` lo que falta aquí. Solo se lee, nunca se modifica. El botón `Completar...` y la tecla `i` para un completado único ya no existen; lo que dio un completado único anterior se queda. Así asigna el completado:

- Las **plataformas** van juntas si sus carpetas se llaman igual (mayúsculas y minúsculas no cuentan) o llevan otros nombres habituales del mismo sistema, por ejemplo `genesis` y `megadrive`, `a2600` y `atari2600`, `tg16` y `pcengine`. Una carpeta de la otra colección completa también las carpetas propias que con `j` o `v` entran en su pareja: `psp` de la otra colección rellena así también `pspminis` y `psp/PSP-`. Cada carpeta propia toma de una sola carpeta de la otra colección, primero de la del mismo nombre. La pregunta nombra las carpetas sin pareja.
- Los **juegos** van juntos, en este orden: 1. mismo contenido (suma de comprobación; en un ZIP más de la mitad de sus archivos debe estar en exactamente un juego de la otra colección, porque los juegos arcade de la misma placa comparten chips, como las mismas PROM en Pac-Man, Ms. Pac-Man y Pengo; un solo archivo que comparten dos juegos de tu colección, como la misma pista de audio en `Crazy Taxi 2.A1.bin` y `Dead or Alive 2 (USA).A1.bin`, no cuenta por su contenido, solo por su nombre; tampoco uno que en la otra colección está en juegos distintos, aunque las copias del mismo juego allí sí; solo se leen archivos de tamaño adecuado; las sumas de los archivos propios que el análisis aún no conocía las guarda la base de datos, otra ejecución no las vuelve a leer), 2. mismo nombre de archivo, 3. el mismo juego en la misma región, según la misma comparación de nombres que las reglas (`Pac-Man (USA)` = `PacMan (USA) (Namco)`), pero solo si encaja exactamente una entrada. Otra región (`Contra (Japan)` para `Contra (USA)`) no vale. Una entrada sin ROM en la otra carpeta puede encajar igualmente por su nombre (pasos 2 y 3).
- Solo se **rellenan** los campos vacíos: nombre, nombre de orden, descripción, valoración, fecha, desarrollador, editor, género, número de género, jugadores, región, idiomas, para niños. Solo en la descripción gana la más larga: si la de la otra colección es más larga que la tuya, sustituye a la tuya; Deshacer devuelve la tuya. Los campos que cambiaste a mano (`✎`) se quedan. Favorito, oculto, tiempo de juego, número de partidas y última partida nunca se toman: describen cómo se jugó en otro lugar.
- **Archivos multimedia** (imágenes, vídeos, manuales) se anotan si la ROM de aquí aún no tiene ninguno de esa categoría, ni siquiera por la comparación de nombres. En la otra carpeta cuentan también los archivos a los que su `gamelist.xml` no remite, si el nombre coincide exactamente o por la comparación de nombres (entonces solo mismo juego, mismos paréntesis, exactamente una coincidencia); la prueba los cuenta aparte. No se copia nada: la base de datos anota dónde está el archivo en la otra colección, y solo la copia maestra lo copia (a `images`, `videos` o `manuals`). Si la otra colección no está accesible entonces (por ejemplo una unidad que falta), la pregunta de la copia maestra nombra los archivos que faltan; un nuevo escaneo no los olvida.
- En la **vista del juego** los campos tomados llevan un `⇐`, y una línea indica de dónde vienen. Una nueva importación del propio `gamelist.xml` los deja como están mientras no tenga un valor para ese campo; si lo tiene, vale ese.
- **Carpetas arcade entre sí:** `F12` hace que las carpetas arcade de tu colección se completen entre sí, por sí solo y solo si sus archivos o información han cambiado desde la última vez (`mame`, `fbneo`, `neogeo`, `cps1` …, todo lo que el resumen lista bajo Arcade): el mismo juego está a menudo en varias, y lo que una sabe a la otra le falta. Van juntos los archivos del mismo nombre cuyo contenido coincide en más de la mitad; para ello no se lee nada, las sumas de comprobación ya están en la base de datos. Si hay varias parejas, da la de la descripción más larga, luego la de más campos y medios. Valen las mismas reglas de arriba (campos vacíos, la descripción más larga). La pregunta de `F12` lo nombra: `Completado desde las propias carpetas arcade entre sí: 12 juego(s) …`.
- Ambas colecciones quedan como están.

Para el origen de los campos la base de datos recibe una columna nueva (versión 6); las versiones anteriores del programa ya no la abren después.

**Incluir más colecciones.** `Colecciones...` en el resumen toma de otra colección también sus juegos (`Completa`) o solo información y medios. Un nuevo paquete de ROM en el NAS pasa así a formar parte de tu colección sin copiarlo: solo en la base de datos, ambas carpetas solo se leen. Solo la copia maestra toma de todas las colecciones el mejor juego.

- **Añadir:** elige la carpeta con la selección de carpetas habitual del programa y da un nombre corto (se propone el nombre de la carpeta, por ejemplo `Paket2`). La carpeta debe estar fuera de la propia colección y de su game repository; un game repository propio de la otra colección no se tiene en cuenta.
- **Resumen:** sus carpetas se analizan como las propias y entran solas en la carpeta del mismo sistema; sangradas debajo aparecen como `Paket2: SFC`. Un sistema que solo tiene la colección incluida aparece como fila propia y se añade sin preguntar. Los nombres de carpeta de cada colección se leen por separado (`SFC`, `FC` del firmware de serie igual que `snes`, `nes`).
- **Duplicados:** valen tus reglas (región, versión, `delete_tags`) en todas las colecciones. Si no ven diferencia, gana la propia colección, luego las incluidas en su orden. En la vista del juego un archivo de una colección incluida aparece como `Zelda (USA).sfc  [Paket2: SFC]`.
- **Copia maestra:** si gana un archivo de la colección incluida, se lleva la información de la propia, según las reglas del completado: se rellenan los campos vacíos, gana la descripción más larga, gana lo cambiado a mano (✎). Si conservas (con `k`) dos archivos distintos con el mismo nombre, el de la colección incluida recibe además su nombre: `Zelda (USA) [Paket2].sfc`. Una carpeta que marcaste con `n` como «sin juegos» (`bios`, `bezels`) entra entera en la copia maestra como en la propia colección, con su propio nombre: `Paket2: bios` acaba en `bios`, y un archivo que también tiene la propia carpeta `bios` sigue siendo el propio.
- **No accesible** (NAS apagado, falta la unidad): sus carpetas desaparecen del resumen, pero no se olvida nada, y `F12` deja sus juegos en la copia maestra; la pregunta antes de `F12` nombra la colección.
- **Mayúsculas y minúsculas:** las carpetas de una colección incluida que solo se diferencian en eso (`MAME` y `mame` en el NAS) se quedan fuera hasta que se corrijan en el NAS; el aviso del resumen las nombra.
- **Quitar:** `Colecciones...` → `Quitar`, nombre corto, pregunta. Sus plataformas salen de la base de datos, el siguiente `F12` saca sus juegos de la copia maestra; donde entonces vuelve a ganar un juego propio, este tiene su información. En la carpeta misma no cambia nada.
- **Solo información y medios:** tras el nombre corto el programa pregunta qué debe aportar la colección: `Completa` (también sus juegos, como arriba) o `Solo información y medios`. Una colección solo para información, por ejemplo un antiguo conjunto ya scrapeado como `Combined_R1.1` o la copia maestra guardada, no aporta juegos ni filas en el resumen. Según las reglas del completado (arriba) rellena los campos vacíos, gana la descripción más larga, se añaden medios, lo cambiado a mano se queda. Lo hace `F12` por sí solo antes de planificar, pero solo si desde la última vez ha cambiado un `gamelist.xml` de la colección o los archivos de la propia colección; si no, solo cuesta una mirada a las carpetas. La pregunta de `F12` dice cuántos juegos recibieron algo (`Completado desde R11: 12 juego(s) …`). La lista en `Colecciones...` la muestra con `(solo información y medios)`. Para ella, `Quitar` pregunta si se queda lo que rellenó (`Conservar`: las descripciones y los medios guardados se quedan, su carpeta puede desaparecer después) o si se deshace (`Deshacer`).
- **Guardar los medios tomados:** los medios que el completado (una colección «Solo información y medios» o un completado único anterior) toma de otra colección, `F12` los copia tras escribir la copia maestra en el game repository, en la carpeta `Donor Media` (debajo, la ruta sin unidad, por ejemplo `Donor Media\Software\ArcadeImages\Sicherung\Golden Copy\nes\Media\…`). La pregunta de `F12` dice cuántos son, el mensaje posterior cuántos se guardaron. La copia maestra no se reescribe para ello y sigue actualizada. Después el programa ya no necesita la otra colección; puede desaparecer. `Quitar` con `Deshacer` borra también sus medios guardados. La primera ejecución puede tardar con muchas imágenes y vídeos y necesita el espacio correspondiente; la base de datos se escribe en bloques de 500 medios, una interrupción repite como mucho un bloque.
- **Carpetas solo con medios:** si una carpeta de sistema de la otra colección no tiene `gamelist.xml` pero sí subcarpetas, como la caché de un scraper (Skraper: `downloaded_images` con `Contra (USA)-boxart.png`, `-video.mp4` …, `manuals` con `Contra (USA)_(us).pdf`), el completado asigna sus medios a los juegos propios por el nombre: exactamente o de forma estricta según la comparación de nombres de las reglas, solo tipos que un juego aún no tiene. Los manuales (PDF) se añaden como tipo `manual`. Si algo ha cambiado, `F12` lo reconoce por la hora de las subcarpetas.
- **Versión de terminal:** el mismo botón `Colecciones...`; la carpeta la eliges en la selección de carpetas, el nombre corto lo escribes.

Las colecciones las recuerda la base de datos en una tabla nueva (versión 15, con el tipo de colección versión 16, con los medios guardados versión 17, con el estado del cruce arcade versión 18); las versiones más antiguas del programa ya no la abren después.

**Progreso.** `F12` para todas las plataformas y el completado trabajan en segundo plano: la línea de abajo muestra lo que está pasando (por ejemplo al completar `Leyendo psx: 131 de 131 entradas`, luego `Comparando contenido en psx: 47 de 131 archivos`; al limpiar primero `Planificando la copia maestra: psx (3 de 40)`, luego `Comparando con la copia maestra: 40000 de 108000 archivos`, luego `Actualizando la copia maestra: 120 de 900 archivos`; para la planificación (si un medio está, cuánto ocupa un archivo) y la comparación el programa lee tamaño y fecha carpeta por carpeta, en una unidad de red mucho más rápido que archivo por archivo; con imágenes de CD en una unidad de red esta comparación puede durar muchos minutos la primera vez), al lado una barra de progreso. Al escribir la copia maestra y al exportar, tras los primeros 20 segundos aparece también cuánto falta aproximadamente (`…, quedan unos 2 h 10 min`); se calcula a partir de los bytes ya escritos y del tiempo empleado, no del número de archivos, porque una imagen de CD es cien veces más grande que una ROM de NES. Durante `Analizar todo`, la copia maestra, la exportación y el completado una línea roja arriba dice que puede tardar desde algunos minutos hasta horas, igual que mientras `j` integra y analiza una subcarpeta. Si mientras tanto pulsas una tecla del resumen (como `n`, `j`, `F12`), una línea amarilla dice durante unos segundos que solo actúa cuando el trabajo termine; en la versión de terminal el mismo mensaje aparece abajo a la derecha. La ventana sigue siendo usable, pero el resumen está bloqueado. Mientras se escriben archivos, la ventana no se puede cerrar; la línea de abajo dice entonces `Espera`. En la versión de terminal la barra está bajo la línea de estado del resumen. Si vuelves de una plataforma con `Esc` o `Resumen`, el programa recalcula solo esa plataforma, con las carpetas que le pertenecen; las demás filas se quedan como estaban (en un NAS con 390 carpetas un segundo en vez de 20). Si para las demás ha cambiado algo en la unidad, el resumen lo muestra en la siguiente carga completa, por ejemplo tras `Analizar todo`, `F12` o al abrir la colección. También la carga completa del resumen lee las carpetas de plataforma en paralelo en vez de una tras otra, en segundo plano; la ventana sigue dibujándose, pero durante esos segundos no acepta teclas ni clics. Mientras tanto una línea azul arriba muestra `Leyendo el resumen de la base de datos …` y abajo una barra en marcha; en la versión de terminal el texto está en la línea de estado al arrancar. Así ya no aparece como «No responde», blanca o encogida.

**Carpetas sin juegos.** Una carpeta como `bios` o `saves` no contiene juegos. `n` marca la carpeta resaltada como `sin juegos`: no se analiza (tampoco con `Analizar todo` ni `--scan-all`) ni se abre, no cuenta en el total, y `Ocultar vacías` la oculta; si el interruptor está activado, tras `n` la línea de estado dice que la carpeta ahora está oculta y que `h` la muestra. Si la carpeta entraba en otra (por ejemplo `sms` en `mastersystem`), deja esa unión. Lo que la base de datos sabía de ella se borra. Una carpeta `sin juegos` entra entera en la copia maestra, tal como está (`bios`, `bezels`). Lo mismo vale para una carpeta con juegos de laserdisc para Daphne (`daphne`): allí un juego es una carpeta `ace.daphne` con su ROM en `roms/ace.zip`, y el `gamelist.xml` nombra las carpetas `.daphne`. Entra en la copia maestra con `roms/`, las carpetas de medios y el `gamelist.xml`; su página cuenta cada carpeta `.daphne` como un juego, y la exportación se lleva las entradas. Si no debe entrar en absoluto, por ejemplo una carpeta con programas (`kodi`, `teamzt`) o una colección por género de muchos sistemas (`shmups`), pulsa `n` una segunda vez: el estado pasa a ser `excluida`, la carpeta se queda fuera de la copia maestra, y el siguiente `F12` quita lo que uno anterior copió de ella. Un tercer `n` la convierte de nuevo en una carpeta normal; queda entonces `sin analizar` y puede volver a entrar en una unión. Un botón para ello no existe, a propósito. Una carpeta `excluida` aparece en amarillo y cursiva, como una subcarpeta no integrada.

**Repartir carpetas mixtas.** Una colección por género o por serie como `Retropie32: shmups` o `Retropie32: collections` contiene juegos de muchos sistemas. `j` sobre una carpeta sin sistema conocido mira a qué plataformas pertenecen sus juegos; en un NAS tarda unos segundos, porque para ello el programa mira dentro de los ZIP. Si hay juegos que pertenecen a una plataforma, pregunta si debe repartirlos y antes da las cifras: cuántos juegos van a dónde (por ejemplo `pcengine 41, megadrive 29, snes 24`), cuántos archivos se quedan fuera y por qué (`set arcade 312, imagen de CD 13, .bin 3`) y dónde estará la lista de los archivos no asignados. Si no, `j` elige como siempre la primera carpeta de una unión.
- La plataforma se reconoce por la extensión del archivo, en un ZIP por la extensión del archivo de juego que contiene; el ZIP entero va entonces sin cambios a la carpeta. La base es una tabla de todas las consolas y ordenadores domésticos según RetroPie y ES-DE ([tabla de extensiones](docs/extensions-table.md), en inglés): extensiones que usa un solo sistema (`.gba`, `.nds`, `.a26`, `.d64`, `.adf` …) y las que una consola usa de por sí y otras solo a través de un emulador común (`.sms` Master System, `.md` y `.smd` Mega Drive, `.nes` NES, `.pce` PC Engine).
- Una subcarpeta que lleva el nombre de una plataforma o de un emulador (`neogeo`, `fba`, `mame2003`) le da sus ZIP y los archivos de esa plataforma. Las carpetas de medios (`downloaded_images`, `snap`, `wheel`) y las partidas guardadas (`.srm`, `.hi`, `.nv`, `.fs`) no cuentan.
- Se queda fuera lo que no se puede asignar con claridad: `.bin`, imágenes de CD (`.chd`, `.cue`, `.iso`, `.img`, `.pbp`), extensiones de varios sistemas (`.rom`, `.dsk` …) y sets arcade (ZIP con muchos archivos de chips; no se ve para qué sistema son).
- Una subcarpeta de una carpeta sin sistema cuyos archivos no se pueden asignar todos (`collections/pacman` solo con sets de MAME) aparece en gris y cursiva con el aviso `pacman  (asignación imposible, ver No repartidos.txt)` y el estado `excluida`. `j` solo la integraría en la carpeta sin sistema, que ninguna exportación toma; por eso en ella no se puede cambiar nada: `j`, `Intro` y las demás teclas solo nombran el motivo y la lista. Sus archivos están en la lista de los archivos no repartidos, aunque la carpeta de encima no esté repartida. Arriba en esa lista dice qué hacer: mover a mano los archivos en la colección a la carpeta de la plataforma correcta (los sets arcade de MAME por ejemplo a `mame`) y analizar esa plataforma; el programa mismo no mueve nada.
- Tras `Sí` la carpeta misma pasa a `excluida`, y por cada plataforma aparece una carpeta con solo sus archivos, por ejemplo `Retropie32: shmups [pcengine]`. Entra sola en la carpeta de esa plataforma, como una subcarpeta integrada; allí las reglas deciden como siempre sobre los duplicados. Si la copia maestra aún no tiene carpeta para una plataforma (por ejemplo `x68000`), la nueva carpeta pasa a ser ella misma esa plataforma. En la copia maestra los juegos acaban planos en la carpeta de la plataforma, también desde subcarpetas (`megaman/Mega Man.nes` pasa a ser `nes/Mega Man.nes`). `Analizar todo` o `F12` analizan las carpetas nuevas.
- Lo que se queda fuera está en el game repository en `No repartidos.txt`, por línea la ruta completa, el motivo y, donde se sabe, la posible plataforma; así se puede copiar a mano a las carpetas adecuadas. El archivo vale para todas las carpetas repartidas juntas y se reescribe en cada reparto.
- `j` sobre una carpeta repartida pregunta si se deshace el reparto. Entonces desaparecen las carpetas por plataforma, y la carpeta recupera su estado anterior.

**Los cambios a mano** (`k`/`x`) están enseguida en la base de datos en una colección; `Esc` para volver al resumen, otra carpeta o cerrar ya no preguntan por eso si se descartan. Solo con una carpeta suelta sin colección el programa sigue preguntando. Se conservan, también tras cerrar, hasta que ejecutes o vuelvas a analizar la plataforma. Un archivo conservado con `k` se sigue conservando después: tras ejecutar ya no cuenta como cambio pendiente, pierde el fondo marrón y lleva la nota `Conservado a mano (se queda hasta x)`, también tras un nuevo análisis y cuando la ejecución quitó el número delante de su nombre. Solo `x` lo devuelve a las reglas. Si un archivo cambia, su cambio a mano se descarta.

**Ajustes para una plataforma.** Con una plataforma abierta, los ajustes muestran arriba `Ajustes generales` o `Ajustes específicos de NES`. Con la opción específica, la prioridad, las palabras de borrado y la elección entre archivo normal y ZIP valen solo para esta plataforma; se guardan en la base de datos, y `redundanz_config.json` sigue siendo el estándar para todas las demás. Unos ajustes específicos nuevos empiezan con los valores estándar; volver a `Ajustes generales` los descarta. La línea bajo el título de los ajustes indica dónde se guardan: `redundanz_config.json` o, con la opción específica, la base de datos de la colección (el idioma sigue en `redundanz_config.json`). El idioma vale siempre para todo. En el resumen, esas plataformas llevan un `*` tras el nombre.

**Sin ventana**, `--scan-all` analiza todas las plataformas, por ejemplo de noche:

```powershell
python rom_cleanup_workbench.py "D:\Game-Repository" --scan-all
```

Puedes indicar el repositorio de juegos o la carpeta `roms`, si está en el repositorio de juegos. Si la colección está en otro lugar, indica el repositorio de juegos. Si una carpeta `roms` aún no tiene repositorio de juegos, `--scan-all` lo dice y no hace nada; se crea en la ventana o en la versión para terminal. Con `--deep-scan` se vuelve a leer cada archivo (escaneo profundo). Así nunca se elimina nada.

## Ventana de análisis

Como los archivos ZIP se tienen que descomprimir para obtener el tamaño, la suma SHA-256 y el nombre de su contenido, tras elegir una carpeta puede pasar un momento hasta que se muestren los resultados.

La fila verde de arriba muestra a la izquierda `Rom Cleanup Workbench` y a la derecha la carpeta; debajo aparece en verde `Plataforma:` con el nombre de la carpeta abierta en negrita, seguido de `*` como en la vista general si la plataforma tiene ajustes propios; luego viene una línea vacía. A la derecha están las teclas principales de la vista, en la lista `x Eliminar`, `k Conservar`, `Enter Info del juego`, `F12 Realizar la limpieza` y `F1 / ? Ayuda: más teclas`, en la vista general `Enter Abrir`, `r Analizar`, `a Analizar todo`, `F1 / ? Ayuda: más teclas` y detrás `F12 Limpiar todo`. `F1` o `?` muestra en lugar de la lista todas las teclas, ordenadas por tema; `Esc`, `F1` o `?` las cierra de nuevo. En la vista general ambas muestran las teclas de la vista general y debajo, en `Bueno saber`, qué significan los estados, el análisis y el análisis profundo. La prioridad vigente la muestran los ajustes. En la vista general la palabra `Colección` también está en verde. La penúltima fila verde muestra el estado, durante el análisis por ejemplo `Analizando: 120 de 2007 archivos`. Mientras tanto aparece también una barra de progreso en el centro. La ventana muestra también los errores, por ejemplo en la configuración, y mientras el análisis falle no se puede eliminar nada. Al eliminar, la barra de progreso aparece en el centro y la fila verde muestra por ejemplo `Eliminando: 120 de 500 archivos`; la ventana no acepta entradas hasta que termina la eliminación. Después comunica el resultado y quita de la lista los archivos eliminados sin volver a analizar la carpeta; los archivos que no se pudieron eliminar siguen marcados. `F5` vuelve a analizar la carpeta si lo quieres. Abajo a la derecha están `Ajustes...`, en una plataforma de la colección `Resumen` (en la vista general `Carpeta...`) y `Analizar de nuevo`; la copia maestra la creas en el resumen con `Copia maestra...`. No hay botón para cerrar: `Esc` o `q` lleva de una plataforma a la vista general, una segunda vez cierra el programa (igual que la `X` de la ventana).

Si en toda la carpeta no hay nada marcado y ningún archivo es sospechoso de ser un archivo de estado o partida guardada, `Nada que hacer.` parpadea en el centro de la ventana.

Los tres botones de opción deciden lo que muestra la lista:

- `Para eliminar`: los juegos de los que se eliminan archivos y queda al menos uno (predeterminado en el primer inicio). Los juegos de los que no quedaría nada solo están en `Eliminados por completo`; la limpieza elimina igualmente sus archivos marcados, y la fila de estado los cuenta. En un juego problemático, su fila de título indica los motivos en la columna `Nota`, por ejemplo `Distintas grafías del nombre`; la fila de estado cuenta los juegos problemáticos de la vista.
- `Eliminados por completo`: los juegos de los que no quedaría ningún archivo, casi siempre porque las palabras para eliminar afectan a todos sus archivos (por ejemplo `Ikaruga (Japan).cdi` con la palabra para eliminar `Japan`). Vale la pena comprobar si las palabras para eliminar abarcan demasiado. La confirmación nombra estos juegos por separado: los eliminados por palabras para eliminar, como se pidió, y los demás.
- `Todos los juegos`: todos los juegos, por ejemplo para repasar la información de los juegos u ordenarlos por género. Sus archivos se pueden marcar entonces también con `x`, y aparecen además los casos problemáticos sin archivo marcado, como un ZIP ilegible.

**Solo nombres de juegos.** El interruptor `Solo nombres de juegos` (en la ventana junto a las vistas, en el terminal a la derecha del campo de filtro) o `z` pliega la lista a las filas con los nombres de los juegos, sin líneas de separación: así ves de un vistazo qué juegos tiene la plataforma, con valoración, jugadores y año en sus columnas. El filtro, las vistas y el orden por género siguen valiendo. `Tab` salta de un juego a otro, `Enter` muestra la vista del juego del archivo conservado. `x` y `k` solo actúan sobre archivos; en la ventana, un doble clic o la flecha derecha despliega un solo juego. Un segundo `z` vuelve a mostrar los archivos; la elección queda guardada.

La ventana recuerda la última vista elegida y los archivos de estado o partidas guardadas confirmados (regla 9) en `rom_cleanup_workbench_settings.json` junto al programa.

| Tecla | Efecto |
| --- | --- |
| Flechas | elige una fila, con Mayús varias (por ejemplo todos los discos de un juego) |
| `Tab` / `Mayús+Tab` | va al juego siguiente / anterior; se elige el primer archivo del juego |
| `x` | marca el archivo para eliminar; pasa al final de su juego |
| `k` | conserva el archivo; pasa al lugar que le dan las reglas |
| `1` `2` `3` | las vistas `Para eliminar`, `Eliminados por completo`, `Todos los juegos` |
| `z` | mostrar solo los nombres de los juegos o de nuevo los archivos (como el interruptor `Solo nombres de juegos`) |
| `Ctrl` + rueda del ratón | agranda o reduce la letra (de 8 a 32 pt, vale hasta cerrar la ventana) |
| `s` | como el botón `Ajustes...`: muestra u oculta los ajustes de idioma, prioridad, palabras para eliminar y ZIP o archivo normal (consulta [Ajustes](#ajustes)) |
| `/` | va al campo de filtro |
| `F12` | como el botón `Copia maestra...` del resumen: crear o actualizar la copia maestra, tras una pregunta (ver [Crear la copia maestra](#la-colección-muchas-plataformas-y-la-base-de-datos)); en la colección no se elimina nada |
| `f` | en una plataforma solo un aviso: otro repositorio de juegos lo eliges en el resumen (`Esc`, luego `f`) |
| `r` o `F5` | analiza de nuevo, también vuelve a leer la configuración |
| `c` | muestra los créditos |
| `Enter` | en una plataforma de la colección: todo lo que se sabe del juego resaltado (también doble clic en la ventana); `Enter`, `Esc` o `q` cierra |
| `n` | en una plataforma de la colección: marca los archivos seleccionados como `no es un juego` (por ejemplo un archivo BIOS) o lo deshace |
| `g` | en una plataforma de la colección: el informe gamelist de la plataforma |
| `e` | en la vista del juego: editar la información del juego; `Ctrl+S` guarda, `Esc` vuelve |
| `F1` o `?` | muestra u oculta todas las teclas |
| `q` o `Esc` | cierra sin eliminar nada; en una plataforma de una colección ambas vuelven primero al resumen; tras cambios a mano el programa pregunta antes |

Unas líneas horizontales separan los juegos, y uno de cada dos juegos tiene fondo gris oscuro. La columna `Tamaño` muestra el tamaño de cada archivo en KB, redondeado hacia arriba como en el Explorador de Windows (`1.234 KB`); `?` significa que no se pudo leer el tamaño. El tamaño se lee durante el análisis. Los archivos conservados aparecen en negrita verde bajo `Conservar:`, los que se van a eliminar en rojo bajo `Marcado para eliminar`. La ventana muestra texto blanco en Lucida Sans Typewriter 11 pt sobre fondo negro. Si la fuente no está instalada, Windows elige en silencio una sustituta. Los archivos movidos a mano tienen fondo marrón y llevan la nota `A mano`; mientras la fila está elegida, aparece azul. Las notas del programa no cambian, aunque se refieran a un archivo que has movido.

`Eliminados por completo` oculta todos los juegos de los que queda algo, el filtro los juegos que no coinciden. **Sus archivos marcados tampoco llegan a la copia maestra.** Los juegos que cambiaste a mano siempre quedan visibles, salvo que el filtro los oculte.

### Filtro

El campo de filtro a la izquierda de la fila inferior limita la vista actual a los juegos con un nombre de archivo que contiene el patrón. Un juego se muestra completo si uno de sus archivos coincide. La lista se actualiza poco después de escribir; no se lee el contenido de los archivos.

- `*` representa cualquier número de caracteres, `?` exactamente uno. Todos los demás caracteres, incluidos `[` y `]`, cuentan literalmente, y no se distingue entre mayúsculas y minúsculas. Los espacios al principio y al final solo cuentan entre comillas: `" by "` encuentra `Mario by Mick` pero no `Moby Dick`; sin comillas `by` encuentra ambos.
- El patrón puede aparecer en cualquier parte del nombre: `Beta`, `*Beta*` y `Mario?2` encuentran todos también `Super Mario 2 (Beta).nes`. Por tanto, `S*` encuentra cualquier nombre que contenga una `S`, no solo los que empiezan por ella.
- `Intro`, `Tab` y la flecha abajo vuelven a la lista; `Esc` vacía el filtro y vuelve a la lista.
- Mientras el cursor está en el campo, las teclas solo escriben allí: `x`, `k`, `Enter`, `f`, `r`, `F5` y `Esc` no ejecutan sus funciones de la lista.
- El filtro sigue activo después de `F5`, después de eliminar y después de elegir otra carpeta. No se guarda.

**El filtro solo cambia la vista. Los archivos marcados que oculta el filtro tampoco llegan a la copia maestra.**

### Ajustes

El botón `Ajustes...` de la fila inferior, o `s`, muestra los cambios más frecuentes de `redundanz_config.json` en la ventana principal, en lugar de la lista de archivos. A la izquierda están las palabras para eliminar y debajo la prioridad, porque las palabras para eliminar deciden antes que la región; a la derecha el idioma de la interfaz, la elección entre archivo normal y archivo ZIP y los favoritos. `Guardar` o `Cancelar`, `Esc`, `Ctrl+E` u otro clic en `Ajustes...` devuelven la lista. En el resumen de la colección, `s` abre los ajustes generales para todas las plataformas; `Guardar` o `Cancelar` llevan de vuelta al resumen, y las reglas cambiadas vuelven a contar los estados de las plataformas. Mientras tanto, el filtro, las vistas, `Analizar de nuevo` y `Carpeta...` están bloqueados, y `x`, `k`, `Enter` y `F12` no hacen nada, para que nada cambie en la lista oculta.

- **Palabras para eliminar:** Establecen qué versiones de un juego se eliminan siempre. Separadas por comas, por ejemplo `Hack, Hacks`. Los archivos que las contienen se marcan para eliminar (regla 2).
- **Prioridad:** Establece qué versiones regionales tienen preferencia sobre las demás. La mejor región arriba; la información adicional como `Beta` o `Proto` va tras `none`, para que esos archivos queden al final (regla 6). Elige una entrada y muévela con `Subir` y `Bajar`, quítala con `Quitar` o con la tecla `Supr`, y añade una nueva con el campo bajo la lista y `Añadir` (o `Intro`).
- **Idioma de la interfaz:** Establece qué idioma habla el programa. Elige entre los seis idiomas. Un idioma nuevo se aplica a partir del próximo inicio del programa.
- **El mismo juego como archivo normal y como archivo ZIP:** Establece cuál de los dos se conserva cuando ambos son de la misma versión. `Conservar el archivo normal` (predeterminado) marca el archivo ZIP, `Conservar el archivo ZIP` marca los archivos normales (consulta [Archivos ZIP](#archivos-zip)).
- **¿Debe una marca de favorito o de jugado (gamelist.xml) anular la prioridad calculada?** `No, solo un aviso en la lista` (predeterminado) deja decidir a las reglas; un archivo que se va a eliminar y que según el `gamelist.xml` es favorito o tiene tiempo de juego recibe el aviso `Favorito o jugado – se borrará`. `Sí, conservarlos primero` conserva, dentro de un juego, el archivo favorito, si no el de más tiempo de juego; si las reglas habían conservado otro archivo único, este cede, y las partidas guardadas siguen al archivo conservado. Vale en general o por plataforma (`prefer_played` en la configuración).

`Guardar` escribe el archivo y vuelve a analizar la carpeta si la prioridad, las palabras o la elección entre archivo normal y archivo ZIP han cambiado; si has cambiado marcas a mano, el programa pregunta antes, porque esos cambios se pierden. Todas las demás entradas del archivo se quedan como están. Los valores incorrectos, como una lista de regiones vacía o la misma región dos veces, se notifican, no se escribe nada y los ajustes siguen abiertos. Si el archivo no se puede leer, los ajustes no se abren, para que no puedan sobrescribir entradas que no conocen. Con `--config`, los ajustes editan ese archivo; con `--priority`, para esta ejecución sigue valiendo la prioridad indicada allí.

Solo es problemático aquello en lo que algo puede perderse sin querer. Lo que piden las palabras para eliminar es deseado, y un archivo cuyo contenido está en un archivo conservado (`Contenido idéntico a …`) no se pierde. Un juego cuenta como problemático si

- no se conservaría ninguno de sus archivos sin que lo pidan las palabras para eliminar (un juego que desaparece del todo por palabras para eliminar o como partida guardada sin ROM aparece en `Eliminados por completo`, pero no es problemático),
- el contenido de un ZIP marcado no aparece en ningún otro sitio (`El contenido del juego difiere de la versión conservada`),
- un ZIP está dañado, cifrado o no es legible,
- un archivo se conserva como posible archivo de estado o partida guardada (regla 9),
- las reglas solo decidieron por un `Empate` y el archivo marcado tiene otro contenido,
- varios ZIP de la misma versión tienen contenido distinto,
- los nombres de archivo escriben el juego de forma distinta (`Title 1-2` y `Title 12`) y un archivo marcado de una grafía distinta a la de todos los conservados tiene otro contenido,
- un archivo marcado tiene un tipo de archivo distinto al de los conservados (`.nes` y `.sfc`) y su contenido no está en ningún archivo conservado.

Si una palabra para eliminar marca un archivo, este no hace problemático el juego en ninguno de estos casos.

La ventana usa `tkinter`, que forma parte de la instalación habitual de Python en Windows. Si falta, el programa lo notifica y no elimina nada.

## Después de la limpieza automática

Incluso después de la limpieza automática pueden quedar versiones redundantes de un juego. La forma más sencilla de encontrarlas es el filtro (tecla `/` y luego el nombre del juego). Después puedes marcar los archivos que aún hay que eliminar.

## Versión para terminal (Linux)

El mismo programa funciona también en un terminal de texto, por ejemplo por SSH (PuTTY, MobaXterm), en `tmux` o en la consola de Linux. Muestra la misma lista, aplica las mismas reglas y comparte con la ventana `redundanz_config.json`, `rom_cleanup_workbench_settings.json` y `translations.py`.

En Linux se inicia por sí sola cuando no hay pantalla gráfica (ni `DISPLAY` ni `WAYLAND_DISPLAY` están definidas, como por SSH). `--tui` la inicia en cualquier otro lugar, también en Windows; úsalo donde haya una pantalla gráfica pero quieras el terminal, por ejemplo en MobaXterm o en WSL.

Necesita [Textual](https://textual.textualize.io/) (probado con 8.2.8). Cómo instalarlo e iniciar el programa se describe en [Instalación](#instalación) y [Uso](#uso).

Sin Textual, el programa lo dice y no elimina nada. La pantalla tiene las filas de la ventana de arriba abajo: la fila verde del título con la carpeta (también en el resumen de la colección, como en cada página), la plataforma con las teclas principales, la lista, el campo de filtro con el interruptor `Solo nombres de juegos`, las tres vistas y la fila verde de estado. En la lista, cada juego empieza con su nombre en negrita, seguido de guiones hasta el borde derecho; un aviso como `Distintas grafías del nombre` aparece en esa fila. En un terminal estrecho, por ejemplo las 80 columnas de PuTTY, los nombres de archivo y los avisos largos pasan a la línea siguiente en su columna en lugar de salirse de la pantalla. `Nada que hacer.` parpadea con el parpadeo propio del terminal; en PuTTY puede que haya que activar antes el texto parpadeante. Las preguntas y los mensajes aparecen en un marco sobre la lista, con botones en el idioma del programa; `No` está preseleccionado.

A la derecha de la plataforma están las teclas principales; `F1` o `?` las muestra todas, ordenadas por tema. La ventana y la versión para terminal tienen las mismas teclas.

| Tecla | Efecto |
| --- | --- |
| Flechas | elige una fila, con Mayús varias |
| `Tab` / `Mayús+Tab` | juego siguiente / anterior; se elige su primer archivo |
| `x` / `k` | marca los archivos elegidos para eliminar / los conserva |
| `1` `2` `3` | las vistas `Para eliminar`, `Eliminados por completo`, `Todos los juegos` |
| `z` | mostrar solo los nombres de los juegos o de nuevo los archivos (como el interruptor `Solo nombres de juegos`) |
| `/` | va al campo de filtro |
| `F12` | crear o actualizar la copia maestra, tras una pregunta (como `Copia maestra...` en el resumen; desde una plataforma se pasa para ello al resumen) |
| `f` | en una plataforma solo un aviso: otro repositorio de juegos lo eliges en el resumen (`Esc`, luego `f`) |
| `s` | ajustes (en el resumen los generales para todas las plataformas; después de nuevo el resumen): `Mayús+Arriba`/`Mayús+Abajo` mueven una región, `Supr` la quita, `Ctrl+S` guarda, `Esc` cancela |
| `r` o `F5` | analiza de nuevo, también vuelve a leer la configuración |
| `c` | muestra los créditos |
| `Enter` | en una plataforma de la colección: todo lo que se sabe del juego resaltado (también doble clic en la ventana); `Enter`, `Esc` o `q` cierra |
| `n` | en una plataforma de la colección: marca los archivos seleccionados como `no es un juego` (por ejemplo un archivo BIOS) o lo deshace |
| `g` | en una plataforma de la colección: el informe gamelist de la plataforma |
| `e` | en la vista del juego: editar la información del juego; `Ctrl+S` guarda, `Esc` vuelve |
| `F1` o `?` | muestra u oculta todas las teclas (también `?`, porque algunos terminales reservan `F1` para su propia ayuda) |
| `q` o `Esc` | cierra sin eliminar nada; en una plataforma de una colección ambas vuelven primero al resumen; tras cambios a mano el programa pregunta antes |
| En una pregunta | `Izquierda`/`Derecha` eligen un botón, `Intro` lo pulsa, `Esc` responde `No`; una pregunta con líneas largas (una ruta, la prueba de una exportación) se hace más ancha, hasta 110 columnas y nunca más ancha que el terminal, y deja una columna de espacio antes de la barra de desplazamiento |

El ratón también funciona: un clic elige una fila, la rueda desplaza, y las vistas y los botones se pueden pulsar. Las letras escritas en un campo se quedan en el campo, aunque se escriban rápido o se peguen: una `x` en el filtro nunca marca un archivo.

**Colores y caracteres.** Con 256 colores o más, la versión para terminal usa los colores de la ventana, pero negro detrás de cada juego (sin rayas). Donde el terminal solo tiene 16 colores (`TERM=xterm`, `TERM=linux`), pasa a colores ANSI sencillos: selección azul, filas de título y de estado verdes, archivos conservados en verde y marcados en rojo, filas marrones con texto negro cambiadas a mano. En la consola de Linux, en terminales como `vt100` y cuando la configuración regional indica un juego de caracteres distinto de UTF-8 (por ejemplo `en_US` o `de_DE.ISO-8859-1`), dibuja solo caracteres ASCII: vistas como `(*)`, marcos hechos de `+`, `-` y `|`. `--ascii` lo fuerza. Si el terminal solo muestra gris y negro, `echo $TERM` indica cómo se identifica el terminal. PuTTY se identifica como `xterm` (16 colores); para los colores de la ventana, pon *Connection → Data → Terminal-type string* en `xterm-256color`. MobaXterm se identifica como `xterm-r6` (un xterm antiguo con 8 colores); allí elige `xterm-256color` en la sesión en *Edit session → Terminal settings → Terminal type*, o para sesiones nuevas en *Settings → Configuration → Terminal*, y vuelve a abrir la sesión. Con cualquier terminal sirve también `export TERM=xterm-256color` en el `~/.bashrc` del ordenador en el que se ejecuta el Workbench. Los nombres de archivo y los textos en otras escrituras, como el japonés, siguen necesitando un terminal y una fuente que puedan mostrarlos.

Diferencias con la ventana: no hay zoom de letra propio, porque la fuente pertenece al terminal; algunos terminales hacen zoom por sí mismos, MobaXterm por ejemplo con `Ctrl` y la rueda del ratón, en PuTTY se hace en *Window → Appearance*; y los juegos no van a rayas, sino que empiezan con una línea de guiones. Con 16 colores, las filas verdes tienen texto negro, que sigue siendo legible sobre un verde claro. Al eliminar, la versión para terminal elimina en segundo plano y muestra la barra de progreso; todas las teclas están bloqueadas hasta que termina. La ventana y la versión para terminal guardan su vista y las partidas guardadas confirmadas en el mismo `rom_cleanup_workbench_settings.json`.

## Configuración: `redundanz_config.json`

El archivo está junto al programa y se vuelve a leer en cada análisis. Idioma, prioridad, palabras para eliminar y la elección entre archivo normal y archivo ZIP se cambian más fácilmente en la ventana con `Ajustes...` (consulta [Ajustes](#ajustes)). En el propio archivo basta con cambiar el orden en `region_priority` y guardar el archivo:

```json
"region_priority": ["USA", "Europe", "none", "Japan", "Beta"],
"delete_tags": [],
"prefer_zip": false,
"prefer_played": false,
```

Si el archivo contiene un error, por ejemplo una entrada mal escrita, no se realiza ningún análisis y no se elimina nada. Así es el archivo incluido: el idioma es el inglés, la prioridad USA, Europe, none, Japan, Beta, no hay palabras para eliminar, junto a un archivo ZIP se conserva el archivo normal y los favoritos y los juegos jugados solo reciben un aviso. Por tanto, los archivos sin región van antes que los japoneses. Si falta el archivo o una entrada, se aplican los mismos valores predeterminados.

- `language`: el idioma de la ventana, de las notas y de la salida en el terminal (ver abajo).
- `region_priority`: regiones e información adicional, la mejor primero. `none` representa los archivos sin región conocida; las palabras de los otros idiomas (`keine`, `nessuna`, `ninguna`, `aucune`, `なし`) también sirven. La información adicional como `Beta` tras `none` deja esos archivos al final (regla 6); `Beta` también coincide con `Beta 2`.
- `region_aliases`: otras grafías de una región, por ejemplo `Europa` para `Europe`. También se incluyen las formas cortas `U`, `E` y `J` de los nombres GoodTools como `Title (J) [o1].nes`.
- `delete_tags`: las palabras para eliminar, información adicional que siempre lleva a eliminar (regla 2). De forma predeterminada la lista está vacía. Una palabra para eliminar cuenta como palabra entera en cualquier lugar de un paréntesis: `Hack` coincide con `(Hack)`, `(Hack 2)`, `(Hack by Someone)` y `(Micks Hack)`, pero no con `(Hacks)` ni `(Hackers)`, ni con una palabra fuera de los paréntesis como en `Hack Attack (USA)`; quien quiera eliminar los hacks introduce por tanto `Hack` y `Hacks`.
- `part_tags`: partes de una versión, por ejemplo `Disc 1`.
- `prefer_zip`: `false` (predeterminado) conserva el archivo normal cuando un juego existe como archivo normal y como archivo ZIP de la misma versión, `true` conserva el archivo ZIP.
- `prefer_played`: `false` (predeterminado) deja decidir a las reglas en los favoritos y los juegos jugados y solo da un aviso, `true` conserva con preferencia el archivo favorito o con más tiempo de juego (ver [Ajustes](#ajustes)).

Los archivos antiguos pueden contener todavía `low_priority_tags`, información adicional con la prioridad más baja. El programa lee sus entradas como si estuvieran al final de `region_priority`, tras `none`; los ajustes las mueven allí al guardar, y la entrada desaparece.

### Idioma

```json
"language": "de",
```

| Valor | Idioma |
| --- | --- |
| `en` | inglés (predeterminado) |
| `de` | alemán |
| `it` | italiano |
| `es` | español |
| `fr` | francés |
| `ja` | japonés |

El idioma vale para la ventana, las notas y la salida en el terminal, y el programa lo lee al iniciarse: después de cambiarlo, cierra el programa y vuelve a iniciarlo. `F5` no cambia el idioma. Un valor desconocido cuenta como error en la configuración, como se describe arriba. Las reglas deciden igual en todos los idiomas. Los textos están en `translations.py`.

Para el japonés, Windows muestra los caracteres con una fuente sustituta, porque Lucida Sans Typewriter no tiene caracteres japoneses.

## Reglas

El programa pasa por alto algunos archivos por completo: no aparecen en ningún sitio y nunca se eliminan. Cuentan como paréntesis `( )`, `[ ]` y `{ }`, igual en todas partes: para el nombre del juego, la prioridad, las versiones y las palabras para eliminar.

- Archivos cuyo nombre empieza por `gamelist`, sin distinguir mayúsculas y minúsculas. No son archivos ROM.
- Archivos ocultos: nombres que empiezan por un punto, como `.xxx` o `.DS_Store`, y archivos con el atributo de Windows «oculto».

1. Los archivos van juntos si el texto antes del primer paréntesis es igual. Mayúsculas y minúsculas, espacios, guiones y guiones bajos no cuentan, así que `Pac-Man` = `Pac Man` = `Pac_Man` = `PacMan`. Por eso también `Title 1-2` = `Title 12`. Además cuentan como iguales `und` = `and` = `&` = `&&`, `Sullivan's` = ``Sullivan`s`` = `Sullivan´s` = `Sullivans` (los apóstrofos no cuentan), los números romanos de `I` a `IX` como palabra completa iguales a `1`-`9` (`Final Fantasy VII` = `Final Fantasy 7`; a partir de `X` se quedan como están, porque `Mega Man X` y `Mega Man 10` son dos juegos) y `The Title` = `Title The` = `Title, The` = `Title`. Un `The` en medio del nombre sí cuenta. Del mismo modo, `vs` = `vs.` = `versus`. Un número delante del nombre, por ejemplo de una colección numerada, no cuenta: `057 Robocop vs Terminator` = `057 - Robocop vs Terminator` = `Robocop vs Terminator`. Si el nombre consiste solo en el número (`1942`) o el número va pegado a la palabra (`2Fast`), sigue siendo parte del nombre; `4 in 1` y `3 in 1` siguen siendo juegos distintos. Como entonces los nombres solo coinciden gracias a la comparación, el juego cuenta como problemático (`Distintas grafías del nombre`) si un archivo marcado de la otra grafía tiene un contenido distinto al de los conservados. Además van juntos los archivos que en el `gamelist.xml` se llaman igual (del propio, de otra colección, de un scraper o cambiado a mano; los paréntesis no cuentan) y cuya ROM descomprimida tiene el mismo tamaño, siempre que sus nombres de archivo no lleven números distintos (`Angry Birds` y `Angry Bird 2` siguen separados; un número de lista delante como `085` no cuenta): `Adventure Island Classic (Europe).zip` y `Hudson's Adventure Island (USA).zip` son el mismo juego con dos títulos. Las demás reglas deciden después como siempre, casi siempre por la región. El nombre solo no basta, porque los scrapers dan a menudo el mismo nombre a juegos distintos. Se exceptúan las carpetas arcade (`mame`, `fbneo` …), donde los clones se llaman como su original, y el nombre `ZZZ(notgame)`, con el que Skraper marca los archivos que no son juegos.
2. Los archivos con una palabra para eliminar (`delete_tags`, ninguna de forma predeterminada, por ejemplo `Hack` y `Hacks`) se marcan siempre, aunque sea el único archivo del juego. `k` conserva igualmente un archivo así. El aviso dice entonces `Eliminado por la palabra para eliminar (Hack) - como se pidió`; para estos archivos no hay advertencia sobre el contenido, ya que su contenido debe desaparecer. Excepción: si un paréntesis nombra varias regiones y una de ellas es exactamente la palabra para eliminar, pero otra es una región de tu lista de prioridad, la palabra para eliminar no vale para ese paréntesis. `(Japan, USA)` es también la versión USA: con la palabra para eliminar `Japan` y `USA` en la lista se queda y se clasifica como versión USA; `(Japan)` solo se sigue marcando. También se marcan los archivos que un scraper señala en el `gamelist.xml` como no juego: Skraper los llama `ZZZ(notgame):#NONGAME`, por ejemplo cartuchos de prueba, demos y cartuchos de trucos. El aviso dice entonces `No es un juego según el scraper (ZZZ(notgame) en el gamelist.xml)`, y `k` conserva aun así un archivo así, porque la marca también alcanza a algún juego real. Nunca se marcan aquí los archivos BIOS (un BIOS conocido o “BIOS” en el nombre del archivo o del scraper) ni las carpetas arcade. Lo que el propio programa trata como no juego, es decir BIOS, archivos auxiliares de Batocera, partidas guardadas y ajustes, sigue entrando en la copia maestra.
3. De los archivos restantes se conserva el que tiene la mejor entrada en `region_priority`. Dentro de un paréntesis cuenta la mejor entrada: con `(USA, Japan)`, la mejor de las dos. Entre paréntesis distintos cuenta la peor: `(USA) (Beta)` cuenta como `Beta` (regla 6).
4. Todos los archivos de la misma versión se conservan juntos, por ejemplo `(Disc 1)` y `(Disc 2)` o `.cue` y `.bin`. Todo lo demás se marca. Excepción: si solo una parte de estos archivos tiene un número delante del nombre (`073 Batman (USA).sfc` y `Batman (USA).sfc`), se conservan los que tienen número y los demás se marcan (`Se prefiere el nombre con número`). Segunda excepción: si dos archivos normales con la misma extensión y los mismos paréntesis tienen el mismo contenido, por ejemplo `Bard's Tale, The (USA).nes` y `Bard's Tale  The (USA).nes`, solo se queda uno; el otro se marca (`Contenido idéntico a …`). Se queda el que tiene partida guardada, en una colección si no el que tiene favorito, tiempo de juego, número de partidas o información del `gamelist.xml`, si no el que no tiene espacios dobles en el nombre, y si no el primero según la regla 8. `(Disc 1)` y `(Disc 2)` o `.cue` y `.bin` nunca cuentan como copias el uno del otro.
5. Una región que no está en `region_priority` cuenta como `none`. Esto vale también para indicaciones como `(Rev 1)`.
6. La información adicional como `Beta`, `Proto` o `Alpha` se escribe en `region_priority` tras `none`. Los archivos que la llevan van después de todos los demás, incluso después de los archivos sin región, y en el orden de la lista: con `none, Beta, Proto`, una Beta va antes que un Proto. Solo se conservan si no hay un archivo mejor del juego. Entre ellos cuenta de nuevo la región, luego la versión de la regla 7 y luego el número tras la información adicional: `Beta 2` gana a `Beta 1`, y `Beta 1` a `Beta` sin número. Los números se comparan numéricamente (`Beta 10` antes que `Beta 9`). El archivo que pierde recibe la nota `Beta anterior`.
7. Con la misma prioridad gana el número de versión más alto, comparado numéricamente (`v1.10` antes que `v1.9`). Entre paréntesis se reconocen `v1.1`, `Ver 1.1`, `Version 1.1`, `Rev 1` y `Rev A`; en el nombre del juego solo la forma `Title v1.1`, también con `-` o `_` en lugar del espacio. Un archivo sin versión pierde frente a uno con versión. La región cuenta antes que la versión.
8. Después gana el archivo con un número delante del nombre (`073 Batman` antes que `Batman`), luego el que tiene menos información adicional, luego un archivo sin ZIP (con `prefer_zip`: un archivo ZIP) y luego el orden alfabético. El informe muestra entonces `Empate`.
9. Un archivo más pequeño que 1/4 del archivo más grande del juego se aparta antes de las reglas 3 a 8 y se conserva: podría ser un archivo de estado o de partida guardada. Por eso no se puede eliminar ni desplazar a la ROM verdadera, por ejemplo `1941.state` al archivo `1941.zip`. La columna de avisos muestra entonces `Posible archivo de estado o partida guardada` y el juego cuenta como problemático. Un juego así aparece en `Para eliminar` y `Todos los juegos`, aunque ninguno de sus archivos esté marcado. Al eliminar, el programa confirma todos los demás archivos sospechosos como legítimos: se quedan donde están, siguen sin eliminarse nunca y ya no aparecen en `Para eliminar`, tampoco después de `F5` o de reiniciar. La confirmación indica su número. El programa los recuerda con ruta y tamaño en `rom_cleanup_workbench_settings.json`; si el tamaño cambia, el archivo vuelve a ser sospechoso. Si no hay nada marcado, `F12` ofrece confirmarlos sin eliminar nada. Los ZIP cuentan con su tamaño descomprimido. Esto no vale para un archivo normal pequeño junto a un archivo normal grande de su misma versión, por ejemplo un `.cue` junto a su `.bin`, ni para un archivo con la misma extensión que el más grande (un `.nes` pequeño junto a un `.nes` grande es una ROM sobre la que deciden las reglas 3 a 8), ni para archivos marcados por `delete_tags` o por un ZIP defectuoso. Con `x` puedes marcar igualmente el archivo a mano. Las partidas guardadas con una extensión típica (`.srm`, `.sav`, `.eep`, `.mpk`, `.fla`, `.sra`, `.rtc`, `.dsv`, `.mcr`, `.state`, `.state1` …, `.state.auto`, `.st0` …, `.ss0` …) no entran en esta regla: un emulador carga una partida solo si se llama exactamente igual que la ROM (sin extensión). Por eso una partida guardada solo se conserva si un archivo conservado tiene exactamente ese nombre, por ejemplo `Mario Kart 64 (USA).srm` junto a `Mario Kart 64 (USA).n64`. Cualquier otra se marca, también una de otra región o de otra versión como `Mario Kart 64 (U) [!].mpk`, con el aviso `Partida guardada sin archivo ROM del mismo nombre`. Las palabras para eliminar valen también para las partidas guardadas.
10. En la copia maestra cada archivo conservado pierde el número delante del nombre, con los espacios, puntos, guiones o guiones bajos que siguen: `073 Batman (USA).sfc` pasa a `Batman (USA).sfc`, `057 - Robocop.md` pasa a `Robocop.md`. En la colección el nombre se queda como está. El número se queda si al juego pertenece un archivo `.cue`, `.gdi`, `.m3u`, `.mds`, `.toc` o `.ccd` (nombra los nombres de archivo en su contenido) o si el nombre sin número ya está ocupado. El contenido de los ZIP no se renombra. En la fila de título de un juego el nombre aparece como lo escribe el primer archivo conservado (`Street Fighter II` o `Street Fighter 2`), siempre sin número; si mueves archivos con `k` o `x`, el título se adapta. Un número cuenta como número de lista solo cuando es seguro: con cero inicial (`057`), con un separador detrás (`057 - `, `283. `) o si el mismo juego está también sin número (`283 Dynamite Bowl` junto a `Dynamite Bowl (J)`); si un número de un juego es seguro, todos sus números cuentan como números de lista. Si no, el número pertenece al título y se queda, en el nombre de archivo como en la fila de título: `1080 Snowboarding`, `720 Degrees`.

## Archivos ZIP

Cada archivo ZIP se lee completo, aunque sea el único archivo de un juego. Su contenido se compara con los demás archivos del juego mediante SHA-256.

- **Mismo contenido que un archivo conservado:** el archivo ZIP se marca y el informe indica el archivo con el mismo contenido.
- **Si tras la selección quedan un ZIP y un archivo normal:** el ZIP siempre se marca, incluso con contenido distinto, si es el único archivo que contiene una parte como `(Disc 1)` o si no es legible.
- **Con `Conservar el archivo ZIP` (`prefer_zip`):** Es al revés: junto a un archivo ZIP legible de la misma versión se marcan los archivos normales (`Se prefiere el archivo ZIP`). Si el contenido de un archivo así no aparece en ningún ZIP conservado, el informe muestra `El contenido del juego difiere del archivo ZIP conservado` y el juego se considera problemático (`El contenido de un archivo normal marcado no se conserva`). Un ZIP no legible no desplaza ningún archivo normal. La prioridad sigue yendo primero: un archivo normal `(USA)` gana a un ZIP `(Japan)`.
- **Varios ZIP de la misma versión con contenido distinto:** se conservan todos y el informe lo indica.
- **Marcado, pero el contenido no aparece en ningún archivo conservado:** el informe muestra `El contenido del juego difiere de la versión conservada`. El archivo sigue marcado.
- **Sin región ni versión en el nombre del ZIP:** el dato se toma de los archivos del ZIP, siempre que tengan el mismo nombre de juego.
- **ZIP dañado o cifrado:** el archivo siempre se marca, aunque sea el único archivo del juego. El contenido de un ZIP cifrado no se comprueba.
- **ZIP bloqueado o método desconocido (por ejemplo Deflate64):** esto no dice nada sobre el estado del archivo. Sin un archivo normal del juego, se conserva y se indica en el informe.

## Seguir desarrollándolo con Claude Code

El programa es software libre: puedes clonar el repositorio y seguir desarrollándolo con [Claude Code](https://claude.com/claude-code), sin programar tú mismo. Así se escribió también.

1. Instala Claude Code. Necesita una suscripción a Claude o una cuenta de la API de Claude. En Windows, en PowerShell:

   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```

   En Linux:

   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   ```

2. Clona el repositorio e inicia Claude Code en él:

   ```bash
   git clone https://github.com/arved9926/rom-cleanup-workbench.git
   cd rom-cleanup-workbench
   claude
   ```

3. Describe con tus palabras qué debe cambiar, por ejemplo "Añade una opción que muestre solo los archivos ZIP". Claude Code lee el código, propone cambios y pregunta antes de cambiar archivos o ejecutar comandos. Después haz que ejecute las pruebas (`python -m unittest` en la carpeta `Rom Cleanup Workbench`) y prueba el cambio en una copia de tu colección.

Los planes de cambios anteriores están en `docs/`. Quien distribuya sus cambios debe publicarlos también bajo la GPL.

**Construir los paquetes de instalación.** `installer\build_windows.ps1` construye con PyInstaller `RomCleanupWorkbench.exe` (solo la ventana) y a partir de él, con Inno Setup 6, el Setup.exe y un archivo ZIP, en `installer\Output`; la versión sale de la última etiqueta de Git o de `-Version`. Hacen falta `python -m pip install pyinstaller pillow` y `winget install JRSoftware.InnoSetup`. Para Linux, `sh installer/build_linux.sh [versión]` construye el AppImage y el `.tar.gz`, también en `installer/Output`, con ventana y versión para terminal. Lo mejor es construirlos en Ubuntu 22.04 (por ejemplo como segundo sistema en WSL: `wsl --install Ubuntu-22.04`), para que el paquete funcione también en distribuciones más antiguas; allí hacen falta `sudo apt install python3-venv python3-tk binutils` y, en un entorno virtual, `pip install pyinstaller textual==8.2.8 pillow`, cuyo Python indica `PYTHON=…`. El script descarga appimagetool por sí solo la primera vez.

## Licencia y exención de responsabilidad

Copyright (C) 2026 M. Kärcher

Rom Cleanup Workbench es software libre: puedes redistribuirlo y/o modificarlo según los términos de la GNU General Public License publicada por la Free Software Foundation, ya sea la versión 3 de la licencia o (a tu elección) cualquier versión posterior. El texto completo está en [LICENSE](<../LICENSE>); solo este texto original en inglés tiene validez legal.

**Uso bajo tu propio riesgo.** El programa escribe y elimina archivos en la copia maestra y en Targets; tu colección solo la lee, y no hay ninguna garantía; quien lo usa asume todos los riesgos relacionados. Recomendamos encarecidamente tener una copia de seguridad de la propia colección de ROM.

## Créditos

- Idea: M. Kärcher
- Programación: Claude Code
