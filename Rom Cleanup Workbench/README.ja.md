<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

# Rom Cleanup Workbench

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · **日本語**

複数の ROM コレクションを 1 つのきれいなコピー、ゴールデンコピーにまとめ、そこから各デバイスに合った版を作ります。概要と流れの図は[プロジェクトのトップページ](../README.md) (英語) にあります。

> **アルファ版:** プログラムはコレクションを読み取るだけです。それでもバックアップを用意し、エクスポートは頼りにする前に確認してください。

**このページの内容:** [インストール](#インストール) · [最初のステップ](#最初のステップ) · [プログラムでできること](#プログラムでできること) · [ターゲットシステム](#ターゲットシステム) · [主なキー](#主なキー) · [ヘルプ](#ヘルプ)

**さらに詳しく:** チュートリアル ([PDF](<docs/Rom Cleanup Workbench - チュートリアル.pdf>) · [Word](<docs/Rom Cleanup Workbench - チュートリアル.docx>)) · ユーザーガイド ([PDF](<docs/Rom Cleanup Workbench - ユーザーガイド.pdf>) · [Word](<docs/Rom Cleanup Workbench - ユーザーガイド.docx>)) · すべてのルール、キー、設定を載せた[リファレンス](docs/reference.md) (英語)

## インストール

完成したパッケージは[最新リリース](https://github.com/arved9926/rom-cleanup-workbench/releases/latest)の **Assets** にあります。Python は必要ありません。`<Version>` は `0.50` のような番号を表します。

### Windows

1. `RomCleanupWorkbench-<Version>-Setup.exe` をダウンロードしてダブルクリックします。
2. プログラムに署名がないため、初回は Windows が警告を出します。**詳細情報**、次に **実行** をクリックします。
3. スタートメニューから Rom Cleanup Workbench を起動します。

管理者権限は不要です。セットアップなしでも使えます。`RomCleanupWorkbench-<Version>.zip` を展開し、`RomCleanupWorkbench.exe` を起動してください。

### Linux

パッケージは x86_64 の PC で、2022 年ごろ以降の主なディストリビューションで動きます。ウィンドウ版とターミナル版の両方が入っています。

**AppImage (1 つのファイル):**

```bash
chmod +x RomCleanupWorkbench-*.AppImage
./RomCleanupWorkbench-*.AppImage
```

`libfuse.so.2` がない場合は `libfuse2` (Ubuntu 24.04 以降は `libfuse2t64`) をインストールするか、`--appimage-extract-and-run` を付けて起動します。

**tar.gz (メニュー項目付き):**

```bash
tar -xzf rom-cleanup-workbench-*.tar.gz
./rom-cleanup-workbench/install.sh
```

SSH ではターミナル版が自動的に起動します。それ以外では `--tui` を付けます。

### NAS 上の Docker

コンテナーではターミナル版が動きます。完成したイメージはまだないため、ソースコードからビルドします。

```bash
cd "/volume1/docker/rom-cleanup-workbench/Rom Cleanup Workbench"
sudo docker build -t rom-cleanup-workbench .
sudo sh workbench-docker.sh -m /volume1/games/Test /volume1/games/Test/Game-Repository
```

- `-m` には、コレクションとゲームリポジトリが入っているフォルダーを指定します。コンテナーから見えるのは、指定したフォルダーだけです。
- **ScreenScraper** は、ここでは自分の開発者用認証情報がある場合だけ使えます。プログラムのアクセス情報は完成したパッケージにしか入っていないためです。
- Windows で作ったゲームリポジトリは、コンテナーでは開けません。コンテナー用に別のものを作ってください。

### 新しいバージョン

Windows では新しいセットアップを実行し、Linux では古いファイルまたはフォルダーを置き換えます。設定とゲームリポジトリは残ります。

## 最初のステップ

プログラムを知るには**チュートリアル**が最適です。スタートメニューの `Rom Cleanup Workbench - チュートリアル` (Linux では `--tutorial`) が、架空のゲームの練習用コレクションを作ります。その後は自分のゲームで進めます。

1. **開く:** プラットフォームのフォルダー (`nes`、`snes`、`psx` …) が入ったフォルダーを選びます。プログラムはその隣に*ゲームリポジトリ*を作り、書き込むものはすべてそこに入ります。
2. **ほかのコレクションを取り込む:** `コレクション...` で、たとえばデバイスのカードを取り込みます。
3. **スキャンする:** `スキャン ▾` → `すべて`。初回がいちばん長くかかり、その後は新しいものと変わったものだけを読み取ります。
4. **確認する:** `Enter` でプラットフォームを開くと、除外されるものが表示されます。`k` でゲームを保持し、`x` で除外します。
5. **ゴールデンコピーを作る:** `F12`。コレクションは変わりません。
6. **画像と説明を取得する:** `g` でゴールデンコピーを表示し、`スクレイプ...` をクリックします。その後 `F12` で新しい情報がゴールデンコピーに入ります。
7. **エクスポートする:** 同じページの `エクスポート...`。何がコピーされ、どれだけの容量が必要かを、先に試行で表示します。

## プログラムでできること

### 重複したゲーム

- 表記が違っても同じゲームと認識します: `Pac-Man` と `Pac Man`、`Final Fantasy VII` と `Final Fantasy 7`。
- 地域、言語、バージョン番号で選びます。順番は自分で決められます。既定は USA、ヨーロッパ、地域なし、日本、Beta です。
- 希望すれば、`Hack` や `Proto` など特定の語を名前に含むファイルも除外します。
- 組になっているものは一緒に残ります。ゲームの複数のディスクや、`.cue` と `.bin` などです。

DAT ファイルとの照合は行いません。それには RomVault や clrmamepro などのプログラムがあります。

### ゴールデンコピー

- 複数のフォルダーに分かれたプラットフォーム (`genesis` と `megadrive`) は 1 つにまとまります。
- 複数のコレクションのゲーム情報とメディアが互いに補い合います。
- 次の実行では、新しいものと変わったものだけをコピーします。

### 画像と説明

- **ScreenScraper.fr:** 自分の無料アカウントが必要です。`設定...` → `ScreenScraper...` に入力します。埋めるのは不足分だけで、自分の情報はそのまま残ります。いつでも止めて後で続けることも、すべて取り消すこともできます。
- **ほかの情報源**には現在対応していません。その場合は Skraper や ARRM など自分のスクレイパーを `Golden Copy` フォルダーに向けてください。次の `F12` が、そこに追加されたものを取り込みます。

### デバイス用のプロファイル

- プロファイルは、デバイスに入れるものをプラットフォーム、ジャンル、ゲーム機の発売年、星の数、最大サイズで選びます。たとえば「2000 年より前のゲーム機、最大 32 GB」です。
- BIOS ファイルとアーケードのクローンの親セットは自動的に入ります。
- 個々のゲームは、ゲーム画面の `エクスポートから除外` で外せます。
- エクスポートはデバイス上のセーブデータを上書きしません。

## ターゲットシステム

| システム | フォルダー名 | 画像とゲーム情報 |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`、`megadrive` | `gamelist.xml` と `Media` |
| **RetroPie** | Batocera と同じで、一部は RetroPie 独自の名前 | `gamelist.xml` と `Media` |
| **muOS** | `snes`、`wsc` | muOS のカタログ: 箱、プレビュー、マニュアル、テキスト |
| **Onion (Miyoo Mini)** | `FC`、`PS` | `Imgs` にゲームごとの画像 1 枚。ports と ScummVM は除く |
| **Anbernic Linux** (純正ファームウェア) | `SFC`、`MD`、`PS` | `Imgs` にゲームごとの画像 1 枚 |
| **Anbernic Android** | ES-DE の名前: `snes`、`genesis` | ES-DE の `gamelists` と `downloaded_media` |

Anbernic Android のフォルダーは Daijišhō と RGLauncher でも使えます。詳しくは[ターゲットシステムの調査](docs/target-systems-research.md)と[拡張子の表](docs/extensions-table.md) (英語) にあります。

## 主なキー

| 場所 | キー | 働き |
| :--- | :--- | :--- |
| どこでも | `F1` または `?` | すべてのキーを表示 |
| 一覧 | `Enter` | プラットフォームを開く |
| 一覧 | `r` / `a` / `d` | 1 つをスキャン / すべてスキャン / ディープスキャン |
| 一覧 | `F12` | ゴールデンコピーを作成または更新 |
| 一覧 | `g` | ゴールデンコピーを表示 |
| プラットフォーム | `k` / `x` | 保持 / 除外 |
| プラットフォーム | `1` / `2` / `3` | 除外した別バージョン / 採用しないゲーム / すべてのゲーム |
| ゴールデンコピー | `p` / `+` / `e` | プロファイルの切り替え / 新規 / 編集 |
| ゴールデンコピー | `b` | エクスポート |

すべてのキー、コマンドラインのオプション、ルールは[リファレンス](docs/reference.md) (英語) にあります。

## ヘルプ

- **質問:** [Discussions, Q&A](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/q-a)
- **アイデアと未対応のシステム:** [Discussions, Ideas](https://github.com/arved9926/rom-cleanup-workbench/discussions/categories/ideas)
- **不具合:** [Issue を作成](https://github.com/arved9926/rom-cleanup-workbench/issues)し、システム、バージョン、ターゲットデバイス、不具合までの手順を書いてください

ROM や BIOS ファイル、それらへのリンクは共有しないでください。

## 開発を続ける

プログラムは [Claude Code](https://claude.com/claude-code) で書かれており、同じ方法で開発を続けられます。リポジトリをクローンし、その中で `claude` を起動して、変えたいことを説明してください。テストは `Rom Cleanup Workbench` フォルダーで `python -m unittest` を実行します。ソースコードからの起動とパッケージの作り方は[リファレンス](docs/reference.md) (英語) にあります。

## ライセンスとクレジット

Copyright (C) 2026 M. Kärcher. GNU General Public License バージョン 3 以降のフリーソフトウェアです。[LICENSE](../LICENSE) を参照してください。使用は自己責任で、いかなる保証もありません。コレクションのバックアップを用意してください。

- アイデア: M. Kärcher
- プログラミング: Claude Code
- 任意で取得する情報とメディア: [ScreenScraper.fr](https://www.screenscraper.fr) とその利用者
