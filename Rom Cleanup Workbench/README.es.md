<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · **Español** · [Français](README.fr.md) · [日本語](README.ja.md)

Convierte varias colecciones de ROM en una sola copia limpia, la copia maestra, y esta en la versión adecuada para cada dispositivo. De qué se trata, con el camino en una imagen: [página de inicio del proyecto](../README.md) (en inglés).

> **Versión alfa:** El programa solo lee tus colecciones. Aun así, ten una copia de seguridad y comprueba una exportación antes de confiar en ella.

**En esta página:** [Instalación](#instalación) · [Primeros pasos](#primeros-pasos) · [Qué puede hacer el programa](#qué-puede-hacer-el-programa) · [Sistemas de destino](#sistemas-de-destino) · [Teclas importantes](#teclas-importantes) · [Ayuda](#ayuda)

**Para saber más:** tutorial ([PDF](<docs/Rom Cleanup Workbench - Tutorial (Español).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Español).docx>)) · guía del usuario ([PDF](<docs/Rom Cleanup Workbench - Guía del usuario.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guía del usuario.docx>)) · [referencia](docs/reference.md) con todas las reglas, teclas y ajustes (en inglés)

## Instalación

Los paquetes listos están en la [última versión publicada](https://github.com/arved9926/rom-cleanup-workbench/releases/latest), en **Assets**. No necesitas Python. `<Version>` es el número, por ejemplo `0.50`.

### Windows

1. Descarga `RomCleanupWorkbench-<Version>-Setup.exe` y haz doble clic en él.
2. La primera vez Windows avisa, porque el programa no está firmado: **Más información** y después **Ejecutar de todas formas**.
3. Inicia Rom Cleanup Workbench desde el menú Inicio.

No hacen falta derechos de administrador. También funciona sin el setup: descomprime `RomCleanupWorkbench-<Version>.zip` e inicia `RomCleanupWorkbench.exe`.

### Linux

Los paquetes funcionan en PC x86_64, con las distribuciones habituales desde 2022 aproximadamente. Incluyen tanto la ventana como la versión para terminal.

**AppImage, un solo archivo:**

```bash
chmod +x RomCleanupWorkbench-*.AppImage
./RomCleanupWorkbench-*.AppImage
```

Si falta `libfuse.so.2`, instala `libfuse2` (en Ubuntu desde la 24.04 `libfuse2t64`) o inicia con `--appimage-extract-and-run`.

**tar.gz, con entrada en el menú:**

```bash
tar -xzf rom-cleanup-workbench-*.tar.gz
./rom-cleanup-workbench/install.sh
```

Por SSH la versión para terminal se inicia sola; si no, con `--tui`.

### Docker en un NAS

En el contenedor funciona la versión para terminal. Todavía no hay una imagen lista; la creas a partir del código fuente:

```bash
cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
sudo docker build -t rom-cleanup-workbench .
sudo sh workbench-docker.sh -m /volume1/juegos/Test /volume1/juegos/Test/Game-Repository
```

- `-m` indica la carpeta que contiene las colecciones y el repositorio de juegos. El contenedor solo ve las carpetas que le das.
- **ScreenScraper** aquí solo funciona con credenciales de desarrollador propias, porque el acceso del programa solo está en los paquetes listos.
- En el contenedor el programa no abre un repositorio de juegos creado en Windows. Crea allí uno propio.

### Nueva versión

En Windows ejecuta el nuevo setup; en Linux sustituye el archivo o la carpeta anterior. Los ajustes y los repositorios de juegos se quedan.

## Primeros pasos

La mejor forma de conocer el programa es el **tutorial**: la entrada `Rom Cleanup Workbench - Tutorial` del menú Inicio (en Linux `--tutorial`) crea colecciones de práctica con juegos inventados. Después, con tus propios juegos:

1. **Abrir:** Elige la carpeta con tus carpetas de plataformas (`nes`, `snes`, `psx` …). A su lado el programa crea un *repositorio de juegos*; todo lo que escribe va allí.
2. **Incluir más colecciones:** con `Colecciones...`, por ejemplo la tarjeta de un dispositivo.
3. **Analizar:** con `Analizar ▾` → `Todas`. La primera vez es la que más tarda; después el programa solo lee lo nuevo o lo que ha cambiado.
4. **Comprobar:** `Enter` abre una plataforma y muestra lo que se descarta. `k` conserva un juego, `x` lo descarta.
5. **Crear la copia maestra:** `F12`. Tus colecciones no cambian.
6. **Cargar imágenes y descripciones:** `g` muestra la copia maestra; haz clic allí en `Scrapear...`. Después `F12` lleva lo nuevo a la copia maestra.
7. **Exportar:** `Exportar...` en la misma página. Una prueba muestra antes qué se copia y cuánto espacio necesita.

## Qué puede hacer el programa

### Juegos duplicados

- Reconoce el mismo juego aunque se escriba de otra forma: `Pac-Man` y `Pac Man`, `Final Fantasy VII` y `Final Fantasy 7`.
- Elige por región, idioma y número de versión. El orden lo decides tú; el predeterminado es EE. UU., Europa, sin región, Japón, Beta.
- Si quieres, descarta también los archivos con ciertas palabras en el nombre, como `Hack` o `Proto`.
- Lo que va junto se queda junto: varios discos de un juego, o `.cue` y `.bin`.

No comprueba los sets con archivos DAT; para eso están programas como RomVault o clrmamepro.

### Copia maestra

- Las plataformas repartidas en varias carpetas (`genesis` y `megadrive`) van a una sola.
- La información de los juegos y los medios de varias colecciones se completan entre sí.
- Otra ejecución copia solo lo nuevo o lo que ha cambiado.

### Imágenes y descripciones

- **ScreenScraper.fr:** Necesitas una cuenta propia y gratuita; introdúcela en `Ajustes...` → `ScreenScraper...`. Solo se rellenan los huecos; tus propios datos se quedan. Puedes parar en cualquier momento, continuar más tarde y deshacerlo todo.
- **Otras fuentes** no están disponibles por ahora. Para ellas, dirige un scraper propio, como Skraper o ARRM, a la carpeta `Golden Copy`. El siguiente `F12` recoge lo que haya añadido allí.

### Perfiles para tus dispositivos

- Un perfil elige lo que va a un dispositivo: por plataforma, género, año de la consola, estrellas o tamaño máximo, por ejemplo *consolas anteriores a 2000, como máximo 32 GB*.
- Los archivos BIOS y los sets principales de los clones arcade van incluidos automáticamente.
- Los juegos sueltos los excluyes en la vista del juego con `Excluir de la exportación`.
- La exportación no sobrescribe las partidas guardadas del dispositivo.

## Sistemas de destino

| Sistema | Nombres de las carpetas | Imágenes e información de los juegos |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` y `Media` |
| **RetroPie** | como Batocera, con los nombres propios de RetroPie | `gamelist.xml` y `Media` |
| **muOS** | `snes`, `wsc` | catálogo de muOS: caja, vista previa, manual, texto |
| **Onion (Miyoo Mini)** | `FC`, `PS` | una imagen por juego en `Imgs`; sin ports ni ScummVM |
| **Anbernic Linux** (firmware de fábrica) | `SFC`, `MD`, `PS` | una imagen por juego en `Imgs` |
| **Anbernic Android** | nombres de ES-DE: `snes`, `genesis` | `gamelists` y `downloaded_media` de ES-DE |

Daijišhō y RGLauncher también aceptan las carpetas de Anbernic Android. Los detalles están en el [estudio de los sistemas de destino](docs/target-systems-research.md) y en la [tabla de extensiones](docs/extensions-table.md) (en inglés).

## Teclas importantes

| Dónde | Tecla | Efecto |
| :--- | :--- | :--- |
| en todas partes | `F1` o `?` | muestra todas las teclas |
| resumen | `Enter` | abre la plataforma |
| resumen | `r` / `a` / `d` | analiza una plataforma / todas / análisis profundo |
| resumen | `F12` | crea o actualiza la copia maestra |
| resumen | `g` | muestra la copia maestra |
| plataforma | `k` / `x` | conservar / descartar |
| plataforma | `1` / `2` / `3` | alternativas descartadas / juegos no incluidos / todos los juegos |
| copia maestra | `p` / `+` / `e` | cambiar de perfil / nuevo / editar |
| copia maestra | `b` | exportar |

Todas las teclas, las opciones de la línea de comandos y las reglas están en la [referencia](docs/reference.md) (en inglés).

## Ayuda

- **Preguntas:** [Discussions, Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a)
- **Ideas y sistemas que faltan:** [Discussions, Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas)
- **Errores:** [abre una issue](https://github.com/arved9926/rom-cleanup-workbench/issues), por favor con tu sistema, la versión, el dispositivo de destino y los pasos que llevaron al error

Por favor, no compartas allí ROM ni archivos BIOS, ni enlaces a ellos.

## Seguir desarrollándolo

El programa se escribió con [Claude Code](https://claude.com/claude-code), y puedes seguir desarrollándolo de la misma forma: clona el repositorio, inicia `claude` en él y describe qué debe cambiar. Las pruebas se ejecutan con `python -m unittest` en la carpeta `Rom Cleanup Workbench`. Cómo iniciarlo desde el código fuente y crear los paquetes se explica en la [referencia](docs/reference.md) (en inglés).

## Licencia y créditos

Copyright (C) 2026 M. Kärcher. Software libre bajo la GNU General Public License, versión 3 o posterior; consulta [LICENSE](../LICENSE). Uso bajo tu propio riesgo, sin ninguna garantía. Ten una copia de seguridad de tu colección.

- Idea: M. Kärcher
- Programación: Claude Code
- Datos y medios a petición - de [ScreenScraper.fr](https://www.screenscraper.fr) y sus usuarios
