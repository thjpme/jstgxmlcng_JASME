---
paths:
  - "src/jasme_jats/ai_assist.py"
  - "src/jasme_jats/structure.py"
  - "src/jasme_jats/report.py"
  - "tests/test_ai*.py"
---

# AI による仕上げ

- AI による仕上げは必須にしない（AI を条件に変換を中止しない。推奨の手順 `ai_finish`）。AI の回答で変えてよいのは、図・表の位置、文字だけのテキストボックスの
  種類と位置、リンク、姓名の境目と、注の区切り・資料の始まり（`ai_assist.BOUNDARY_KINDS`。直したら要確認 `ai_boundary`）だけ。「資料見出し」スタイルで決まった資料は変えない。Word のスタイルで直せる誤りは
  AI の回答では直さず、提案として要確認 `style_check` に載せる（要対応 `authors_missing`・`front_check` で知らせた段落は載せない）。AI は段落を除外できない。AI に渡すのは依頼文と出版版 PDF だけで、docx の画像は渡さない。
  回答は依頼の番号（`ai_assist.request_stamp`）と段落の先頭の文字で確かめてから使い（`ai_assist.check_answer`）、出版版 PDF を見て答えたかも
  確かめる（`ai_assist.pdf_seen`。見ていない回答では手順を済みにしない。機械的に置いた 2 段にまたがる図・表〈`FloatInfo.wide`〉は、PDF を見た
  回答のときだけ AI の位置で置く〈`ai_assist.wide_rejects`〉）。
