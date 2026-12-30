<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/logo-banner-dark.jpg">
  <img src="docs/logo/logo-banner-light.jpg" alt="Rom Cleanup Workbench" width="720">
</picture>
</p>

<h1 align="center">Rom Cleanup Workbench</h1>

<h3 align="center"><em>Clean up once, scrape once, export everywhere.</em></h3>

[English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md) · [Français](README.fr.md) · **日本語**

複数の ROM コレクションを 1 つのきれいなコピー、ゴールデンコピーにまとめ、そこから各デバイスに合った版を作ります。概要と流れの図は[プロジェクトのトップページ](../README.md) (英語) にあります。

> **ベータ版:** プログラムはコレクションを読み取るだけですが、まだテスト段階です。そのためバックアップを用意し、エクスポートは頼りにする前に確認してください。

**このページの内容:** [インストール](#インストール) · [最初のステップ](#最初のステップ) · [プログラムでできること](#プログラムでできること) · [ターゲットシステム](#ターゲットシステム) · [主なキー](#主なキー) · [ヘルプ](#ヘルプ)

**さらに詳しく:** チュートリアル ([PDF](<docs/Rom Cleanup Workbench - チュートリアル.pdf>) · [Word](<docs/Rom Cleanup Workbench - チュートリアル.docx>)) · ユーザーガイド ([PDF](<docs/Rom Cleanup Workbench - ユーザーガイド.pdf>) · [早見表](docs/cheat-sheet.ja.pdf) · [Word](<docs/Rom Cleanup Workbench - ユーザーガイド.docx>)) · すべてのルール、キー、設定を載せた[リファレンス](docs/reference.md) (英語)

## インストール

完成したパッケージは[最新リリース](https://github.com/arved9926/rom-cleanup-workbench/releases/latest)の **Assets** にあります。Python は必要ありません。`<Version>` は `0.55.1` のような番号を表します。

### Windows

1. `RomCleanupWorkbench-<Version>-Setup.exe` をダウンロードしてダブルクリックします。
2. プログラムに署名がないため、初回は Windows が警告を出します。**詳細情報**、次に **実行** をクリックします。
3. スタートメニューから Rom Cleanup Workbench を起動します。

管理者権限は不要です。セットアップなしでも使えます。`RomCleanupWorkbench-<Version>.zip` を展開し、`RomCleanupWorkbench.exe` を起動してください。

### Linux

AppImage は 1 つのファイルで、x86_64 の PC で、2022 年ごろ以降の主なディストリビューションで動きます ([対応する版の詳細](docs/reference.md#installation)、英語)。ウィンドウ版とターミナル版の両方が入っています。ファイルをそのまま置いておけるフォルダーに入れ、そこでターミナルを開いて起動します。次はバージョン 0.55.1 の例です。

```bash
chmod +x RomCleanupWorkbench-0.55.1-x86_64.AppImage
./RomCleanupWorkbench-0.55.1-x86_64.AppImage
```

初回の起動時に、デスクトップのメニューに項目を追加するかどうかをプログラムが尋ねます。

SSH ではターミナル版が自動的に起動します。それ以外では `--tui` を付けます。

### NAS 上の Docker

NAS では、ソースコードからビルドしたコンテナーでターミナル版が動きます。コンテナーでは ScreenScraper.fr に現在対応していません。必要なアクセス情報は完成したパッケージにしか入っていないためです。手順は[ユーザーガイド](<docs/Rom Cleanup Workbench - ユーザーガイド.pdf>)の 6.3 節と[リファレンス](docs/reference.md#docker-for-example-on-a-synology) (英語) にあります。

### 新しいバージョン

Windows では新しいセットアップを実行し、Linux では新しいファイルを一度起動します。メニュー項目は自動的に新しい版を指します。設定とゲームリポジトリは残ります。

## 最初のステップ

プログラムを知るには**チュートリアル**が最適です。スタートメニューの `Rom Cleanup Workbench - チュートリアル` (Linux では `--tutorial`) が、架空のゲームの練習用コレクションを作ります。その後は自分のゲームで進めます。

1. **開く:** プラットフォームのフォルダー (`nes`、`snes`、`psx` …) が入ったフォルダーを選びます。同じページで*ゲームリポジトリ*の場所も決めます。プログラムが書き込むものはすべてそこに入ります。
2. **ほかのコレクションを取り込む:** `ほかのコレクションを追加...` で、たとえばデバイスのカードを取り込みます。
3. **スキャンする:** `スキャン ▾` → `すべて`。初回がいちばん長くかかり、その後は新しいものと変わったものだけを読み取ります。
4. **確認する:** `Enter` でプラットフォームを開くと、除外されるものが表示されます。`k` でゲームを保持し、`x` で除外します。
5. **ゴールデンコピーを作る:** `F12`。コレクションは変わりません。
6. **画像と説明を取得する:** `g` でゴールデンコピーを表示し、`スクレイプ...` をクリックします。その後 `F12` で新しい情報がゴールデンコピーに入ります。
7. **エクスポートする:** 3 つ目のページ `機器` (`b`) で `新しい機器` を使って機器を登録し、`更新` をクリックします。何がコピーされ、どれだけの容量が必要かを、エクスポートの準備が先に表示します。

## プログラムでできること

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/overview-ja-dark.jpg">
  <img src="docs/logo/overview-ja.jpg" alt="全体の流れ: 複数のコレクションが 1 つの表示にまとまり、そこからプログラムが 1 つのゴールデンコピーを作り、ゴールデンコピーから各ターゲットプラットフォーム用の版を作ります">
</picture>

### 重複したゲーム

- 表記が違っても同じゲームと認識します: `Pac-Man` と `Pac Man`、`Final Fantasy VII` と `Final Fantasy 7`、`The Simpsons` と `Simpsons, The`。
- 地域、言語、バージョン番号で選びます。優先順位は自分で決められます。既定は USA > ヨーロッパ > 地域なし > 日本 > Beta です。同じゲームではバージョン 2.1 が 1.0 より優先されます。
- 希望すれば、`Hack`、`Chinese`、`Proto` など特定の語を名前に含むファイルも除外します。それによってゲーム全体が除外されることもあります。
- 組になっているものは一緒に残ります。ゲームの複数のディスクや、`.cue` と `.bin` などです。

### ゴールデンコピー

- 複数のフォルダーに分かれたプラットフォーム (`genesis` と `megadrive`) は 1 つにまとまります。
- 複数のコレクションのゲーム情報とメディアが互いに補い合います。
- 次の実行では、新しいものと変わったものだけをコピーします。

### 画像と説明

- **ScreenScraper.fr:** 提供元で作成した自分の無料アカウントが必要です。`設定...` → `ScreenScraper...` に入力します。埋めるのは不足分だけで、自分の情報はそのまま残ります。いつでも止めて後で続けることも、すべて取り消すこともできます。
- **ほかのスクレイピング元**には現在対応していません。その場合は Skraper や ARRM など自分のスクレイパーを `Golden Copy` フォルダーに向けてください。次の `F12` が、そこに追加されたものを取り込みます。

### あなたの機器

- 機器 (カードやゲーム機) ごとに、ゴールデンコピーから何を入れるかの条件を持てます。プラットフォーム、ジャンル、ゲーム機の発売年、星の数、最大サイズで選びます。たとえば「2000 年より前のゲーム機、ジャンルはアドベンチャー、星 3 つ以上、最大 32 GB」です。
- `機器` のページには、機器ごとに、接続されているか、空き容量、次のエクスポートで何が変わるかが表示されます。
- カードは `.rcw` フォルダーの ID で見分けるので、ドライブ文字が変わっても認識します。別の機器のカードには何も書き込みません。
- BIOS ファイルとアーケードのクローンの親セットは自動的に入ります。
- ゴールデンコピーでの `x` はゲームをすべての機器に対してロックし、機器のゲーム一覧での `x` はその機器でだけ外します。
- エクスポートは機器上のセーブデータを上書きしません。

## ターゲットシステム

| システム | フォルダー名 | 画像とゲーム情報 |
| :--- | :--- | :--- |
| **Knulli / Batocera** | `snes`、`megadrive` | `gamelist.xml` と `Media` |
| **RetroPie** | Batocera と同じで、一部は RetroPie 独自の名前 | `gamelist.xml` と `Media` |
| **muOS** | `snes`、`wsc` | muOS のカタログ: 箱、プレビュー、テキスト |
| **Onion (Miyoo Mini)** | `FC`、`PS` | `Imgs` にゲームごとの画像 1 枚。ports と ScummVM は除く |
| **Anbernic Linux** (純正ファームウェア) | `SFC`、`MD`、`PS` | `Imgs` にゲームごとの画像 1 枚 |
| **Anbernic Android** | ES-DE の名前: `snes`、`genesis` | ES-DE の `gamelists` と `downloaded_media` |
| **Anbernic Android (RGLauncher)** | Anbernic Android と同じ | プラットフォームフォルダー内の `gamelist.xml` と `images` |

Anbernic Android のフォルダーは Daijišhō でも使えます。詳しくは[ターゲットシステムの調査](docs/target-systems-research.md)と[拡張子の表](docs/extensions-table.md) (英語) にあります。

`[!]` や `(Rev A)`、`fbneo` のようなフォルダーの意味は、[ROMとフォルダーの名前の意味](docs/rom-names.ja.md)で説明しています。

## 主なキー

| 場所 | キー | 働き |
| :--- | :--- | :--- |
| どこでも | `F1` または `?` | すべてのキーを表示 |
| コレクション | `Enter` | プラットフォームを開く |
| コレクション | `r` / `a` / `d` | 1 つをスキャン / すべてスキャン / ディープスキャン |
| コレクション | `F12` | ゴールデンコピーを同期 |
| コレクション | `g` | ゴールデンコピーを表示 |
| コレクション | `/` / `L` | 全プラットフォームのゲームを検索 / フィルター |
| プラットフォーム | `k` / `x` | 保持 / 除外 |
| プラットフォーム | `t` | 版を入れ替え: 保持中のファイルの代わりに選んだファイル |
| プラットフォーム | `1` / `2` / `3` | 除外した別バージョン / 採用しないゲーム / すべてのゲーム |
| ゴールデンコピー | `x` / `k` | ゲームをすべてのエクスポートに対してロック / 解除 |
| ゴールデンコピー | `z` | 画像またはリスト |
| 機器 | `+` / `e` / `b` | 新規 / 編集 / 更新 |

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

- アイデア・コンセプト: M. Kärcher
- プログラミング: Claude Code
- 任意で取得する情報とメディア: [ScreenScraper.fr](https://www.screenscraper.fr) とその利用者
