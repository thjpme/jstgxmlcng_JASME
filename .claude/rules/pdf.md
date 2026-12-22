---
paths:
  - "src/jasme_jats/pdfmatch.py"
  - "src/jasme_jats/pdfdocx.py"
  - "src/jasme_jats/pdfbiblio.py"
  - "src/jasme_jats/fidelity.py"
  - "src/jasme_jats/frontcheck.py"
  - "src/jasme_jats/pipeline.py"
  - "tests/test_pdf*.py"
  - "tests/test_supplement.py"
  - "tests/test_mismatch.py"
  - "tests/test_meta_pdf.py"
---

# 出版版 PDF との照合と、表記の合わせ方

- 記事の出版版 PDF があるときは、docx の表記を PDF に合わせてから変換する（`Options.route` が `pdf`。PDF があるときの既定。合わせない動作は
  コマンドラインの `--route docx` だけに残す）。docx → XML の処理は PDF の有無で変わらず、上の原則はそのまま守る。
  - 著者校正の直しは docx に入っている前提（学会が校正後の docx を受け取る）。**PDF から docx に、内容を足さない・消さない・置き換えない。**
  - docx と PDF の違いは「知らせるか」で 4 つに分ける（`pdfmatch.TextDiff.level`。`pdfmatch.grade`）: (1) 表記の違いで直す・知らせない（全角・半角、その隣の
    PDF にない半角の空白、ダッシュ・ハイフン、引用符、英文の題目などの大文字・小文字、句点どうし・読点どうし〈誌の句読点の統一「．」→「。」「、」→「，」を含む〉）、
    (2) 表記の違いで直さない・知らせない（上付き・下付き、字形だけ、箇条書きの記号・番号の形、注番号の形、英文題目の末尾の「:」。13 章に件数だけ）、
    (3) 内容の違いで直さない・1 つの要確認 `pdf_mismatch` にまとめる（語句・番号・大文字小文字・約物だけの違いと、表のセルの PDF に見つからない行）、(4) 照合できなかった所（理由 `TextDiff.why` の付いた違い、PDF に見つからない段落、
    照合に使わなかった PDF の文字。13 章の記録だけ。PDF にだけある行は拾わない）。
  - docx を直すのは `pdfdocx.py` だけで、直すのは (1) だけ。先に (1) を PDF に合わせた docx（Word の変更履歴つき）を作り、それを変換する。XML は補った docx と
    1 文字も違わない。(1) の直しは、`pdfmatch.typeset_pair` の対（句読点の類 `PUNCT_CLASSES` を含む）と、全角・半角の文字か Word が付ける番号（自動番号・脚注番号）の
    すぐ隣の半角の空白の削除（`drops`）を超えて文字を変えない。1 つの違いに (1) とそれ以外が混ざるとき、直さない違いに間 1 文字以下で続くときは、丸ごと直さない
    （`pdfdocx.hold`）。かっこの組（丸・角・波かっこ）の片方を直さないなら、もう片方も直さない。英文の文の間の全角の「，」「．」（PDF ではすぐ後ろに空白があり docx にはないもの。
    `PdfCheck.spaced_after`）は、半角にすると文の間が詰まるので直さない（全角のまま。空白は足さない。C111）。空白の削除は、根拠の全角・半角の直しを直さないことになったら直さない（片方向。`pdfdocx.Fix.needs`）。
  - 冒頭部（題目・和文の著者名・和文の所属・英文の項目）だけは、PDF に見つからない・少し違う項目も、要確認 `front_check` の 1 項目として知らせる（`frontcheck.pdf_findings`。
    (3)(4) の例外。照合の結果を読むだけで、docx に足さない・直さない。要対応にはしない）。
  - 変換の最後に、補った docx が元の docx から (1) 以外に変わっていないことを、照合・直しとは別の実装で確かめる（補完の確かめ。`fidelity.verify_supplement`。
    照合の結果を受け取らない。文字のほかに、段落ごとの図形〈画像・テキストボックスなど〉の並びも比べる。不合格は要対応）。
  - Word が付ける番号（自動番号・脚注番号）は docx の文字ではないので、変換のときに全角・半角と字形を PDF に合わせる。
  - PDF のページ番号・誌名の行・柱・投稿受付日など（組版で入る文字）と、docx にない図・表の中の文字は docx に足さない（`pdfmatch.pdf_stream`）。
  - docx と PDF が別の論文のとき（題目が PDF の最初の 2 ページになく、段落の半分を超えて見つからない。`pdfmatch.paper_verdict`）は、変換を中止する
    （`pipeline.WrongPaperError`。終了コード 2）。
  - 巻・号・ページ・受付日・受理日は、PDF から読んで入力欄に先に入れる（`pdfbiblio.py`）。XML に出すのは入力の値で、PDF と違えば知らせる（`meta_pdf`）。
