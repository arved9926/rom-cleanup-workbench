<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

<h1 align="center">Rom Cleanup Workbench</h1>

<h3 align="center"><em>Clean up once, scrape once, export everywhere.</em></h3>

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · **Français** · [日本語](README.ja.md)

Transforme plusieurs collections de ROM en une seule copie propre, la copie de référence, puis celle-ci en une version adaptée à chaque appareil. De quoi il s'agit, avec le parcours en image : [page d'accueil du projet](../README.md) (en anglais).

> **Version bêta :** Le programme lit seulement vos collections, mais il est encore en test. Gardez donc une sauvegarde et vérifiez un export avant de vous y fier.

**Sur cette page :** [Installation](#installation) · [Premiers pas](#premiers-pas) · [Ce que le programme sait faire](#ce-que-le-programme-sait-faire) · [Systèmes cibles](#systèmes-cibles) · [Touches importantes](#touches-importantes) · [Aide](#aide)

**Pour aller plus loin :** tutoriel ([PDF](<docs/Rom Cleanup Workbench - Tutoriel.pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutoriel.docx>)) · guide de l'utilisateur ([PDF](<docs/Rom Cleanup Workbench - Guide utilisateur.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guide utilisateur.docx>)) · [Aide-mémoire](docs/cheat-sheet.fr.pdf) · [référence](docs/reference.md) avec toutes les règles, les touches et les paramètres (en anglais)

## Installation

Les paquets prêts à l'emploi se trouvent dans la [dernière version publiée](https://github.com/arved9926/rom-cleanup-workbench/releases/latest), sous **Assets**. Vous n'avez pas besoin de Python. `<Version>` désigne le numéro, par exemple `0.55.1`.

### Windows

1. Téléchargez `RomCleanupWorkbench-<Version>-Setup.exe` et double-cliquez dessus.
2. La première fois, Windows avertit, car le programme n'est pas signé : **Informations complémentaires**, puis **Exécuter quand même**.
3. Lancez Rom Cleanup Workbench depuis le menu Démarrer.

Aucun droit d'administrateur n'est nécessaire. Cela marche aussi sans le setup : décompressez `RomCleanupWorkbench-<Version>.zip` et lancez `RomCleanupWorkbench.exe`.

### Linux

L'AppImage est un seul fichier et fonctionne sur les PC x86_64, avec les distributions courantes depuis 2022 environ ([lesquelles exactement](docs/reference.md#installation), en anglais). Elle contient la fenêtre et la version terminal. Placez le fichier dans un dossier où il peut rester, ouvrez-y un terminal et lancez-le, ici pour la version 0.55.1 :

```bash
chmod +x RomCleanupWorkbench-0.55.1-x86_64.AppImage
./RomCleanupWorkbench-0.55.1-x86_64.AppImage
```

Au premier démarrage, le programme demande s'il doit s'ajouter au menu du bureau.

Par SSH, la version terminal démarre d'elle-même, sinon avec `--tui`.

### Docker sur un NAS

Sur un NAS, la version terminal tourne dans un conteneur que vous construisez à partir du code source. ScreenScraper.fr n'est pas pris en charge dans le conteneur pour le moment, car seuls les paquets prêts à l'emploi contiennent l'accès nécessaire. Les étapes se trouvent dans le [guide utilisateur](<docs/Rom Cleanup Workbench - Guide utilisateur.pdf>), section 6.3, et dans la [référence](docs/reference.md#docker-for-example-on-a-synology) (en anglais).

### Nouvelle version

Sous Windows, exécutez le nouveau setup ; sous Linux, lancez une fois le nouveau fichier : l'entrée du menu suit d'elle-même. Les paramètres et les dépôts de jeux restent.

## Premiers pas

Le meilleur moyen de découvrir le programme est le **tutoriel** : l'entrée `Rom Cleanup Workbench - Tutoriel` du menu Démarrer (sous Linux `--tutorial`) crée des collections d'exercice avec des jeux inventés. Ensuite, avec vos propres jeux :

1. **Ouvrir :** Choisissez le dossier qui contient vos dossiers de plateformes (`nes`, `snes`, `psx` …). Sur la même page, vous décidez où va le *dépôt de jeux* ; tout ce que le programme écrit va là.
2. **Inclure d'autres collections :** avec `Inclure d'autres collections...`, par exemple la carte d'un appareil.
3. **Analyser :** avec `Analyser ▾` → `Toutes`. La première fois est la plus longue ; ensuite, le programme ne lit que ce qui est nouveau ou modifié.
4. **Vérifier :** `Enter` ouvre une plateforme et montre ce qui est écarté. `k` garde un jeu, `x` l'écarte.
5. **Créer la copie de référence :** `F12`. Vos collections restent inchangées.
6. **Charger images et descriptions :** `g` affiche la copie de référence ; cliquez-y sur `Scraper...`. Ensuite, `F12` ajoute les nouveautés à la copie de référence.
7. **Exporter :** Sur la troisième page, `Appareils` (`b`), créez un appareil avec `Nouvel appareil`, puis cliquez sur `Mettre à jour`. La préparation de l'export montre d'abord ce qui sera copié et la place nécessaire.

## Ce que le programme sait faire

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/overview-fr-dark.jpg">
  <img src="docs/logo/overview-fr.jpg" alt="Le chemin en un coup d'œil : plusieurs collections sont réunies dans une vue ; à partir de celle-ci, le programme crée une copie de référence, puis une version pour chaque plateforme cible">
</picture>

### Jeux en double

- Il reconnaît le même jeu malgré des graphies différentes : `Pac-Man` et `Pac Man`, `Final Fantasy VII` et `Final Fantasy 7`, `The Simpsons` et `Simpsons, The`.
- Il choisit selon la région, la langue et le numéro de version. Vous fixez la priorité ; par défaut : États-Unis > Europe > sans région > Japon > Beta. La version 2.1 d'un jeu l'emporte sur la version 1.0.
- Si vous le souhaitez, il écarte aussi les fichiers dont le nom contient certains mots, comme `Hack`, `Chinese` ou `Proto`, et avec eux parfois un jeu entier.
- Ce qui va ensemble reste ensemble : plusieurs disques d'un jeu, ou `.cue` et `.bin`.

### Copie de référence

- Les plateformes réparties dans plusieurs dossiers (`genesis` et `megadrive`) vont dans un seul.
- Les informations et les médias de plusieurs collections se complètent.
- Une nouvelle exécution ne copie que ce qui est nouveau ou modifié.

### Images et descriptions

- **ScreenScraper.fr :** Il vous faut votre propre compte, gratuit, chez le fournisseur ; saisissez-le sous `Paramètres...` → `ScreenScraper...`. Seules les lacunes sont comblées, vos propres données restent. Vous pouvez arrêter à tout moment, continuer plus tard et tout annuler.
- **D'autres sources de scraping** ne sont pas prises en charge pour le moment. Pour cela, dirigez votre propre scraper, comme Skraper ou ARRM, vers le dossier `Golden Copy`. Le prochain `F12` reprend ce qu'il y a ajouté.

### Vos appareils

- Chacun de vos appareils, c'est-à-dire une carte ou une console, a ses propres règles sur ce qu'il reçoit de la copie de référence : par plateforme, genre, année de la console, étoiles ou taille maximale, par exemple *consoles d'avant 2000, genre aventure, 3 étoiles au moins, 32 Go au plus*.
- La page `Appareils` montre pour chaque appareil s'il est connecté, la place libre et ce qui change au prochain export.
- Le programme reconnaît une carte à un identifiant dans le dossier `.rcw`, même sous une autre lettre de lecteur. Il n'écrit rien sur la carte d'un autre appareil.
- Les fichiers BIOS et les sets parents des clones d'arcade suivent d'eux-mêmes.
- `x` dans la copie de référence verrouille un jeu pour tous les appareils ; `x` dans les jeux d'un appareil ne l'écarte que là.
- L'export n'écrase pas les sauvegardes de jeu présentes sur l'appareil.

## Systèmes cibles

| Système | Noms des dossiers | Images et informations sur les jeux |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` et `Media` |
| **RetroPie** | comme Batocera, avec les noms propres à RetroPie | `gamelist.xml` et `Media` |
| **muOS** | `snes`, `wsc` | catalogue de muOS : boîte, aperçu, texte |
| **Onion (Miyoo Mini)** | `FC`, `PS` | une image par jeu dans `Imgs` ; ni ports ni ScummVM |
| **Anbernic Linux** (firmware d'origine) | `SFC`, `MD`, `PS` | une image par jeu dans `Imgs` |
| **Anbernic Android** | noms d'ES-DE : `snes`, `genesis` | `gamelists` et `downloaded_media` d'ES-DE |
| **Anbernic Android (RGLauncher)** | comme Anbernic Android | `gamelist.xml` et `images` dans le dossier de la plateforme |

Daijišhō accepte aussi les dossiers d'Anbernic Android. Les détails se trouvent dans l'[étude des systèmes cibles](docs/target-systems-research.md) et dans le [tableau des extensions](docs/extensions-table.md) (en anglais).

Ce que veulent dire `[!]`, `(Rev A)` ou un dossier comme `fbneo` est expliqué dans [Ce que signifient les noms de ROM et de dossiers](docs/rom-names.fr.md).

## Touches importantes

| Où | Touche | Effet |
| :--- | :--- | :--- |
| partout | `F1` ou `?` | affiche toutes les touches |
| collection | `Enter` | ouvre la plateforme |
| collection | `r` / `a` / `d` | analyse une plateforme / toutes / analyse approfondie |
| collection | `F12` | synchronise la copie de référence |
| collection | `g` | affiche la copie de référence |
| collection | `/` / `L` | chercher des jeux sur toutes les plateformes / filtres |
| plateforme | `k` / `x` | garder / écarter |
| plateforme | `t` | échanger la version : le fichier sélectionné à la place de celui gardé |
| plateforme | `1` / `2` / `3` | variantes écartées / jeux non repris / tous les jeux |
| copie de référence | `x` / `k` | verrouiller un jeu pour tout export / le déverrouiller |
| copie de référence | `z` | images ou liste |
| appareils | `+` / `e` / `b` | nouveau / modifier / mettre à jour |

Toutes les touches, les options de la ligne de commande et les règles se trouvent dans la [référence](docs/reference.md) (en anglais).

## Aide

- **Questions :** [Discussions, Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a)
- **Idées et systèmes manquants :** [Discussions, Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas)
- **Erreurs :** [ouvrez une issue](https://github.com/arved9926/rom-cleanup-workbench/issues), avec votre système, la version, l'appareil cible et les étapes qui ont mené à l'erreur

Merci de ne pas y partager de ROM ni de fichiers BIOS, ni de liens vers eux.

## Faire évoluer le programme

Le programme a été écrit avec [Claude Code](https://claude.com/claude-code), et vous pouvez le faire évoluer de la même façon : clonez le dépôt, lancez-y `claude` et décrivez ce qui doit changer. Les tests se lancent avec `python -m unittest` dans le dossier `Rom Cleanup Workbench`. Le démarrage depuis le code source et la construction des paquets sont décrits dans la [référence](docs/reference.md) (en anglais).

## Licence et crédits

Copyright (C) 2026 M. Kärcher. Logiciel libre sous la GNU General Public License, version 3 ou ultérieure ; voir [LICENSE](../LICENSE). Utilisation à vos risques et périls, sans aucune garantie. Gardez une sauvegarde de votre collection.

- Idée et concept : M. Kärcher
- Programmation : Claude Code
- Données et médias sur demande - de [ScreenScraper.fr](https://www.screenscraper.fr) et de ses utilisateurs
