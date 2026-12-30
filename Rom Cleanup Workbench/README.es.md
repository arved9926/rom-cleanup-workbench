<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

<h1 align="center">Rom Cleanup Workbench</h1>

<h3 align="center"><em>Clean up once, scrape once, export everywhere.</em></h3>

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · **Español** · [Français](README.fr.md) · [日本語](README.ja.md)

Convierte varias colecciones de ROM en una sola copia limpia, la copia maestra, y esta en la versión adecuada para cada dispositivo. De qué se trata, con el camino en una imagen: [página de inicio del proyecto](../README.md) (en inglés).

> **Versión beta:** El programa solo lee tus colecciones, pero todavía está en pruebas. Por eso, ten una copia de seguridad y comprueba una exportación antes de confiar en ella.

**En esta página:** [Instalación](#instalación) · [Primeros pasos](#primeros-pasos) · [Qué puede hacer el programa](#qué-puede-hacer-el-programa) · [Sistemas de destino](#sistemas-de-destino) · [Teclas importantes](#teclas-importantes) · [Ayuda](#ayuda)

**Para saber más:** tutorial ([PDF](<docs/Rom Cleanup Workbench - Tutorial (Español).pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutorial (Español).docx>)) · guía del usuario ([PDF](<docs/Rom Cleanup Workbench - Guía del usuario.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guía del usuario.docx>)) · [Guía rápida](docs/cheat-sheet.es.pdf) · [referencia](docs/reference.md) con todas las reglas, teclas y ajustes (en inglés)

## Instalación

Los paquetes listos están en la [última versión publicada](https://github.com/arved9926/rom-cleanup-workbench/releases/latest), en **Assets**. No necesitas Python. `<Version>` es el número, por ejemplo `0.55.1`.

### Windows

1. Descarga `RomCleanupWorkbench-<Version>-Setup.exe` y haz doble clic en él.
2. La primera vez Windows avisa, porque el programa no está firmado: **Más información** y después **Ejecutar de todas formas**.
3. Inicia Rom Cleanup Workbench desde el menú Inicio.

No hacen falta derechos de administrador. También funciona sin el setup: descomprime `RomCleanupWorkbench-<Version>.zip` e inicia `RomCleanupWorkbench.exe`.

### Linux

La AppImage es un solo archivo y funciona en PC x86_64, con las distribuciones habituales desde 2022 aproximadamente ([cuáles exactamente](docs/reference.md#installation), en inglés). Incluye tanto la ventana como la versión para terminal. Pon el archivo en una carpeta en la que pueda quedarse, abre allí un terminal e inícialo, aquí para la versión 0.55.1:

```bash
chmod +x RomCleanupWorkbench-0.55.1-x86_64.AppImage
./RomCleanupWorkbench-0.55.1-x86_64.AppImage
```

En el primer inicio el programa pregunta si debe añadirse al menú del escritorio.

Por SSH la versión para terminal se inicia sola; si no, con `--tui`.

### Docker en un NAS

En un NAS la versión para terminal funciona en un contenedor que creas a partir del código fuente. ScreenScraper.fr no es compatible por ahora con el contenedor, porque el acceso necesario solo está en los paquetes listos. Los pasos están en la [guía del usuario](<docs/Rom Cleanup Workbench - Guía del usuario.pdf>), sección 6.3, y en la [referencia](docs/reference.md#docker-for-example-on-a-synology) (en inglés).

### Nueva versión

En Windows ejecuta el nuevo setup; en Linux inicia una vez el archivo nuevo: la entrada del menú se actualiza sola. Los ajustes y los repositorios de juegos se quedan.

## Primeros pasos

La mejor forma de conocer el programa es el **tutorial**: la entrada `Rom Cleanup Workbench - Tutorial` del menú Inicio (en Linux `--tutorial`) crea colecciones de práctica con juegos inventados. Después, con tus propios juegos:

1. **Abrir:** Elige la carpeta con tus carpetas de plataformas (`nes`, `snes`, `psx` …). En la misma página decides dónde va el *repositorio de juegos*; todo lo que el programa escribe va allí.
2. **Incluir más colecciones:** con `Incluir más colecciones...`, por ejemplo la tarjeta de un dispositivo.
3. **Analizar:** con `Analizar ▾` → `Todas`. La primera vez es la que más tarda; después el programa solo lee lo nuevo o lo que ha cambiado.
4. **Comprobar:** `Enter` abre una plataforma y muestra lo que se descarta. `k` conserva un juego, `x` lo descarta.
5. **Crear la copia maestra:** `F12`. Tus colecciones no cambian.
6. **Cargar imágenes y descripciones:** `g` muestra la copia maestra; haz clic allí en `Scrapear...`. Después `F12` lleva lo nuevo a la copia maestra.
7. **Exportar:** En la tercera página, `Dispositivos` (`b`), crea un dispositivo con `Nuevo dispositivo` y haz clic en `Actualizar`. La preparación de la exportación muestra antes qué se copia y cuánto espacio necesita.

## Qué puede hacer el programa

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/overview-es-dark.jpg">
  <img src="docs/logo/overview-es.jpg" alt="El camino de un vistazo: varias colecciones se reúnen en una vista; a partir de ella el programa crea una copia maestra y, de la copia maestra, una versión para cada plataforma de destino">
</picture>

### Juegos duplicados

- Reconoce el mismo juego aunque se escriba de otra forma: `Pac-Man` y `Pac Man`, `Final Fantasy VII` y `Final Fantasy 7`, `The Simpsons` y `Simpsons, The`.
- Elige por región, idioma y número de versión. La prioridad la decides tú; la predeterminada es EE. UU. > Europa > sin región > Japón > Beta. La versión 2.1 de un juego gana a la versión 1.0.
- Si quieres, descarta también los archivos con ciertas palabras en el nombre, como `Hack`, `Chinese` o `Proto`, y con ellos a veces un juego entero.
- Lo que va junto se queda junto: varios discos de un juego, o `.cue` y `.bin`.

### Copia maestra

- Las plataformas repartidas en varias carpetas (`genesis` y `megadrive`) van a una sola.
- La información de los juegos y los medios de varias colecciones se completan entre sí.
- Otra ejecución copia solo lo nuevo o lo que ha cambiado.

### Imágenes y descripciones

- **ScreenScraper.fr:** Necesitas una cuenta propia y gratuita del proveedor; introdúcela en `Ajustes...` → `ScreenScraper...`. Solo se rellenan los huecos; tus propios datos se quedan. Puedes parar en cualquier momento, continuar más tarde y deshacerlo todo.
- **Otras fuentes de scraping** no están disponibles por ahora. Para ellas, dirige un scraper propio, como Skraper o ARRM, a la carpeta `Golden Copy`. El siguiente `F12` recoge lo que haya añadido allí.

### Tus dispositivos

- Cada uno de tus dispositivos, es decir, una tarjeta o una consola, tiene sus propias reglas sobre lo que recibe de la copia maestra: por plataforma, género, año de la consola, estrellas o tamaño máximo, por ejemplo *consolas anteriores a 2000, género aventura, desde 3 estrellas, como máximo 32 GB*.
- La página `Dispositivos` muestra de cada dispositivo si está conectado, cuánto espacio queda libre y qué cambia con la próxima exportación.
- El programa reconoce una tarjeta por un identificador en la carpeta `.rcw`, también con otra letra de unidad. En la tarjeta de otro dispositivo no escribe nada.
- Los archivos BIOS y los sets principales de los clones arcade van incluidos automáticamente.
- `x` en la copia maestra bloquea un juego para todos los dispositivos; `x` en los juegos de un dispositivo lo deja fuera solo allí.
- La exportación no sobrescribe las partidas guardadas del dispositivo.

## Sistemas de destino

| Sistema | Nombres de las carpetas | Imágenes e información de los juegos |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` y `Media` |
| **RetroPie** | como Batocera, con los nombres propios de RetroPie | `gamelist.xml` y `Media` |
| **muOS** | `snes`, `wsc` | catálogo de muOS: caja, vista previa, texto |
| **Onion (Miyoo Mini)** | `FC`, `PS` | una imagen por juego en `Imgs`; sin ports ni ScummVM |
| **Anbernic Linux** (firmware de fábrica) | `SFC`, `MD`, `PS` | una imagen por juego en `Imgs` |
| **Anbernic Android** | nombres de ES-DE: `snes`, `genesis` | `gamelists` y `downloaded_media` de ES-DE |
| **Anbernic Android (RGLauncher)** | como Anbernic Android | `gamelist.xml` e `images` en la carpeta de la plataforma |

Daijišhō también acepta las carpetas de Anbernic Android. Los detalles están en el [estudio de los sistemas de destino](docs/target-systems-research.md) y en la [tabla de extensiones](docs/extensions-table.md) (en inglés).

Qué significan `[!]`, `(Rev A)` o una carpeta como `fbneo` se explica en [Qué significan los nombres de ROM y carpetas](docs/rom-names.es.md).

## Teclas importantes

| Dónde | Tecla | Efecto |
| :--- | :--- | :--- |
| en todas partes | `F1` o `?` | muestra todas las teclas |
| colección | `Enter` | abre la plataforma |
| colección | `r` / `a` / `d` | analiza una plataforma / todas / análisis profundo |
| colección | `F12` | sincroniza la copia maestra |
| colección | `g` | muestra la copia maestra |
| colección | `/` / `L` | buscar juegos en todas las plataformas / filtros |
| plataforma | `k` / `x` | conservar / descartar |
| plataforma | `t` | cambiar versión: el archivo marcado en lugar del conservado |
| plataforma | `1` / `2` / `3` | alternativas descartadas / juegos no incluidos / todos los juegos |
| copia maestra | `x` / `k` | bloquear un juego para toda exportación / desbloquearlo |
| copia maestra | `z` | imágenes o lista |
| dispositivos | `+` / `e` / `b` | nuevo / editar / actualizar |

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

- Idea y concepto: M. Kärcher
- Programación: Claude Code
- Datos y medios a petición - de [ScreenScraper.fr](https://www.screenscraper.fr) y sus usuarios
