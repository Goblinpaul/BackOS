<h1 align="center">BackOS</h1>

<p align="center"><b>MacとWindows PCを、1組のキーボードとマウスで。</b><br>画面をまたいでスムーズに移動し、Alt-Tabでマシン間を切り替え、ファイルを移動し、クリップボードを共有できます。無料のオープンソースです。</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="最新リリース"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="ライセンス: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="対応プラットフォーム: macOS と Windows">
</p>

<p align="center">Toby George Read Kalkman（<a href="https://kalkmancode.co.uk">Kalkman Code</a>）による <a href="https://github.com/kalkman-code/beamer">Beamer</a> のコミュニティ・フォークです。彼の成果をもとに作られ、GPL-3.0 のもとで公開しています。<br>BackOS © 2026 GoblinPaul。上流の著作権表示は保持しています。</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="Windows上のBackOS: Overviewページ。PCの右側にMacが接続されている">
  </picture>
</p>

## しくみ

MacとPCを並べて置きます。マウスを一方の画面の端から外へ動かすと、もう一方のコンピューターにポインターが現れます。
キーボードもポインターに追従し、コピー＆ペーストも両方のコンピューターで使えます。

## 3ステップで始める

1. **ダウンロード：**[リリースページ](https://github.com/Goblinpaul/BackOS/releases/latest)から、各コンピューター用のBackOSを入手します（詳細は下記）。
2. **両方のマシンで開きます。**同じローカルネットワークに接続されている必要があります。
3. **ペアリング：**PCで **Pair Nearby…**（または **Enter Code…**）をクリックし、両方の画面に表示されたコードを確認します。完了です。マウスを隣のマシンへ動かしてみましょう。

## BackOSがBeamerに加える機能

- **マシン間のAlt-Tab：**PCでAlt+Tabを押すと、Macのウィンドウを選べます（サムネイル表示は任意）。
- **ファイル：**エクスプローラーでコピーし、反対側へ移動して、Finderに貼り付けられます（逆も可）。進行状況の表示とキャンセルにも対応します。
- **クリップボード履歴**を両側で利用できます。パスワードマネージャーからのコピーは機密としてマークされ、保存されません。
- **注釈付きのスクリーンキャプチャ**と、16進数の値をコピーするカラーピッカー。
- **より賢い再接続：**相手のマシンのIPが変わっても、監視機能が再び見つけ出します。
- **英語、ポルトガル語（ブラジル）、その他のBeamerの言語に対応したインターフェース。**システムの言語に合わせて選ばれます。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="マシン間のAlt-Tab: PCとMacのウィンドウを1つのグリッドに表示し、下に最近のキャプチャを並べた画面">
  </picture>
  <br><sub>Alt+Tabで、両方のコンピューターのウィンドウが1つのグリッドに表示され、最近のスクリーンキャプチャも一緒に並びます。</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="AppearanceとLanguageの設定: ライト、ダーク、システムのテーマと、アプリの言語">
  </picture>
  <br><sub>Windowsに合わせたライト／ダークのテーマと、お好みの言語を、再起動なしで適用できます。</sub>
</p>

## BackOSをダウンロード

最新ビルドは[リリースページ](https://github.com/Goblinpaul/BackOS/releases/latest)から入手できます。

| プラットフォーム | ファイル | 備考 |
|---|---|---|
| Windows 10 / 11 | `BackOS-Setup.exe` | コード署名なし：SmartScreenが警告を表示します。**More info → Run anyway** を選んでください。 |
| macOS 13 以降 | `BackOS.dmg` | 公証なし：初回は、アプリを右クリックして **Open** を選んでください。そのあと、求められたら「アクセシビリティ」「入力監視」「画面収録」を許可します。 |

両方のマシンにBackOSをインストールして開き、画面に表示されるコードでペアリングします。
両方のマシンが同じローカルネットワークにある必要があります。BackOSはBeamerと同じポート（TCP 24820 と
UDP 24821）を使うため、BackOSを起動する前にBeamerを終了してください。

## オープンソース

BackOSは、コミュニティへの恩返しです。Beamerを土台にしており、私たちが追加したものはすべて
同じGPL-3.0ライセンスで公開しています。自由に使用、研究、変更、共有できます。アカウントも、
サブスクリプションも、トラッキングもありません。インターネットへのリクエストは、GitHubでの任意の
1日1回の更新確認だけです。バグ報告、アイデア、プルリクエストを、英語またはポルトガル語でお寄せください。

---

完全なドキュメントは英語です。[README.md](README.md) をご覧ください。
