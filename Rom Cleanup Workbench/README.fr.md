<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · **Français** · [日本語](README.ja.md)

**Guide de l'utilisateur avec captures d'écran :** [PDF](<docs/Rom Cleanup Workbench - Guide utilisateur.pdf>) · [Word](<docs/Rom Cleanup Workbench - Guide utilisateur.docx>)

**Tutoriel pour débuter** (onze leçons sur une collection d'exercice créée par `make_tutorial_collection.py`) : [PDF](<docs/Rom Cleanup Workbench - Tutoriel.pdf>) · [Word](<docs/Rom Cleanup Workbench - Tutoriel.docx>)


Trouve les fichiers ROM en double dans un dossier d'après le nom du jeu et place tout ce qui doit rester dans une copie propre, la copie de référence. Votre collection est seulement lue.
Nécessite Python 3.10 ou plus récent. La fenêtre n'a besoin d'aucun paquet supplémentaire ; la version terminal pour Linux nécessite Textual (voir [Version terminal (Linux)](#version-terminal-linux)).
Le programme parle anglais, allemand, italien, espagnol, français et japonais (voir [Langue](#langue)).

**Important :** Le programme lit seulement votre collection ; ce qu'il écrit va dans le dépôt de jeux à côté (base de données, copie de référence). Fusionner (`j`), renommer (`F2`) et uniformiser (`v`) sont seulement prévus et réalisés dans la copie de référence ; le complément depuis d'autres collections note informations et médias dans la base de données. L'export (`b`) lit la copie de référence. Le programme n'écrit rien dans la collection.

## Installation

Aucun compte GitHub n'est nécessaire. Chaque commande se trouve dans son propre cadre ; saisissez-la telle quelle et appuyez sur Entrée.

### Windows

Saisissez toutes les commandes dans PowerShell.

1. **Vérifier si Python est installé :**

   ```powershell
   python --version
   ```

   - **Il affiche `Python 3.10` ou plus :** Python est là, passez à l'étape 2.

   - **Il affiche une erreur ou une version plus ancienne :** téléchargez Python 3.10 ou plus récent sur [python.org/downloads](https://www.python.org/downloads/) et installez-le. Si l'installateur propose « Add python.exe to PATH », cochez cette option. `tkinter` pour la fenêtre est inclus. Ouvrez ensuite une nouvelle fenêtre PowerShell et refaites la vérification.

2. **Vérifier si Git est installé :**

   ```powershell
   git --version
   ```

   - **Il affiche un numéro de version, par exemple `git version 2.47.0` :** téléchargez le programme avec Git :

     ```powershell
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Il affiche une erreur :** téléchargez le programme sous forme de fichier ZIP. Dans le navigateur, sur la [page GitHub](https://github.com/arved9926/rom-cleanup-workbench), choisissez **Code** puis **Download ZIP** ; décompressez ensuite le fichier avec le bouton droit de la souris (**Extraire tout...**) et renommez le dossier `rom-cleanup-workbench-main` en `rom-cleanup-workbench`. Ou dans PowerShell, commande par commande :

     ```powershell
     Invoke-WebRequest https://github.com/arved9926/rom-cleanup-workbench/archive/refs/heads/main.zip -OutFile rom-cleanup-workbench.zip
     ```

     ```powershell
     Expand-Archive rom-cleanup-workbench.zip -DestinationPath .
     ```

     ```powershell
     Rename-Item rom-cleanup-workbench-main rom-cleanup-workbench
     ```

3. **Aller dans le dossier du programme :**

   ```powershell
   cd "rom-cleanup-workbench\Rom Cleanup Workbench"
   ```

   La fenêtre n'a besoin d'aucun autre paquet. Seuls ceux qui veulent la version terminal sous Windows installent en plus Textual :

   ```powershell
   python -m pip install textual==8.2.8
   ```

### Linux

Saisissez toutes les commandes dans un terminal. Les exemples valent pour Debian et Ubuntu.

1. **Vérifier si Python est installé :**

   ```bash
   python3 --version
   ```

   - **Il affiche `Python 3.10` ou plus :** Python est là, passez à l'étape 2.

   - **Il affiche une erreur ou une version plus ancienne :** installez Python :

     ```bash
     sudo apt install python3 python3-venv
     ```

   Le paquet `python3-tk` n'est nécessaire que si vous voulez la fenêtre au lieu de la version terminal sous Linux avec un affichage graphique.

2. **Vérifier si Git est installé :**

   ```bash
   git --version
   ```

   - **Il affiche un numéro de version :** téléchargez le programme avec Git :

     ```bash
     git clone https://github.com/arved9926/rom-cleanup-workbench.git
     ```

   - **Il affiche une erreur :** téléchargez le programme sous forme de fichier ZIP et décompressez-le, commande par commande :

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

3. **Aller dans le dossier du programme :**

   ```bash
   cd "rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

4. **Installer Textual dans un environnement virtuel :**

   ```bash
   python3 -m venv ~/venvs/rom-cleanup-workbench
   ```

   ```bash
   ~/venvs/rom-cleanup-workbench/bin/pip install textual==8.2.8
   ```

### Docker (par exemple sur un Synology)

Sur un NAS avec Docker, sur Synology le Container Manager, la version terminal tourne dans son propre conteneur. Tu n'as alors besoin ni de Python ni de Textual sur le NAS ; le conteneur apporte les deux et ne voit que les dossiers que tu lui donnes. Tu tapes les commandes par SSH ; Docker y a besoin de `sudo`.

1. **Mettre le programme sur le NAS,** avec `git clone` comme sous Linux ou en fichier ZIP, décompressé sous Windows et copié dans un partage. Ensuite, passe dans le dossier du programme, par exemple :

   ```bash
   cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
   ```

2. **Construire l'image** (une fois, et après chaque nouvelle version du programme) :

   ```bash
   sudo docker build -t rom-cleanup-workbench .
   ```

3. **Démarrer** avec le script `workbench-docker.sh` et le dossier que le programme doit ouvrir (un Game-Repository ou une collection). `-m` donne au conteneur d'autres dossiers, par exemple le dossier où collections et Game-Repository sont côte à côte :

   ```bash
   sudo sh workbench-docker.sh -m /volume1/games/Test /volume1/games/Test/Game-Repository
   ```

Le script monte chaque dossier sous son propre chemin, car la base de données retient des chemins qui doivent correspondre de nouveau au prochain démarrage. Sans dossier, le programme ouvre le dernier ouvert ; il faut alors le donner avec `-m`. Les paramètres et `redundanz_config.json` se trouvent dans `~/.rom-cleanup-workbench` de l'utilisateur qui appelle `sudo` (un autre endroit avec `WORKBENCH_CONFIG=…`), car le programme lui-même est dans l'image. Le programme tourne avec l'ID utilisateur de cet utilisateur ; la Golden Copy et les exports lui appartiennent donc, et non à `root`. Sans le script, il en va de même : `docker run -it` avec `--user`, un dossier pour `/config` et chaque dossier sous son propre chemin.

Un Game-Repository créé sous Windows n'a pas sa place dans le conteneur : il connaît la collection sous un chemin Windows (`O:\…`), et le programme ne l'y ouvre pas. Crée-en un propre au conteneur en ouvrant la collection dans le conteneur.

## Utilisation

### Windows

Ouvrez un terminal (par exemple PowerShell) dans le dossier `Rom Cleanup Workbench` et lancez le programme avec le dossier de vos jeux :

```powershell
cd "rom-cleanup-workbench\Rom Cleanup Workbench"
```

```powershell
python rom_cleanup_workbench.py "D:\Games"
```

Sans dossier, le programme rouvre le dernier dossier choisi, un dossier `roms` avec sa vue d'ensemble, tout autre directement ; la première fois, la fenêtre en demande un. Pour la version terminal, ajoutez `--tui`.

### Linux

Placez-vous dans le dossier `Rom Cleanup Workbench` et lancez le programme avec le Python de l'environnement virtuel et le dossier de vos jeux :

```bash
cd "rom-cleanup-workbench/Rom Cleanup Workbench"
```

```bash
~/venvs/rom-cleanup-workbench/bin/python rom_cleanup_workbench.py ~/roms
```

Sans affichage graphique, par exemple via SSH, la version terminal démarre d'elle-même. Avec un affichage graphique, la fenêtre s'ouvre (il faut `python3-tk`) ; avec `--tui`, la version terminal démarre quand même. Plus d'informations dans [Version terminal (Linux)](#version-terminal-linux).

### Ce qui se passe ensuite

Le programme ouvre la fenêtre d'analyse et y affiche tout ; il n'écrit rien dans le terminal et n'y demande rien. Les questions, les messages et le choix du dossier apparaissent aussi dans la fenêtre, dans la langue du programme, jamais comme fenêtres surgissantes de Windows ; Entrée choisit le bouton présélectionné et Échap répond Non. Sans dossier, la fenêtre demande le dossier. Les fichiers ne sont supprimés qu'après la confirmation dans la fenêtre. **Les fichiers supprimés ne vont pas dans la Corbeille.**

| Option | Effet |
| --- | --- |
| `--review all` | ouvre la fenêtre avec `À supprimer` pour ce démarrage |
| `--priority USA Europe Japan none` | fixe la priorité pour cette exécution |
| `--delete-tag Hack Hacks Proto` | fixe les mots à supprimer pour cette exécution |
| `--config file.json` | utilise une autre configuration |
| `--report-only` | sans fenêtre : affiche seulement le rapport dans le terminal |
| `--yes` | sans fenêtre : mettre à jour la copie de référence du dépôt de jeux sans demander ; la collection est seulement lue. Un dossier sans dépôt de jeux reçoit un message |
| `--scan-all` | sans fenêtre : analyser tous les dossiers de plateforme de la collection dans la base de données de son dépôt de jeux (on indiquez le dépôt de jeux ou le dossier `roms`) ; ne supprime rien |
| `--deep-scan` | avec `--scan-all` : analyse approfondie, relit chaque fichier au lieu des seuls fichiers nouveaux et modifiés (`--full` marche toujours) |
| `--all` | avec `--report-only` : montre aussi les jeux sans fichier marqué |
| `--tui` | utilise la version terminal au lieu de la fenêtre (automatique sous Linux sans affichage graphique) |
| `--ascii` | version terminal avec des caractères ASCII seulement (automatique sur la console Linux) ; implique `--tui` |

Les options de la ligne de commande et leur aide (`--help`) sont toujours en anglais.

Les tests se lancent avec `python -m unittest`.

## La collection : de nombreuses plateformes et la base de données

Le plus souvent, les jeux sont dans un dossier commun, séparés par plateforme, comme `roms/nes`, `roms/snes`, `roms/n64`. Si vous choisissez ce dossier `roms` ou son dépôt de jeux (voir plus bas), le programme affiche la **vue d'ensemble** de toutes les plateformes. Dès lors, il démarre sans dossier toujours avec la vue d'ensemble du dernier dépôt de jeux utilisé, même si une plateforme était ouverte en dernier ou si vous avez choisi directement un dossier de plateforme ; il le retient au choix et à chaque fermeture. Un dossier `roms` est un dossier qui a déjà un dépôt de jeux ou une base de données de la version 0.24, ou qui ne contient lui-même aucun fichier ROM mais des sous-dossiers. Les fichiers d'accompagnement comme `info.txt`, les images ou les PDF ne comptent pas comme fichiers ROM. Un dossier de plateforme, le programme ne l'ouvre que comme partie de sa collection. Tout autre dossier, il le refuse avec un message : il n'analyse plus un dossier seul sans collection.

**Le dépôt de jeux.** Le programme n'écrit rien dans votre collection. Tout ce qu'il écrit se trouve dans un dossier à lui à côté d'elle, le dépôt de jeux :

```
Game-Repository/
+--- Originals/     votre collection (le dossier roms) ; seulement lue, peut aussi se trouver ailleurs
+--- Database/      repository.json (où se trouve la collection) et la base de données avec analyses, marques et plan
+--- Golden Copy/   construite par le programme (F12) : seulement ce qui reste, noms standard, un nouveau gamelist.xml
+--- Targets/       seulement sur demande (b) : Batocera/roms, Anbernic Linux/Roms, Anbernic Android/ROMs
```

**Le plan.** Ce que vous décidez reste comme plan dans la base de données et n'agit que dans la copie de référence : marques (`x`, `k`), fusions (`j`, `v`), noms (`F2`), systèmes (`t`), informations de jeu modifiées (`e`) et complétées. Chaque partie peut être annulée : `x`/`k` à nouveau, `j` sur le dossier qui rejoint un autre, `F2` avec le champ vide, `t` avec le champ vide, `Collections...` → `Retirer` avec *Annuler*. `F12` en construit la copie de référence, `b` à partir d'elle les exports.

Si vous choisissez un dossier `roms` qui n'a pas encore de dépôt de jeux, le programme demande s'il doit en créer un et propose un dossier à côté de la collection : `Game-Repository` (ou `Game-Repository <nom>` s'il existe déjà). Si le dossier `roms` s'appelle `Originals`, c'est le dossier qui le contient. `Créer` accepte la proposition, `Ailleurs...` choisit un autre dossier, `Annuler` ne crée rien. Ensuite il demande un nom pour le dépôt de jeux ; il propose le nom du dossier `roms` (ou du dossier qui le contient, s'il s'appelle `roms` ou `Originals`). Le nom est enregistré dans `repository.json` et figure dans la ligne de titre et dans le menu pour changer. Le dépôt de jeux ne peut pas se trouver dans la collection elle-même. Si la collection se trouve dans le dépôt de jeux, son chemin est enregistré en relatif dans `repository.json`, sinon en entier ; elle peut donc aussi être sur un autre lecteur. La ligne de titre de la vue d'ensemble nomme les deux dossiers : `Dépôt de jeux : …   Collection : …`.

**Un Game-Repository reste sur son système d'exploitation.** `repository.json` note s'il a été créé sous Windows ou sous Linux ; pour les plus anciens, cela découle du chemin de la collection (`O:\…` ou `\\NAS\…` signifie Windows, `/volume1/…` signifie Linux). Les chemins qu'il contient ne valent que sur son propre système, et le programme ne les traduit pas. Si tu ouvres un Game-Repository de l'autre système, le programme le refuse avec un message, dans la fenêtre, dans la version terminal et en ligne de commande. Il n'en crée pas non plus de nouveau à sa place, et `repository.json` reste inchangé. Si la collection se trouve dans le Game-Repository et que son chemin y est donc relatif, cela marche sur les deux systèmes. Pour tester sous Linux, copie la collection et crée là-bas un Game-Repository propre.

**Plusieurs dépôts de jeux.** Le programme retient chaque dépôt de jeux ouvert. S'il en connaît au moins deux, `f` (ou `Dossier...`) dans la vue d'ensemble affiche d'abord un petit menu avec leurs noms ; un clic ouvre celui choisi, `Autre...` choisit un dossier comme avant. Un dépôt de jeux qui n'existe plus n'apparaît pas dans le menu. Dans une plateforme, `Échap` mène d'abord à la vue d'ensemble ; c'est là qu'on change.

**Passage depuis la 0.24.** Jusqu'à la version 0.24, la base de données se trouvait dans le dossier caché `.rom_cleanup_workbench` du dossier `roms`. À la création du dépôt de jeux, elle est copiée entièrement dans `Database`, avec toutes les analyses, modifications à la main et réglages propres ; une nouvelle analyse n'est pas nécessaire. L'ancienne reste et n'est plus utilisée ; un message dit que vous pouvez la supprimer.

**La base de données.** La base de données SQLite du dossier `Database` enregistre les résultats de chaque analyse : fichiers, tailles, dates de modification, contenu des ZIP avec sommes de contrôle. À partir de là, le programme recalcule les décisions en un instant à l'ouverture d'une plateforme. Les réglages modifiés agissent donc tout de suite, sans nouvelle analyse. Elle contient aussi les modifications à la main (`k`/`x`), les réglages propres de chaque plateforme et le plan. C'est le dossier qui compte : si un dossier de plateforme n'existe plus, la vue d'ensemble efface à l'ouverture tout ce que la base de données savait de lui, réglages propres et `sans jeux` compris. Un nouveau dossier du même nom repart de zéro. Un dossier renommé dans l'Explorateur repart aussi de zéro ; `F2` fixe le nom dans la copie de référence sans renommer le dossier. Si le dossier `roms` lui-même n'est pas joignable, par exemple un lecteur réseau sans connexion, rien n'est effacé.

**La vue d'ensemble** affiche par plateforme : fichiers et jeux ; sous `Supprimer` les ROM en trop marquées pour suppression (`ROMs en trop`) et les jeux dont aucun fichier ne resterait (`jeu entier`) ; sous `Métadonnées` à quel point les informations des jeux sont complètes (`complètes`) et les entrées du `gamelist.xml` qui n'ont pas été reprises (`orphelines`) ; puis la dernière analyse et l'état (`non analysée`, `à jour` ou `modifiée` si des fichiers ont été ajoutés, retirés ou modifiés depuis), avec le total en dessous. Un trait sépare le total des plateformes ; l'état `modifiée` est en jaune (dans la fenêtre, toute la ligne). Un clic sur l'en-tête `Plateforme`, `Fichiers`, `Jeux`, `ROMs en trop`, `jeu entier`, `complètes` ou `orphelines` trie selon celui-ci, un second clic dans l'autre sens ; une flèche indique le sens, le total reste en bas, les plateformes sans chiffres viennent en dernier et le choix est mémorisé. Les plateformes sont groupées par fabricant : une ligne d'en-tête verte nomme le fabricant, par exemple Nintendo, Sega ou Sony, avec les sommes de ses plateformes, et ses plateformes figurent en retrait en dessous. Les fabricants suivent l'ordre alphabétique ; les émulateurs arcade de divers fabricants (MAME, FinalBurn), les consoles imaginaires, le PC ainsi que les moteurs et portages forment leurs propres groupes, et les dossiers sans fabricant connu viennent en dernier sous `Autres`. Triées par plateforme, les plateformes d'un fabricant suivent l'année de sortie de leur console, la plus ancienne d'abord (`nes`, `gb`, `snes`, `n64`) ; un second clic inverse l'ordre, et les moteurs et portages sans année suivent par nom. Triées par une colonne de chiffres, le chiffre s'applique au sein de chaque fabricant. Dans la fenêtre, un fabricant se replie avec la flèche devant son nom.

**Chaque plateforme en groupe.** Chaque plateforme figure comme ligne d'en-tête avec le nom qu'elle reçoit dans la copie de référence et ses chiffres ; en dessous, en retrait, figurent ses dossiers, d'abord le sien avec le nom de sa collection, puis ceux qui y entrent, par exemple `tg16cd`, en dessous `BUDZ71: tg16cd  → tg16cd`, ou `pcenginecd`, en dessous `BUDZ71: pcenginecd  → pcenginecd` et `35XXPro: PCECD  → pcenginecd`. Un dossier propre figure avec le nom du dossier `roms`, celui d'une collection incluse avec le nom court de cette collection. La ligne du dossier propre montre, comme les dossiers qui entrent dans la plateforme, ses propres fichiers, son dernier scan et son état ; jeux, suppressions et métadonnées sont décidés par les règles sur tous les dossiers de la plateforme, ils sont dans la ligne d'en-tête, comme la somme des fichiers. Des touches comme `Entrée`, `j`, `n` ou `t` agissent sur elle comme sur la ligne d'en-tête.

| Bouton | Touche | Effet |
| --- | --- | --- |
| `Ouvrir` | `Entrée` | ouvre la plateforme surlignée dans la liste habituelle (aussi double clic) |
| `Analyser` | `r` ou `F5` | analyser la plateforme sélectionnée (avec les dossiers qui s'y fondent) ; la vue d'ensemble reste ouverte, `Entrée` ouvre la plateforme |
| `Tout analyser` | `a` | analyse toutes les plateformes l'une après l'autre ; chacune est enregistrée tout de suite et ses chiffres apparaissent aussitôt dans la vue d'ensemble ; `Annuler` garde celles qui sont finies ; ne supprime rien |
| `Analyse approfondie` | `d` | interrupteur (point rouge) pour Analyser et Tout analyser : relit chaque fichier au lieu des seuls fichiers nouveaux et modifiés |
| `Copie de réf...` | `F12` | créer ou mettre à jour la copie de référence de toutes les plateformes analysées, après une seule question (voir plus bas) |
| `Fusionner...` | `j` | prévoir que la plateforme surlignée rejoigne une autre dans la copie de référence : `j` sur la source, puis `j` sur la cible ; `Échap` annule ; `j` sur une plateforme qui en rejoint une autre l'annule (voir plus bas) |
| `Renommer...` | `F2` | prévoir le nom qu'un dossier sans système reconnu reçoit dans la copie de référence (voir plus bas) |
| | `t` | définir quel système contient la plateforme sélectionnée (voir ci-dessous) |
| | `v` | refondre en un seul les dossiers d'un système que `j` garde séparés, après une question (voir plus bas) |
| `Exporter...` | `b` | copier la copie de référence pour un système cible dans `Targets` du dépôt de jeux (voir plus bas) ; grisé tant qu'il n'y a pas encore de copie de référence |
| `Voir la copie de réf.` | `g` | voir la copie de référence, en jaune : une ligne par dossier (voir plus bas) ; `Entrée` montre les jeux d'un dossier en colonnes triables et dedans chaque jeu, `o` l'ouvre dans l'Explorateur ; là aussi les profils de cible (`p`, `+`, `e`, `Suppr`, `b`) |
| `Collections...` | | inclure un autre dossier `roms` avec ses jeux dans votre collection ou l'en retirer, seulement dans la base de données (voir plus bas) |
| `Masquer les vides` | `h` | interrupteur (point rouge) : masque les dossiers sans fichier de jeu, par exemple `bios` ou un dossier avec seulement `info.txt` ; les fichiers annexes ne comptent pas comme fichiers de jeu ; le choix est mémorisé |
| `Dossier...` | `f` | choisir un autre dépôt de jeux ou un autre dossier `roms` ; si au moins deux dépôts de jeux sont connus, d'abord un menu avec leurs noms |
| | `n` | marquer le dossier sélectionné comme `sans jeux`, la deuxième fois comme `exclu`, la troisième de nouveau normal (voir plus bas) |
| | `q` ou `Échap` | ferme le programme |

Les touches sont les mêmes dans la fenêtre et dans la version terminal. La ligne au-dessus du tableau nomme les principales ; `F1` ou `?` les montre toutes.

**Analyser.** Une analyse est d'habitude rapide : elle ne lit que les fichiers nouveaux et modifiés (reconnus par leur nom, leur taille et leur date de modification) et reprend tout le reste de la base de données. Avec `Analyse approfondie`, chaque fichier est relu. `F5` dans la liste analyse rapidement la plateforme ouverte. `Copie de réf...` inscrit tout de suite les fichiers supprimés et renommés ; aucune nouvelle analyse n'est nécessaire ensuite.

**Retour à la vue d'ensemble** : dans la liste `Échap`, `q` ou le bouton `Vue d'ensemble`, dans la version terminal aussi `o`. `Échap` ou `q` dans la vue d'ensemble ferme le programme ; pour sortir tout à fait, on appuie donc deux fois. Cela vaut aussi si vous choisissez directement un dossier de plateforme : il appartient à sa collection, et `Échap` mène à sa vue d'ensemble.

**Le gamelist.xml.** Si un dossier de plateforme contient un `gamelist.xml` (EmulationStation, RetroPie, Batocera, ES-DE, ARRM), l'analyse le lit et reprend dans la base de données ce qui peut être vérifié : nom, description, note, date, développeur, éditeur, genre, joueurs, région, favori, temps de jeu et les liens vers les fichiers multimédias comme les images et les vidéos, par catégorie (`wheel` et `logo` restent distincts même s'ils pointent vers le même fichier). Tous les autres champs sont conservés tels quels. Le nombre de `<genreid>` (par exemple `1538`) vient de la liste des genres de Recalbox : genre principal × 256 plus sous-genre, donc `1538` = `0x0602` = Sport, sous-genre 2 « Simulation sportive » ; des outils comme ARRM l'écrivent lors du scraping. La vue du jeu affiche le nombre avec son nom, par exemple « 1538 – Simulation sportive (Sport) ». Il n'a rien à voir avec les numéros de genre de ScreenScraper. Si une plateforme a des numéros de genre, la liste affiche une colonne `Genre`. Un clic sur son en-tête trie les jeux par genre (dans l'ordre de la liste Recalbox, les jeux sans genre en dernier, par nom au sein d'un genre), un second clic ou un clic sur `Fichier` de nouveau par nom ; le choix est mémorisé. Dans le formulaire de modification, `Genre (liste Recalbox)` choisit le numéro parmi tous les genres Recalbox ; le champ texte `Genre` reste libre à côté. Un numéro choisi à la main est conservé lors d'une nouvelle importation. Ne sont pas repris, et comptent comme problèmes, les entrées dont la ROM n'est pas dans le dossier de la plateforme et les liens vers des fichiers qui n'existent pas. Les chemins d'un autre ordinateur comme `/home/pi/RetroPie/roms/nes/…` sont réécrits vers le dossier de la plateforme et comptés comme remarques. Le fichier n'est lu que s'il a changé ; un `gamelist.xml` modifié met l'état sur `modifiée`. Le fichier lui-même n'est pas modifié. Le stockage, c'est la base de données, pas le `gamelist.xml` : si le fichier est supprimé, les informations restent ; si en revanche une ROM ou un fichier multimédia disparaît du dossier, il disparaît aussi de la base de données, et une ROM supprimée emporte ses informations. Sous `Métadonnées`, la vue d'ensemble indique dans `complètes` à quel point les informations des jeux sont complètes, et dans `orphelines` ce qui n'a pas été repris. Pour `complètes`, chaque jeu reçoit des points : description et image 3 chacune, note, date, développeur, éditeur, genre, joueurs, vidéo et boxart 1 chacun, 14 au total. Comptent comme image `image`, `screenshot`, `snap`, `mix` et les images de titre, comme boxart `boxart`, `box`, `cover`, `3dbox` et `thumbnail`. C'est le fichier du jeu ayant le plus de points qui compte ; la plateforme affiche ses points rapportés à tous les points possibles, arrondis vers le bas, donc 100 % seulement si chaque jeu a tout. Un jeu avec seulement un nom et une image obtient 3 points sur 14, soit 21 % ; après le nom de la plateforme, un texte gris indique combien d'entrées ont été reprises. Si le fichier est abîmé, rien n'est repris et l'existant reste.

**gamelist.xml et médias hors du dossier de la plateforme.** Si le dossier de la plateforme n'a pas son propre `gamelist.xml`, le Workbench cherche là où les frontends le rangent, dans cet ordre : `~/ES-DE/gamelists/<plateforme>/` (ES-DE), `~/.emulationstation/gamelists/<plateforme>/` (EmulationStation, RetroPie) et sous Linux `/etc/emulationstation/gamelists/<plateforme>/`. Le nom du dossier de la plateforme vaut nom du système. Les chemins comme `%ROMPATH%/nes/…` se rapportent au dossier de la plateforme. La ligne grise et le rapport nomment l'endroit. Les médias, le Workbench les cherche aussi dans `~/ES-DE/downloaded_media/<plateforme>/` (ou dans le dossier de médias choisi dans les réglages d'ES-DE) ainsi que dans `~/.emulationstation/downloaded_media/` et `downloaded_images/`. Ces médias hors de la collection sont affichés et copiés dans la copie de référence, mais jamais modifiés.

**Médias dans les sous-dossiers.** À chaque analyse, le Workbench cherche en outre dans tous les sous-dossiers d'une plateforme des images, vidéos et manuels que le `gamelist.xml` ne nomme pas déjà. N'est attribué que ce que le nom dit sans ambiguïté : un dossier par catégorie avec le nom de la ROM (`wheel/10yard.png`, `marquees/10yard.png`) ou nom de la ROM, séparateur (`-`, `.` ou `_`) et catégorie dans un dossier quelconque (`downloaded_images/10yard-wheel.png`, `game.image.jpg`). Les dossiers des systèmes cibles comptent aussi comme dossier par catégorie : `Imgs` (le Linux d'Anbernic, Onion) comme image, `preview` (muOS) comme capture d'écran ; ainsi un dossier sans `gamelist.xml`, par exemple un export vers Anbernic Linux, apporte lui aussi ses images quand on l'inclut. Si plusieurs ROM conviennent, le nom le plus long gagne (`sf2ce-image.png` appartient à `sf2ce.zip`, pas à `sf2.zip`) ; il n'y a pas d'attribution par ressemblance. Ce qui n'est pas univoque reste sans ROM. Chaque ROM de jeu sans entrée dans le `gamelist.xml` reçoit une entrée vide avec le nom avant la première parenthèse ; les fichiers BIOS (`BIOS` dans une parenthèse ou noms connus comme `neogeo`, `pgm`, `skns`), les fichiers auxiliaires des frontends (`Scan_for_new_games.alg` de Batocera et Knulli, `Scan_for_new_games.easyrpg` d'ArkOS), les scripts de démarrage de RetroPie (`+Start Amiberry.sh`, `+Start DOSBox.sh` : ils lancent l'émulateur sans jeu ; contrairement aux autres, ils n'entrent pas non plus eux-mêmes dans la copie de référence), les fichiers vides (0 octet, comme `menu.ldb` d'ArkOS) ainsi que les sauvegardes et réglages des émulateurs (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` et semblables ; aussi ceux qui comptaient auparavant comme jeu, à la prochaine analyse) ne comptent pas comme jeu et ne reçoivent pas de médias. Ils n'entrent pas dans le `gamelist.xml` de la copie de référence, mais le fichier lui-même oui, car le frontend l'attend là. Un dossier qui, en dehors de tels fichiers auxiliaires et vides, ne contient aucun jeu et des fichiers d'un émulateur (`easyrpg` avec seulement `Scan_for_new_games.easyrpg`, un `menu.ldb` vide et un fichier journal ; `astrocde` avec seulement `mame/cfg/astrocde.cfg`) ne compte pas comme dossier de jeux : il n'entre pas dans la copie de référence, et ce qu'un `F12` précédent en a copié, le suivant le retire. Après le nom de la plateforme, un texte gris dit combien de médias sont attribués et combien sont restés sans ROM ; les médias trouvés comptent pour `complètes` comme ceux du `gamelist.xml`.

**Médias par comparaison des noms.** Si aucun nom de fichier ne correspond exactement, le Workbench associe un média par la même comparaison des noms que pour les ROM (règle 1) : `images/PacMan (USA) (Namco)-image.png` appartient à `Pac-Man (USA).nes`, `Bard's Tale, The (USA)-image.png` à `Bard's Tale  The (USA).nes`. Si un fichier du jeu a exactement les mêmes parenthèses, le média lui appartient, sinon à tous les fichiers du jeu. Une terminaison comme `-video` fixe la catégorie, même dans un dossier de catégorie. Ces médias ne comptent jamais comme inutilisés lors du nettoyage, et le rapport `g` les liste sous `Médias associés en comparant les noms` pour vérification.

**Créer la copie de référence.** `Copie de réf...` dans la vue d'ensemble ou `F12` (dans la vue d'ensemble comme dans une plateforme) ne supprime rien dans votre collection. Il place à la place tout ce que les règles gardent dans le dossier `Golden Copy` du dépôt de jeux, en vraies copies :

- Les fichiers marqués ne sont pas copiés ; les fichiers gardés perdent le numéro devant le nom (`057 Robocop (USA).nes` arrive comme `Robocop (USA).nes`, règle 10). Si le jeu n'a pas d'entrée dans un `gamelist.xml` ni d'entrée d'un donneur, il prend le nom du nouveau fichier : « Robocop » au lieu de « 057 Robocop ». Un nom que vous avez changé avec `e` reste.
- Les fichiers qui n'ont qu'un numéro comme nom (`000501.chd`, comme dans certains packs pour consoles portables) reçoivent dans la copie de référence le nom de leur jeu tiré du `gamelist.xml`, tel qu'il y figure, avec la région si elle y est : `Speed Racer.chd`, `Spider-Man 2 - Enter - Electro (USA).chd`. `:` devient ` -`, les autres caractères que Windows n'accepte pas (`? * " < > | /`) disparaissent. Les fichiers du même numéro (`000501.cue` et `000501.bin`, une sauvegarde `000501.srm`) reçoivent ensemble le nouveau nom, et un fichier `.cue` ou `.m3u` y nomme les nouveaux noms de fichiers. Si un tel fichier n'a pas de nom dans le `gamelist.xml`, il reste tel quel ; dans les dossiers arcade (`mame`, `fbneo` …) le numéro reste toujours, car là `1942.zip` est le nom du jeu pour l'émulateur. Si deux fichiers recevaient le même nom, le second reçoit en plus sa provenance, comme décrit plus bas.
- Les sauvegardes et réglages des émulateurs (`.srm`, `.sav`, `.state`, `.cfg`, `.nv` et semblables) vont aussi dans la copie de référence, mais ne sont pas des jeux : ils ne figurent ni dans le `gamelist.xml` ni dans le tableau des jeux, et la page d'un dossier les compte sous « Autres fichiers ». Si la même sauvegarde ou le même réglage (même nom, même sous-dossier) vient de plusieurs dossiers de la collection, la copie de référence prend le plus récent au lieu d'une deuxième copie avec `[dossier]` à côté ; l'émulateur n'en lit de toute façon qu'un.
- Chaque plateforme reçoit le nom standard de son système comme dans Knulli et Batocera (`genesis` devient `megadrive`). Les dossiers du même système finissent dans un seul ; le même fichier n'y entre qu'une fois, le même nom avec un autre contenu reçoit le dossier source en plus (`Sonic (USA) [md].gen`). Les dossiers sans système connu gardent leur nom, les dossiers `sans jeux` (par exemple `bios`) sont copiés entiers.
- Chaque plateforme reçoit un nouveau `gamelist.xml` issu de la base de données, avec vos modifications (`e`), et un média par jeu et catégorie. Tous les médias d'une plateforme sont dans un seul dossier `Media`, où qu'ils soient dans la collection (`images`, `downloaded_images`, `wheel`, `videos`, ES-DE …) ; si deux ont le même nom, le second reçoit ` [2]`. Si le fichier gardé d'un jeu n'a pas de média dans une catégorie, il prend celui d'un fichier marqué du même jeu.

Auparavant, le programme planifie en arrière-plan et demande une fois : où, combien de fichiers sont à écrire, combien sont déjà à jour, combien des siens ne servent plus, la place nécessaire et la place libre, et quelles plateformes sont laissées de côté. Si la place ne suffit pas, rien n'est écrit. Les plateformes jamais analysées ou modifiées depuis la dernière analyse sont d'abord analysées (rapidement, seulement ce qui a changé, comme `Tout analyser`) ; la ligne du bas affiche alors `Analyse …`. Cela vaut aussi pour `--yes` et pour la mise à jour avant un export.

**Mettre à jour.** La base de données tient une liste de tous les fichiers que le programme a écrits dans la copie de référence. Un nouveau passage ne copie que ce qui est nouveau ou modifié ; une nouvelle marque retire juste ce fichier de la copie de référence (et son entrée du `gamelist.xml`). Seul ce qui figure dans la liste y est jamais supprimé : les fichiers que vous avez mis vous-même dans la copie de référence restent intacts, même là où le programme voudrait écrire ; la question les nomme. La vue d'ensemble montre dans la colonne `Copie de réf.` pour chaque plateforme analysée `absente`, `à jour` ou `dépassée` (dépassée signifie : depuis la dernière construction, des fichiers, marques, réglages ou informations de jeu ont changé).

**Voir la copie de référence.** `g` dans la vue d'ensemble montre à la place de la vue d'ensemble toute la copie de référence, en jaune : une ligne par dossier de la copie de référence avec les dossiers de la collection dont il provient (`Depuis`, par exemple `famicom, nes` ou `35XXPro: A2600, atari2600`, écrits comme dans la vue d'ensemble), le nombre de jeux, la taille, les médias dans `Media`, à quel point les informations des jeux sont complètes (`complètes`, voir plus bas), s'il a un `gamelist.xml`, et l'état (`à jour`, `dépassée`, `complétée`, voir plus bas) ; en bas le total. Les dossiers sont, comme dans la vue d'ensemble, sous leur fabricant (un titre avec les totaux du groupe), dedans par année de sortie de la console, la plus ancienne d'abord. L'en-tête et la ligne d'état sont jaunes au lieu de vertes sur cette page ; la ligne d'état donne le nombre de dossiers et de jeux de la copie de référence. `complètes` se calcule comme dans la vue d'ensemble de la collection (description et image 3 points chacune, note, date, développeur, éditeur, genre, joueurs, vidéo et boîte 1 chacun, 14 en tout), mais à partir de ce qui est vraiment dans le `gamelist.xml` de la copie de référence, donc avec les compléments et les données des scrapers ; les lignes des fabricants et le total montrent la part de leurs jeux ensemble. Compte comme jeu ce que nomme le `gamelist.xml` du dossier, un fichier par jeu ; ainsi le total correspond aux jeux que la collection garde. Les pistes d'un jeu, les données et réglages des émulateurs, les sauvegardes et les fichiers BIOS sont aussi copiés dans la copie de référence, mais ne comptent pas comme jeux (voir plus bas) ; les dossiers sans `gamelist.xml` comme `themes`, `ports` ou `bezels` n'ont pas de jeux. `Entrée` (ou un double-clic) montre les jeux du dossier surligné : en haut, dans une ligne jaune, jeux, autres fichiers (pistes, données, sauvegardes, réglages, BIOS), taille, médias, entrées du `gamelist.xml` et état ; en dessous un tableau avec les colonnes `Nom` (le nom du `gamelist.xml` de la copie de référence, sinon le fichier avec son sous-dossier), `Médias` (combien), `Desc.` (✓ s'il y a une description), `Taille`, `Note` (étoiles), `Joueurs` et `Année`. Un clic sur un titre de colonne trie selon elle (nom et année croissants, les autres le plus ou le meilleur d'abord ; les jeux sans valeur sont toujours à la fin), un second clic dans l'autre sens. Si une plateforme a plusieurs dossiers dans la copie de référence, ses jeux sont sous le dossier. `Entrée` ou un double-clic sur un jeu l'ouvre comme la vue de jeu d'une plateforme : le fichier dans la copie de référence, d'où il vient (`snes/057 Game (USA).sfc`, aussi pour les fichiers renommés ou ceux d'un autre dossier), sa taille, tout ce que le `gamelist.xml` de la copie de référence dit du jeu, et ses médias ; `Entrée`, `g` ou `Échap` ramènent aux jeux. `x` verrouille un jeu pour tous les exports, `k` le libère (voir *Verrouiller des jeux*). `e` ouvre, dans la liste des jeux et dans la vue de jeu, le formulaire des informations du jeu surligné, le même que `e` dans la vue de jeu d'une plateforme. L'enregistrement se fait dans la base de données, pour le fichier dans le dossier de la collection d'où vient le jeu ; la collection elle-même reste inchangée, et ce qui a été modifié à la main reste aussi lors d'importations ultérieures. La page montre la modification aussitôt, avec `✎` sur les champs modifiés ; elle arrive dans le `gamelist.xml` de la copie de référence au prochain `F12`. Sur la page avec les dossiers de la copie de référence, `e` modifie comme avant le profil choisi. `o` ouvre le dossier surligné dans l'Explorateur (sous Linux dans le gestionnaire de fichiers) ; `g`, `q` ou `Échap` remontent d'un niveau, jusqu'à la vue d'ensemble. Le bouton `Vers la collection` en bas de la page ramène directement à la vue d'ensemble de la collection, comme `Voir la copie de réf.` dans la vue d'ensemble mène à cette page. Si la copie de référence est encore vide, la ligne d'état le dit. Dans la version terminal, il en va de même.

**Scrapers dans la copie de référence.** Votre collection reste intacte ; les images, vidéos et descriptions, vous les chargez donc avec un scraper comme ARRM ou Skraper dans la copie de référence. Le Workbench les reprend au lieu de les écraser à la construction suivante : si le `gamelist.xml` d'un dossier de la copie de référence a changé depuis la construction, le dossier apparaît comme `complétée` sur sa page. `F12` lit alors d'abord ce `gamelist.xml` et inscrit dans la base de données ce qui est nouveau, comme le complément : seulement les champs vides, jamais ce que vous avez modifié à la main (`e`), ni favoris, ni temps de jeu, ni nombre de parties, des médias seulement d'une catégorie que le jeu n'a pas encore. Il place en outre ces médias dans le dossier `Scraped` du dépôt de jeux, de sorte que même une copie de référence reconstruite de zéro les ait. Ensuite `F12` réécrit le `gamelist.xml`, avec votre collection et ce qui a été ajouté ; les exports le reçoivent aussi. La question de `F12` dit ce qui a été repris. Dans la vue de jeu, ces champs portent un ⇐.

**Profils de cible.** Sur la page de la copie de référence (`g`), vous créez des profils pour un appareil, par exemple *Consoles d'avant 2000 pour la portable* ou *Seulement des jeux de course, 32 Go au plus*. Un profil dit ce qui doit y entrer ; il ne peut rien exclure. Il a un nom (son dossier sous `Targets`), un appareil et ces critères, chacun vide pour *tous* :

- **Plateformes :** dossiers cochés de la copie de référence.
- **Année de la console de – à :** l'année de sortie de la console, pas du jeu ; il prend donc des plateformes entières (la NES est sortie en 1983).
- **Genres :** selon la liste de Recalbox ; un genre principal inclut ses sous-genres. Compte l'identifiant du genre dans le `gamelist.xml`, sinon le texte du genre (aussi dans d'autres langues et avec des synonymes comme *Shoot'em up* pour *Shooter*). Les jeux sans genre restent dehors dès qu'un genre est coché.
- **Seulement les jeux avec :** description, image, vidéo, manuel, note, joueurs ; coché, un jeu doit avoir chacun d'eux dans le `gamelist.xml` de la copie de référence. Si rien n'est coché, il n'y a aucune condition : tout jeu convient, même un jeu sans description ni image. Comptent comme image les mêmes catégories que pour `complètes` (`image`, `screenshot`, `snap`, `mix`, images de titre), comme note seulement une supérieure à 0.
- **Étoiles au moins :** de 0,5 à 5 (aussi `3,5`) ; un jeu doit avoir au moins autant d'étoiles que la vue de jeu en montre (la note de 0 à 1 du `gamelist.xml` fois 5). Les jeux sans note restent dehors dès que quelque chose est saisi ici.
- **Taille maximale en Go :** remplie à tour de rôle entre les plateformes : chaque plateforme donne à son tour son prochain meilleur jeu (par note, puis par nom), jusqu'à ce qu'aucune n'en ait plus ; les jeux sans note (ou avec 0) viennent en dernier. Si un jeu ne tient plus, il reste dehors, et sa plateforme passe au suivant. Ainsi une plateforme avec beaucoup de très bonnes notes ne prend pas toute la limite. Seul compte ce que reçoit le système cible : avec Knulli / Batocera tous les médias, avec Anbernic Linux une image par jeu, avec Android une par dossier d'ES-DE.

**Où un profil exporte.** Le formulaire contient deux dossiers. `Dossier des jeux` reçoit les dossiers des plateformes, par exemple `E:\ROMs` sur une carte SD insérée ; `Choisir...` ouvre la boîte de dialogue des dossiers de Windows, dans le terminal vous tapez le chemin. `Dossier ES-DE` ne vaut que pour Anbernic Android et reçoit `gamelists` et `downloaded_media`, par exemple le dossier `ES-DE` de la carte si ES-DE y garde ses données. Laissés vides, tout reste comme avant : `Targets/<appareil>/<profil>/<ROMs>` et `.../ES-DE` dans le dépôt de jeux. Le programme ne cherche pas de carte de lui-même. Il copie toujours, et la collection est seulement lue.

- Dans chacun de ces dossiers, l'export note dans `.rcw-export.json` ce qu'il a écrit. Seul cela est retiré par un export ultérieur quand le profil ne le prend plus ou qu'un jeu est verrouillé ; les fichiers étrangers sur la carte restent.
- **Jeux étrangers :** Si les dossiers de plateforme dans lesquels le profil écrit contiennent déjà des jeux qu'aucun export de ce profil n'y a mis, l'essai indique les dossiers et le nombre. Un fichier qui correspond exactement à celui de l'export (même taille et même heure, par exemple une copie à la main depuis `Targets`) compte comme le sien. Il y a alors trois boutons : `Vider les dossiers...` supprime, après une deuxième question, tout ce qui se trouve dans ces dossiers de plateforme, sauvegardes comprises, puis exporte à nouveau (seulement ces dossiers, jamais toute la carte) ; `Copier quand même` laisse ce qui s'y trouve et n'écrase que les fichiers de même nom ; `Annuler`.
- **gamelist.xml :** L'export fusionne ses entrées dans un `gamelist.xml` existant au lieu de le remplacer. Les entrées des jeux étrangers restent inchangées, les siennes sont remplacées ou ajoutées, les siennes de jeux que le profil ne prend plus disparaissent ; à nom de fichier égal, l'entrée de l'export l'emporte. Ce que l'appareil a écrit dans une entrée (favori, masqué, compteur de parties, dernière partie, temps de jeu et autres champs d'ES-DE et de Batocera) est conservé. Avant chaque modification, la version précédente se trouve à côté sous `gamelist.xml.bak` (seulement la dernière). Après `Vider les dossiers`, le `gamelist.xml` est réécrit. S'il ne reste aucune entrée dans un `gamelist.xml`, il est supprimé.
- Les images et vidéos de l'export vont à leur place ; les étrangères restent.

La liste `Profil :` au-dessus des lignes (ou `p`, qui passe au profil suivant) choisit un profil ; les lignes montrent alors dans la colonne `Dans le profil` combien de jeux il prend de chaque dossier (`2 sur 5`), la taille ne compte que ceux-ci, les dossiers sans jeu du profil sont gris, et en dessous figure le total (`Profil Jusqu'à 1990 (Anbernic Linux) : 412 jeux, 18 230 Mo sur 32 768 Mo`). `Entrée` sur un dossier montre ses jeux ; ce que le profil ne prend pas est gris, et la vue de jeu donne la raison (`pas dans le profil : plateforme`, `année de la console`, `genre`, `métadonnées manquantes`, `trop peu d'étoiles` ou `ne tient plus dans la taille`, pour un jeu verrouillé `verrouillé : ne va dans aucun export`). Pour le choix, le programme lit chaque `gamelist.xml` de la copie de référence ; avec une grande collection cela prend quelques secondes, et pendant ce temps une ligne rouge `Choix des jeux pour <système cible> selon le profil <nom> ...` figure en haut, et en bas la ligne d'état compte les plateformes lues (`Plateforme 12 sur 119 : nes`) avec une barre, jaune comme la barre de la copie de référence ; de même après `Modifier...` et lors d'un export avec profil ; la liste `Profil :` montre tout de suite le nouveau profil, et la ligne d'état nomme le travail en cours au lieu du message précédent. Dans le terminal l'indication figure en rouge dans la ligne d'état. Lors de l'export, le programme ne lit que les dossiers des plateformes que le profil prend ; la ligne de progression ne compte que celles-ci. Tant que le programme travaille (un profil est choisi, essai ou export), les commandes du haut sont grisées, et `Échap`, `g`, `q` et `Vers la collection` ne font rien ; la page reste jusqu'à ce que le travail soit fini. Avec un profil s'ajoute la colonne `Dans le profil` ; pour cela la colonne `Origine` cède de la place, afin que `gamelist` et `État` restent visibles. `+` (ou `Inser`, `Nouveau...`) crée un profil, `e` (`Modifier...`) change celui choisi, `Suppr` (`Supprimer`) le supprime après une question ; son dossier sous `Targets` reste. Dans le formulaire, un clic ou la barre d'espace cochent plateformes, genres et métadonnées ; les listes des plateformes et des genres sont côte à côte, chacune aussi large que son entrée la plus longue. Dans le terminal, chaque libellé est sur une ligne avec son champ, tous les champs commencent dans la même colonne ; années, taille et étoiles sont des champs courts, en gris derrière figure ce que signifie un champ vide (pour le nom et les dossiers en gris dans le champ vide) ; des lignes vides séparent nom et appareil, les conditions et les dossiers ; les listes en dessous sont plus petites, et le formulaire défile quand le terminal est bas ; `Ctrl+S` enregistre, `Échap` annule. `b` (`Exporter...`) exporte le profil choisi vers ses dossiers (sinon vers `Targets/<appareil>/<profil>`) comme un export normal, avec essai à blanc et question ; sans profil, `b` demande le système cible comme dans la vue d'ensemble. Un nouvel export du même profil y retire ce que le profil ne prend plus, mais seulement les fichiers qu'il a écrits lui-même.

**Verrouiller des jeux.** Dans la liste des jeux d'un dossier de la copie de référence (`Entrée` sur le dossier, avec ou sans profil choisi), `x` verrouille le jeu surligné et `k` le libère. Un jeu verrouillé apparaît en gris clair et en italique dans la liste et reste dans la copie de référence, mais aucun export ne le prend plus : aucun profil, ni l'export de toute la copie de référence (`b` dans la vue d'ensemble). Ce qu'un export précédent a déjà mis sur l'appareil, le prochain export vers cet endroit le retire (`b`) ; `F12` ne change rien aux cibles. La colonne `Dans le profil` recompte après le retour. Les verrous sont dans la base de données et valent pour tous les profils. Les profils sont dans la base de données. Dans la version terminal, il en va de même ; là, `b` exporte depuis la vue d'ensemble, qui montre la progression. Sous le tableau, il y a les mêmes boutons que dans la fenêtre : `Profil : <nom> (p)` (passe au profil suivant), `Nouveau...`, `Modifier...`, `Supprimer`, `Exporter...` et `Vers la collection (g)` ; dans un terminal étroit, ils passent sur une ligne de plus. Les touches restent.

**Vue du jeu, nom et rapport.** Le nom du `gamelist.xml` vaut pour tout le jeu, pas pour un fichier : l'en-tête d'un jeu affiche le nom du fichier conservé et notre titre entre parenthèses derrière, par exemple `10-Yard Fight (10yard)` ; si les deux sont identiques ou s'il n'y en a pas, seul notre titre apparaît. Dans la ligne portant le nom d'un jeu, des colonnes propres affichent la note sous forme d'étoiles côte à côte, par demi-pas (`★★★★½` pour 4,5 sur 5, avec `--ascii` `****+`), les joueurs (`1-2`) et l'année de sortie, alignés à droite les uns sous les autres ; une colonne n'apparaît que si la plateforme a ces informations, et sans information la cellule reste vide. Un clic sur `Note`, `Joueurs` ou `Année` trie les jeux selon celles-ci (meilleure note, plus de joueurs, année la plus ancienne d'abord ; jeux sans information en dernier, égaux par nom), un second clic ou un clic sur `Fichier` de nouveau par nom ; le choix est mémorisé, comme pour le genre. « Par nom » veut dire par le nom que montre la liste, pas par le nom du fichier : un fichier `000501.chd` que le `gamelist.xml` appelle « Speed Racer » figure sous S et non avant `007 - …`. Les valeurs viennent du fichier conservé ou, s'il n'en a pas, d'un autre fichier du jeu ; si des fichiers de même nom se trouvent dans plusieurs dossiers d'une plateforme (par exemple `Berzerk (USA).zip` dans le dossier propre, chez Anbernic et chez Batocera), la liste et la vue du jeu montrent les informations du fichier de son propre dossier. Les fichiers BIOS et les fichiers marqués avec `n` affichent `pas un jeu` dans la colonne `Remarque`. `Entrée` (dans la fenêtre aussi un double-clic sur un fichier) affiche à la place de la liste tout ce que l'on sait du jeu : ses fichiers avec leur décision, les champs comme la description, la note (en x / 5), la date, le développeur, le temps de jeu et le favori, les autres champs du `gamelist.xml` et les fichiers multimédias par catégorie ; il n'y a volontairement pas d'aperçus. `g` affiche le rapport gamelist : ce qui n'a pas été repris et pourquoi, les remarques, les ROM sans informations, les fichiers multimédias sans ROM et les fichiers qui ne sont pas des jeux. `n` marque les fichiers sélectionnés comme `pas un jeu` ou annule cela ; un `gamelist.xml` ultérieur n'y change rien. Ce sont toujours les règles qui décident si un fichier est gardé ou supprimé. Le résumé du `gamelist.xml` et des fichiers multimédias apparaît en gris sur une ligne à part sous la ligne de la plateforme.

**Médias dans la copie de référence.** Les médias arrivent dans la copie de référence par le `gamelist.xml` et la base de données : seulement ceux des jeux gardés, un par catégorie. Les médias inutilisés et en double restent ainsi simplement dehors, sans que rien ne soit supprimé dans la collection.

**Modifier les informations du jeu.** Dans la vue du jeu, `e` ouvre un formulaire pour le fichier : nom, nom de tri, description, note (de 0 à 5 étoiles, aussi 3,5), date de sortie (`AAAA`, `AAAA-MM` ou `AAAA-MM-JJ`), développeur, éditeur, genre, joueurs, région, langues ainsi que favori, masqué et pour enfants. Le temps de jeu, le nombre de parties et l'identifiant restent tels que le frontend et le scraper les tiennent. `Ctrl+S` ou `Enregistrer` enregistre, `Échap` ou `Annuler` revient à la vue du jeu sans enregistrer ; une valeur erronée est signalée et le formulaire reste ouvert. Les champs modifiés portent un `✎` dans la vue du jeu ; une nouvelle importation du `gamelist.xml` les laisse tels quels. La modification transforme une entrée vide en une vraie entrée. Lors de l'écriture du `gamelist.xml`, les modifications y entrent.

**Renommer des fichiers.** Dans la liste des jeux de la copie de référence (`g`, puis `Entrée` sur un dossier), `F2` prévoit le nom que reçoit le fichier du jeu sélectionné dans la copie de référence, par exemple `Captain Saver` pour `210 Captain Saver.nes` ; l'extension peut manquer. Prévu veut dire : le nom est dans la base de données, la collection reste telle quelle, et seul le prochain `F12` renomme le fichier dans la copie de référence, avec son entrée dans le `gamelist.xml`. Un nom que le dossier a déjà est refusé. Un nom vide annule la prévision. Cela compte surtout pour les appareils sans `gamelist.xml` (Anbernic Linux, Onion), qui affichent le nom du fichier.

**Le gamelist.xml de la copie de référence.** Le `gamelist.xml` de chaque plateforme de la copie de référence est refait à partir de la base de données à chaque mise à jour ; le `gamelist.xml` de votre collection reste tel quel. Il contient tous les jeux gardés, aussi ceux à entrée vide, mais aucun fichier BIOS ni autre non-jeu ; en plus tous les champs connus avec vos modifications (`e`) et ce qui a été complété, un média par catégorie, l'id et tous les autres champs tels qu'ils ont été lus. Les valeurs par défaut manquent, comme chez EmulationStation. Le bloc `<provider>` indique comme logiciel `RCW` (Rom Cleanup Workbench), avec notre page GitHub. Si plusieurs jeux conservés d'une plateforme portent le même nom, parce qu'un scraper ou une autre collection a donné un seul nom à des fichiers différents (quatre fois « Angry Birds 2 » pour `Angry Birds`, `Angry Bird 2`, `Angry bird 3` et `Angry Bird 4` ; cinq fois « Destiny of an Emperor » pour l'original et ses hacks), chacun dont le nom de fichier dit autre chose reçoit dans la copie de référence le nom tiré de son nom de fichier, par exemple « Destiny of an Emperor - Rise of Lu Bu V2 ». Restent : un nom modifié à la main (`e`), un nom qui ne diffère du nom de fichier que par la ponctuation, les noms de fichier faits uniquement de chiffres (`000592.chd`) et les dossiers arcade, où le nom de fichier est un nom court. De même, un nom fait seulement de l'initiale et du nom de fichier perd la lettre : un `gamelist.xml` trié par lettres (par exemple de `Combined_R1.1`) appelle `AETHER FIGHTER.NES` « A AETHER FIGHTER », la copie de référence « AETHER FIGHTER » ; un nom modifié à la main reste, et « A Boy and His Blob » aussi, car le nom de fichier a lui-même le « A ». La base de données garde les noms tels quels.

**Nettoyer toutes les plateformes.** `F12` dans la vue d'ensemble et `F12` dans une plateforme font la même chose : ils mettent à jour la copie de référence de toutes les plateformes analysées. Les réglages de chaque plateforme s'appliquent, ainsi que vos modifications à la main (`k`/`x`), qui sont tout de suite dans la base de données. Une erreur sur un fichier n'arrête pas les autres ; à la fin, le programme nomme ce qui n'a pas marché.

**Nom dans la copie de référence.** Dans la copie de référence, chaque plateforme reçoit le nom standard de son système, tel que l'attendent Batocera et Knulli (`SFC` → `snes`, `genesis` → `megadrive`) ; un autre système s'attribue avec `t`. Seulement pour les dossiers sans système reconnu, par exemple `Mes jeux`, `F2` (ou `Renommer...`) fixe le nom : l'actuel est proposé ; `Entrée` le reprend, `Échap` annule, un champ vide fait garder de nouveau au dossier son propre nom. Le dossier de la collection garde son nom ; le nom prévu apparaît dans la vue d'ensemble après une flèche, par exemple `Mes jeux  → handheld`, et vaut à la prochaine mise à jour de la copie de référence.

- Le nom ne doit contenir aucun des caractères `< > : " / \ | ? *`, ni finir par un point ou une espace, ni commencer par un point ou par `gamelist`.
- Si une autre plateforme porte déjà ce nom dans la copie de référence, rien n'est prévu ; pour réunir les deux, il y a `j`.
- Pour un dossier avec système reconnu, `F2` indique seulement le nom qu'il reçoit.

**Le système derrière le nom du dossier.** La vue d'ensemble reconnaît au nom du dossier quel système contient une plateforme. La référence est les noms de dossier de Batocera, que Knulli utilise aussi. Les autres noms sont ramenés à ces noms standard : les majuscules du firmware Anbernic et Miyoo (`FC` → `nes`, `SFC` → `snes`, `MD` → `megadrive`, `PS` → `psx`), d'autres frontends (`genesis` → `megadrive`, `sms` → `mastersystem`) et les noms MinUI avec l'abréviation entre parenthèses (`Super Nintendo (SFC)` → `snes`). Majuscules et minuscules ne comptent pas. Si le nom du dossier diffère du nom standard, celui-ci suit le dossier après une flèche, en gris dans le terminal : `SFC  → snes`. Fabricant, année de sortie et tri suivent le système reconnu ; ainsi `SFC` figure aussi chez Nintendo en 1990.

- Les hacks et variantes comme `snesh`, `gbh` ou `megadrive-japan` sont des systèmes à part ; ils ne sont pas rattachés au système principal.
- `PICO` signifie PICO-8 chez Anbernic et Miyoo, et la Pico de Sega dans EmulationStation. La majorité des autres dossiers décide : s'ils portent surtout les noms du firmware d'origine (`FC`, `SFC`, `MD` …), PICO-8 s'applique.
- `amiga` compte comme `amiga500`, `msx` comme `msx1`, `pspminis` comme `psp` (chez Sony) et `VARCADE` comme `arcade`.
- `t` demande quel système contient la plateforme surlignée, par exemple pour un dossier comme `Mes jeux`. Tout nom connu vaut, `SFC` comme `snes` ; un champ vide fait de nouveau reconnaître le système au nom du dossier. L'attribution reste dans la base de données.
- Les dossiers ne sont ni renommés ni déplacés ; dans la copie de référence, la plateforme reçoit le nom standard du système.

**Dossiers d'un système.** Si un système se trouve dans plusieurs dossiers, comme `ATOMISWAVE` et `atomiswave`, `sms` et `mastersystem` ou `genesis` et `md`, ils se fondent d'eux-mêmes en un seul, comme avec `j` : la vue d'ensemble montre une ligne avec les autres dossiers en retrait en dessous, et ils sont analysés comme une plateforme (doublons d'un dossier à l'autre). Dans la copie de référence, ils aboutissent dans le dossier au nom standard. Le dossier au nom standard accueille les autres même s'il ne contient lui-même aucun jeu, par exemple seulement un `gamelist.xml` : `PCECD` se trouve alors sous `pcenginecd`, et `pcenginecd` reste visible malgré `Masquer les vides`. Les autres dossiers sans jeux (comme `tg16cd` avec seulement un `gamelist.xml`) restent tels quels. La collection reste telle qu'elle est. `arcade` (et `varcade`) compte aussi comme `mame` et rejoint `mame` de lui-même : sur les appareils, les deux tournent avec le même cœur MAME, et la copie de référence a chaque set une seule fois, chaque fichier BIOS une seule fois. Si un set se trouve dans les deux dossiers avec un contenu différent (versions de MAME différentes), celui qui convient le mieux à MAME 2003-Plus reste : le Workbench compare les fichiers ROM du ZIP (nom et taille) avec le DAT que la collection apporte (`mame2003-plus.dat` ou `mame2003.dat` dans un dossier `clrmamepro`, `dat` ou `dats` de `mame` ou `arcade`, par exemple `mame/clrmamepro/mame2003/mame2003.dat`). Si les deux conviennent aussi bien ou s'il n'y a pas de DAT, les règles décident comme d'habitude ; la vue de jeu de l'autre nomme le set qui convient le mieux. Un profil cible qui nomme `arcade` prend `mame`.

- Les autres sont accueillis par le dossier qui porte le nom standard (aussi dans une autre graphie) ; s'il n'y en a pas, le premier dans l'ordre alphabétique.
- Les variantes comme `snesh`, les dossiers sans système reconnu, les dossiers avec un nom propre (`F2`) et les dossiers que vous avez intégrés ailleurs à la main restent à part. Là où le système reconnu n'est pas le bon (comme `amiga`, qui compte comme `amiga500`), attribuez-le avec `t`.
- Si un dossier doit rester une plateforme à part, `j` sur lui annule la fusion ; cela reste enregistré. `v` (ou un nouveau `j`) le refond : une question nomme chaque dossier gardé à part avec une case à cocher.

**Réunir des collections : sous Windows, via Windows.** Si vous voulez réunir plusieurs collections sur le NAS en une seule (comme la vôtre et celle d'une carte Anbernic), copiez-les avec l'Explorateur Windows via le partage réseau, pas sur le NAS lui-même (Linux, File Station, SSH). La raison : Windows traite `MAME` et `mame` comme le même dossier et les fusionne à la copie. Linux les tient pour deux dossiers et les crée côte à côte. Le NAS contient alors des dossiers et des fichiers qui ne diffèrent que par les majuscules et minuscules, et Windows ne peut plus les distinguer (voir plus bas). Si Windows demande pendant la copie s'il faut remplacer un fichier existant, c'est exactement un tel cas ; dans le doute, choisissez `Me laisser décider pour chaque fichier` et cochez-y les deux côtés. Windows garde alors les deux (la copie avec un numéro dans le nom), et le programme décide plus tard selon ses règles lequel reste. Copier par le réseau prend plus de temps, mais évite le rangement. Exception : si le partage du NAS distingue majuscules et minuscules (sous Samba `case sensitive = yes`), les doublons apparaissent aussi via Windows. Qui les a déjà et sait se servir d'un shell sur le NAS peut les résoudre avec `fix_case_twins.sh` du dossier du programme.

**Dossiers dans une autre graphie.** Si le NAS contient deux dossiers qui ne diffèrent que par les majuscules et minuscules (comme `mame` et `MAME`), Windows ne les distingue pas sur le lecteur réseau : il montre les fichiers de l'un avec la taille ou la date de l'autre. Ces dossiers comptent donc comme modifiés (jaunes) après chaque analyse, et des jeux de l'un peuvent apparaître dans l'autre. Il en va de même pour des fichiers dans un dossier, comme `Qix (USA).zip` et `QIX (USA).zip` : Windows lit l'un à la place de l'autre, leur contenu ne se distingue donc pas. L'analyse prend la taille et la date dans la liste du dossier, qui nomme les deux correctement ; une telle plateforme ne reste donc pas jaune après l'analyse. Sous Windows, la vue d'ensemble le signale une fois par démarrage du programme et nomme les dossiers et fichiers ; sous Linux, où de tels noms sont deux, non. La copie de référence ne contient aucun nom qui ne diffère que par la graphie : les dossiers se fondent en un seul, les fichiers identiques sont copiés une fois, et un fichier au contenu différent reçoit ` [2]` avant l'extension (`Qix (USA) [2].nes`), avec ses propres informations de jeu et images. La copie de référence et les exports sont ainsi utilisables aussi sous Windows et sur cartes SD (FAT32, exFAT). Le seul remède est sur le NAS : renommer ou supprimer l'un de chaque paire, ou pour les dossiers y déplacer leurs jeux dans l'un. Le programme ne modifie pas la collection.

**Exporter.** `b` (ou `Exporter...`) prépare la copie de référence pour un système cible, en copie dans le dossier `Targets` du dépôt de jeux. La copie de référence et la collection sont seulement lues. Vous choisissez seulement le système cible ; un essai indique ensuite ce qui est copié, l'espace nécessaire et l'espace libre, et seul `Exporter` copie. Tant que l'essai calcule, l'indication rouge dit : `Simulation : rien n'est encore copié.` Pour un grand profil, cela peut prendre des minutes. Si l'espace ne suffit pas, rien n'est copié. De là, vous copiez le dossier du système cible sur la carte SD. Tant qu'il n'y a pas encore de copie de référence, `Exporter...` est grisé, et `b` dit seulement qu'il faut d'abord la copie de référence.

| Système cible | Dossier dans `Targets` | Dossiers de plateforme |
| --- | --- | --- |
| Knulli / Batocera | `Batocera/roms` | noms standard (`snes`, `megadrive`) |
| RetroPie | `RetroPie/roms` | comme Knulli / Batocera, avec les noms du `platforms.cfg` de RetroPie (`amiga`, `pc`, `wonderswancolor` ; CPS et HBMAME dans `arcade`, PC Engine CD et SuperGrafx dans `pcengine`) |
| Anbernic Linux | `Anbernic Linux/Roms` | majuscules du firmware d'origine (`SFC`, `MD`, `PS`) |
| Onion (Miyoo Mini) | `Onion/Roms` | comme Anbernic Linux (une image par jeu dans `Imgs`), avec les dossiers d'Onion (`FC`, `PS`, `SEVENTYEIGHTHUNDRED`) ; pas les ports ni ScummVM, qui ont besoin de raccourcis propres à Onion |
| Anbernic Android | `Anbernic Android/ROMs` et `Anbernic Android/ES-DE` | noms d'ES-DE (`snes`, `genesis`), que prennent aussi Daijišhō et le RGLauncher |
| muOS | `muOS/ROMS` et `muOS/MUOS/info/catalogue` | noms auxquels muOS attribue lui-même un cœur (`snes`, `wsc`) ; boîte, aperçu, manuel et description dans le catalogue `<système>/box`, `preview`, `manual`, `text` |

- Si la copie de référence d'une plateforme manque ou n'est pas à jour, `b` demande d'abord : *Mettre à jour d'abord* (comme `F12`, puis l'export), *Exporter telle quelle* ou *Annuler*. Sans aucune copie de référence, il n'y a rien à exporter.
- RetroPie et Onion sont des variantes : ils reprennent la structure, les médias et les informations de jeu de Knulli / Batocera ou d'Anbernic Linux et n'ont que des noms de dossiers propres. Dans le choix, ils figurent sous leur base.
- Les systèmes que la cible ne connaît pas (par exemple `ps2` chez Anbernic Linux) sont omis et indiqués dans l'essai, de même que les dossiers sans système reconnu.
- À consulter : comment les systèmes cibles nomment leurs dossiers et où ils rangent informations et médias se trouve dans la [recherche sur les systèmes cibles](docs/target-systems-research.md) (en anglais) ; quelle extension appartient à quel système, dans la [table des extensions](docs/extensions-table.md) (en anglais).
- Si la cible met plusieurs systèmes dans un dossier (Anbernic Linux : `nes` et `famicom` dans `FC`, `ngp` et `ngpc` dans `NGP`), ils y sont regroupés. Le même fichier n'y entre qu'une fois ; le même nom avec un autre contenu reçoit en plus le nom du dossier source, par exemple `A (USA) [famicom].nes`. Le dossier au nom standard a la priorité.
- Sont copiés les jeux, c'est-à-dire les fichiers et dossiers de jeu de chaque plateforme (par exemple `Game.pc` pour DOS), ainsi que leurs informations de jeux et leurs médias de la base de données, sous la forme de la cible :
  - **Knulli / Batocera :** `gamelist.xml` et médias dans le dossier de la plateforme, comme dans la copie de référence (médias dans `Media`).
  - **Anbernic Linux :** pas de `gamelist.xml`, mais une image par jeu sous `Imgs/<nom de la ROM>.png`, comme les rangent le firmware d'origine et son Tiny Scraper. On prend la première présente parmi box art, jaquette, boîte 3D, image, capture, miniature, mix, écran titre, marquee et logo. Le firmware n'affiche que du PNG ; un JPG est converti si Pillow est installé (`pip install pillow`), sinon il est omis et compté dans l'essai. Le firmware d'origine n'affiche pas de vidéos.
  - **Anbernic Android :** `ES-DE/gamelists/<système>/gamelist.xml` et les médias dans `ES-DE/downloaded_media/<système>/covers`, `screenshots`, `titlescreens`, `marquees`, `videos`, `manuals`, etc., chacun au nom de la ROM, comme ES-DE les cherche.
- Un `gamelist.xml` dans la cible est remplacé quand quelque chose a changé.
- `snap`, `title` et `thumb` du `gamelist.xml` vont aussi avec les médias ; le `gamelist.xml` de la cible ne nomme jamais un fichier qui y manque.
- **Seulement les sous-dossiers que prévoit le système cible :** les sous-dossiers dans le dossier de plateforme de la cible, l'export les crée lui-même (`Media`, `Imgs`, le catalogue de muOS). Une collection dans un sous-dossier qui n'a pas d'entrée dans le `gamelist.xml` (par exemple `nes/HACKS` dans une ancienne copie de référence) n'est pas copiée, avec ou sans profil ; l'essai à blanc la nomme. Un jeu qui est lui-même un dossier (DOS `Game.pc`, plusieurs disques) est copié. Un profil ne compte pas non plus ces sous-dossiers comme fichiers d'accompagnement de sa plateforme.
- Ne sont pas copiés les dossiers DAT d'un gestionnaire de ROM (`clrmamepro`, `dat`, `dats`) ni aucun `gamelist.xml` de sous-dossiers ; ES-DE ne les y lit pas et avertit à chaque démarrage.
- **Fichiers des émulateurs** (sauvegardes comme `.srm` et `.state`, `.nv`, `.hi`, `.cfg`, les `.fs` de FinalBurn, tout dans des dossiers comme `cfg`, `hi`, `nvram`, `saves`, `ppsspp` ou `SAVEDATA`) ne sont jamais copiés, avec ou sans profil : ils viennent d'une collection, pas de l'appareil. Ceux de l'appareil restent dans la cible ; un export ne les écrase et ne les supprime jamais.
- **Extensions que la cible ne lance pas :** ES-DE (Anbernic Android) ne lance par système que certaines extensions et saute les autres jeux avec le message `extension is not configured in es_systems.xml` ; OpenBOR par exemple seulement en `.openbor`, pas en `.pak`. Ces jeux restent hors de l'export pour Anbernic Android, avec leur entrée dans le `gamelist.xml` et leurs médias ; la question avant l'export les nomme. La liste provient du `es_systems.xml` d'ES-DE pour Android. Pour Knulli/Batocera et Anbernic Linux, rien n'est vérifié.
- **Fichiers BIOS** comme `neogeo.zip` ou `pgm.zip` vont toujours avec un profil cible dès qu'il prend un jeu de leur dossier, quoi que demande le profil (métadonnées, étoiles, genre) ; ils ne comptent pas comme jeux.
- **Les sets parents des clones arcade** sont copiés aussi : un clone comme `mspacman.zip` ne démarre pas sans son set parent (`puckman.zip`). Si un profil prend un clone, il emporte son set parent du même dossier, même si les conditions ou la taille du profil l'excluraient sinon ; un set verrouillé avec `x` reste verrouillé. Quel set est le clone de quel autre figure dans les fichiers DAT (clrmamepro, Logiqx XML) des dossiers arcade de la copie de référence, par exemple `mame/clrmamepro/mame2003/mame2003.dat` ; si différentes versions de MAME nomment des parents différents, c'est celui qui est dans le dossier qui compte. La question avant l'export dit combien de sets parents sont copiés ainsi, et nomme les clones pris dont le set parent n'est pas dans la copie de référence : ils ne démarreront probablement pas.
- Toujours de vraies copies, aussi sur le même disque : une modification d'un fichier dans la cible n'atteint jamais la copie de référence.
- Un nouvel export dans le même dossier ne copie que ce qui est nouveau ou a changé (taille ou heure). Les fichiers de la cible que l'export ne nomme pas restent en place.


**Fusionner des plateformes.** Si la même plateforme se trouve dans deux dossiers, par exemple `A2600` et `atari2600` ou `famicom` et `nes`, `j` prévoit qu'ils n'en fassent qu'un dans la copie de référence : `j` (ou `Fusionner...`) sur la plateforme qui rejoint l'autre, puis `j` sur la cible ; `Échap` annule. Dans la collection, rien n'est déplacé, supprimé ni renommé ; `j` sur la plateforme qui rejoint l'autre annule la fusion.

- Dès lors, les deux sont une plateforme : la vue d'ensemble montre une ligne avec les nombres des deux dossiers et, en retrait dessous, le dossier qui rejoint l'autre. `Entrée` sur l'un des deux les ouvre ensemble dans une seule liste.
- Les règles comparent les deux dossiers : si le même fichier se trouve dans les deux, la copie du dossier qui rejoint l'autre est marquée. Si un fichier a le même nom mais un autre contenu, il compte comme `Zelda (USA) [famicom].nes` et est à égalité avec l'autre. Dans la liste, les fichiers du dossier qui rejoint l'autre portent son nom entre crochets après eux, par exemple `Zelda (USA).nes  [famicom]`.
- `k`, `x`, `e` et `n` valent pour le fichier dans son propre dossier ; ils restent même si vous annulez la fusion.
- Dans la copie de référence, les deux finissent dans un dossier au nom standard de la cible, avec un `gamelist.xml` commun. Un fichier que les deux dossiers gardent reçoit, du côté du dossier qui rejoint l'autre, le nom du dossier : `Zelda (USA) [famicom].nes`. D'une copie marquée du même fichier, l'entrée reprend les informations et médias qui manquent ; pour favori, temps de jeu et nombre de parties, la plus grande valeur compte.
- Les réglages propres de la cible s'appliquent.

**Numéros de liste.** Certaines collections numérotent leurs jeux à la suite, aussi directement dans le dossier de la plateforme : R36Ultra `nes` a de `001 Super Mario Bros.nes` à `500 Shatterhand.nes` parmi quelque 7 000 fichiers sans numéro. Ces numéros disparaissent dans la copie de référence, dans le dossier de la plateforme comme dans le sous-dossier, si trois conditions sont remplies : au moins 15 fichiers portent devant un numéro du même nombre de chiffres (de `001` à `500`), aucun numéro n'apparaît deux fois, et les numéros couvrent au moins 90 % de leur plage ; de temps en temps, il peut en manquer un (R36Ultra `nes` : 497 sur 500). Les autres nombres restent : `3-D WorldRunner`, `3 in 1 Supergun` ou `1942` ne font pas partie de la suite. Dans les dossiers arcade, tout nombre reste ; c'est là le nom du set. Le nom dans le `gamelist.xml` perd aussi un numéro que le nom du fichier dans la copie de référence n'a plus : `001 Super Mario Bros` devient `Super Mario Bros`. Un nom que vous avez modifié avec `e`, le programme le laisse tel quel. Les petits dossiers numérotés (moins de 15 fichiers) gardent leurs numéros ; renommez-les à la main si besoin (voir **Renommer des fichiers**).

**Fichiers de liste des jeux.** Un `.cue`, `.gdi` ou `.m3u` nomme les autres fichiers d'un jeu (`track01.bin`) ; le programme le lit pour que ces fichiers accompagnent le jeu. Il ne le lit que s'il fait au plus 1 Mo et contient du texte. Un plus grand est une image avec une mauvaise extension (par exemple un `Daytona USA (USA).gdi` de 770 Mo) : il ne nomme aucun fichier et est copié comme tout autre fichier.

**Collections dans les sous-dossiers.** Certains dossiers de plateforme contiennent des sous-dossiers avec leur propre collection de jeux, comme `famicom/# PT-BR #` (jeux traduits) ou `famicom/top100` (`001 - Super Mario Bros. 3 (USA).zip` …). Compte comme tel un sous-dossier avec au moins deux jeux différents et uniquement des ROM, de quelque type que ce soit : `gb/Featured Games` avec des fichiers `.gb` en fait partie, même si `gb` lui-même ne contient que des ZIP. Les dossiers de médias comme `images`, les dossiers de jeu comme `Game.pc`, un jeu sur plusieurs disques, les dossiers avec des fichiers de programme (`.exe`, `.dat`, `.hi`, `.nv` …) et les dossiers d'un émulateur comme `hi`, `nvram`, `cfg`, `saves` ou `snap` ne comptent pas ; ces derniers n'entrent pas non plus dans la copie de référence. Les réglages d'un émulateur pour tout le dossier (`sfc.cfg` et `smc.cfg` dans `sfc/Featured Games`) et les sauvegardes à côté des ROM (`.srm`, `.rtc` dans `gbc/Featured Games`, un `.srm` dans `nes/HACKS`) ne gênent pas : le sous-dossier compte quand même comme collection, et ces fichiers ne passent pas dans la plateforme lors de l'intégration. Un sous-dossier qui ne contient lui-même que des dossiers par lettre (`A` à `Z`, `0-9`, `#`) compte comme une collection avec les jeux de toutes les lettres, par exemple `gb/GB official game ROM complete works/A/…`.

- La vue d'ensemble les montre en retrait sous leur plateforme, d'abord avec `(non intégré)`, en jaune et en italique pour qu'on les voie. Ainsi elles restent hors de la copie de référence jusqu'à ce que vous les intégriez expressément. Elles ne sont analysées qu'à l'intégration ; mais la colonne `Fichiers` montre déjà avant combien de fichiers de jeu elles contiennent (`sfc/GAMES` avec 3 406), et `Entrée` montre leurs fichiers de jeu par nom sans rien intégrer : un `✓` devant chaque fichier dont la plateforme a déjà le nom (pour `mame/# MK #` les trois).
- `j` sur un tel sous-dossier l'intègre à sa plateforme et l'analyse aussitôt ; la ligne montre alors `top100  → famicom`. Un second `j` le laisse de nouveau dehors. Intégré veut dire : ses jeux se fondent dans la plateforme, pas dans un sous-dossier propre de la copie de référence ; les règles gardent une version par jeu à travers tous les dossiers, ainsi un sous-dossier n'ajoute que les jeux que la plateforme n'a pas déjà dans une meilleure version. Si la plateforme elle-même entre dans une autre (`sfc` dans `snes`), la ligne nomme aussi son dossier : `sfc/Featured Games  → snes` à côté de `Featured Games  → snes` venant de `snes` ; les deux peuvent être intégrés séparément. `Entrée` sur un sous-dossier intégré ouvre la plateforme ; `n`, `t` et `F2` ne valent pas pour les sous-dossiers.
- Un sous-dossier qui porte le nom d'un émulateur (`fba`, `fbneo`, `mame2003-plus` et semblables) entre de lui-même dans sa plateforme s'il contient des ROM. S'il ne contient que des sauvegardes, de la NVRAM et des réglages de l'émulateur (`aburner.fs`, `sf2.nv`), il reste dehors ; `j` décide comme pour tout autre sous-dossier.
- Un sous-dossier qui porte le nom de sa plateforme, seulement écrit autrement (comme `mame/MAME` ou `gb/GB`, après avoir déplacé un dossier dans l'autre), n'est pas une collection à part : il rejoint de lui-même sa plateforme. La plateforme affiche alors `non analysée` jusqu'à ce que vous l'ouvriez ou l'analysiez avec `r`. `j` le retire, et il reste dehors jusqu'à ce qu'un nouveau `j` l'intègre de nouveau.
- Une fois intégré, ses jeux sont analysés avec ceux de la plateforme, comme avec `j` entre deux plateformes : le même fichier dans le sous-dossier et dans la plateforme est marqué dans le sous-dossier. Dans la copie de référence, ils aboutissent à plat dans le dossier de la plateforme, sans le sous-dossier et sans dossiers par lettre ; si la plateforme elle-même rejoint une autre, ses sous-dossiers suivent. Les sous-dossiers avec seulement des fichiers d'accompagnement comme `backup/gamelist.xml` ou des journaux n'entrent pas dans la copie de référence.
- Si les fichiers d'un sous-dossier sont numérotés à la suite, le numéro disparaît dans la copie de référence : `001 - Super Mario Bros. 3 (USA).zip` devient `Super Mario Bros. 3 (USA).zip`, et il ne compte pas dans la comparaison. Sinon il reste, comme pour `1943 - The Battle of Midway (U) (PT-BR).zip`. Quand une numérotation compte comme une suite est expliqué sous **Numéros de liste** plus bas.

**Compléter depuis une autre collection.** Une collection que vous incluez sous `Collections...` comme « Seulement informations et médias » (voir plus bas), par exemple une deuxième collection ou un ancien ensemble déjà scrapé, complète d'elle-même à chaque `F12` ce qui manque ici. Elle est seulement lue, jamais modifiée. Le bouton `Compléter...` et la touche `i` pour un complément ponctuel n'existent plus ; ce qu'un complément ponctuel antérieur a apporté reste. Voici comment le complément associe :

- Les **plateformes** vont ensemble si leurs dossiers portent le même nom (majuscules et minuscules ne comptent pas) ou d'autres noms courants du même système, par exemple `genesis` et `megadrive`, `a2600` et `atari2600`, `tg16` et `pcengine`. Un dossier de l'autre collection complète aussi vos propres dossiers qui entrent dans son partenaire avec `j` ou `v` : `psp` de l'autre collection remplit donc aussi `pspminis` et `psp/PSP-`. Chaque dossier propre ne prend que dans un seul dossier de l'autre collection, d'abord dans celui du même nom. La question nomme les dossiers sans partenaire.
- Les **jeux** vont ensemble, dans cet ordre : 1. même contenu (somme de contrôle ; pour un ZIP, plus de la moitié de ses fichiers doit se trouver dans exactement un jeu de l'autre collection, car les jeux d'arcade d'une même carte partagent des puces, comme les mêmes PROM dans Pac-Man, Ms. Pac-Man et Pengo ; un fichier unique que deux jeux de votre collection ont en commun, comme la même piste audio dans `Crazy Taxi 2.A1.bin` et `Dead or Alive 2 (USA).A1.bin`, ne compte pas par son contenu, seulement par son nom ; de même un fichier qui se trouve dans des jeux différents de l'autre collection, alors que les copies d'un même jeu là-bas, oui ; seuls les fichiers de taille correspondante sont lus ; les sommes des fichiers propres que l'analyse ne connaissait pas encore, la base de données les garde, un nouveau passage ne les relit pas), 2. même nom de fichier, 3. le même jeu dans la même région, selon la même comparaison de noms que les règles (`Pac-Man (USA)` = `PacMan (USA) (Namco)`), mais seulement si exactement une entrée correspond. Une autre région (`Contra (Japan)` pour `Contra (USA)`) ne compte pas. Une entrée sans ROM dans l'autre dossier peut tout de même correspondre par son nom (étapes 2 et 3).
- Seuls les champs vides sont **remplis** : nom, nom de tri, description, note, date, développeur, éditeur, genre, numéro de genre, joueurs, région, langues, pour enfants. Seulement pour la description, la plus longue gagne : si celle de l'autre collection est plus longue que la vôtre, elle remplace la vôtre ; Annuler ramène la vôtre. Les champs que vous avez modifiés à la main (`✎`) restent. Favori, masqué, temps de jeu, nombre de parties et dernière partie ne sont jamais repris : ils décrivent comment on a joué ailleurs.
- **Médias** (images, vidéos, manuels) sont notés si la ROM d'ici n'en a encore aucun de cette catégorie, pas même par la comparaison des noms. Dans l'autre dossier, comptent aussi les médias auxquels son `gamelist.xml` ne renvoie pas, si leur nom correspond exactement ou par la comparaison des noms (alors seulement même jeu, mêmes parenthèses, exactement une correspondance) ; l'essai les compte à part. Rien n'est copié : la base de données note où se trouve le fichier dans l'autre collection, et seule la copie de référence le copie (dans `images`, `videos` ou `manuals`). Si l'autre collection n'est alors pas joignable (un disque manquant, par exemple), la question de la copie de référence nomme les médias manquants ; une nouvelle analyse ne les oublie pas.
- Dans la **vue du jeu**, les champs repris portent un `⇐`, et une ligne indique d'où ils viennent. Une nouvelle importation du propre `gamelist.xml` les laisse tels quels tant qu'il n'a pas de valeur pour ce champ ; s'il en a une, c'est elle qui compte.
- **Dossiers arcade entre eux :** `F12` fait que les dossiers arcade de votre collection se complètent mutuellement, de lui-même et seulement si leurs fichiers ou informations ont changé depuis la dernière fois (`mame`, `fbneo`, `neogeo`, `cps1` …, tout ce que la vue d'ensemble range sous Arcade) : le même jeu se trouve souvent dans plusieurs d'entre eux, et ce que l'un sait manque à l'autre. Vont ensemble les fichiers du même nom dont le contenu concorde à plus de la moitié ; rien n'est lu pour cela, les sommes de contrôle sont déjà dans la base de données. S'il y a plusieurs partenaires, c'est celui qui a la plus longue description qui donne, puis celui qui a le plus de champs et de médias. Les mêmes règles que plus haut valent (champs vides, la description la plus longue). La question de `F12` le nomme : `Complété depuis les propres dossiers arcade entre eux : 12 jeu(x) …`.
- Les deux collections restent telles quelles.

Pour l'origine des champs, la base de données reçoit une nouvelle colonne (version 6) ; les versions plus anciennes du programme ne l'ouvrent plus ensuite.

**Inclure d'autres collections.** `Collections...` dans la vue d'ensemble prend dans une autre collection aussi ses jeux (`Entière`) ou seulement les informations et médias. Un nouveau pack de ROM sur le NAS devient ainsi partie de votre collection sans que vous le copiiez : seulement dans la base de données, les deux dossiers sont seulement lus. Seule la copie de référence prend dans toutes les collections le meilleur jeu.

- **Ajouter :** choisissez le dossier avec le choix de dossier habituel du programme et donnez un nom court (le nom du dossier est proposé, par exemple `Paket2`). Le dossier doit se trouver hors de votre collection et de son game repository ; un game repository propre à l'autre collection n'est pas pris en compte.
- **Vue d'ensemble :** ses dossiers sont analysés comme les vôtres et entrent d'eux-mêmes dans le dossier du même système ; en retrait en dessous, ils figurent comme `Paket2: SFC`. Un système que seule la collection incluse possède figure comme ligne propre et s'ajoute sans question. Les noms de dossiers de chaque collection sont lus séparément (`SFC`, `FC` du firmware d'origine comme `snes`, `nes`).
- **Doublons :** vos règles (région, version, `delete_tags`) valent pour toutes les collections. Si elles ne voient pas de différence, votre collection gagne, puis les collections incluses dans leur ordre. Dans la vue du jeu, un fichier d'une collection incluse figure comme `Zelda (USA).sfc  [Paket2: SFC]`.
- **Copie de référence :** si un fichier de la collection incluse gagne, il emporte les informations de la vôtre, selon les règles du complément : les champs vides sont remplis, la description la plus longue gagne, ce qui a été modifié à la main (✎) gagne. Si vous gardez (avec `k`) deux fichiers différents du même nom, celui de la collection incluse reçoit son nom en plus : `Zelda (USA) [Paket2].sfc`. Un dossier que vous avez marqué avec `n` comme « sans jeux » (`bios`, `bezels`) entre entier dans la copie de référence, comme pour votre collection, sous son propre nom : `Paket2: bios` aboutit dans `bios`, et un fichier que votre dossier `bios` a aussi reste le vôtre.
- **Injoignable** (NAS éteint, lecteur absent) : ses dossiers disparaissent de la vue d'ensemble, mais rien n'est oublié, et `F12` laisse ses jeux dans la copie de référence ; la question avant `F12` nomme la collection.
- **Majuscules et minuscules :** les dossiers d'une collection incluse qui ne diffèrent que par là (`MAME` et `mame` sur le NAS) restent dehors jusqu'à ce qu'ils soient corrigés sur le NAS ; l'indication de la vue d'ensemble les nomme.
- **Retirer :** `Collections...` → `Retirer`, nom court, question. Ses plateformes quittent la base de données, le prochain `F12` retire ses jeux de la copie de référence ; là où un jeu propre gagne de nouveau, il a ses informations. Rien ne change dans le dossier lui-même.
- **Seulement informations et médias :** après le nom court, le programme demande ce que la collection doit apporter : `Entière` (ses jeux aussi, comme plus haut) ou `Seulement informations et médias`. Une collection seulement pour les informations, par exemple un ancien ensemble déjà scrapé comme `Combined_R1.1` ou la copie de référence sauvegardée, n'apporte ni jeux ni lignes dans la vue d'ensemble. Selon les règles du complément (plus haut), elle remplit les champs vides, la description la plus longue gagne, les médias s'ajoutent, ce qui a été modifié à la main reste. `F12` le fait de lui-même avant de planifier, mais seulement si un `gamelist.xml` de la collection ou les fichiers de votre collection ont changé depuis la dernière fois ; sinon cela ne coûte qu'un coup d'œil aux dossiers. La question de `F12` dit combien de jeux ont reçu quelque chose (`Complété depuis R11 : 12 jeu(x) …`). La liste sous `Collections...` la montre avec `(seulement informations et médias)`. Pour elle, `Retirer` demande si ce qu'elle a rempli reste (`Garder` : les descriptions et les médias sauvegardés restent, son dossier peut disparaître ensuite) ou s'il est annulé (`Annuler`).
- **Sauvegarder les médias repris :** les médias que le complément (une collection « Seulement informations et médias » ou un complément ponctuel antérieur) reprend d'une autre collection, `F12` les copie après l'écriture de la copie de référence dans le game repository, dans le dossier `Donor Media` (en dessous, le chemin sans lecteur, par exemple `Donor Media\Software\ArcadeImages\Sicherung\Golden Copy\nes\Media\…`). La question de `F12` dit combien il y en a, le message suivant combien ont été sauvegardés. La copie de référence n'est pas réécrite pour cela et reste à jour. Ensuite le programme n'a plus besoin de l'autre collection ; elle peut disparaître. `Retirer` avec `Annuler` supprime aussi ses médias sauvegardés. La première exécution peut durer avec beaucoup d'images et de vidéos et demande la place correspondante ; la base de données est écrite par blocs de 500 médias, une interruption ne répète au plus qu'un bloc.
- **Dossiers seulement avec des médias :** si un dossier de système de l'autre collection n'a pas de `gamelist.xml` mais des sous-dossiers, comme le cache d'un scraper (Skraper : `downloaded_images` avec `Contra (USA)-boxart.png`, `-video.mp4` …, `manuals` avec `Contra (USA)_(us).pdf`), le complément attribue ses médias à vos jeux par le nom : exactement ou strictement selon la comparaison des noms des règles, seulement des types qu'un jeu n'a pas encore. Les manuels (PDF) s'ajoutent comme type `manual`. Si quelque chose a changé, `F12` le reconnaît à l'heure des sous-dossiers.
- **Version terminal :** le même bouton `Collections...` ; vous choisissez le dossier dans le choix de dossier et tapez le nom court.

La base de données retient les collections dans une nouvelle table (version 15, avec le type de collection version 16, avec les médias sauvegardés version 17, avec l'état de la comparaison arcade version 18) ; les versions plus anciennes du programme ne l'ouvrent plus ensuite.

**Progression.** `F12` pour toutes les plateformes et le complément travaillent en arrière-plan : la ligne du bas montre ce qui se passe (par exemple pendant le complément `Lecture de psx : 131 sur 131 entrées`, puis `Comparaison du contenu dans psx : 47 sur 131 fichiers` ; pendant le nettoyage d'abord `Planification de la copie de référence : psx (3 sur 40)`, puis `Comparaison avec la copie de référence : 40000 sur 108000 fichiers`, puis `Mise à jour de la copie de référence : 120 sur 900 fichiers` ; pour la planification (si un média est là, quelle taille a un fichier) et la comparaison, le programme lit taille et date dossier par dossier, sur un lecteur réseau bien plus vite que fichier par fichier ; avec des images de CD sur un lecteur réseau, cette comparaison peut durer de nombreuses minutes la première fois), à côté une barre de progression. Lors de l'écriture de la copie de référence et de l'export, après les 20 premières secondes s'affiche aussi le temps restant approximatif (`…, encore environ 2 h 10 min`) ; il est calculé à partir des octets déjà écrits et du temps mis, pas du nombre de fichiers, car une image de CD est cent fois plus grande qu'une ROM NES. Pendant `Tout analyser`, la copie de référence, l'export et le complément, une ligne rouge en haut dit que cela peut prendre de quelques minutes à plusieurs heures, de même tant que `j` intègre et analyse un sous-dossier. Si vous appuyez entre-temps sur une touche de la vue d'ensemble (comme `n`, `j`, `F12`), une ligne jaune dit pendant quelques secondes qu'elle n'agira qu'une fois le travail terminé ; dans la version terminal, le même message apparaît en bas à droite. La fenêtre reste utilisable, mais la vue d'ensemble est verrouillée. Tant que des fichiers sont écrits, la fenêtre ne peut pas être fermée ; la ligne du bas dit alors `Veuillez patienter`. Dans la version terminal, la barre est sous la ligne d'état de la vue d'ensemble. Si vous revenez d'une plateforme avec `Échap` ou `Vue d'ensemble`, le programme ne recalcule que cette plateforme, avec les dossiers qui lui appartiennent ; les autres lignes restent comme elles étaient (sur un NAS avec 390 dossiers, une seconde au lieu de 20). Si quelque chose a changé pour les autres sur le lecteur, la vue d'ensemble le montre au prochain chargement complet, par exemple après `Tout analyser`, `F12` ou l'ouverture de la collection. Le chargement complet de la vue d'ensemble aussi lit les dossiers de plateforme en parallèle plutôt que l'un après l'autre, en arrière-plan ; la fenêtre continue de se dessiner, mais n'accepte ni touches ni clics pendant ces secondes. Pendant ce temps, une ligne bleue en haut affiche `Lecture de la vue d'ensemble depuis la base de données …` et en bas une barre qui défile ; dans la version terminal, le texte figure dans la ligne d'état au démarrage. Ainsi elle n'apparaît plus comme « Ne répond pas », blanche ou réduite.

**Dossiers sans jeux.** Un dossier comme `bios` ou `saves` ne contient pas de jeux. `n` marque le dossier sélectionné comme `sans jeux` : il n'est ni analysé (pas non plus par `Tout analyser` et `--scan-all`) ni ouvert, ne compte pas dans le total, et `Masquer les vides` le masque ; si cet interrupteur est activé, la ligne d'état dit après `n` que le dossier est maintenant masqué et que `h` le montre. Si le dossier entrait dans un autre (par exemple `sms` dans `mastersystem`), il quitte cette fusion. Ce que la base de données savait de lui est supprimé. Un dossier `sans jeux` entre entier dans la copie de référence, tel quel (`bios`, `bezels`). De même pour un dossier de jeux laserdisc pour Daphne (`daphne`) : un jeu y est un dossier `ace.daphne` avec sa ROM dans `roms/ace.zip`, et le `gamelist.xml` nomme les dossiers `.daphne`. Il entre dans la copie de référence avec `roms/`, les dossiers de médias et le `gamelist.xml` ; sa page compte chaque dossier `.daphne` comme un jeu, et l'export emporte les entrées. S'il ne doit pas y entrer du tout, par exemple un dossier de programmes (`kodi`, `teamzt`) ou une collection par genre de nombreux systèmes (`shmups`), appuyez une deuxième fois sur `n` : l'état devient `exclu`, le dossier reste hors de la copie de référence, et le prochain `F12` retire ce qu'un précédent en avait copié. Un troisième `n` en refait un dossier normal ; il est alors `non analysée` et peut de nouveau entrer dans une fusion. Il n'y a pas de bouton pour cela, exprès. Un dossier `exclu` figure en jaune et en italique, comme un sous-dossier non intégré.

**Répartir des dossiers mixtes.** Une collection par genre ou par série comme `Retropie32: shmups` ou `Retropie32: collections` contient des jeux de nombreux systèmes. `j` sur un dossier sans système connu regarde à quelles plateformes appartiennent ses jeux ; sur un NAS cela prend quelques secondes, car le programme regarde pour cela dans les ZIP. Si des jeux appartiennent à une plateforme, il demande s'il doit les répartir et donne d'abord les chiffres : combien de jeux vont où (par exemple `pcengine 41, megadrive 29, snes 24`), combien de fichiers restent dehors et pourquoi (`set d'arcade 312, image CD 13, .bin 3`) et où se trouvera la liste des fichiers non attribués. Sinon `j` choisit comme toujours le premier dossier d'une fusion.
- La plateforme est reconnue à l'extension du fichier, pour un ZIP à l'extension du fichier de jeu qu'il contient ; le ZIP entier va alors inchangé dans le dossier. La base est une table de toutes les consoles et de tous les ordinateurs familiaux d'après RetroPie et ES-DE ([table des extensions](docs/extensions-table.md), en anglais) : les extensions qu'un seul système utilise (`.gba`, `.nds`, `.a26`, `.d64`, `.adf` …), et celles qu'une console utilise d'origine et d'autres seulement par un émulateur commun (`.sms` Master System, `.md` et `.smd` Mega Drive, `.nes` NES, `.pce` PC Engine).
- Un sous-dossier qui porte le nom d'une plateforme ou d'un émulateur (`neogeo`, `fba`, `mame2003`) lui donne ses ZIP et les fichiers de cette plateforme. Les dossiers de médias (`downloaded_images`, `snap`, `wheel`) et les sauvegardes (`.srm`, `.hi`, `.nv`, `.fs`) ne comptent pas.
- Reste dehors ce qui ne peut pas être attribué clairement : `.bin`, images CD (`.chd`, `.cue`, `.iso`, `.img`, `.pbp`), extensions de plusieurs systèmes (`.rom`, `.dsk` …) et sets d'arcade (ZIP avec beaucoup de fichiers de puces ; on ne voit pas pour quel système ils sont).
- Un sous-dossier d'un dossier sans système dont aucun fichier ne peut être attribué (`collections/pacman` avec seulement des sets MAME) figure en gris et en italique avec l'indication `pacman  (attribution impossible, voir Non répartis.txt)` et l'état `exclu`. `j` ne l'intégrerait que dans le dossier sans système, qu'aucun export ne prend ; c'est pourquoi on ne peut rien y changer : `j`, `Entrée` et les autres touches ne donnent que la raison et la liste. Ses fichiers figurent dans la liste des fichiers non répartis, même si le dossier au-dessus n'est pas réparti. En haut de cette liste figure ce qu'il faut faire : déplacer à la main les fichiers dans la collection vers le dossier de la bonne plateforme (les sets d'arcade de MAME par exemple vers `mame`) et analyser cette plateforme ; le programme lui-même ne déplace rien.
- Après `Oui`, le dossier lui-même devient `exclu`, et pour chaque plateforme apparaît un dossier avec seulement ses fichiers, par exemple `Retropie32: shmups [pcengine]`. Il entre de lui-même dans le dossier de cette plateforme, comme un sous-dossier intégré ; les règles y décident comme toujours des doublons. Si la copie de référence n'a pas encore de dossier pour une plateforme (par exemple `x68000`), le nouveau dossier devient lui-même cette plateforme. Dans la copie de référence, les jeux arrivent à plat dans le dossier de la plateforme, aussi depuis des sous-dossiers (`megaman/Mega Man.nes` devient `nes/Mega Man.nes`). `Tout analyser` ou `F12` analysent les nouveaux dossiers.
- Ce qui reste dehors figure dans le game repository dans `Non répartis.txt`, par ligne le chemin complet, la raison et, si elle est connue, la plateforme possible ; on peut ainsi le copier à la main dans les bons dossiers. Le fichier vaut pour tous les dossiers répartis ensemble et est réécrit à chaque répartition.
- `j` sur un dossier réparti demande s'il faut annuler la répartition. Alors les dossiers par plateforme disparaissent, et le dossier retrouve son état d'avant.

**Les modifications à la main** (`k`/`x`) sont aussitôt dans la base de données dans une collection ; `Échap` pour revenir à la vue d'ensemble, un autre dossier ou la fermeture ne demandent donc plus s'il faut les rejeter. Seulement pour un dossier isolé sans collection, le programme demande encore. Elles restent enregistrées, même après la fermeture, jusqu'à ce que tu exécutes ou analyses de nouveau la plateforme. Un fichier gardé avec `k` reste gardé ensuite aussi : après l'exécution, il ne compte plus comme modification en attente, perd son fond marron et porte la remarque `Conservé à la main (reste jusqu’à x)`, même après une nouvelle analyse et quand l'exécution a retiré le numéro devant son nom. Seul `x` le rend aux règles. Si un fichier change, sa modification à la main tombe.

**Paramètres d'une plateforme.** Quand une plateforme est ouverte, les paramètres affichent en haut `Paramètres généraux` ou `Paramètres propres à NES`. Avec le choix propre à la plateforme, la priorité, les mots de suppression et le choix entre fichier normal et ZIP ne valent que pour cette plateforme ; ils sont dans la base de données, et `redundanz_config.json` reste le standard pour toutes les autres. De nouveaux paramètres propres partent des valeurs standard ; revenir à `Paramètres généraux` les abandonne. La ligne sous le titre des paramètres indique où ils sont enregistrés : `redundanz_config.json` ou, avec le choix propre à la plateforme, la base de données de la collection (la langue reste dans `redundanz_config.json`). La langue vaut toujours pour tout. Dans la vue d'ensemble, ces plateformes ont un `*` après leur nom.

**Sans fenêtre**, `--scan-all` analyse toutes les plateformes, par exemple pendant la nuit :

```powershell
python rom_cleanup_workbench.py "D:\Game-Repository" --scan-all
```

Vous pouvez indiquer le dépôt de jeux ou le dossier `roms`, s'il se trouve dans le dépôt de jeux. Si la collection se trouve ailleurs, indiquez le dépôt de jeux. Si un dossier `roms` n'a pas encore de dépôt de jeux, `--scan-all` le dit et ne fait rien ; il se crée dans la fenêtre ou dans la version terminal. Avec `--deep-scan`, chaque fichier est relu (analyse complète). Rien n'est jamais supprimé ainsi.

## Fenêtre d'analyse

Comme les fichiers ZIP doivent être décompressés pour obtenir la taille, la somme SHA-256 et le nom de leur contenu, il peut falloir un moment après le choix d'un dossier avant que les résultats s'affichent.

La ligne verte du haut affiche à gauche `Rom Cleanup Workbench` et à droite le dossier ; en dessous figure en vert `Plateforme :` avec le nom du dossier ouvert en gras, suivi de `*` comme dans la vue d'ensemble si la plateforme a ses propres paramètres ; vient ensuite une ligne vide. À droite se trouvent les principales touches de la vue, dans la liste `x Supprimer`, `k Garder`, `Entrée Infos du jeu`, `F12 Effectuer le nettoyage` et `F1 / ? Aide : autres touches`, dans la vue d'ensemble `Entrée Ouvrir`, `r Analyser`, `a Tout analyser`, `F1 / ? Aide : autres touches` et ensuite `F12 Tout nettoyer`. `F1` ou `?` affiche toutes les touches à la place de la liste, classées par thème ; `Échap`, `F1` ou `?` les referme. Dans la vue d'ensemble, les deux affichent les touches de la vue d'ensemble et en dessous, sous `Bon à savoir`, ce que signifient les états, l'analyse et l'analyse approfondie. Les paramètres montrent la priorité en vigueur. Dans la vue d'ensemble, le mot `Collection` est aussi en vert. L'avant-dernière ligne verte affiche l'état, pendant l'analyse par exemple `Analyse : 120 sur 2007 fichiers`. Pendant ce temps, une barre de progression apparaît aussi au milieu. La fenêtre affiche aussi les erreurs, par exemple dans la configuration, et tant que l'analyse échoue, rien ne peut être supprimé. Pendant la suppression, la barre de progression apparaît au milieu et la ligne verte affiche par exemple `Suppression : 120 sur 500 fichiers` ; la fenêtre n'accepte aucune saisie avant la fin de la suppression. Ensuite, elle indique le résultat et retire les fichiers supprimés de la liste sans analyser à nouveau le dossier ; les fichiers qui n'ont pas pu être supprimés restent marqués. `F5` analyse à nouveau le dossier si vous le souhaitez. En bas à droite se trouvent `Paramètres...`, dans une plateforme de la collection `Vue d'ensemble` (dans la vue d'ensemble `Dossier...`) et `Analyser à nouveau` ; la copie de référence se crée dans la vue d'ensemble avec `Copie de réf...`. Il n'y a pas de bouton pour fermer : `Échap` ou `q` mène d'une plateforme à la vue d'ensemble, une seconde fois ferme le programme (comme le `X` de la fenêtre).

Si rien n'est marqué dans tout le dossier et qu'aucun fichier n'est soupçonné d'être un fichier d'état ou de sauvegarde, `Rien à faire.` clignote au milieu de la fenêtre.

Les trois boutons radio déterminent ce que montre la liste :

- `À supprimer` : les jeux dont des fichiers sont supprimés et dont au moins un reste (par défaut au premier démarrage). Les jeux dont rien ne resterait ne figurent que dans `Retirés entièrement` ; le nettoyage supprime quand même leurs fichiers marqués, et la ligne d'état les compte. Pour un jeu problématique, sa ligne de titre indique les raisons dans la colonne `Remarque`, par exemple `Orthographes différentes du nom` ; la ligne d'état compte les jeux problématiques de la vue.
- `Retirés entièrement` : les jeux dont aucun fichier ne resterait, le plus souvent parce que des mots à supprimer touchent tous leurs fichiers (par exemple `Ikaruga (Japan).cdi` avec le mot à supprimer `Japan`). Il vaut la peine de vérifier si les mots à supprimer en prennent trop. La confirmation nomme ces jeux séparément : ceux retirés par des mots à supprimer, comme demandé, et les autres.
- `Tous les jeux` : tous les jeux, par exemple pour parcourir les informations des jeux ou pour les trier par genre. Leurs fichiers peuvent alors aussi être marqués avec `x`, et les cas problématiques sans fichier marqué, comme un ZIP illisible, apparaissent aussi.

**Noms des jeux seulement.** L'interrupteur `Noms des jeux seulement` (dans la fenêtre à côté des vues, dans le terminal à droite du champ de filtre) ou `z` replie la liste sur les lignes portant les noms des jeux, sans traits de séparation : vous voyez ainsi d'un coup d'œil quels jeux a la plateforme, avec la note, les joueurs et l'année dans leurs colonnes. Le filtre, les vues et le tri par genre s'appliquent toujours. `Tab` passe d'un jeu à l'autre, `Entrée` affiche la vue du jeu du fichier conservé. `x` et `k` n'agissent que sur des fichiers ; dans la fenêtre, un double-clic ou la flèche droite déplie un seul jeu. Un second `z` affiche de nouveau les fichiers ; le choix est mémorisé.

La fenêtre retient la dernière vue choisie et les fichiers d'état ou de sauvegarde confirmés (règle 9) dans `rom_cleanup_workbench_settings.json` à côté du programme.

| Touche | Effet |
| --- | --- |
| Flèches | choisit une ligne, avec Maj plusieurs (par exemple tous les disques d'un jeu) |
| `Tab` / `Maj+Tab` | va au jeu suivant / précédent ; le premier fichier du jeu est choisi |
| `x` | marque le fichier pour suppression ; il passe à la fin de son jeu |
| `k` | garde le fichier ; il passe à la place que lui donnent les règles |
| `1` `2` `3` | les vues `À supprimer`, `Retirés entièrement`, `Tous les jeux` |
| `z` | afficher seulement les noms des jeux ou de nouveau les fichiers (comme l'interrupteur `Noms des jeux seulement`) |
| `Ctrl` + molette de la souris | agrandit ou réduit le texte (de 8 à 32 pt, jusqu'à la fermeture de la fenêtre) |
| `s` | comme le bouton `Paramètres...` : affiche ou masque les paramètres de langue, de priorité, de mots à supprimer et de ZIP ou fichier normal (voir [Paramètres](#paramètres)) |
| `/` | va au champ de filtre |
| `F12` | comme le bouton `Copie de réf...` de la vue d'ensemble : créer ou mettre à jour la copie de référence, après une question (voir [Créer la copie de référence](#la-collection--de-nombreuses-plateformes-et-la-base-de-données)) ; rien n'est supprimé dans la collection |
| `f` | dans une plateforme, seulement un avis : un autre dépôt de jeux se choisit dans la vue d'ensemble (`Échap`, puis `f`) |
| `r` ou `F5` | analyse à nouveau, relit aussi la configuration |
| `c` | affiche les crédits |
| `Entrée` | dans une plateforme de la collection : tout ce que l'on sait du jeu surligné (aussi double-clic dans la fenêtre) ; `Entrée`, `Échap` ou `q` ferme |
| `n` | dans une plateforme de la collection : marque les fichiers sélectionnés comme `pas un jeu` (par exemple un fichier BIOS) ou annule cela |
| `g` | dans une plateforme de la collection : le rapport gamelist de la plateforme |
| `e` | dans la vue du jeu : modifier les informations du jeu ; `Ctrl+S` enregistre, `Échap` revient |
| `F1` ou `?` | affiche ou masque toutes les touches |
| `q` ou `Échap` | ferme sans rien supprimer ; dans une plateforme d'une collection, les deux reviennent d'abord à la vue d'ensemble ; après des modifications à la main, le programme demande d'abord |

Des lignes horizontales séparent les jeux, et un jeu sur deux a un fond gris foncé. La colonne `Taille` montre la taille de chaque fichier en Ko, arrondie au supérieur comme dans l'Explorateur Windows (`1 234 Ko`) ; `?` signifie que la taille n'a pas pu être lue. La taille est lue pendant l'analyse. Les fichiers conservés sont affichés en gras et en vert sous `Garder :`, ceux à supprimer en rouge sous `Marqué pour suppression`. La fenêtre affiche du texte blanc en Lucida Sans Typewriter 11 pt sur fond noir. Si la police n'est pas installée, Windows choisit discrètement une police de substitution. Les fichiers déplacés à la main ont un fond marron et portent la remarque `À la main` ; tant que la ligne est choisie, elle apparaît en bleu. Les remarques du programme restent inchangées, même si elles concernent un fichier que vous avez déplacé.

`Retirés entièrement` masque tous les jeux dont il reste quelque chose, le filtre les jeux qui ne correspondent pas. **Leurs fichiers marqués n'arrivent pas pour autant dans la copie de référence.** Les jeux que vous avez modifiés à la main restent toujours visibles, sauf si le filtre les masque.

### Filtre

Le champ de filtre à gauche de la ligne du bas restreint la vue actuelle aux jeux dont un nom de fichier contient le motif. Un jeu reste complet si l'un de ses fichiers correspond. La liste se met à jour peu après la saisie ; le contenu des fichiers n'est pas lu.

- `*` remplace un nombre quelconque de caractères, `?` exactement un. Tous les autres caractères, y compris `[` et `]`, comptent littéralement, et les majuscules et minuscules ne comptent pas. Les espaces au début et à la fin ne comptent qu'entre guillemets : `" by "` trouve `Mario by Mick` mais pas `Moby Dick` ; sans guillemets, `by` trouve les deux.
- Le motif peut apparaître n'importe où dans le nom : `Beta`, `*Beta*` et `Mario?2` trouvent tous aussi `Super Mario 2 (Beta).nes`. Par conséquent, `S*` trouve tout nom contenant un `S`, pas seulement les noms qui commencent par lui.
- `Entrée`, `Tab` et la flèche vers le bas reviennent à la liste ; `Échap` vide le filtre et revient à la liste.
- Tant que le curseur est dans le champ, les touches n'écrivent que là : `x`, `k`, `Enter`, `f`, `r`, `F5` et `Échap` n'exécutent pas leurs fonctions de liste.
- Le filtre reste actif après `F5`, après la suppression et après le choix d'un autre dossier. Il n'est pas enregistré.

**Le filtre ne change que l'affichage. Les fichiers marqués masqués par le filtre n'arrivent pas pour autant dans la copie de référence.**

### Paramètres

Le bouton `Paramètres...` de la ligne du bas, ou `s`, affiche les modifications les plus fréquentes de `redundanz_config.json` dans la fenêtre principale, à la place de la liste des fichiers. À gauche se trouvent les mots à supprimer et en dessous la priorité, car les mots à supprimer décident avant la région ; à droite la langue de l'interface, le choix entre fichier normal et fichier ZIP et les favoris. `Enregistrer` ou `Annuler`, `Échap`, `Ctrl+E` ou un autre clic sur `Paramètres...` ramènent la liste. Dans la vue d'ensemble de la collection, `s` ouvre les paramètres généraux pour toutes les plateformes ; `Enregistrer` ou `Annuler` ramènent à la vue d'ensemble, et des règles modifiées recomptent les états des plateformes. Pendant ce temps, le filtre, les vues, `Analyser à nouveau` et `Dossier...` sont bloqués, et `x`, `k`, `Entrée` et `F12` ne font rien, afin que rien ne change dans la liste masquée.

- **Mots à supprimer :** Définissent quelles versions d'un jeu sont toujours supprimées. Séparés par des virgules, par exemple `Hack, Hacks`. Les fichiers qui les contiennent sont marqués pour suppression (règle 2).
- **Priorité :** Définit quelles versions régionales ont la priorité sur les autres. La meilleure région en haut ; les infos supplémentaires comme `Beta` ou `Proto` se placent après `none`, pour que ces fichiers viennent en dernier (règle 6). Choisissez une entrée et déplacez-la avec `Monter` et `Descendre`, retirez-la avec `Retirer` ou la touche `Suppr`, et ajoutez-en une nouvelle avec le champ sous la liste et `Ajouter` (ou `Entrée`).
- **Langue de l'interface :** Définit la langue que parle le programme. Choisissez parmi les six langues. Une nouvelle langue s'applique au prochain démarrage du programme.
- **Même jeu en fichier normal et en fichier ZIP :** Définit lequel des deux est conservé quand les deux sont de la même version. `Garder le fichier normal` (par défaut) marque le fichier ZIP, `Garder le fichier ZIP` marque les fichiers normaux (voir [Fichiers ZIP](#fichiers-zip)).
- **Une marque de favori ou de jeu joué (gamelist.xml) doit-elle l'emporter sur la priorité calculée ?** `Non, seulement une remarque dans la liste` (par défaut) laisse décider les règles ; un fichier qui doit être supprimé et qui, selon le `gamelist.xml`, est un favori ou a du temps de jeu reçoit la remarque `Favori ou joué – sera supprimé`. `Oui, les garder d'abord` garde, au sein d'un jeu, le fichier favori, sinon celui qui a le plus de temps de jeu ; si les règles avaient gardé un autre fichier unique, celui-ci cède la place, et les sauvegardes suivent le fichier gardé. S'applique en général ou par plateforme (`prefer_played` dans la configuration).

`Enregistrer` écrit le fichier et analyse à nouveau le dossier si la priorité, les mots ou le choix entre fichier normal et fichier ZIP ont changé ; si vous avez modifié des marquages à la main, le programme demande d'abord, car ces modifications sont perdues. Toutes les autres entrées du fichier restent telles quelles. Les valeurs erronées, comme une liste de régions vide ou deux fois la même région, sont signalées, rien n'est écrit et les paramètres restent ouverts. Si le fichier ne peut pas être lu, les paramètres ne s'ouvrent pas, afin qu'ils ne puissent pas écraser des entrées qu'ils ne connaissent pas. Avec `--config`, les paramètres modifient ce fichier ; avec `--priority`, la priorité qui y est indiquée reste valable pour cette exécution.

N'est problématique que ce qui peut être perdu involontairement. Ce que demandent les mots à supprimer est voulu, et un fichier dont le contenu se trouve dans un fichier conservé (`Contenu identique à …`) n'est pas perdu. Un jeu compte comme problématique si

- aucun de ses fichiers ne serait conservé sans que des mots à supprimer le demandent (un jeu qui disparaît entièrement à cause de mots à supprimer ou comme sauvegarde sans ROM figure dans `Retirés entièrement`, mais n'est pas problématique),
- le contenu d'un ZIP marqué n'apparaît nulle part ailleurs (`Le contenu du jeu diffère de la version conservée`),
- un ZIP est endommagé, chiffré ou illisible,
- un fichier est conservé comme fichier d'état ou de sauvegarde présumé (règle 9),
- les règles n'ont décidé que par `Égalité` et le fichier marqué a un contenu différent,
- plusieurs ZIP de la même version ont un contenu différent,
- les noms de fichiers écrivent le jeu différemment (`Title 1-2` et `Title 12`) et un fichier marqué d'une orthographe différente de celle de chaque fichier conservé a un contenu différent,
- un fichier marqué a un autre type de fichier que les fichiers conservés (`.nes` et `.sfc`) et son contenu ne se trouve dans aucun fichier conservé.

Si un mot à supprimer marque un fichier, celui-ci ne rend le jeu problématique dans aucun de ces cas.

La fenêtre utilise `tkinter`, qui fait partie de l'installation habituelle de Python sous Windows. S'il manque, le programme le signale et ne supprime rien.

## Après le nettoyage automatique

Même après le nettoyage automatique, des versions redondantes d'un jeu peuvent rester. Le plus simple pour les trouver est le filtre (touche `/` puis le nom du jeu). Vous pouvez ensuite marquer les fichiers qui restent à supprimer.

## Version terminal (Linux)

Le même programme fonctionne aussi dans un terminal texte, par exemple via SSH (PuTTY, MobaXterm), dans `tmux` ou sur la console Linux. Il montre la même liste, applique les mêmes règles et partage avec la fenêtre `redundanz_config.json`, `rom_cleanup_workbench_settings.json` et `translations.py`.

Sous Linux, elle démarre d'elle-même lorsqu'il n'y a pas d'affichage graphique (ni `DISPLAY` ni `WAYLAND_DISPLAY` ne sont définies, comme via SSH). `--tui` la démarre partout ailleurs, aussi sous Windows ; utilisez-le là où un affichage graphique existe mais où vous voulez le terminal, par exemple dans MobaXterm ou sous WSL.

Elle nécessite [Textual](https://textual.textualize.io/) (testé avec 8.2.8). L'installation et le lancement du programme sont décrits dans [Installation](#installation) et [Utilisation](#utilisation).

Sans Textual, le programme le signale et ne supprime rien. L'écran reprend les lignes de la fenêtre de haut en bas : la ligne de titre verte avec le dossier (aussi dans la vue d'ensemble de la collection, comme sur chaque page), la plateforme avec les principales touches, la liste, le champ de filtre avec l'interrupteur `Noms des jeux seulement`, les trois vues et la ligne d'état verte. Dans la liste, chaque jeu commence par son nom en gras, suivi de tirets jusqu'au bord droit ; une remarque comme `Orthographes différentes du nom` figure sur cette ligne. Dans un terminal étroit, par exemple les 80 colonnes de PuTTY, les noms de fichiers et les remarques longs passent à la ligne dans leur colonne au lieu de sortir de l'écran. `Rien à faire.` clignote avec le clignotement propre du terminal ; dans PuTTY, il faut peut-être d'abord activer le texte clignotant. Les questions et les messages apparaissent dans un cadre au-dessus de la liste, avec des boutons dans la langue du programme ; `Non` est présélectionné.

À droite de la plateforme se trouvent les touches principales ; `F1` ou `?` les montre toutes, rangées par thème. La fenêtre et la version terminal ont les mêmes touches.

| Touche | Effet |
| --- | --- |
| Flèches | choisit une ligne, avec Maj plusieurs |
| `Tab` / `Maj+Tab` | jeu suivant / précédent ; son premier fichier est choisi |
| `x` / `k` | marque les fichiers choisis pour suppression / les garde |
| `1` `2` `3` | les vues `À supprimer`, `Retirés entièrement`, `Tous les jeux` |
| `z` | afficher seulement les noms des jeux ou de nouveau les fichiers (comme l'interrupteur `Noms des jeux seulement`) |
| `/` | va au champ de filtre |
| `F12` | créer ou mettre à jour la copie de référence, après une question (comme `Copie de réf...` dans la vue d'ensemble ; depuis une plateforme, on passe pour cela à la vue d'ensemble) |
| `f` | dans une plateforme, seulement un avis : un autre dépôt de jeux se choisit dans la vue d'ensemble (`Échap`, puis `f`) |
| `s` | paramètres (dans la vue d'ensemble les généraux pour toutes les plateformes ; ensuite de nouveau la vue d'ensemble) : `Maj+Haut`/`Maj+Bas` déplacent une région, `Suppr` la retire, `Ctrl+S` enregistre, `Échap` annule |
| `r` ou `F5` | analyse à nouveau, relit aussi la configuration |
| `c` | affiche les crédits |
| `Entrée` | dans une plateforme de la collection : tout ce que l'on sait du jeu surligné (aussi double-clic dans la fenêtre) ; `Entrée`, `Échap` ou `q` ferme |
| `n` | dans une plateforme de la collection : marque les fichiers sélectionnés comme `pas un jeu` (par exemple un fichier BIOS) ou annule cela |
| `g` | dans une plateforme de la collection : le rapport gamelist de la plateforme |
| `e` | dans la vue du jeu : modifier les informations du jeu ; `Ctrl+S` enregistre, `Échap` revient |
| `F1` ou `?` | affiche ou masque toutes les touches (aussi `?`, car certains terminaux gardent `F1` pour leur propre aide) |
| `q` ou `Échap` | ferme sans rien supprimer ; dans une plateforme d'une collection, les deux reviennent d'abord à la vue d'ensemble ; après des modifications à la main, le programme demande d'abord |
| Dans une question | `Gauche`/`Droite` choisissent un bouton, `Entrée` l'actionne, `Échap` répond `Non` ; une question avec de longues lignes (un chemin, l'essai d'un export) s'élargit, jusqu'à 110 colonnes et jamais plus large que le terminal, et laisse une colonne d'espace avant la barre de défilement |

La souris fonctionne aussi : un clic choisit une ligne, la molette fait défiler, et on peut cliquer sur les vues et les boutons. Les lettres tapées dans un champ restent dans le champ, même tapées vite ou collées : un `x` dans le filtre ne marque jamais un fichier.

**Couleurs et caractères.** Avec 256 couleurs ou plus, la version terminal utilise les couleurs de la fenêtre, mais du noir derrière chaque jeu (pas de rayures). Là où le terminal n'a que 16 couleurs (`TERM=xterm`, `TERM=linux`), elle passe à des couleurs ANSI simples : sélection bleue, lignes de titre et d'état vertes, fichiers conservés en vert et marqués en rouge, lignes marron à texte noir modifiées à la main. Sur la console Linux, dans des terminaux comme `vt100` et quand la locale indique un jeu de caractères autre que UTF-8 (par exemple `en_US` ou `de_DE.ISO-8859-1`), elle ne dessine que des caractères ASCII : vues sous la forme `(*)`, cadres faits de `+`, `-` et `|`. `--ascii` l'impose. Si le terminal n'affiche que du gris et du noir, `echo $TERM` indique comment le terminal se présente. PuTTY se présente comme `xterm` (16 couleurs) ; pour les couleurs de la fenêtre, réglez *Connection → Data → Terminal-type string* sur `xterm-256color`. MobaXterm se présente comme `xterm-r6` (un ancien xterm à 8 couleurs) ; choisissez-y `xterm-256color` dans la session sous *Edit session → Terminal settings → Terminal type*, ou pour les nouvelles sessions sous *Settings → Configuration → Terminal*, et rouvrez la session. Avec n'importe quel terminal, `export TERM=xterm-256color` dans le `~/.bashrc` de l'ordinateur sur lequel tourne le Workbench fonctionne aussi. Les noms de fichier et les textes dans d'autres écritures, comme le japonais, nécessitent toujours un terminal et une police capables de les afficher.

Différences avec la fenêtre : pas de zoom du texte propre, car la police appartient au terminal ; certains terminaux zooment eux-mêmes, MobaXterm par exemple avec `Ctrl` et la molette de la souris, dans PuTTY cela se fait sous *Window → Appearance* ; et les jeux ne sont pas rayés mais commencent par une ligne de tirets. Avec 16 couleurs, les lignes vertes ont du texte noir, qui reste lisible sur un vert clair. Pendant la suppression, la version terminal supprime en arrière-plan et montre la barre de progression ; toutes les touches sont bloquées jusqu'à la fin. La fenêtre et la version terminal conservent leur vue et les fichiers de sauvegarde confirmés dans le même `rom_cleanup_workbench_settings.json`.

## Configuration : `redundanz_config.json`

Le fichier se trouve à côté du programme et est relu à chaque analyse. La langue, la priorité, les mots à supprimer et le choix entre fichier normal et fichier ZIP se modifient le plus facilement dans la fenêtre avec `Paramètres...` (voir [Paramètres](#paramètres)). Dans le fichier lui-même, il suffit de changer l'ordre dans `region_priority` et d'enregistrer le fichier :

```json
"region_priority": ["USA", "Europe", "none", "Japan", "Beta"],
"delete_tags": [],
"prefer_zip": false,
"prefer_played": false,
```

Si le fichier contient une erreur, par exemple une entrée mal écrite, aucune analyse n'a lieu et rien n'est supprimé. Voici le fichier fourni : la langue est l'anglais, la priorité USA, Europe, none, Japan, Beta, il n'y a pas de mots à supprimer, à côté d'un fichier ZIP le fichier normal est conservé, et les favoris et jeux joués reçoivent seulement une remarque. Les fichiers sans région passent donc avant les fichiers japonais. Si le fichier ou une entrée manque, les mêmes valeurs par défaut s'appliquent.

- `language` : la langue de la fenêtre, des remarques et de la sortie dans le terminal (voir ci-dessous).
- `region_priority` : régions et infos supplémentaires, la meilleure d'abord. `none` désigne les fichiers sans région connue ; les mots des autres langues (`keine`, `nessuna`, `ninguna`, `aucune`, `なし`) fonctionnent aussi. Une info supplémentaire comme `Beta` après `none` place ces fichiers en dernier (règle 6) ; `Beta` correspond aussi à `Beta 2`.
- `region_aliases` : autres orthographes d'une région, par exemple `Europa` pour `Europe`. Les formes courtes `U`, `E` et `J` des noms GoodTools comme `Title (J) [o1].nes` sont également fournies.
- `delete_tags` : les mots à supprimer, infos supplémentaires qui mènent toujours à la suppression (règle 2). Par défaut, la liste est vide. Un mot à supprimer compte comme mot entier n'importe où dans une parenthèse : `Hack` correspond à `(Hack)`, `(Hack 2)`, `(Hack by Someone)` et `(Micks Hack)`, mais pas à `(Hacks)` ni à `(Hackers)`, ni à un mot hors des parenthèses comme dans `Hack Attack (USA)` ; pour supprimer les hacks, saisissez donc `Hack` et `Hacks`.
- `part_tags` : parties d'une version, par exemple `Disc 1`.
- `prefer_zip` : `false` (par défaut) conserve le fichier normal quand un jeu existe en fichier normal et en fichier ZIP de la même version, `true` conserve le fichier ZIP.
- `prefer_played` : `false` (par défaut) laisse décider les règles pour les favoris et les jeux joués et donne seulement une remarque, `true` garde de préférence le fichier favori ou celui qui a le plus de temps de jeu (voir [Paramètres](#paramètres)).

Les anciens fichiers peuvent encore contenir `low_priority_tags`, des infos supplémentaires avec la priorité la plus basse. Le programme lit ses entrées comme si elles se trouvaient à la fin de `region_priority`, après `none` ; les paramètres les y déplacent lors de l'enregistrement, et l'entrée disparaît.

### Langue

```json
"language": "de",
```

| Valeur | Langue |
| --- | --- |
| `en` | anglais (par défaut) |
| `de` | allemand |
| `it` | italien |
| `es` | espagnol |
| `fr` | français |
| `ja` | japonais |

La langue s'applique à la fenêtre, aux remarques et à la sortie dans le terminal, et le programme la lit au démarrage : après l'avoir changée, fermez le programme et redémarrez-le. `F5` ne change pas la langue. Une valeur inconnue compte comme une erreur dans la configuration, comme décrit plus haut. Les règles décident de la même façon dans toutes les langues. Les textes se trouvent dans `translations.py`.

Pour le japonais, Windows affiche les caractères dans une police de substitution, car Lucida Sans Typewriter n'a pas de caractères japonais.

## Règles

Le programme ignore complètement certains fichiers : ils n'apparaissent nulle part et ne sont jamais supprimés. Comptent comme parenthèses `( )`, `[ ]` et `{ }`, partout de la même façon : pour le nom du jeu, la priorité, les versions et les mots à supprimer.

- Les fichiers dont le nom commence par `gamelist`, sans tenir compte des majuscules. Ce ne sont pas des fichiers ROM.
- Les fichiers cachés : noms commençant par un point, comme `.xxx` ou `.DS_Store`, et fichiers avec l'attribut Windows « caché ».

1. Les fichiers vont ensemble si le texte avant la première parenthèse est identique. Majuscules et minuscules, espaces, traits d'union et tirets bas ne comptent pas, donc `Pac-Man` = `Pac Man` = `Pac_Man` = `PacMan`. Ainsi `Title 1-2` = `Title 12` aussi. De plus, comptent comme identiques `und` = `and` = `&` = `&&`, `Sullivan's` = ``Sullivan`s`` = `Sullivan´s` = `Sullivans` (les apostrophes ne comptent pas), les chiffres romains de `I` à `IX` en tant que mot entier égaux à `1`-`9` (`Final Fantasy VII` = `Final Fantasy 7` ; à partir de `X`, ils restent tels quels, car `Mega Man X` et `Mega Man 10` sont deux jeux) et `The Title` = `Title The` = `Title, The` = `Title`. Un `The` au milieu du nom compte en revanche. De même, `vs` = `vs.` = `versus`. Un numéro devant le nom, par exemple issu d'une collection numérotée, ne compte pas : `057 Robocop vs Terminator` = `057 - Robocop vs Terminator` = `Robocop vs Terminator`. Si le nom ne se compose que du nombre (`1942`) ou si le nombre est collé au mot (`2Fast`), il reste une partie du nom ; `4 in 1` et `3 in 1` restent des jeux différents. Comme les noms ne concordent alors que grâce à la comparaison, le jeu compte comme problématique (`Orthographes différentes du nom`) si un fichier marqué de l'autre orthographe a un contenu différent de celui des fichiers conservés. De plus, vont ensemble les fichiers qui portent le même nom dans le `gamelist.xml` (le vôtre, celui d'une autre collection, d'un scraper ou modifié à la main ; les parenthèses ne comptent pas) et dont la ROM décompressée a la même taille, à condition que leurs noms de fichier ne portent pas de numéros différents (`Angry Birds` et `Angry Bird 2` restent séparés ; un numéro de liste devant comme `085` ne compte pas) : `Adventure Island Classic (Europe).zip` et `Hudson's Adventure Island (USA).zip` sont le même jeu sous deux titres. Les autres règles décident ensuite comme d'habitude, le plus souvent par la région. Le nom seul ne suffit pas, car les scrapers donnent souvent le même nom à des jeux différents. Font exception les dossiers arcade (`mame`, `fbneo` …), où les clones portent le nom de leur original, et le nom `ZZZ(notgame)`, par lequel Skraper marque les fichiers qui ne sont pas des jeux.
2. Les fichiers avec un mot à supprimer (`delete_tags`, aucun par défaut, par exemple `Hack` et `Hacks`) sont toujours marqués, même si c'est le seul fichier du jeu. `k` garde tout de même un tel fichier. La remarque indique alors `Supprimé selon le mot à supprimer (Hack) - comme demandé` ; il n'y a pas d'avertissement sur le contenu pour ces fichiers, puisque leur contenu doit disparaître. Exception : si une parenthèse nomme plusieurs régions et que l'une d'elles est exactement le mot à supprimer, mais qu'une autre est une région de votre liste de priorité, le mot à supprimer ne s'applique pas à cette parenthèse. `(Japan, USA)` est aussi la version USA : avec le mot à supprimer `Japan` et `USA` dans la liste, elle reste et est classée comme version USA ; `(Japan)` seul reste marqué. Sont aussi marqués les fichiers qu'un scraper désigne dans le `gamelist.xml` comme n'étant pas un jeu : Skraper les nomme `ZZZ(notgame):#NONGAME`, par exemple des cartouches de test, des démos et des cartouches de triche. L'indication dit alors `Pas un jeu selon le scraper (ZZZ(notgame) dans le gamelist.xml)`, et `k` garde quand même un tel fichier, car le marquage touche aussi quelques vrais jeux. Ne sont jamais marqués ici les fichiers BIOS (un BIOS connu ou « BIOS » dans le nom du fichier ou du scraper) et les dossiers arcade. Ce que le programme lui-même traite comme non-jeu, c'est-à-dire BIOS, fichiers auxiliaires de Batocera, sauvegardes et réglages, continue d'aller dans la copie de référence.
3. Parmi les fichiers restants, celui qui a la meilleure entrée dans `region_priority` est conservé. Dans une même parenthèse, la meilleure entrée compte : avec `(USA, Japan)`, la meilleure des deux. D'une parenthèse à l'autre, la moins bonne compte : `(USA) (Beta)` compte comme `Beta` (règle 6).
4. Tous les fichiers d'une même version sont conservés ensemble, par exemple `(Disc 1)` et `(Disc 2)` ou `.cue` et `.bin`. Tout le reste est marqué. Exception : si une partie seulement de ces fichiers a un numéro devant le nom (`073 Batman (USA).sfc` et `Batman (USA).sfc`), ceux avec le numéro sont conservés et les autres sont marqués (`Nom avec numéro préféré`). Deuxième exception : si deux fichiers normaux avec la même extension et les mêmes parenthèses ont le même contenu, par exemple `Bard's Tale, The (USA).nes` et `Bard's Tale  The (USA).nes`, un seul reste ; l'autre est marqué (`Contenu identique à …`). Reste celui qui a une sauvegarde, dans une collection sinon celui avec favori, temps de jeu, nombre de parties ou informations du `gamelist.xml`, sinon celui sans doubles espaces dans le nom, sinon le premier selon la règle 8. `(Disc 1)` et `(Disc 2)` ou `.cue` et `.bin` ne comptent jamais comme copies l'un de l'autre.
5. Une région absente de `region_priority` compte comme `none`. Cela vaut aussi pour des indications comme `(Rev 1)`.
6. Les infos supplémentaires comme `Beta`, `Proto` ou `Alpha` s'écrivent dans `region_priority` après `none`. Les fichiers qui les portent viennent après tous les autres, même après les fichiers sans région, et dans l'ordre de la liste : avec `none, Beta, Proto`, une Beta vient avant un Proto. Ils ne sont conservés que s'il n'y a pas de meilleur fichier du jeu. Entre eux, la région compte de nouveau, puis la version de la règle 7, puis le numéro après l'info supplémentaire : `Beta 2` l'emporte sur `Beta 1`, et `Beta 1` sur `Beta` sans numéro. Les numéros sont comparés numériquement (`Beta 10` avant `Beta 9`). Le fichier perdant reçoit la remarque `Bêta plus ancienne`.
7. À priorité égale, le numéro de version le plus élevé l'emporte, comparé numériquement (`v1.10` avant `v1.9`). Sont reconnus entre parenthèses `v1.1`, `Ver 1.1`, `Version 1.1`, `Rev 1` et `Rev A` ; dans le nom du jeu seulement la forme `Title v1.1`, aussi avec `-` ou `_` à la place de l'espace. Un fichier sans version perd face à un fichier avec version. La région compte avant la version.
8. Ensuite le fichier avec un numéro devant le nom l'emporte (`073 Batman` avant `Batman`), puis celui avec le moins d'informations supplémentaires, puis un fichier sans ZIP (avec `prefer_zip` : un fichier ZIP), puis l'ordre alphabétique. Le rapport affiche alors `Égalité`.
9. Un fichier plus petit que 1/4 du plus grand fichier du jeu est mis de côté avant les règles 3 à 8 et conservé : il pourrait s'agir d'un fichier d'état ou de sauvegarde. Il ne peut donc ni être supprimé ni évincer la vraie ROM, par exemple `1941.state` le fichier `1941.zip`. La colonne des remarques affiche alors `Fichier d'état ou de sauvegarde présumé`, et le jeu compte comme problématique. Un tel jeu apparaît dans `À supprimer` et `Tous les jeux`, même si aucun de ses fichiers n'est marqué. Lors de la suppression, le programme confirme tous les autres fichiers présumés comme légitimes : ils restent où ils sont, ne sont toujours jamais supprimés et n'apparaissent plus dans `À supprimer`, même après `F5` ou un redémarrage. La confirmation en indique le nombre. Le programme les mémorise avec leur chemin et leur taille dans `rom_cleanup_workbench_settings.json` ; si la taille change, le fichier redevient suspect. Si rien n'est marqué, `F12` propose de les confirmer sans rien supprimer. Les ZIP comptent avec leur taille décompressée. Cela ne s'applique pas à un petit fichier normal à côté d'un grand fichier normal de sa propre version, par exemple un `.cue` à côté de son `.bin`, ni à un fichier ayant la même extension que le plus grand fichier (un petit `.nes` à côté d'un grand `.nes` est une ROM sur laquelle décident les règles 3 à 8), ni aux fichiers marqués à cause de `delete_tags` ou d'un ZIP défectueux. Avec `x`, vous pouvez tout de même marquer le fichier à la main. Les sauvegardes avec une extension typique (`.srm`, `.sav`, `.eep`, `.mpk`, `.fla`, `.sra`, `.rtc`, `.dsv`, `.mcr`, `.state`, `.state1` …, `.state.auto`, `.st0` …, `.ss0` …) ne relèvent pas de cette règle : un émulateur ne charge une sauvegarde que si elle porte exactement le nom de la ROM (sans extension). Une sauvegarde n'est donc conservée que si un fichier conservé porte exactement ce nom, par exemple `Mario Kart 64 (USA).srm` à côté de `Mario Kart 64 (USA).n64`. Toute autre est marquée, même une d'une autre région ou d'une autre version comme `Mario Kart 64 (U) [!].mpk`, avec la remarque `Sauvegarde sans fichier ROM du même nom`. Les mots à supprimer s'appliquent aussi aux sauvegardes.
10. Dans la copie de référence, chaque fichier gardé perd le numéro devant le nom, avec les espaces, points, tirets ou tirets bas qui suivent : `073 Batman (USA).sfc` devient `Batman (USA).sfc`, `057 - Robocop.md` devient `Robocop.md`. Dans la collection, le nom reste tel quel. Le numéro reste si un fichier `.cue`, `.gdi`, `.m3u`, `.mds`, `.toc` ou `.ccd` appartient au jeu (il nomme les noms de fichiers dans son contenu) ou si le nom sans numéro est déjà pris. Le contenu des ZIP n'est pas renommé. Dans la ligne de titre d'un jeu, le nom apparaît tel que l'écrit le premier fichier gardé (`Street Fighter II` ou `Street Fighter 2`), toujours sans numéro ; si vous déplacez des fichiers avec `k` ou `x`, le titre suit. Un nombre ne compte comme numéro de liste que quand c'est certain : avec un zéro initial (`057`), avec un séparateur après (`057 - `, `283. `) ou si le même jeu existe aussi sans numéro (`283 Dynamite Bowl` à côté de `Dynamite Bowl (J)`) ; si un numéro d'un jeu est certain, tous ses numéros comptent comme numéros de liste. Sinon, le nombre appartient au titre et reste, dans le nom de fichier comme dans la ligne de titre : `1080 Snowboarding`, `720 Degrees`.

## Fichiers ZIP

Chaque fichier ZIP est lu entièrement, même s'il est le seul fichier d'un jeu. Son contenu est comparé aux autres fichiers du jeu à l'aide de SHA-256.

- **Même contenu qu'un fichier conservé :** le fichier ZIP est marqué et le rapport nomme le fichier au même contenu.
- **S'il reste un ZIP et un fichier normal après la sélection :** le ZIP est toujours marqué, même avec un contenu différent, s'il est le seul fichier contenant une partie comme `(Disc 1)` ou s'il est illisible.
- **Avec `Garder le fichier ZIP` (`prefer_zip`) :** C'est l'inverse : à côté d'un fichier ZIP lisible de la même version, les fichiers normaux sont marqués (`Fichier ZIP préféré`). Si le contenu d'un tel fichier n'apparaît dans aucun ZIP conservé, le rapport affiche `Le contenu du jeu diffère du fichier ZIP conservé` et le jeu est considéré comme problématique (`Le contenu d'un fichier normal marqué n'est pas conservé`). Un ZIP illisible n'évince aucun fichier normal. La priorité passe toujours en premier : un fichier normal `(USA)` l'emporte sur un ZIP `(Japan)`.
- **Plusieurs ZIP de la même version au contenu différent :** tous sont conservés et le rapport le signale.
- **Marqué, mais le contenu n'apparaît dans aucun fichier conservé :** le rapport affiche `Le contenu du jeu diffère de la version conservée`. Le fichier reste marqué.
- **Pas de région ni de version dans le nom du ZIP :** l'information est tirée des fichiers du ZIP, à condition qu'ils aient le même nom de jeu.
- **ZIP endommagé ou chiffré :** le fichier est toujours marqué, même s'il est le seul fichier du jeu. Le contenu d'un ZIP chiffré n'est pas vérifié.
- **ZIP verrouillé ou méthode inconnue (par exemple Deflate64) :** cela ne dit rien de l'état du fichier. Sans fichier normal du jeu, il est conservé et signalé dans le rapport.

## Faire évoluer le programme avec Claude Code

Le programme est un logiciel libre : vous pouvez cloner le dépôt et le faire évoluer avec [Claude Code](https://claude.com/claude-code), sans programmer vous-même. C'est aussi ainsi qu'il a été écrit.

1. Installez Claude Code. Il faut un abonnement Claude ou un compte pour l'API Claude. Sous Windows, dans PowerShell :

   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```

   Sous Linux :

   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   ```

2. Clonez le dépôt et lancez Claude Code dedans :

   ```bash
   git clone https://github.com/arved9926/rom-cleanup-workbench.git
   cd rom-cleanup-workbench
   claude
   ```

3. Décrivez avec vos propres mots ce qui doit changer, par exemple « Ajoute une option qui n'affiche que les fichiers ZIP ». Claude Code lit le code, propose des modifications et demande avant de modifier des fichiers ou d'exécuter des commandes. Faites-lui ensuite lancer les tests (`python -m unittest` dans le dossier `Rom Cleanup Workbench`) et essayez la modification sur une copie de votre collection.

Les plans des modifications précédentes se trouvent dans `docs/`. Si vous diffusez vos modifications, vous devez aussi les publier sous la GPL.

## Licence et clause de non-responsabilité

Copyright (C) 2026 M. Kärcher

Rom Cleanup Workbench est un logiciel libre : vous pouvez le redistribuer et/ou le modifier selon les termes de la GNU General Public License publiée par la Free Software Foundation, soit la version 3 de la licence, soit (à votre choix) toute version ultérieure. Le texte complet se trouve dans [LICENSE](<../LICENSE>) ; seul ce texte original anglais fait foi juridiquement.

**Utilisation à vos risques et périls.** Le programme écrit et supprime des fichiers dans la copie de référence et dans Targets ; votre collection, il la lit seulement, et il n'y a aucune garantie ; qui l'utilise en assume tous les risques. Nous recommandons vivement d'avoir une sauvegarde de sa propre collection de ROM.

## Crédits

- Idée : M. Kärcher
- Programmation : Claude Code
