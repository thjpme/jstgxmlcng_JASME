# jstgxmlcng_JASME — 論文 docx を J-STAGE 全文 XML に変換するツール

『全国数学教育学会誌 数学教育学研究』（J-STAGE 資料コード `jasme`）のテンプレートで作成された論文（Word の .docx）を、
J-STAGE の全文 XML（JATS 1.1、FULL-J）に変換します。

- **本文の文字は 1 文字も変えません**（誤字脱字も含めてそのまま）。変換の最後に、docx と XML の文字を 1 文字ずつ照合して確かめます。
- 出版版 PDF を入れると、全角・半角や句読点などの表記を PDF に合わせた docx（Word の変更履歴つき）を作って変換し、語句などの内容が
  PDF と違う箇所を要確認で知らせます（[docs/USAGE.md](docs/USAGE.md) の「出版版 PDF との照合」）。docx は著者校正の後のものを使ってください。
- 見出し・本文・図表・ブロック引用・注・謝辞・付記・引用文献・英文要旨・資料などを、テンプレートのスタイルから機械的に変換します
  （2026-12 の版のテンプレートの「資料見出し」スタイルにも、それより前の版にも対応します）。
- 本文中の「図1」「表2」、注の上付き番号、引用（`Claude (2025)` の **2025 の部分だけ**）、URL・DOI に機械的にリンクを付けます。
- 機械的に決められない箇所（Word のテキストボックスなどに入った図・表の位置、リンクの取りこぼし、姓名の境目など）は、生成 AI
  （Claude）による仕上げで補えます（強く推奨。必須ではありません）。AI に出版版 PDF を渡すと、図・表を出版版と同じ位置に置けます。
  スタイルの誤り（見出し・引用・謝辞など）は AI の提案として知らせるだけで、XML は直しません（Word で直して変換し直します）。
  AI は文字を変更できず、回答はプログラムが検証してから反映します。AI が判断した箇所はレポートに一覧で出ます。
- 出力は J-STAGE のアップロード用フォルダ構成の ZIP と、変換レポートです。

## 使い方（Google Colab。パソコンへのインストールは不要）

ノートブックは 2 つあります。どちらも同じツールで変換し、結果は同じです。

| | ノートブック | 使い方 |
|---|---|---|
| **一般の利用者用（1 画面）** | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/thjpme/jstgxmlcng_JASME/blob/main/notebooks/JASME_docx_to_JSTAGE_XML_GUI.ipynb) | セルを 1 つ実行すると画面が開きます。画面に docx と PDF、書誌情報を入れて「変換する」を押し、「ZIP を保存」で結果を受け取ります |
| 従来版（手順ごとのセル） | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/thjpme/jstgxmlcng_JASME/blob/main/notebooks/JASME_docx_to_JSTAGE_XML.ipynb) | 手順 1〜9 のセルを上から順に実行します。入力欄の値を残したまま続けて変換するときや、1 画面版がうまく開かないときに使います |

1. 上のボタンからノートブックを開きます（Google アカウントが必要）。
2. 論文の docx（と出版版の PDF）をアップロードし、巻・号・ページなどの書誌情報を入力して、変換します。
3. 結果（`変換結果_○巻○号_開始ページ.zip`）をダウンロードし、その中の `jasme_巻_開始ページ.zip` を J-STAGE の編集登載システムにアップロードします。

手順の詳細・結果の見方・できないことは **[docs/USAGE.md](docs/USAGE.md)**、AI の API キーの作り方と手動モードの手順は
[docs/USAGE_AI.md](docs/USAGE_AI.md) にあります。

## しくみ（要点）

```
docx ─読み取り→ 中間表現 ─スタイルで構造化→ ─機械的リンク→ ┬─────────────→ XML 組み立て ─ 文字の不変性チェック ─ 目印を除去 ─ 最終チェック ─ DTD 検証 ─ ZIP・レポート
                                                      └─ AI による仕上げ（推奨）: AI は種類ごとの一覧の JSON を返すだけ → Python が検証して適用 ┘
```

- 段落の文字は「アトム」の列として保持し、リンクや書式は文字を包む要素として付け加えるだけにしています。文字列を書き換える処理はありません。
- 変換途中の XML では、各段落の文字を `<jx:span src="段落ID">` で囲んでおき、docx から別の実装で取り出した文字列と段落ごとに照合します。
  照合が済んでから目印を取り除き、取り除いた後の XML でもう一度文字列を照合します。
- AI に XML や docx を直接編集させることはありません。AI が返すのは「この図はこの段落の後ろ」「この段落のこの文字列を文献 B3 に
  リンクする」といった種類ごとの一覧で、プログラムが 1 件ずつ検証します（存在しない文字列・リンク先、年以外へのリンクなどは不採用として
  レポートに記録）。

詳しくは [docs/DESIGN.md](docs/DESIGN.md) を参照してください。

## ローカル（パソコン）で使う場合

Python 3.10 以上が必要です。

```bash
pip install "jasme-jats[ai,images] @ git+https://github.com/thjpme/jstgxmlcng_JASME.git@main"
python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --ai none  # AI を使わない
python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --ai manual  # 手動モード（依頼文を作る。--ai を書かないときの既定）
python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --ai manual --ai-response 回答.json
ANTHROPIC_API_KEY=... python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --ai api
OPENAI_API_KEY=... python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --ai api --ai-provider openai --ai-model モデル名
GEMINI_API_KEY=... python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --ai api --ai-provider gemini --ai-model モデル名
SAKANA_API_KEY=... python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --ai api --ai-provider sakana --ai-model モデル名
python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --images 画像フォルダ   # 図・表の画像（fig01.png・25_77_fig01.png など。PNG・JPEG・GIF）を入れる
python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --pdf 記事.pdf               # 出版版 PDF に表記を合わせて作る（巻・号・ページ・日付は、書誌情報ファイルに書かなければ PDF から読む）
python -m jasme_jats 論文.docx --meta 書誌情報.toml --out output --pdf 記事.pdf --route docx  # 表記を合わせず docx のまま作る（PDF とは照合だけ）
```

書誌情報ファイルの例: [examples/meta_example.toml](examples/meta_example.toml)

API で使う AI は Claude を推奨します（`--ai-provider openai`・`gemini`・`sakana` は動作を確かめていません）。

コマンドラインの終了コードは、**0 が要対応なし、1 が要対応あり、2 が変換の中止**です（要対応・要確認・手順の一覧は標準エラーに出します。
要確認や推奨の手順だけなら 0）。次の場合も 1 になります: `--meta` を指定しない（開始ページがないので、J-STAGE のアップロード時チェックの EMSGM230E
で要対応になる）、図・表の画像をまだ入れていない（必須の手順「図の画像を入れる」。docx の画像は使わないので、画像の要る図・表があれば毎回。`--images` で全部入れると 0）。AI による仕上げ（手動モードの最初の実行〈依頼文を作る実行。AI の回答をまだ反映していない〉、AI の回答が途中で切れていた、AI の呼び出しに失敗した・回答を読めなかった）は推奨の手順で、標準エラーに「手順（推奨）: …」と出して、終了コードは 0 です
（スクリプトから呼ぶときは、依頼文ができていれば次に進んでください。以前は 1 でした）。
書誌情報の誤り（巻・号・ページの英数字以外の文字、読めない日付など）、
`--ai api` で API キー（環境変数）がないとき、`--ai manual` でないのに `--ai-response` を指定したとき（`--ai none`・`--ai api` では、回答のファイルは読まれない。`--ai` の既定は manual）、指定したファイル・フォルダ（docx・`--meta`・`--pdf`・`--ai-response`・`--images`）が
ないとき（ファイルの代わりにフォルダを指定したときも）、`--images` の画像を読めないとき（画像は 1 枚も入れません）、同じ種類の見出し（引用文献・注・付記・謝辞・英文要旨）が
2 つある、著者名の付かない所属があるなど、原稿の構造を Word で直す必要があるとき（[docs/USAGE.md](docs/USAGE.md) の「変換を中止するとき」）は 2 で止まります。

## 開発・引き継ぎ

- 利用者向けの説明: [docs/USAGE.md](docs/USAGE.md)、AI の API キーと手動モード: [docs/USAGE_AI.md](docs/USAGE_AI.md)
- 設計: [docs/DESIGN.md](docs/DESIGN.md)
- スタイルと JATS 要素の対応: [docs/STYLE_MAPPING.md](docs/STYLE_MAPPING.md)
- 新しく開発を引き継ぐ人へ（環境の作り方。Claude Code を使う前提）: [docs/HANDOFF.md](docs/HANDOFF.md)
- 開発者向け（テスト・コードの構成・引き継ぎ）: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)
- J-STAGE の仕様の要点と出典: [docs/JSTAGE_NOTES.md](docs/JSTAGE_NOTES.md)

引用文献の抽出規則は、先行ツール「文献チェック」（refcheck）で磨いたものを移植しています。
