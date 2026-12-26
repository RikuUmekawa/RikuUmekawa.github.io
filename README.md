# 梅川璃空（うめかわ りく）(Riku UMEKAWA) — 研究者個人サイト

Quartoで日英のサイトとCV（Web・PDF）を作り、GitHub Pagesで公開しています。

## 最初の準備

1. [Python 3.10以上](https://www.python.org/downloads/)と[Quarto 1.10.18](https://quarto.org/docs/download/)を用意します。Windowsでは `python scripts/install_quarto.py` で公式のポータブル版をこのフォルダの `.tools/` に取得することもできます。
2. VS Codeでこのフォルダを開き、推奨されるQuarto拡張を入れます。
3. `python scripts/build_site.py` を実行します。公開データの正常取得済みスナップショットから、オフラインでも `_site/` にサイトと日英CV PDFを生成できます。

Pythonパッケージの追加インストールは不要です。`.tools/` と `_site/` はGit管理から除外しています。

## 編集

| 更新したい内容 | 編集する場所 |
|---|---|
| 日英の自己紹介 | `content/about-ja.md`, `content/about-en.md` |
| 日英の研究紹介 | `content/research-ja.md`, `content/research-en.md` |
| 顔写真 | `assets/images/umekawa_pic.png` |
| 左側の項目 | `content/sidebar-ja.md`, `content/sidebar-en.md` |
| ページの説明や見出し | ルートと `en/` 内の `.qmd` |
| 配色・余白・文字 | `styles.css` |
| 論文 | ORCIDの公開記録（DOIの書誌情報はCrossrefで照合） |
| 学会発表 | Googleスプレッドシートの `Conferences` タブ |
| 大会名の英語表記 | 同じスプレッドシートの `NameTranslation` タブ |
| 所属・メール・学歴・研究費・受賞歴など | `data/public.json` の保存済み公開情報（手動更新） |

`generated/` は生成ファイルです。直接編集すると次回生成時に上書きされます。文章の編集には `content/` を使ってください。researchmapから取得したプロフィールの短い要約は `generated/summary-*.md` に生成されます。初稿の紹介文は手修正を保持するため自動更新しません。

各ページ上部の日本語／Englishスイッチで言語を切り替えます。左側の項目は表示中の言語のページに移動します。論文と学会発表は生成時にAPA形式へ整形します。発表種別が元データにないため、すべて「学会発表／Conference presentation」として表示します。

## データ更新とローカルプレビュー

```powershell
python scripts/site_data.py refresh
python scripts/build_site.py
python scripts/preview_site.py
```

プレビューは `http://localhost:4322/` で開きます。起動したターミナルを閉じるとプレビューも停止するため、その場合は `python scripts/preview_site.py` を再実行してください。停止はターミナルで `Ctrl+C` です。VS Codeの「タスクの実行」から同じ操作も選べます。ネットワークがない場合は更新コマンドを省略し、コミット済みの `data/public.json` からビルドできます。

通常の更新では、発表と大会名をGoogleスプレッドシートから、論文をORCIDとCrossrefから取得します。発表一覧の生CSVと経費列は保存しません。取得・検証に失敗した場合は既存の公開サイトを保持します。`NOTICE` 行は大会名の表記など、確認が必要な点です。

[researchmapのAPI接続制限](https://researchmap.jp/blogs/blog_entries/view/515443/aa49a13e16adbab0824b2b779a4f5ac0?frame_id=1028063)に対応し、通常の更新とGitHub Actionsではresearchmapへの接続を行いません。`data/public.json` の `profile`、`projects`、`fellowships`、`awards` がそのまま公開されます。所属・連絡先の変更や非公開化も自動では反映されないため、これらの項目を編集し、ビルドと確認後に変更をコミットしてください。GitHub Actionsで取得したデータはリポジトリには書き戻されません。

researchmap APIの利用申請が済み、登録済みIPから接続できる場合に限り、`python scripts/site_data.py refresh --refresh-researchmap` で上記4項目も取得し直せます。手動編集した内容も置き換わるため、公開前に差分を確認してください。`researchmap_updated` は最後にresearchmapから取得した日時です。

発表は「タイトル」列がある行を日本語サイト・CVにすべて載せます。英語サイト・CVには元の題名が英語の行だけを載せます。国内開催でも英語題名なら英語版に載ります。公開発表一覧の `日時` を使って年と順序を決めています。英語版の日本語大会名は毎回 `NameTranslation` の基本表記から変換します。

確認用コマンド：

```powershell
python scripts/check_site.py
```

## GitHub Pagesへの公開手順（ローカル確認後）

1. ページ内容、`_site/`、`_site/downloads/` のPDFを確認します。
2. GitHubで `RikuUmekawa.github.io` という公開リポジトリを作成します。既存の同名リポジトリがある場合は内容を先に確認して統合してください。
3. このフォルダで `git add .`、`git commit -m "Create researcher website"`、`git remote add origin https://github.com/RikuUmekawa/RikuUmekawa.github.io.git`、`git push -u origin main` の順に実行します。既にリモートがある場合は `git remote add` を省き、内容を先に確認してください。認証方法はGitHubの案内に従ってください。
4. リポジトリの **Settings → Pages → Build and deployment** で **GitHub Actions** を選びます。
5. `.github/workflows/pages.yml` がpush時、毎日、日本時間9時（UTC 0時）、手動実行時に公開データを更新してサイトを生成します。Actionsが成功したら `https://rikuumekawa.github.io/` を確認します。

手動更新はGitHubの **Actions → Build and publish website → Run workflow** から実行できます。公開後、GitHub上で文章ファイルを編集して `main` に反映すると自動再生成します。外部取得に失敗した実行はデプロイまで進みません。

## 参照元と現在の確認事項

- [researchmap](https://researchmap.jp/r.umekawa)：所属、公開メール、学歴・経歴、研究キーワード、研究費
- [ORCID](https://orcid.org/0009-0008-2677-4916)：論文とDOI
- [Crossref](https://www.crossref.org/)：DOIに対応する著者名、巻号、ページ／記事番号
- [公開発表一覧](https://docs.google.com/spreadsheets/d/1UWDhckUJgN7-VIlu2iDGIBti3dUtH2Bm/edit)：発表と大会名対応表

右上のアイコンは[ORCID公式配布画像](https://orcid.org/assets/vectors/orcid.logo.icon.svg)と[researchmap公式サイトのロゴ画像](https://researchmap.jp/img/logo_small.gif)を `assets/brands/` に保存して使用しています。

2026年10月1日の取得では、題名のある発表20件（英語題名7件）、DOI付き論文3件、研究費2件、DC1を確認しました。名前の読み「うめかわ りく」はresearchmapの公開かな表記で確認しました。英語CVに含む英語題名の国内発表の開催地と、英語表記のない受賞機関名は原文の日本語のままです。

サイト初稿の紹介文と英語表現は公開情報から起こしています。内容を確認して必要なら `content/` を修正してください。
