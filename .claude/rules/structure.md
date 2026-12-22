---
paths:
  - "src/jasme_jats/docx_reader.py"
  - "src/jasme_jats/ooxml.py"
  - "src/jasme_jats/structure.py"
  - "src/jasme_jats/article.py"
  - "src/jasme_jats/frontcheck.py"
  - "src/jasme_jats/builder.py"
  - "src/jasme_jats/fidelity.py"
  - "src/jasme_jats/pdfdocx.py"
  - "tests/test_reader.py"
  - "tests/test_structure.py"
  - "tests/test_front.py"
  - "tests/test_app_style.py"
  - "tests/test_fidelity.py"
---

# docx の読み取りと、論文の構造・冒頭部

- 「docx の文字」は Word で表示される文字（変更履歴を承諾し、隠し文字を隠した状態）。段落のつながり（段落記号の削除。`ooxml.joined_paragraphs`）と
  隠し文字の判定（スタイルの `w:vanish`。`ooxml.HiddenRule`）の規則は、読み取り（`docx_reader`）・検証（`fidelity.source_texts`）・PDF に合わせる処理（`pdfdocx`）で共有する。図形 1 つが段落に置く画像のアトムの数（`ooxml.graphic_atoms`）は、読み取りと PDF に合わせる処理で共有する。
- 「資料見出し」スタイル（テンプレートの 2026-12 の版。役割 `app_title`。`structure.APP_TITLE`）は著者の明示として資料を始める（推定の記録をしない）。
  英文要旨の後ろ（`build_front_en`）と引用文献などの後ろ（`build_back`。要確認 `app_place`）だけで資料にし、本文の中・和文の冒頭・図形の中では資料にしない
  （文字は本文の段落として出すか、理由付きで除外に記録する）。文字のない（画像だけの）そのスタイルの段落は資料の見出しにしない。
  旧版のテンプレートの原稿のために、文字の形からの推定（`appendix_heading`）は残す。
- 冒頭部（題目・著者名・所属）の誤り（和文の著者名が 1 人もない・テンプレートの見本の行・題目の段落の数・翻訳の題目がない副題・所属と氏名の入れ替わりなど）は、
  構造を推定で直さず、`frontcheck.py` が plan を読んで要対応 `authors_missing`・要対応か要確認 `front_check` で知らせる（Word の直し方つき。XML は変えない）。
  空白だけの段落は、本文の役割（章見出しなど）のスタイルでも和文の冒頭を本文に切り替えない（`structure.split_regions`。C041 と同じ規則）。
