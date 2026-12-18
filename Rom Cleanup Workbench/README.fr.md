<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · **Français** · [日本語](README.ja.md)

Transforme plusieurs collections de ROM en une seule copie propre, la copie de référence, puis celle-ci en une version adaptée à chaque appareil. De quoi il s'agit, avec le parcours en image : [page d'accueil du projet](../README.md) (en anglais).

> **Version alpha :** Le programme lit seulement vos collections. Gardez tout de même une sauvegarde et vérifiez un export avant de vous y fier.

**Sur cette page :** [Installation](#installation) · [Premiers pas](#premiers-pas) · [Ce que le programme sait faire](#ce-que-le-programme-sait-faire) · [Systèmes cibles](#systèmes-cibles) · [Touches importantes](#touches-importantes) · [Aide](#aide)

**Pour aller plus loin :** tutoriel ([PDF](<docs/Rom Cleanup Workbench - Tutoriel.pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutoriel.docx>)) · guide de l'utilisateur ([PDF](<docs/Rom Cleanup Workbench - Guide utilisateur.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guide utilisateur.docx>)) · [référence](docs/reference.md) avec toutes les règles, les touches et les paramètres (en anglais)

## Installation

Les paquets prêts à l'emploi se trouvent dans la [dernière version publiée](https://github.com/arved9926/rom-cleanup-workbench/releases/latest), sous **Assets**. Vous n'avez pas besoin de Python. `<Version>` désigne le numéro, par exemple `0.50`.

### Windows

1. Téléchargez `RomCleanupWorkbench-<Version>-Setup.exe` et double-cliquez dessus.
2. La première fois, Windows avertit, car le programme n'est pas signé : **Informations complémentaires**, puis **Exécuter quand même**.
3. Lancez Rom Cleanup Workbench depuis le menu Démarrer.

Aucun droit d'administrateur n'est nécessaire. Cela marche aussi sans le setup : décompressez `RomCleanupWorkbench-<Version>.zip` et lancez `RomCleanupWorkbench.exe`.

### Linux

Les paquets fonctionnent sur les PC x86_64, avec les distributions courantes depuis 2022 environ. Ils contiennent la fenêtre et la version terminal.

**AppImage, un seul fichier :**

```bash
chmod +x RomCleanupWorkbench-*.AppImage
./RomCleanupWorkbench-*.AppImage
```

S'il manque `libfuse.so.2`, installez `libfuse2` (sur Ubuntu à partir de 24.04 `libfuse2t64`) ou lancez avec `--appimage-extract-and-run`.

**tar.gz, avec une entrée de menu :**

```bash
tar -xzf rom-cleanup-workbench-*.tar.gz
./rom-cleanup-workbench/install.sh
```

Par SSH, la version terminal démarre d'elle-même, sinon avec `--tui`.

### Docker sur un NAS

La version terminal tourne dans le conteneur. Il n'y a pas encore d'image prête à l'emploi ; vous la construisez à partir du code source :

```bash
cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
sudo docker build -t rom-cleanup-workbench .
sudo sh workbench-docker.sh -m /volume1/jeux/Test /volume1/jeux/Test/Game-Repository
```

- `-m` indique le dossier qui contient les collections et le dépôt de jeux. Le conteneur ne voit que les dossiers que vous lui donnez.
- **ScreenScraper** ne fonctionne ici qu'avec vos propres identifiants de développeur, car seuls les paquets prêts à l'emploi contiennent l'accès du programme.
- Dans le conteneur, le programme n'ouvre pas un dépôt de jeux créé sous Windows. Créez-y un dépôt à part.

### Nouvelle version

Sous Windows, exécutez le nouveau setup ; sous Linux, remplacez l'ancien fichier ou l'ancien dossier. Les paramètres et les dépôts de jeux restent.

## Premiers pas

Le meilleur moyen de découvrir le programme est le **tutoriel** : l'entrée `Rom Cleanup Workbench - Tutoriel` du menu Démarrer (sous Linux `--tutorial`) crée des collections d'exercice avec des jeux inventés. Ensuite, avec vos propres jeux :

1. **Ouvrir :** Choisissez le dossier qui contient vos dossiers de plateformes (`nes`, `snes`, `psx` …). À côté, le programme crée un *dépôt de jeux* ; tout ce qu'il écrit va là.
2. **Inclure d'autres collections :** avec `Collections...`, par exemple la carte d'un appareil.
3. **Analyser :** avec `Analyser ▾` → `Toutes`. La première fois est la plus longue ; ensuite, le programme ne lit que ce qui est nouveau ou modifié.
4. **Vérifier :** `Enter` ouvre une plateforme et montre ce qui est écarté. `k` garde un jeu, `x` l'écarte.
5. **Créer la copie de référence :** `F12`. Vos collections restent inchangées.
6. **Charger images et descriptions :** `g` affiche la copie de référence ; cliquez-y sur `Scraper...`. Ensuite, `F12` ajoute les nouveautés à la copie de référence.
7. **Exporter :** `Exporter...` sur la même page. Un essai montre d'abord ce qui sera copié et la place nécessaire.

## Ce que le programme sait faire

### Jeux en double

- Il reconnaît le même jeu malgré des graphies différentes : `Pac-Man` et `Pac Man`, `Final Fantasy VII` et `Final Fantasy 7`.
- Il choisit selon la région, la langue et le numéro de version. Vous fixez l'ordre ; par défaut : États-Unis, Europe, sans région, Japon, Beta.
- Si vous le souhaitez, il écarte aussi les fichiers dont le nom contient certains mots, comme `Hack` ou `Proto`.
- Ce qui va ensemble reste ensemble : plusieurs disques d'un jeu, ou `.cue` et `.bin`.

Il ne vérifie pas les sets avec des fichiers DAT ; des programmes comme RomVault ou clrmamepro sont là pour cela.

### Copie de référence

- Les plateformes réparties dans plusieurs dossiers (`genesis` et `megadrive`) vont dans un seul.
- Les informations et les médias de plusieurs collections se complètent.
- Une nouvelle exécution ne copie que ce qui est nouveau ou modifié.

### Images et descriptions

- **ScreenScraper.fr :** Il vous faut votre propre compte, gratuit ; saisissez-le sous `Paramètres...` → `ScreenScraper...`. Seules les lacunes sont comblées, vos propres données restent. Vous pouvez arrêter à tout moment, continuer plus tard et tout annuler.
- **D'autres sources** ne sont pas prises en charge pour le moment. Pour cela, dirigez votre propre scraper, comme Skraper ou ARRM, vers le dossier `Golden Copy`. Le prochain `F12` reprend ce qu'il y a ajouté.

### Profils pour vos appareils

- Un profil choisit ce qui va sur un appareil : par plateforme, genre, année de la console, étoiles ou taille maximale, par exemple *consoles d'avant 2000, 32 Go au plus*.
- Les fichiers BIOS et les sets parents des clones d'arcade suivent d'eux-mêmes.
- Vous excluez des jeux précis dans la vue du jeu avec `Exclure de l'export`.
- L'export n'écrase pas les sauvegardes de jeu présentes sur l'appareil.

## Systèmes cibles

| Système | Noms des dossiers | Images et informations sur les jeux |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`, `megadrive` | `gamelist.xml` et `Media` |
| **RetroPie** | comme Batocera, avec les noms propres à RetroPie | `gamelist.xml` et `Media` |
| **muOS** | `snes`, `wsc` | catalogue de muOS : boîte, aperçu, manuel, texte |
| **Onion (Miyoo Mini)** | `FC`, `PS` | une image par jeu dans `Imgs` ; ni ports ni ScummVM |
| **Anbernic Linux** (firmware d'origine) | `SFC`, `MD`, `PS` | une image par jeu dans `Imgs` |
| **Anbernic Android** | noms d'ES-DE : `snes`, `genesis` | `gamelists` et `downloaded_media` d'ES-DE |

Daijišhō et RGLauncher acceptent aussi les dossiers d'Anbernic Android. Les détails se trouvent dans l'[étude des systèmes cibles](docs/target-systems-research.md) et dans le [tableau des extensions](docs/extensions-table.md) (en anglais).

## Touches importantes

| Où | Touche | Effet |
| :--- | :--- | :--- |
| partout | `F1` ou `?` | affiche toutes les touches |
| vue d'ensemble | `Enter` | ouvre la plateforme |
| vue d'ensemble | `r` / `a` / `d` | analyse une plateforme / toutes / analyse approfondie |
| vue d'ensemble | `F12` | crée ou met à jour la copie de référence |
| vue d'ensemble | `g` | affiche la copie de référence |
| plateforme | `k` / `x` | garder / écarter |
| plateforme | `1` / `2` / `3` | variantes écartées / jeux non repris / tous les jeux |
| copie de référence | `p` / `+` / `e` | changer de profil / nouveau / modifier |
| copie de référence | `b` | exporter |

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

- Idée : M. Kärcher
- Programmation : Claude Code
- Données et médias sur demande - de [ScreenScraper.fr](https://www.screenscraper.fr) et de ses utilisateurs
