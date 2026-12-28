# 開発者向け（引き継ぎ用）

## 環境

```bash
git clone -b main https://github.com/thjpme/jstgxmlcng_JASME.git
cd jstgxmlcng_JASME
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m pytest
```

図・表の画像は docx から書き出さない（作業する人が入れる。修正計画 W1）ので、テストに LibreOffice は要らない（`tests/make_fixtures.py` で照合用の PDF を作り直すときだけ使う）。

## コードの構成（`src/jasme_jats/`）

層・依存関係・データの流れ・`convert()` の段階・「変えたいときはどこを見るか」の逆引きは `docs/ARCHITECTURE.md`（コードの地図）。
2026-11 の点検で見つけた問題と、直すべき度合いの分類は `docs/REVIEW_2026-11.md`。
2026-11-11 の実地テスト（実際の原稿 28 論文・46 docx を両ルートで変換）とソース点検で見つけた問題は `docs/FIELD_TEST_2026-11.md`
（ルート別・優先度別。修正必須 26 件）、直す順番と担当は `docs/FIX_PLAN_RELEASE.md`。

| ファイル | 役割 |
|---|---|
| `ooxml.py` | docx の低水準処理。**文字ポリシー**（何を docx の文字とみなすか）と、検証用の独立した文字列取り出し `canonical_text()`・`canonical_texts()`。読み取り・検証・PDF に合わせる処理が共有する規則: 段落記号の削除でつなぐ段落（`joined_paragraphs()`。つなげないものは `unjoined_deleted_marks()`）と、隠し文字の判定（`HiddenRule`。直接の指定・文字スタイル・段落スタイル・既定の書式の `w:vanish`）、`mc:AlternateContent` の採る側（`choose_alternate()`。`preprocess()` が使う）、記号フォントの記号（`SYMBOL_TABLES`・`symbol_char()`・`sym_char()`・`w_t_text()`。Symbol・Wingdings 系の私用領域の符号を、フォントごとの表で Unicode にする。C011）。読み取りと PDF に合わせる処理が共有する規則: 図形 1 つが段落に置く画像のアトムの並び（`graphic_atoms()`・`in_textbox()`。C048） |
| `docx_reader.py` | docx → 中間表現（`model.py` の `Document` / `Para` / `Atom`）。コンテンツコントロール（`w:sdt`）・`w:customXml` に包まれた表の行・セル、テキストボックスの段落・表も、文書の順にたどって読む（`_children()`）。テキストボックスごとに `model.TextBox`（ID・アンカー段落・行内か・VML の位置指定・グループの中か・幅と高さ）を記録し、中の段落・表に `textbox_id` を付ける（入れ子の内側は外側の ID）。Word の脚注・文末脚注は、種類と ID の組の注の鍵（`model.note_key`。「footnote:5」。人が読む表記は `model.note_label`）で区別する（番号・リンク・PDF との照合・レポートのどれも、この鍵で注を引く）。削除の変更履歴の中の脚注・文末脚注の参照は、参照にせず `Document.deleted_note_refs` に記録する。段落記号が削除された段落は、次の段落とつないで連鎖の最初の段落の ID の 1 つの段落として読み（`Document.joined`。スタイルの違うものは `Document.joins`）、つなげないものは 10 章の警告にする。変更履歴で削除された、文字のない表の行は読み飛ばす（`Document.deleted_rows`）。スタイル・既定の書式の設定で隠した文字・画像は、隠し文字の一覧とは別にも記録する（`Document.style_hidden`・`ImageRef.hidden_style`。規則が暫定なので要確認）。記号フォントの私用領域の符号（箇条書きの記号・`w:sym`・ランの `w:t`）を Unicode にしたもの・しなかったものは `Document.symbols`（`model.SymbolReplaced`）に記録する（要確認 `symbol_replaced`）。結果を持たないまま終わるフィールド（`separate` がない、または結果が空）のうち、Word では表示のあるもの（EQ の囲い文字・分数・ルビ、SYMBOL、フォームのチェックボックスなど。`ooxml.FIELD_DRAWN`）は `Document.resultless_fields`（`model.ResultlessField`。段落の ID・種類・コード・位置・段落の文字）に記録する（要確認 `resultless_field`。XML は変えない）。画像の Word のトリミング・回転などの加工は読まない（画像は書き出さないため。W1 の手順 16 で `ImageRef.crop`・`edits` をなくした）。画像の置き場所を決める手がかりとして、画像ごとに `ImageRef.draw_id`（同じ `w:drawing`・`w:pict`・`w:object` の画像は同じ値）・`digest`（画像ファイルまたは図形の XML の SHA-1）・`para_src`、画像を持たない図形の飾りの種類 `decoration`（`shape_decoration`）も記録する（`draw_id`・`digest` は画像の置き場所の単位と名前の幹に使う〈`structure.Classifier.assign_slots`〉。`decoration` は出力にはまだ使わない）。表の行の前後で飛ばしたグリッド（`w:gridBefore`・`w:gridAfter`）は `Row.grid_before`・`grid_after`、行の番号は `Row.number` に読み、`w:gridSpan` の 0・負・数でない値は 1 にそろえる（`_grid_span`） |
| `numbering.py` | Word の自動段落番号を表示どおりの文字列にする。`w:numStyleLink` は、styles.xml の番号付けスタイルをたどって段の定義を得る（`Numbering(root, styles_root)`。`_follow_style_links`）。num の `w:lvlOverride/w:lvl`（段の書式の上書き）は、書かれた子要素（start・numFmt・lvlText・番号の書式のフォント）だけを abstractNum の段の定義に重ね、`w:startOverride` は、その num を最初に使った段落で数えを振り直す（`Numbering.label`。lvl の start より優先。0.30.0。R6）。数えは Word と同じく abstractNum ごとで、同じ abstractNum を使う num は番号を共有する（振り直した後に元の num に戻ると、振り直した後の続き。C008・R7。振り直しの開始番号は `restarts` に持ち、数えの初期値と、上位の段が未出現のときの `%n` の両方に使う）。表の削除された行を読み飛ばすときは、数え方を `Numbering.snapshot()`・`restore()` で戻す（`counters` を直接触らない）。`w:isLgl`・`w:lvlRestart` などは未対応（`docs/REVIEW_2026-11.md` の R8・R11） |
| `omml.py` | Word の数式（OMML）→ MathML 2.0。根号の `degHide` が真でも `m:deg` に文字があれば `mroot`（文字を落とさない。`h_rad`） |
| `article.py` | 論文の構造の型（0.27.1 で `structure.py` から本体を変えずに移した。修正計画の U6。`structure` からも同じ名前で import できる）: `ArticlePlan`（判断の記録 `decide()`、出力しない段落の記録 `exclude()`・`exclude_blank()`・組み立ての途中で出力に戻す `unexclude()`〈0.38.0。和文で 1 つにまとめた所属を解くとき〉、位置を決められない図表・囲みを置いた位置の説明 `float_place()`・`box_place()`、注の番号をリンクにしない段落 `no_link_paras()` など）、構造のノード（`Sec`・`PNode`・`ListNode`・`QuoteNode`・`FigNode`・`TableNode`・`FormulaNode`・`BoxNode`・`FnNode`・`RefNode`・`BackSec`・`AppNode`・`Author`・`Aff`）、浮動配置の図形と文字だけのテキストボックスの扱いの記録（`FloatInfo`・`BoxInfo`）、段落の文字 `_para_text()`。`model.py` にだけ依存する（`structure` → `article` の一方向。`tests/test_article.py` が、別のプロセスで import して循環 import がないことを確かめる）。0.29.0 で `ArticlePlan.fn_guess_checks`・`fn_guess_numbered`（文字から推定した「注」の扱いの記録）と `float_unlinked`（番号が重なる・枝番があるためリンクしなかった図・表の参照。要素は `UnlinkedRef`〈図か表・段落 ID・文字・段落の中の範囲〉）、`fn_guess_span`（「注見出し」にしたとき注の節に入る段落）を足した。0.31.0 で `FnNode.tables`（注の節の中の表。`ArticlePlan.fn_table_paras()` がそのキャプション・セルの段落 ID を返し、linker が注番号をリンクしない）と、構造の衝突の記録 `StructureConflict`・`ArticlePlan.structure_conflicts`（K1・K2）を足した |
| `structure.py` | 段落の役割の決定と論文の構造（`ArticlePlan`。型は `article.py`）の組み立て（`Classifier`。`Classifier.run` の流れと段階ごとのメソッドの目次は、冒頭の docstring）。出力しない段落の記録（`ArticlePlan.exclude()`、空白だけの段落は `exclude_blank()`）。浮動配置の図表の配置（`Classifier.place_floats`。位置を決められない図表の仮の位置は `provisional_target`。AI の指定は位置〈after〉だけを使う）と、図の本体の組み方（浮動配置の図形の中身 `float_units`〈AI の指定の有無にかかわらず組む。図の画像に写る図形の文字は除外、写らない図形の文字は本文の段落〉、表のセルの画像とキャプション `cell_figures`、図形の外の図キャプションの図〈同じ段落・続く画像だけの段落・近くの段落の画像。近くの段落に結び付いたキャプションのないグループ図形は、図形ごとその図に含め、図キャプションの位置に置く `take_float`〉`figure_units`・`near_images`、画像のない図キャプションの隣の表 `table_for_figure`、文字のある段落に結び付いた浮動の画像を段落の後ろのキャプションなしの図にする `anchored_figures`、本体の表のない表キャプションの後ろの画像を表の画像にする `table_image_paras`〈画像で貼った表。`float_units` も同じ規則〉、表のセルの図キャプションの画像 `cell_figures_in`、資料の図キャプション `pair_app_figures`）。図・表・キャプションのない画像の置き場所の一覧 `figure_rows`（`article.FigureRow`。図形ごとの図・表の節は `FloatInfo.nodes`）。文字だけのテキストボックス（囲み・図に重ねた注記・決められないもの。`Classifier.place_boxes`。囲みは `BoxNode` → `<boxed-text>`。`docs/DESIGN.md` の 6.2）。本文の外（引用文献・注・英文の部分）の段落に結び付いた図形は、その領域の段落にせず本文の最後に回す（`classify` が組み立てを 2 回行う。`Classifier.outside`。6.1）。Word の脚注・文末脚注を、本文で最初に参照される順の通し番号の注にする（`Classifier.attach_word_notes`。参照のない注は理由付きで除外。参照が XML に出力しない段落と、題目・引用文献など注の番号をリンクにしない段落〈`ArticlePlan.no_link_paras`。builder の `xref=False` の文脈をなぞる〉の中にだけある注は、本文からのリンクのない注）。英文要旨の後ろの資料の見出し（`appendix_heading`〈形は `RE_APPENDIX`。文の形の段落〈`appendix_sentence`〉は除き、判断の一覧に記録する〉、見出しのスタイル。`Classifier.build_front_en`）、「資料見出し」スタイル（役割 `APP_TITLE`。0.39.0）の資料（英文要旨の後ろと引用文献などの後ろ〈`build_back` の状態 `app`〉で、文字にかかわらず資料を始める。最初の行のセルにそのスタイルの段落がある表〈`app_cell`〉からは見出しのない資料。資料の始まりと中身は `start_app`・`add_app_block` を共有。本文の中は本文のまま、和文の冒頭は除外、図形の中は資料にしない。`ArticlePlan.app_style_titles`・`app_misplaced`・`app_in_shape`・`AppNode.styled`・`place`。要確認 `app_place`。docx にそのスタイルがあるのに推定で始めた資料は `StyleSuspect` の `app_style`）と、英文要旨の中の和文の段落・引用文献などの後ろの資料の見出し・手で書いた注と番号が重なる Word の注の知らせ（`ArticlePlan.abstract_ja`・`app_after_refs`・`note_overlap`・`warnings`）。本文スタイルの「注」だけの段落を文字から注の見出しと推定して後付けに切り替えた後、見出しのスタイル（sec1〜sec3）の段落が資料の見出し以外で現れたら本文に戻す（`split_regions`・`check_fn_guess`。要確認 `fn_guess`。AI が役割を指定した段落は推定しない）。キャプションの番号と枝番は `caption_label`・`RE_CAP_BRANCH`（区切り `CAP_BRANCH_SEP`、数字 `CAP_BRANCH_NUM` は builder・linker と共有）で読み、段落でも表でもよいブロックの識別は `block_id`。付記・謝辞・資料の自動番号の段落は `add_back_para` で `ListNode`（見出しの役割の段落は箇条にせず `PNode`）にする。0.31.0 で、除外の理由を定数にし（`FRONT_DECORATION_EXCLUDED`・`FRONT_OTHER_EXCLUDED`・`BACK_TABLE_EXCLUDED`・`EN_OTHER_EXCLUDED` など）、位置を決められない理由を `UNPLACED_EXCLUSIONS`、英文の部分の理由を `EN_PART_EXCLUSIONS` にまとめた（冒頭部の装飾・誌名行は `front_decoration` と jasme.toml の `front_lines` で見分け、知らせない。英文要旨が 1 段落もないときの英文の部分の除外は `abstract_missing_srcs`）。注の節の中の表は `build_back` が `FnNode.tables` に入れる（注に入れられない表は `BACK_TABLE_EXCLUDED`）。同じ種類の後付けの見出し・英文要旨の見出しが 2 つになるとき（`replace_back`。空白だけの見出しは前でも後ろでも空白の除外）と著者名の付かない所属（`aff_conflict`）を `plan.structure_conflicts` に記録し、AI の後の組み直しで使わない set_role の範囲を `conflict_overrides` が返す |
| `linker.py` | 図・表・数式・注・URL・DOI の機械的リンク、アトムにリンクを付ける共通関数 `apply_span()`。本文の上付きの数字は、論文の注番号の書き方（`Linker.note_style`・`bare_notes`）と、番号の形・指数・単位の形（`_sup_marks`）でリンクするかを決め、語の中の「図1」「表1」（直前が漢字。`FLOAT_REF_OK_BEFORE` を除く）はリンクしない（`float_refs`）。リンクしなかったものは、その番号の注・図表があれば判断の一覧に記録する（applied=False。AI の text と occurrence は `occurrence_at`）。同じ番号のキャプションが複数ある・枝番つきのキャプションの番号は、参照をリンクせず（`Linker.float_numbers`・`float_refs`）、`plan.float_unlinked` と判断の一覧に記録して要確認 `float_ref` で知らせる（上の「枝番」の規則は `docs/DESIGN.md` の 6 章）。`body_paragraphs` は図・表キャプションの 2 段落目以降（`caption_more`）も文脈 `caption` で返す。URL・DOI はリンクの範囲（LinkSpec）だけを `_trim` で決め（文字は変えない）、リンク先に非 ASCII が残るものと http・https・mailto・ftp 以外のリンク先は `href_problems` が拾って要確認 `link_iri` で知らせる（推定で切らない・値を書き換えない。C089・C090） |
| `refparse.py` | 引用文献の解析と著者・年方式の引用の抽出・照合（先行ツール「文献チェック」refcheck.py から移植） |
| `ai_assist.py` | AI による仕上げ（依頼文の作成、API 呼び出し（Claude・ChatGPT・Gemini・Sakana AI）、回答の検証と適用。既定の AI モデルは `DEFAULT_MODEL` と `DEFAULT_MODEL_INFO`〈表示名・料金・提供終了の予定〉の 1 か所で決める。回答の形は `RESPONSE_SCHEMA`（request_id・pdf と種類ごとの一覧 placements・boxes・boundaries・links・names・style_fixes・notes。修正計画 W8 の手順 10）。途中で切れた回答から、最後まで書かれた図表の位置の指定だけを読む `parse_cut_response()`）。依頼の番号 `request_stamp`（R-構造の印-本文の印）で、どの依頼文への回答かを `check_answer` が確かめる（構造の印が違う・番号のない回答は使わない。段落の ID のずれは先頭の文字で読み替える。W8 の手順 17）。回答の欄に貼られた依頼文（行頭の見出し `REQUEST_TITLE`・`DATA_HEADING`。`RE_REQUEST_HEADING`）・`{` で始まるコードブロックが 2 つ以上ある回答・見本の写し（値がまるごと「＜…＞」の項目。`RE_SAMPLE_VALUE`）を含む回答・`operations` を持つ前の形の回答（`OLD_FORM_MSG`）は、回答全体を `ValueError` で断る（`_misuse`・`_copied_sample`。C019）。回答の最上位が一覧（`[ ]`）のもの・回答の項目がないもの・一覧でない項目・入れ子が深すぎるもの（`RecursionError`）は読めない回答にし、それぞれの文（`TOP_ARRAY_MSG`・`SINGLE_OP_MSG`・`NO_OPS_MSG`・`OPS_NOT_LIST_MSG`・`DEEP_MSG`）で出し直しを頼む（0.30.0。A9・A10）。検証は種類ごと（`link_ops`・`name_ops`・`style_fixes`・`boundary_overrides`・`float_placements`・`box_kinds`・`missing_answers`。要素の型は `_items`、段落の先頭の文字は `head_of`・`same_head`）。区切りの可否は `boundary_problem()`（`set_role_problem()` を先に通す）。`notes` は `_notes_list` で文字列の一覧にする。`apply_ops` は、リンクと姓名の区切りを検証して適用し、題目・著者名・所属・引用文献・別行数式の段落へのリンクを不採用にする。AI が図・表にリンクを付けた参照は、範囲が重なるものだけ `plan.float_unlinked` から除く。docx の画像は AI に渡さない（W1）。依頼文は `build_request` が `AIRequest`（【作業する方へ】・指示の部分・データの部分。手動は `manual_text()`、API は system に `system_text()`、利用者の内容に `data`）で作り、出す節と番号は `request_sections` の 1 か所で決める（W8 の手順 13。データの部分は、段落の節・図表式の一覧〈手順 14〉、未解決の一覧・スタイルを確かめる段落・除外・氏名〈手順 15。未解決の項目は `linker.Unresolved` で、段落の表記と何回目か〉、位置を決める図・表とテキストボックスの節〈手順 16〉）。位置を決められない図形には位置（`after`）だけを聞き、図形ごとに「中身」（変換ツールが組んだ図・表の ID とキャプションの段落。`float_contents`。画像の ID は書かない）・仮の位置・docx の配置（日本語）・推定を書く（`float_section`。段落は「## 本文」に載せた段落〈`after_ids`〉で示す） |
| `emit.py` / `builder.py` | XML の組み立て（文字は必ず `jx:span` の中に書く。囲みは `<boxed-text>`。本文の最上位では `<p>` で包む）。表のセルの段落の中の改行の前に `<break/>` を補い（`emit.Ctx.breaks`）、改行のある段落を `BuildInfo.newlines` に記録して 10 章の警告にする。姓と名の区切りがない氏名は `BuildInfo.unsplit_names`（段落の ID・氏名・言語。AI 依頼文に使う）に記録し、英文の氏名なら 10 章の警告にする。和文の氏名は `split_eastern` の規則で分け（字の間に空白を入れて揃えた氏名は、いちばん長い空白か、推定した境目で分ける。字の間の空白・氏名の前後の空白は `Emitter.drop()` で落とす）、いちばん長い空白・推定で分けた氏名と分けられなかった氏名を `BuildInfo.name_splits` に記録して要確認 `name_split` にする（`pdfdocx._name_shape` も同じ規則を使う）。すべての行が見出し行の表は `<thead>` を作らず `<tbody>` にし、謝辞 `<ack>` の中の別行数式・表・リストは `<p>` で包む。表の縦の結合（`Builder.table`）は、幅の同じ継続だけを結合し、見出し行から本文の行へは延ばさず（どちらも 10 章の警告）、すべてのセルが継続の行は出力せずに `rowspan` を出力する行だけで数え、行の前後で飛ばしたグリッドは空のセルで埋める（出力した表は `BuildInfo.tables`）。Word の自動番号は、どの場所でも生成文字（`jx:gen kind="autonum" src="段落 ID"`）で出す（`autonum_mark`・`caption`・`heading_title`）。題目・副題・著者名・所属の番号は出さず、`BuildInfo.unshown_numbers` に記録して 10 章の警告にする。画像は置き場所（`article.ImageSlot`）ごとに 1 つ書く（図 1 つに `<graphic>` 1 つ。段落の中の画像は置き場所の最初の画像の位置だけに `<inline-graphic>`。名前は `Builder.slot_name`、出力した置き場所は `BuildInfo.slots`） |
| `tracking.py` | 変換途中の目印の定義（`jx:gen` の kind が autonum なら `src` に番号の段落 ID） |
| `frontcheck.py` | 冒頭部（題目・著者名・所属）の確かめ（単位 C。C009・C015・C016・C035・C036・W6）。plan を読むだけで、文字も構造も変えない。`FrontFinding`（項目 1 つ。種類は template・title_multi・title_missing・subtitle_orphan〈翻訳の題目がなく副題だけがある。0.38.0。要対応〉・swap・ja_missing・aff_missing・en_missing・en_count と PDF の pdf_missing・pdf_near・pdf_en_missing）、`plan_findings`（PDF の要らない項目）、`authors_missing_applies`・`author_candidates`（和文の著者名が 1 人もないときの候補）、`pdf_findings`（`pdfmatch.check_pdf` が PDF の文字を渡して呼ぶ。結果は `PdfCheck.front`・`front_on_page`）、`front_findings`（`report.front_findings` が使う） |
| `fidelity.py` | 文字の不変性チェック（出力した段落が除外にも記録されていないか、空白だけとした除外が本当に空白だけか、も確かめる）と、補完の確かめ（`verify_supplement`。補った docx が元の docx から組版の違い（区分 (1)。1 文字ずつの対と決まった空白の削除）以外に変わっていないか。照合・直しの結果は受け取らず、別の実装で、共有するのは `pdfmatch` の表の定数（`PUNCT_CLASSES` を含む）と `pdfdocx` の `AUTHOR`・`PARTS` だけ。文字のほかに、段落ごとと部品全体の図形〈`w:drawing`・`w:pict`・`w:object`〉の並びも比べる。`ooxml.graphic_atoms` は使わない）。`final_check` は、最終出力が実体を解決するパーサでも読めることと、実体の宣言（`<!ENTITY`）がないことも確かめ、読めない・宣言があるときは `FidelityResult.final_unreadable`、文字の差分があるときは `final_differs` を立てる（`report._fidelity_action` が文を分ける） |
| `validate.py` | DTD 検証（`dtd/` に J-STAGE 指定 DTD を同梱）。`resolve_entities=False` なので未定義の実体参照は見つからない（`fidelity.final_check` が補う）。`jats_element_names()` は同梱 DTD の要素名（`report.md_tag` が使う）。`validate(xml, where)` のエラーは `DtdError`（文字列。「引用文献 129件目（B129）「…」: 日本語の説明（lxml の英語の文）」）で、検証用に整形した写しを検証し直して、エラーの行から id を持つ祖先を引く（出力の XML は変えない。`where` は `pipeline.dtd_places` の {id: 場所の文}）。同じ文は `group_errors` で件数にまとめる（`report._dtd_action`・12 章） |
| `floats.py` | 浮動配置の図形（テキストボックス・グループ図形）の位置: 機械的に配置できるかの判定、AI に渡す位置の説明と行数の推定。文字だけのテキストボックスが囲みか図の注記か決められないかの判定（`textbox_kind`。しきい値は `BOX_CHARS` などの定数）と行数の推定（`box_lines`） |
| `pdfmatch.py` | 出版版 PDF との照合（段落ごとの対応付けと、違いの一覧）。違いを表記の違い（区分 (1)。`typeset_pair`・`QUOTE_CLASSES`・`PUNCT_CLASSES`・`NUMBER_PAIRS`・`case_paragraphs`。`TextDiff.kind` が `typeset`、全角・半角の `width`・PDF にない空白の `drops`、Word が付ける番号の `numbers`）・内容の違い（`kind` が `text`）・決められない違い（`TextDiff.why`）に分ける。1 つの違いに表記の違いと内容の違いが混ざるときは `diff_parts`（`typeset_ops`）で直す単位に分ける。照合の最後に `grade` が、違いのそれぞれに知らせるかの区分（`TextDiff.level`: `FIX`・`SILENT`・`CONTENT`・`UNSURE` ＝ (1)〜(4)。内訳の名前 `label`）を付ける（違いを `typeset_ops` で部分に分けて `_part_label` で内訳を決め、いちばん重いものを違いの区分にする。内容の違いのうち docx の文字が PDF の別の位置にそのままあるものは裏取りで `UNSURE`〈`elsewhere`〉。区分を読むのは `level_of`、`PdfCheck.content_diffs`・`silent_diffs`・`unsure_diffs`。文字の規則は `nfk`・`loose`・`core`・`unreadable`・`script`、注番号の位置は `_note_spans`。見つからない段落のうち PDF にそのままあるものは `found_elsewhere`。表のセル・囲みの行〈8 文字以上〉のうち PDF のどこにもないものは `cell_misses`〈`CELL_MIN`。簡易な確かめ。文字は直さず、要確認 `pdf_mismatch` の一覧の最後と 13.1 に載せる〉）。別の論文かの判定は `paper_verdict`〈`PdfCheck.verdict`: 空・`suspect`・`wrong`・`garbled`。数える段落のうち見つからない段落が半分を超えたときだけ、PDF の文字を読めたか〈`pdf_readable`。読めなければ `garbled` で `ok` を偽にする〉と題目の一致の割合〈`_title_ratio`。0.6 未満で `wrong`〉を見る。知らせは要確認 `pdf_mismatch`、中止は `pipeline.WrongPaperError`〉）。区分は知らせ（`report.py`）と、直す・直さないの判断の根拠（`pdfdocx.hold`）に使う（照合の判断と `kind`・`fixable`・`why` は区分では変えない）。PDF のページ番号・誌名の行・柱・投稿受付日など（組版で入る文字）と、docx にない図・表の中の文字は照合に使わず、段落の途中にあったものを一覧にする（`pdf_stream()`、`PdfCheck.ignored_lines`）。照合の位置（`PdfStream.keys`・`_joint`・`_align` など）は「1 文字 = 1 キー」を前提にするので、照合の鍵 `key()` は必ず 1 文字を返す（`lower()` が 2 文字になる「İ」だけは小文字にせず、そのまま返す。C056）。ページの途中の数字だけの行（引用文献の「pp.11-」の後の「16」のような前の行の続きを除く）・何ページにも出る行は、照合する列から除き、行全体でしか docx の文字と一致させない（`PdfStream.line_only`）。段落ごとの PDF の窓は、全段落を docx の順につないでまとめて照合して決める（`_joint`。0.21.0。PDF の中で表・図・ほかの段落に分断された段落も照合する）。docx に足すか・docx の文字を消すか決められない違いは、理由付きで直さない（`TextDiff.why`。`EDGE_WHY`・`UNSURE_WHY`・`WHOLE_WHY`・`LONG_WHY`・`DISPLACED_WHY`・`HEAD_WHY`・`MATH_WHY`〈文字として取り出せない数式の位置。`PdfStream.formula`〉）。docx のダッシュ（en dash・em dash など）と同じ位置の PDF の行末の「-」は、(1) のダッシュ・ハイフンとして PDF に合わせて「-」に直す（`DASHES`。docx のハイフンの仲間〈`HYPHENS`。「‐」、Word の改行なしハイフン「‑」など〉と、PDF の行末の docx と違う「-」「‐」も、行の途中と同じく PDF に合わせる） |
| `pdfdocx.py` | 出版版 PDF で補った docx（Word の変更履歴つき）を作る。表記の違い（区分 (1)。`Fix` の kind が `width`・`space`・`glyph`）だけを直す。`plan_fixes` は内容の違い（kind が `text`）の Fix も理由なしで返し、書き込む前に `hold` が理由を付ける（内容の違い `CONTENT_REASON`、同じ違いの組、直さない違いに間 1 文字以下で続く表記の直しと、止めたかっこの組のもう片方 `ADJACENT_REASON`。`UNFIXABLE_REASON` の違いは始まりにしない）。理由のない kind `text` の Fix を `write_fixed_docx` に渡すと `ValueError`（`check_held`）。書き込んだ後に文字列と構造（役割・領域・リンク・注の区切り・著者と所属・姓と名の分け方。`_verify`・`_structure`）を確かめる。段落の文字（`paragraph_units()`）と段落のつながり（`_chains()`）は、読み取りと同じ規則（`ooxml.HiddenRule`・`joined_paragraphs`・`graphic_atoms`。図形は読み取りと同じ数の画像のアトムにし、ルビのある段落は組み立てない）で決める。空白の削除は根拠の全角・半角の直しに片方向で従う（`Fix.needs`・`spread_reasons`。1 つの違いを分けた組は `FixGroup`・`link_fixes`。かっこの組は `BRACKETS`・`BRACKET_CLOSE`〈丸・角・波かっこ。0.38.0 で波かっこを足した。「＜＞」は不等号にも使うので組にしない〉。かっこの全角・半角の直しは、直すと組の全角・半角が混ざるなら、書き込みの段階でも直さない〈`Fix.pair`〉）。入力の docx と書き出し先が同じファイルなら `write_fixed_docx` は書く前に `ValueError`（`same_file`）。削除されたランの図形は `paragraph_units` で読み飛ばす |
| `pdfbiblio.py` | 出版版 PDF の 1 ページ目から書誌情報（巻・号・年・最初と最後のページ・投稿受付日・再投稿受付日・採用決定日・PDF のページ数）を読む（W5。手順 11）。`read_biblio(pdf_path, journal) -> PdfBiblio`（読めない項目は空で、例外にしない）・`biblio_from_pages`・`biblio_inputs`（入力欄に入れる文字列。再投稿受付日は入れない）・`fill_missing`（入力の空の欄だけ埋める）・`mismatches`（入力と PDF の違い。読めなかった項目と空の入力は比べない。違う日付が 2 つ以上あって採らなかった受付日・受理日は `PdfBiblio.ambiguous` に残し、入力があれば「複数の日付があり読めません」と知らせる〈0.38.0〉）・`page_count_ok`。誌ごとの形（誌名の行の正規表現・日付のラベル）はコードに書かず、`JournalConfig.pdf_issue_line`・`pdf_date_labels`（`data/jasme.toml` の `[pdf_biblio]`）に置く。XML に出すのはいつも入力の値で、PDF の値は入力の手助けと知らせにだけ使う。`pipeline.convert` が `Result.pdf_biblio` に読み、`report._meta_pdf_action`（入力と違えば `meta_pdf`。巻・号・ページは要対応、日付・年・ページ数は要確認）・11 章の「PDF から読んだ値」の列・`cli.py`（`--meta` の空の項目を埋める。`ArticleMeta.load(path, defaults)`・`read_dict`）が使う（W5。手順 12）。発行日・受付日・受理日は入力で必須で、空のまま変換したときは `report._meta_dates_action`（要対応 `meta_dates`。`report.missing_dates`・`REQUIRED_DATES`。変換は止めない。3 画面とも、日付が空でも変換は押せる）が知らせる |
| `jstage_rules.py` | J-STAGE のアップロード時チェック（記事アップロードメッセージ一覧）のうち XML だけで判定できるものの再現 |
| `images.py` / `imagelist.py` / `package.py` / `report.py` | 作業する人が入れる図・表の画像の受け取り（`images.SlotImage`〈置き場所ごとの状態〉・`check_user_image`〈中身が PNG・JPEG・GIF かを確かめるだけで、バイト列は変えない〉・`match_names`〈ファイル名を置き場所の幹に合わせる〉。docx の画像は書き出さない。修正計画 W1）、入れた画像を XML に反映する `package.apply_images()`（1 か所）、ZIP、レポート（図の画像の一覧 `report.image_rows`、場所の文 `report.slot_where`）、取り違えの確かめの一覧 `imagelist.write_check()`（出力フォルダに別の HTML「{記事識別子}_図の確かめ.html」を書く。`Result.check_path`。ZIP に入れない）。アップロード用の ZIP に入れるものは `package.upload_entries()` だけで決め（今回の XML・今回指定した PDF・作業する人が入れた画像）、作った ZIP は `package.zip_problems()` で読み直して確かめる（`Result.zip_issues`）。記事フォルダにあるのに ZIP に入れなかったファイルは `package.unzipped_files()`（`Result.not_zipped`。レポートの 10 章）。利用者への知らせ（要対応・要確認）は `report.actions()` の 1 か所で `report.Action` の一覧にする（レポートの冒頭（することの一覧と囲み）、Colab の赤い枠、コマンドラインの標準エラーと終了コードはこれだけで決まる。`docs/DESIGN.md` の 3 章）。知らせの文の画面の操作は目印 `report.step()` で書く（`STEP_NAMES`）。レポートの生のタグは `md_tag()` で囲む。要確認 `app_place`（0.39.0。「資料見出し」スタイルの段落が英文要旨の後ろ以外・図形の中にある）。要確認 `float_ref`（リンクしなかった図・表の参照。手で足す方法 `float_ref_manual` だけを書く。AI の状態で文を分けた `float_ref_ai` は W8 の手順 7 でなくした）と `fn_guess`（文字から推定した「注」の扱い）の `Action` を足した。要確認 `refs_unlinked`（C087）は、引用文献の一覧が「[1]」の番号つきなのに本文が「著者（年）」の引用で、本文から文献へのリンクが 1 件もないときの知らせ（リンクの規則は変えない。数は `plan.numeric_author_year_cites`）。0.38.0 で、要確認 `bibr_dup`（同じ番号の文献が 2 つ以上あるため、本文の「[1]」をリンクしなかった引用。`refparse.link_numeric` が `Unresolved`〈ref_kind "ambiguous"〉に記録し、`_bibr_dup_action` が知らせる）を足し、画像の持ち越し `images.KeptImage.issue`（号。記事識別子に号は入らないので、号だけ違う別の論文を見分ける）を足した。0.30.0 で、要対応 `table_shape`（出力した表の形の崩れ。12 章の「表の形の確かめ」）・`autonum_lost`（XML に出なかった Word の自動番号。8 章）を足した（要確認 `image_crop`・`image_edits` は W1 でなくした）。0.31.0 で、要確認 `excluded_unsure`（論文の中の位置を決められずに除いた段落。理由ごとの直し方は `UNPLACED_GUIDE`）と要対応 `abstract_missing`（英文要旨が見つからない）を足し、構造の衝突で中止するときの文 `structure_conflict_text`（`actions` の知らせではない）を足した。出版版 PDF の知らせは `report.pdf_actions`（`pdf_fallback`・`pdf_unread`・要確認 `pdf_mismatch`〈PDF と文字が違う箇所。内容の違い〈`pdfmatch.CONTENT`〉だけ。`mismatch_diffs`・`mismatch_cells`・`mismatch_lines`。表のセルの見つからない行も件数に入る〉・`pdf_suspect`。表記の違いと照合に使わなかった PDF の文字は知らせにしない。W3 の手順 6）。 |
| `pipeline.py` / `cli.py` | 全体の流れ（画像の置き場所を作れなかった画像の検出 `lost_images()`・XML の画像の名前の確かめ `image_problems()`・飾りの記録 `decorations()`、表の形の確かめ `table_problems()`、自動番号の出力漏れの検出 `lost_autonums()`、最終の XML に残った私用領域の文字の検出 `pua_chars()`〈要対応 `pua_left`〉、記号フォントの記号を置き換えたものの集計 `symbols_replaced()`〈要確認 `symbol_replaced`〉を含む）とコマンドライン。`Result.needs_action`（要対応があるか）・`Result.pdf_fallback`（PDF に合わせるはずが PDF の文字を読めなかった）・`Result.supplement`（補完の確かめ。不合格は `Result.ok` も偽）。コマンドラインの終了コードは、0 が要対応も残っている必須の手順もなし、1 がどちらかあり（`report.blocking()`。推奨の手順は数えない。一覧は標準エラー）、2 が中止（`StructureConflictError`・別の論文のファイルの `WrongPaperError`。位置を決められない図表では中止しない〈W8 の決定 4〉。K1・K2 の構造の衝突は AI を呼ぶ前に、PDF に合わせるときは補う前の元の docx で確かめて中止し、補った docx を残さない〈`_drop_fixed`。O7〉。AI の set_role で衝突ができたときは `_reject_roles` で不採用にして組み直す〈理由 `CONFLICT_ROLE_WHY`〉）。補った docx の書き出し先は `pipeline.fixed_docx_path`（入力が同じファイルなら `_2`、`_3`…の別名） |
| `colab.py` | Colab ノートブックの表示部品（手動モードの依頼文の枠、要対応（赤）・要確認（黄）の枠 `result_boxes()`〈`missing_images_box()` などは、その中の 1 つの枠〉、結果の要約の灰色の枠 `summary_box()`、畳んで出すレポート全文 `report_details()`〈Markdown → HTML は `markdown_text_only`〉）と、続けて変換するときの入力の確認。画面の操作の目印（`report.step`）は `STEP_WORDS`（`notebook`・`app`・`cli`）と `step_text` が画面ごとの語に置き換え、枠を作る関数は `screen` 引数（既定 `notebook`）を受ける。中止の枠は `structure_conflict_box`（0.31.0）。枠は白地に暗い文字に固定し（`LIGHT_STYLE`・クラス `jasme-light`。色は `!important`）、ダークモードでも読める（0.31.1） |
| `app.py` | 一般の利用者用の 1 画面の操作画面（Gradio。`docs/GUI_PLAN.md`。ノートブック `JASME_docx_to_JSTAGE_XML_GUI.ipynb` の 1 セルから `launch()` で開く）。`AppState`（Gradio に依存しない。入力・結果・「変換できるか」「要対応が残っているか」「手動モードで回答待ちか」「足りない画像」・ZIP・次の論文のリセット）と `build_app(state, io)`（画面。Colab に依存する操作は `io`）、`launch()`（share は常に False）。表示は `colab.py` の部品を使う。Gradio の版は pyproject の `gui` で固定。0.27.2 で一般の利用者用の画面として採用（従来のノートブックも残す。`docs/GUI_PLAN.md` の 8 章）。想定外の例外は `AppState.crash()` で赤い枠にし（`convert`・`apply`・`images`・`download` の操作別の案内。`report.actions()` の知らせではない）、変換したときの入力の写し `AppState.run`（`RunInputs`。ファイルは中身の sha256 で比べる）を `convert` が作り、`_run`・`apply_answer`・`add_images`・`download` はこの写しだけを使う。入力が写しと違えば、前の結果・貼り付けた回答・入れた画像を残したまま理由の文で断る（`changed_inputs`・`stale_text`。「このままダウンロード」でも断る。同じファイルの選び直しは変わっていない扱い。AI の方法・モデルは比べず、次の変換から使う）。手動かどうかも写しで決める（O3）。`convert` は確かめが済むまで前の結果と写しを変えず、`_run` は Options を作ってから前の結果 `self.res` を捨てる。別の論文に変えて変換すると回答の欄を空にし、前に別の依頼文へ反映したのと同じ文字の回答は断る（0.30.0）。手動の欄を見せるかは `answer_box_open`（手動モードで作った結果のときだけ、AI による仕上げが済んでいない〈`report.ai_done` が偽。回答待ち・失敗・一部〉か、`float_ref`・`textbox_undecided`・`abstract_missing` の枠が出ているあいだ）。`pdf_selected` の注記には、違う日付が複数あって入れなかった受付日・受理日（`PdfBiblio.ambiguous`）も添える（0.38.0）。入力の写しの比べ方は、`NFKC_INPUTS` の欄だけ NFKC にそろえ、キーワードなど入力のまま XML に出る欄は strip だけにする（0.38.0）。中止（`StructureConflictError`）は `_run` が `InputError` にして枠で出す。PDF を選ぶと `pdf_selected(path)`（`build_app` の `pdf.change`）が `pdfbiblio.read_biblio` で巻・号・ページ・受付日・受理日を読み、読めた欄を PDF の値にして注記を返す（入力済みでも書き換える。読めなければ欄を変えない。XML に出すのは欄の値で、違いは `meta_pdf` が知らせる。W5） |
| `config.py` | 本誌の設定の読み込みと、記事ごとの書誌情報（`ArticleMeta.from_dict()`。巻・号・ページは NFKC にして、巻・号・開始ページが半角の英数字でなければ欄の名前を示して止める。日付は `_date()` で 2026/3/31 などの書き方も読む。責任著者の番号は `_corresp()` が 1 以上の整数かを確かめ、文字列の欄の制御文字・書式文字（Cc・Cf。改行・タブは除く）は `_check_text_fields()` が断る（どちらも `from_dict` の 1 か所。1 画面版・ノートブック・コマンドラインが同じ所を通る。著者の人数の範囲外の番号は変換のあと要確認 `meta_corresp`）。`JournalConfig.pdf_issue_line`・`pdf_date_labels` は PDF の 1 ページ目から書誌情報を読む形〈`data/jasme.toml` の `[pdf_biblio]`。`pdfbiblio.py`〉） |
| `data/jasme.toml` | 本誌の設定（誌名・ISSN・DOI 形式・スタイル名の対応表〈テンプレートの別の版の「英文要約見出し」「英文要約」も別名で英文要旨にする。2026-12 の版の「資料見出し」は役割 `app_title`〈0.39.0。AI の区切りの指定の `app_heading` とは別の名前〉〉、冒頭の誌名行 `front_lines` など） |

## 守るべき原則

1. **文字列を書き換えるコードを書かない。** 構造はアトムに `LinkSpec` を付けるか、段落の役割を変えることで表す。
2. XML に段落の文字を書くときは必ず `Emitter.span()` を通す（`jx:span` で囲まれない文字は不変性チェックで「追加」とみなされる）。
3. 出力しない段落は `plan.exclude()` か `BuildInfo.exclusions` に理由付きで記録する（記録しないと「出力漏れ」になる）。
   空白だけの段落（全角空白だけのものも）は `plan.exclude_blank()` で記録する（不変性チェックが、docx の文字が本当に空白だけかを確かめる）。
   引用文献の節の、文字が 1 文字もない段落（画像だけの段落）も、中身のない `<ref>` にせず `plan.exclude_blank()` で記録する
   （`Classifier.textless`。画像は `pipeline.lost_images()` が今までどおり要対応で知らせる）。空白だけの段落は領域を切り替えない（`split_regions`。後ろが見出しの中身なら切り替える〈`blank_heading_leads`〉）。理由だけ画像用にする（`exclude_blank(para, reason)`）。
   出力した段落を除外にも記録すると、不変性チェックは不合格になる。
   除外の理由は `structure.py` の定数で書き、論文の中の位置（役割）を決められずに除くときは `structure.UNPLACED_EXCLUSIONS` の理由を使う
   （要確認 `excluded_unsure` で知らせ、英文要旨が 1 段落もなく英文の部分を除いたときは要対応 `abstract_missing`。テンプレートの装飾・誌名行のように
   意図して除くものは、知らせない理由〈`FRONT_DECORATION_EXCLUDED` など〉にする）。不変性チェックは除外に記録した段落を正しいものとして数えるので、
   知らせなければ利用者は気づかない。
   組み立てで前の値を上書きして段落が出力にも除外にも入らなくなる形（同じ種類の後付けの見出し・英文要旨の見出しが 2 つ、著者名の付かない所属。
   K1・K2）は、どちらを残すかを変換ツールが決めず、`plan.structure_conflicts` に記録して変換を中止する（`StructureConflictError`）。
   不変性チェックは文字しか見ないので、画像は、変換の後に `pipeline.lost_images()` が、docx の画像の位置のうち画像の置き場所（`article.ImageSlot`）を
   作れなかったもの（引用文献・注の節や、題目・著者名・所属の段落の中）を、置き場所をすべて書いた XML（`Result.xml_base`）で調べ、要対応として知らせる
   （隠し文字の中の画像と、飾りの図形を除く。作業する人が「入れない」とした置き場所は、置き場所ありとみなす）。XML の画像の名前が置き場所の一覧と
   合わないときは `pipeline.image_problems()` が要対応 `image_names` で知らせる。
   図・表の画像は作業する人が入れ（`pipeline.add_images`）、入れるたびに XML を `package.apply_images()` で作り直して、文字が置き場所をすべて書いた XML
   （`Result.xml_base`）と同じこと・DTD・J-STAGE のチェック・ZIP の確かめをやり直す（`pipeline.rebuild_outputs`）。
   表の形（行ごとの列の数・セルの重なり・縦の結合の範囲・セルのない行）は `pipeline.table_problems()` が、builder の結合の判断に頼らず
   docx の行ごとの列の数と出力した `<table>` の割り当てだけで確かめ、崩れていれば要対応（`table_shape`）。本体（`<table>`・`<graphic>`・`<alternatives>`）のない
   `<table-wrap>`（キャプションだけの表）は `pipeline.bodyless_tables()` が置き場所をすべて書いた XML（`Result.xml_base`）の木で数え、要対応（`table_body`）。Word の自動番号が XML に出なかった段落は
   `pipeline.lost_autonums()` が検出し、要対応 `autonum_lost` で知らせる（`jx:gen` の kind autonum には段落 ID の `src` を付ける。
   番号を出さないと決めた題目・副題・著者名・所属は `BuildInfo.unshown_numbers` に記録して飛ばす）。最終の XML に私用領域（U+E000–U+F8FF）の文字が残ったら、
   `pipeline.pua_chars()` が段落 ID・符号・フォント・生成文字か docx の文字かを添えて要対応 `pua_left` で知らせる。守りは、最後の組み立ての木と `BuildInfo` を使う。
4. 構造の区切りとして空白を落とす場合は `Emitter.drop()` を使う（空白以外は落とせない）。著者名の前後の空白と、和文の著者名の字の間の空白（「試　験　六　郎」。`builder.split_eastern`）も同じく `Emitter.drop()` で落とし、理由を付けて 7 章に記録する（C010・C072）。
5. 新しい種類の docx の要素に対応するときは、`ooxml.canonical_text()`（検証側）と `docx_reader.py`（変換側）、PDF に合わせる処理の
   `pdfdocx.paragraph_units()`・`raw_paragraph_ids()` の 3 か所を同じ文字ポリシーで直し（数式の中の要素なら `omml.run_text()` も）、その要素を含む docx を `tests/make_fixtures.py` に
   加えてテストする。段落のつながり（`ooxml.joined_paragraphs()`）と隠し文字の判定（`ooxml.HiddenRule`）は 3 か所で共有する（規則は
   `ooxml.py` の 1 か所に置き、文字の取り出しは別々の実装のまま。規則そのものの誤りは不変性チェックで見つからないので、単体テストで確かめる）。
   テキストボックス内の段落は別の段落だが、削除の変更履歴（`w:del`・`w:moveFrom`）の中の図形の段落は欠番にする（`ooxml.in_deleted_run`。
   読み取り・検証・`pdfdocx.paragraph_units()` の 3 か所で同じ）。
   `mc:AlternateContent` は、前処理（`ooxml.preprocess()`）が `ooxml.choose_alternate()` の採る側の中身に置き換える（読み取り・検証が共有）。
   PDF に合わせる処理の `pdfdocx.raw_paragraph_ids()`・`paragraph_units()` も同じ `choose_alternate()` で採る側を決める（採らない側の段落は数えない。
   ランの中の採る側の `w:t` は直せない単位）。読める名前空間（`UNDERSTOOD_NS`）を増やすときは、その名前空間の Choice が実際の原稿で出る形を確かめて
   `tests/test_alternate.py` に足す。
   記号フォント（Symbol・Wingdings 系）の私用領域の符号は、`ooxml.SYMBOL_TABLES` の表（フォントごと。確かな対応だけ）で Unicode にする。`w:sym` は `sym_char()`、`w:t` は
   `w_t_text()`（ランの直接の rFonts が記号フォントのときだけ）を、読み取り・検証（`canonical_text`）・`pdfdocx.paragraph_units()` の 3 か所が使い、箇条書きの記号は
   `numbering.bullet_text()` が同じ表を使う。表を増やすときは、フォントごとに Unicode に同じ意味の文字があるものだけを足し、`tests/test_symbols.py` に足す。
   最終の XML に残った私用領域の文字は `pipeline.pua_chars()` が要対応 `pua_left` で知らせる。
   結果を持たないまま終わるフィールド（EQ の囲い文字など。Word がフィールドコードから描く表示）は、docx の文字ではないので XML に出さない
   （読み取り・検証・PDF に合わせる処理とも同じに捨てる。囲い文字を合成して文字を作ることはしない）。読み取りが `ooxml.resultless_field_kind()` で
   表示のある種類（`FIELD_DRAWN`）だけを `Document.resultless_fields` に記録し、`report._resultless_field_action` が要確認で知らせる。
   種類を増やすときは `tests/test_resultless_fields.py` に足す。
   画像で補うこともできる（修正計画 W1 の手順 15）: 画像を書ける文脈の段落（`structure.plan_figures` が返す段落。題目・著者名・所属・引用文献は含まない）の
   フィールドごとに、任意の置き場所（`ImageSlot` の `kind` が `optional`。幹は `opt` ＋フィールドコードの SHA-1 の先頭 6 桁）を `assign_slots` が作る。
   `Emitter.span` が、書き出す範囲の中にある位置（`ResultlessField.pos`。`Para.text_only` の文字数。`Emitter.plain_pos` が `plain()` の位置にする）に
   `<inline-graphic>` を書く（文字のアトムを位置で分けるだけで、`Para` には新しい種類のアトムを入れない）。入れていない任意の置き場所は
   `package.apply_images` が取り除くので、入れないときの XML は今と同じで、手順 `images` にも数えない。
6. 出版版 PDF に表記を合わせるときは、XML ではなく docx を直す（`pdfdocx.py`、`docs/DESIGN.md` の 4.4）。直すのは表記の違い（区分 (1)）だけで、内容の違いは
   PDF から足さない・消さない・置き換えない（`pdfdocx.hold` が、内容の違いの直しと、それに続く (1) の直し〈間 1 文字以下〉、直さないかっこの組のもう片方を書き込みから外す。かっこの組の片方を直さないなら、もう片方も直さない。`plan_fixes` は「PDF に合わせるなら
   何を変えるか」を返す関数のまま変えず、照合のテストが使う）。補った docx を変換する処理は PDF のないときと同じなので、1.〜5. はそのまま当てはまる。
   `pdfdocx.py` を直すときは、書き込んだ後の確かめ（読み直した文字列と、段落の役割・リンク・注の区切り）を外さないこと。
   PDF の組版で入る文字（ページ番号・誌名の行・柱・投稿受付日など）と、docx にない図・表の中の文字は docx に足さない（`pdfmatch.pdf_stream()` の印で照合に使わず、
   使わなかった文字はレポートの 13 章に件数を載せる）。描かれない PDF の文字（クリップの外の文字）は `pdfmatch.extract_pages` で除き、照合のどの読み手にも渡さない
   （13.3 に字数だけ。C022）。段落の文字列の組み立て（`pdfdocx.paragraph_units`）は、図形の数の規則を読み取りと共有する（`ooxml.graphic_atoms`。C048）。
   読み取りの図形の扱いを変えるときは、この関数を変え、`tests/test_pdfdocx_graphics.py` の性質テスト（`paragraph_units` の文字列が読み取りの文字列と同じ）を通す。
   (1) の直しは、`typeset_pair` の対と、全角・半角の文字か Word が付ける番号のすぐ隣の半角の空白の削除を超えて文字を変えない。句読点の対（`PUNCT_CLASSES`）は
   句点どうし・読点どうしだけで、句点と読点、句読点とほかの約物は対にしない。PDF にない空白の削除（`drops`）は、PDF の同じ行に区切りの空白が見える所（`pdfmatch._seen_space`。C050）では行わず、根拠の全角・半角の直しに片方向で従わせる
   （`pdfdocx.Fix.needs`。根拠に Word が付ける番号がある空白は、番号の直しが止められないので従わせない）。1 つの違いを分けた直す箇所の組
   （`FixGroup`）だけが双方向で、組に内容の違いがあれば組の全部を直さない。直さない違い（Word の番号・数式・リンクにかかるものを除く）に、間の docx の文字が
   1 文字以下で続く (1) の直しも直さない（一続きの規則。「(１）」のような、docx にも PDF にもない形を作らない）。
   英文の文と文の間の全角の「，」「．」（docx のすぐ後ろが空白でない半角の英数字で、PDF ではすぐ後ろに空白があるもの。`pdfmatch.PdfCheck.spaced_after`）は
   半角に直さない（`pdfdocx.hold` の `NOSPACE_REASON`。半角にすると「night.They」の形になり、空白は足さないので全角のまま残す。一続きの規則の始まりにしない。
   それを根拠にした空白の削除も直さない。C111）。
   違いの区分（`pdfmatch.grade`）を変えるときは、実際の原稿 28 論文で、区分ごとの件数と、(3) の誤報を数え直す（`docs/FIELD_TEST_2026-11.md` の対応の記録に書く）。
   知らせるのは (3) だけで、(2)・(4) を知らせに上げない。
   `pdfmatch`・`pdfdocx` を直すときは、補完の確かめ（`fidelity.verify_supplement`）を外さず、表の定数を変えるときは `typeset_pair` と補完の確かめの判定が
   同じ答えになること（テスト）を確かめる。補完の確かめは、照合・直しの結果を引数に受け取らない。表に対を足すのは、実測で出て、所有者が決めたときだけ。
   補った docx の書き出し先が入力の docx と同じファイルなら別名にする（`pipeline.fixed_docx_path`）。
7. アップロード用 ZIP に入れるものは `package.upload_entries()` だけで決め（`{aid}.xml`・今回置いた `{aid}.pdf`・作業する人が入れた画像
   〈`images.SlotImage` の状態が user〉）、できた ZIP は `package.zip_problems()` で読み直して確かめる（画像は、置き場所にない名前の画像と、入れたのに
   ZIP にない画像を見る。まだ入れていない画像は、手順 `images` が伝えるので数えない）。記事フォルダにあるのに入れなかったファイルは `Result.not_zipped` に持ち、
   レポート 10 章で知らせる（`res.warnings` には入れない）。指定された PDF が PDF として開けない（ページを 1 つも読めない。`pdfmatch.pdf_opens`）ときは、ZIP に入れず記事フォルダにも置かず、`pdf_fallback`・`pdf_unread` の文で「ZIP に入れていない」と知らせる（`report.pdf_not_zipped`。文字を読めないだけの PDF は入れる）。
8. 利用者に知らせること（要対応・要確認・手順）は `report.actions()` に `report.Action` を 1 つ足す（冒頭の文・することの一覧の行・Colab の枠の
   見出しと本文・コマンドラインの文）。レポートの冒頭（することの一覧と囲み）、Colab の手順 5・6・8、コマンドラインに個別の表示を足さない。
   要対応はコマンドラインの終了コード 1 と Colab の手順 8 で一度止めること、要確認は黄色い枠と冒頭（することの一覧と囲み）だけ（終了コード 0）。
   毎回の手順（`report.STEP`）は `Action.required`（必須か推奨か）と `done`（済んだか）・`failed`（失敗したか）・`progress`（進み具合の短い文）を持ち、
   青い枠（`colab.step_box`。済んだ手順は出さない）と することの一覧の行に出す（冒頭の囲みには出さない）。残っている必須の手順は要対応と同じく
   終了コード 1・手順 8 で一度止める。推奨の手順（今は、AI による仕上げ `ai_finish`。状態は `report.ai_state` の未実行・回答待ち・済み・一部・失敗）は、残っていても失敗しても終了コード 0 で、止めない
   （`report.blocking()` が、止める知らせを決める 1 か所。`Result.needs_action`・手順 8・1 画面版のダウンロードの歯止めはこれを使う）。
   することの一覧は手順（必須 → 推奨）→ 要対応 → 要確認の順（`report.checklist_order`）。
   コマンドラインの終了コードは、0 が要対応も残っている必須の手順もなし、1 がどちらかあり、2 が中止。
   冒頭部（題目・著者名・所属）の知らせは `frontcheck.py` が plan から決める（`authors_missing` は和文の著者名が 1 人もないとき〈英文の記事では出さない〉。
   `front_check` は項目をまとめた 1 つで、要対応の項目〈テンプレートの見本の行・題目の段落がない・和文の所属がない・和文の著者名の欠け〉があれば要対応、なければ要確認）。
   同じ段落を 2 つの知らせに重ねない: `authors_missing` が出るときの候補と `front_check` の項目の段落は、要確認 `excluded_unsure`・`name_split`・`style_check` から除く
   （`report.front_reported_srcs`。`authors_missing` が出ないときの冒頭部の段落は、今までどおり `excluded_unsure` に出る）。`authors_missing` が出るときは、
   和文の所属・英文の著者数の食い違い（`aff_missing`・`en_count`・`ja_missing`）を出さない（同じ原因を 2 つ言わない）。
   出版版 PDF との確かめ（`pdf_missing`・`pdf_near`・`pdf_en_missing`）は `pdfmatch.check_pdf` が `frontcheck.pdf_findings` を呼んで `PdfCheck.front` に入れ、要確認にとどめる
   （CLAUDE.md の PDF の区分 (3)(4) の例外。照合の結果を読むだけで、docx に足さない・直さない）。
   `Action.box_detail` では、ノートブックの手順番号や 1 画面版の欄の名前を直接書かず、目印 `report.step(名前)`（名前は `report.STEP_NAMES`）で
   書く。画面ごとの語は `colab.STEP_WORDS`（`notebook`・`app`・`cli`）の 1 か所に書き、枠を作る関数が `screen` 引数で置き換える
   （`colab.step_text`）。1 画面版の語は実際のラベル（`colab.ANSWER_LABEL` など。`app.py` の部品も同じ定数）で書き、`app.CRASH_ADVICE` の
   案内もこの表の語で組み立てる（`app.py` から `report.step` を使う）。目印の名前を足すときは、すべての画面に語を足す。`top`・`checklist`（レポートの文）は目印を使わず、
   「ノートブックは手順 N、1 画面版は…」と両方の言い方を書く。目印は U+0000 で挟む（docx 由来の文字に同じ並びがあっても目印と読まれない）。
   1 画面版の想定外の例外の枠（`app.AppState.crash()`）は、`report.actions()` の知らせではなく、例外の表示（変換ツールの不具合の可能性として
   赤い枠で出す）。変換の中止（`pipeline.StructureConflictError`、別の論文の PDF の `pipeline.WrongPaperError`〈`pdfmatch.paper_verdict` が
   `wrong`＝題目が PDF の最初の 2 ページになく、段落の半分を超えて見つからない。文は `report.wrong_paper_text`〉。終了コード 2）も `report.actions()` の知らせではなく例外の表示で、
   文は目印で書き、コマンドライン（`cli.py`）・1 画面版（`app.py`）・ノートブック（手順 5・6）が同じ枠の関数（`colab.structure_conflict_box`・
   `colab.wrong_paper_box`）か `colab.step_text` で出す（`WrongPaperError` は XML・ZIP・レポート・補った docx を作らない。`pdfdocx.make_fixed_docx` は
   `wrong` なら docx を書かずに返す。`verdict` が `suspect` のときは中止せず、要確認 `pdf_suspect`）。1 画面版の手動の欄（依頼文・回答の欄・「反映」）は、知らせの key ではなく AI による仕上げの状態（`report.ai_done`）で
   決める（`app.AppState.answer_box_open`。AI を勧める文は推奨の手順 `ai_finish` の 1 か所で、ほかの知らせには Word での直し方だけを書く。修正計画 W8 の手順 7）。
9. f 文字列の式の中にバックスラッシュ・外側と同じ種類の引用符を書かない（Python 3.12 で許される書き方で、3.10・3.11 では `SyntaxError`
   になり、モジュールが読めない。`pyproject.toml` の下限は 3.10）。式は変数に出してから f 文字列に入れる。`tests/test_syntax.py` が、3.12 以降でも見つけられるよう
   `tokenize` で検査し、全 `.py` がコンパイルできることも確かめる（3.10・3.11 では、読み込むだけで `SyntaxError` になる）。変更の後は 3.11 でも
   `pytest` を通す。
10. レポート（Markdown）の文に、XML のタグ（`<xref>`・`<label>` など）を生のまま書かない。Markdown を HTML にする `colab.report_details` が
    HTML のタグとして扱い、文字が消えて見える。文の中の JATS のタグは `report.md_tag()` でバッククォートで囲む（名前が JATS の要素名
    〈`validate.jats_element_names`〉のタグの形だけに掛ける。docx の文字の抜粋の「x<y かつ z>w」は変えない）。画面の枠（HTML をエスケープして
    出す）とコマンドラインの文には使わない。docx の抜粋の「x<y>z」「<y かつ z>」「a&amp;b」のような並びは、`colab.report_details` が
    Markdown の生の HTML・自動リンク・実体と、画像・リンク（インライン・参照。`![x](http://…)` で外部の URL へ取得が起きないように。C099）を無効にして HTML にする（`colab.markdown_text_only`。0.29.0）ので消えない。
    原稿の文字を含む文を `gr.Markdown` に渡さず、`colab.markdown_html` で HTML にして `gr.HTML` に出す（1 画面版の「図の画像」の欄）。レポート自身は
    生の HTML を使わない（全 fixture のレポートで、無効にしてもしなくても同じ HTML になることを `tests/test_colab.py` が確かめる）。
    生の HTML を使う必要が出たら、`markdown_text_only` で許す要素を限ってから使う。
11. **AI による仕上げは必須にしない**（AI を条件に変換を中止しない。推奨の手順 `ai_finish`）。AI の回答で変えてよいのは、図・表の位置、
    文字だけのテキストボックスの種類と位置、リンク、姓名の境目と、注の区切り・資料の始まり（`ai_assist.BOUNDARY_KINDS`。直したら要確認
    `ai_boundary`）だけ。Word のスタイルで直せる誤りは AI の回答では直さず、提案として要確認 `style_check` に載せる（要対応 `authors_missing`・`front_check` で
    知らせた段落は載せない。`report.style_check_rows`）。「資料見出し」スタイルで決まった資料（0.39.0）も AI の回答では取り消せない・変えられない
    （`ai_assist.boundary_problem` の `STYLE_APP_WHY`・`OUTSIDE_APP_WHY`・`AFTER_STYLE_APP_WHY`）。AI は段落を除外できない。
    AI に渡すのは依頼文と出版版 PDF だけで、docx の画像は渡さない。回答は依頼の番号（`ai_assist.request_stamp`）と段落の先頭の文字で確かめてから
    使い（`ai_assist.check_answer`）、出版版 PDF を見て答えたかも確かめる（`ai_assist.pdf_seen`。見ていない回答では手順を済みにしない。
    機械的に置いた 2 段にまたがる図・表〈`FloatInfo.wide`。`floats.spans_columns`〉への位置の答えは、PDF を見た回答のときだけ使う〈`ai_assist.wide_rejects`〉。
    位置を聞く図・表か 2 段にまたがる図・表があって、API で PDF を渡したのに見ていない回答は `AI回答.json` に写さず、次の変換で呼び直す
    〈`report.pdf_unseen`・`pipeline.convert`〉）。
    詳しくは `docs/fix_plan_release/units/W8.md`。

## テスト

- `tests/make_fixtures.py` がテスト用の docx（`tests/fixtures/sample_full.docx`, `sample_edge.docx`, `sample_float.docx`, `sample_notes.docx`,
  `sample_pdfcheck.docx`, `sample_reader.docx`, `sample_float_text.docx`, `sample_structure.docx`, `sample_b3_cells.docx`,
  `sample_b3_tablefig.docx`, `sample_b3_place.docx`, `sample_outside.docx`, `sample_links.docx`, `sample_links_bare.docx`, `sample_app_style.docx`）と、照合用の PDF（`sample_pdfcheck.pdf`。
  LibreOffice が要る。なければ作り直さない）を生成する。内容は架空。変更したら `python tests/make_fixtures.py` で作り直してコミットする
  （中身の変わらない docx も作り直されるので、差分は確かめてから）。1 つの docx だけを作り直すときは、その関数だけを呼ぶ
  （例: `cd tests && python -c "import make_fixtures as mf; mf.make_reader(mf.HERE / 'fixtures' / 'sample_reader.docx')"`）。
  新しい docx を足したら、`__main__` とモジュールの docstring にも加える。読み取りの境界ケースを足すときは、件数で確かめるテストがある
  `sample_edge.docx` ではなく、`sample_reader.docx` の節（`READER_SECTIONS`）に足す。構造（領域の分け方など）の境界ケースは
  `sample_structure.docx` の節（`STRUCTURE_SECTIONS`）に足す。`make_article()` は小さな論文を作る関数で、テストの中で境界ケースの docx を
  その場で作るのにも使う（`tests/test_floats.py`・`tests/test_pipeline.py`・`tests/test_lost_images.py`・`tests/test_pdfmatch.py`・
  `tests/test_notes.py`・`tests/test_structure.py`・`tests/test_ai.py`。Word の文末脚注は `endnote()`・`endnote_ref()`、脚注は
  `footnote()`・`footnote_ref()`〈記号を自分で付けた参照は `mark`〉、削除の変更履歴は `deleted()`、引用文献の段落は `refs`、英文要旨の
  段落は `abstract`、英文要旨の後ろの資料は `appendix` で足せる。段落記号の削除は `para_mark_deleted()`〈`kind="move"` で `w:moveFrom`〉、
  段落記号の隠し文字〈スタイル区切り〉は `para_mark_hidden()`、文字スタイル・直接の隠し文字のランは `run_styled()`、段落の中の改行は `br()`・
  `run_with_break()`〈題目などの lxml の段落には `add_break()`〉、変更履歴で削除された表の行・セルは `deleted_row()`・`cell_deleted()`、
  スタイルの定義は `Builder.styles_extra`〈`READER_STYLES`〉で足せる。表の行は `table_row()`〈見出し行・`gridBefore`・`gridAfter`〉、画像は
  `drawing()`〈`src_rect`・`xfrm`・`blip` の引数は、読み取りが加工を読まなくなった今は見た目の指定だけ〉、VML の画像は `vml_image()`、1 つの図形に画像が複数あるグループは `pic_group()`、1 色でない小さな画像は `two_tone()` で作れる）。
- 手動モードで貼り戻す AI の回答は、JSON を手で組まず、`tests/answers.py` の `answer()` で作る（W8 の手順 9）。図・表の位置（`placements`）・
  テキストボックスの種類（`boxes`。囲み・図の注記）・注の区切りと資料の始まり（`boundaries`。`ai_assist.BOUNDARY_KINDS` の語）・リンク
  （`links`。文献・図・表・注・式）・姓と名の境目（`names`）・Word のスタイルで直す提案（`style_fixes`。段落の役割の名前で渡し、この誌の
  スタイル名と直し方に写す）・`notes` を意味で渡すと、回答の形（`ai_assist.RESPONSE_SCHEMA`。修正計画 W8 の手順 10）の文字を返す（`base` で
  見本の回答に足せる。何も渡さなければ何も指定しない回答）。前の形の回答（operations を持つもの。AI 役の回答など）は `to_new(old, plan)` で
  新しい形に写す。区切りの検証を差し替えて構造の衝突の守りを試すときは `force_boundaries`。回答の形を変えるときは `answers.py` の写し方だけを
  直す。回答の形そのもの（`parse_response` が読む形、壊れた回答、項目の型）を試すテストだけは手で書く。写し方は `tests/test_answers.py`、
  種類ごとの検証は `tests/test_ai_answer.py` で確かめる。
- `tests/test_symbols.py`: 記号フォントの私用領域の符号（C011）。フォントごとの表（1 文字が 1 文字・私用領域ではない・フォントを取り違えない）と、箇条書きの記号が段の書式の
  フォントの表で Unicode になること（`numbering.bullet_text()`。Wingdings の F09F・F0A1・F06E。表から外した F0B2 は私用領域のまま。Symbol の F0B7・Wingdings の F0D8・フォントなしの F0B7 は今までどおり）、
  置き換えが要確認 `symbol_replaced` の 1 件（件数でまとめる。以前の版から同じ文字の置き換えは知らせず 8 章の表にだけ）になること、表にない符号が要対応 `pua_left`（段落 ID・符号・フォント・生成文字か docx の文字か。
  終了コード 1）になること、`w:sym` と記号フォントのランの `w:t` の読み方が読み取り・検証・PDF に合わせる処理の直す単位で同じなこと、PDF に合わせる処理で F09F と PDF の「・」が要対応にならないこと。
  小さな docx は `make_fixtures.make_article` で作り、テストの中で numbering.xml の記号とフォントを差し替える。
- `tests/test_alternate.py`: `mc:AlternateContent` の採る側（`ooxml.choose_alternate()`。C012）。Requires を名前空間で解決して Choice か Fallback を採ること
  （読める名前空間の一覧・接頭辞が別の名前空間に結び付く形・接頭辞が未宣言の形・Choice が空の形・Fallback がない形）、記号の挿入（`w16se:symEx` の丸数字）が
  PDF に合わせないときの XML にちょうど 1 回入ること、PDF に合わせる処理で PDF の同じ字を足さず補完の確かめも合格すること、図形のあるランを含む段落が今までどおり
  PDF に合わせる処理で直せること、その段落番号が読み取りと同じこと。小さな docx はテストの中でその場で作る。
- `tests/test_resultless_fields.py`: 結果を持たないフィールドの知らせ（C013）。EQ（`separate` なし・結果が空）が要確認 `resultless_field` の 1 件になること
  （段落の ID・種類・段落の文字の抜粋〈位置に印〉。同じ段落は 1 行。XML の文字は変わらず不変性チェックは合格）、表示のない種類（XE・TC・SET など）と結果のあるフィールド
  （PAGE・HYPERLINK・結果が空の REF）、削除・隠し文字の中のフィールドでは出ないこと、表のセル・脚注・`w:fldSimple` も記録されること、6 章に全件が載ること。
  任意の置き場所（手順 15）は、入れないと XML が今と同じで手順に数えないこと、入れるとその位置（段落の先頭・終わり・太字の途中・表のセル）に `<inline-graphic>` が入り
  文字は不変で DTD に合うこと、同じコードは幹に `_2` が付くこと、題目・引用文献には作らないこと、`lost` にならないこと、持ち越しとまとめて入れる名前。
  小さな docx はテストの中でその場で作る。PDF から読んだ中身の文字は docx に書き込まない（W2。`pdfdocx.hold`。補った docx を Word で開くと二重に見える問題はなくなった）。
- `tests/test_reader.py`: 読み取った段落の文字が、検証側（`ooxml.canonical_texts()`。段落記号の削除でつないだ段落は連鎖の最初の段落の ID に
  連結した文字で、後ろの段落の ID は欠番）と一致すること。逆向きに、文字のある段落
  （本文・表・テキストボックス・Word の脚注・文末脚注）がすべて 1 回だけ読まれていること。`sample_reader.docx` の、コンテンツコントロール
  （`w:sdt`）や `w:customXml` に包まれた表の行・セル、テキストボックスの段落と表も。テキストボックスの記録（`model.TextBox`。浮動配置・
  行内・VML の pt の大きさと position:absolute・pt 以外の単位は読めないこと・グループの拡大率・入れ子の内側が外側の ID を継ぐこと・
  中の表とセルの段落の `textbox_id`。`test_textboxes_are_recorded`）も。読み取りの文字ポリシー（修正計画の G。`sample_reader.docx` の
  節「段落記号の削除」「スタイルの隠し文字」「削除された表の行」と、XML の文字列で作る小さな例）: 段落記号の削除でつなぐ段落（本文・
  文字ごと削除した見出し＋本文〈後ろの書式〉・見出し＋本文〈前の書式〉・3 段落の連鎖・`w:moveFrom`・しおりをはさむもの・セルの中・
  テキストボックスの中）の文字・スタイル・ID の欠番、つなげない場所（次が表・コンテンツコントロール・カスタム XML、コンテンツ
  コントロール・セル・テキストボックスの最後）の 10 章の警告（文字のない段落と段落記号の隠し文字は警告しない）、番号付きの連鎖の
  番号の数え方、後ろの段落に結び付いた図形のアンカー、脚注の 1 段落目の段落記号の削除、スタイルの違う連鎖の記録（`Document.joins`）、
  連鎖のセクションの区切りは最後の段落のもの（`test_joined_paragraph_section_break`）。
  スタイルの隠し文字（`ooxml.HiddenRule` の 22 通り〈`U8_CASES` の u01〜u21 と、指定のない plain〉と、既定の書式にも `w:vanish` を置いた版
  〈修正計画の規則〈ECMA-376 の切り替え〉の期待で、LibreOffice の結果と違うものはコメントに挙げた〉、派生のスタイルの値・既定の段落スタイル・
  既定の書式との打ち消し・basedOn の循環・styles.xml がないとき、隠したときの指定〈`run_hidden_by` の "direct"・"style"。
  `test_hidden_rule_cause`〉）と、隠し文字の一覧に改行・記号・改行なしハイフンが載ること、スタイルで隠した文字だけが `Document.style_hidden`
  に載ること、段落記号の削除でつないだ段落の隠し文字は段落ごとの段落スタイルで決めること（見える段落＋隠す段落、隠す段落＋見える段落。
  `sample_reader.docx` の節「スタイルの隠し文字」）、隠す段落の中のテキストボックスの後ろのランも隠すこと（段落の隠し文字の状態を退避して
  戻す。`test_textbox_keeps_outer_hidden_state`）。変更履歴で削除された
  表の行（文字のない行は読み飛ばして記録、文字の残る行と削除されたセルは出力して警告、図形を読んだ行は読み飛ばさない、読み飛ばした行の
  中の自動番号は数えず、行の中の隠し文字は隠し文字の一覧〈スタイルで隠した文字の一覧も〉に載せない）。
  `ooxml.joined_paragraphs`・`unjoined_deleted_marks`・`canonical_texts` の規則（同じ親の中だけ、目印は飛ばす、ブロックの `w:ins`・表・
  本文の最後ではつながない）。自動番号の上書き（`w:lvlOverride/w:lvl`。書かれていない子要素は abstractNum の段の値。R6）と、同じ abstractNum を使う num の番号の共有・`w:startOverride` の初出の振り直し・削除された行の後の振り直し（C008・R7。`test_shared_abstract_num_*`〔上位の段が未出現のときの `%1`・`w:startOverride` を書いた順を含む〕・`test_numbering_snapshot_restore_includes_started`）、1 つの図形に画像が複数あるときの大きさ（`a:blip` の `a:extLst` を拾わない、グループの縮尺を掛ける）。
- `tests/test_fidelity.py`: 不変性チェックがわざと壊した XML を確実に検出することのテスト（出力と除外の重なり、文字のある
  空白だけの除外も）。検証の docx 側の文字も、読み取りと同じく段落記号の削除でつなぎ、スタイルの隠し文字を隠すこと（欠番の ID の文字や、
  隠した文字を出力すると不合格になること）。チェックの処理を変えたら必ず通すこと。
- `tests/test_ai_request.py`: 依頼文（`ai_assist.AIRequest`。修正計画 W8 の手順 13）。節を出す条件（図形・テキストボックス・手で書いた注・
  資料・氏名のある原稿とない原稿）と、番号が出す節だけで 1 から振られ、節の間の参照もその番号になること、【作業する方へ】が手動だけで、
  PDF のファイル名を渡したときだけ名前を出すこと、`system_text()` の「## 回答の形」の最初の 1 文、指示の部分が前の形（7.4 千字）より短いこと、
  4 社の偽のクライアントで system に指示・利用者の内容にデータが渡ること、依頼文（全体・指示だけ・データだけ）を回答の欄に貼ると断ること。
- `tests/test_ai_data.py`: 依頼文のデータの部分（修正計画 W8 の手順 14。`ai_assist.paper_sections`・`figure_list`）。「## 本文」の段落 ID が
  `plan.body_seq` の文字のある段落と同じこと、図形の中の段落と docx の画像の印を載せないこと、文献と注が 1 回ずつ、Word の番号の ⟦番号: …⟧、
  本文のスタイルの〔 〕の省略、参照らしい文字のないセルの省略、キャプションのない表・式の番号の書き方、「## スタイルの一覧」。
- `tests/test_ai_unresolved.py`: 依頼文のデータの部分 2（修正計画 W8 の手順 15。`ai_assist.unresolved_section`・`suspect_section`・
  `exclusion_section`・`names_section`、`linker.Unresolved`）。同じ文字が同じ段落に 2 回あり 1 回目がリンク済みのとき「（2 回目）」になり、
  その occurrence の links が 2 回目にリンクを付けること、全角・半角の括弧と全角の数字が段落にあるとおりに出ること、並びの番号
  （「図1、3」の 3）の書き方、同じ行を 1 回だけ書くこと・位置のない項目の書き方、レポートの 3 章が前の組のままであること、スタイルを
  確かめる段落と和文の氏名だけの節、除外の一覧に操作の名前とテキストボックスの段落を載せないこと。
- `tests/test_ai_float_data.py`: 依頼文のデータの部分 3（修正計画 W8 の手順 16。`ai_assist.float_section`・`textbox_section`・`fixed_section`・
  `after_ids`・`listed_before`、`floats.describe`）。図・表が 2 つ入った図形の「中身」が XML の順であること、位置が決まっている図形（mechanical・
  caption）は ID だけで中身は答えない節に書くこと、本文として出す段落が「中身」に載り after に書けないこと、`AIRequest.asked` の after が
  「## 本文」の段落と同じこと、段が違う図形の推定が「なし」、「## 本文」にない段落の推定が前の段落に読み替わること、配置の値に英語の語が
  出ないこと、テキストボックスの 3 つの節の見出しが指示の部分の名前と同じこと、依頼文に「AI を使うと」や前の形の操作の名前を書かないこと。
- `tests/test_ai_cache.py`: AI の回答の使い回し（修正計画 W8 の 4.6・手順 18。`AI回答.json`・`Options.ai_cache`・`ai_assist.cached_answer`）。
  同じ meta なら偽の API が呼ばれないこと、モデル・提供元・論文が違えば呼ぶこと、使えなかった回答は写さないこと、手動モードでは使わないこと、
  コマンドラインの `--ai-refresh`、1 画面版（`AppState.ai_cache`。入れた画像は使い回しの後も同じ図に入る）とノートブック（`AI_CACHE`）。
- `tests/test_ai_review13.py`: 点検 review13 の利用者向けの直しと API の形の確かめ（修正計画 W8）。API で出版版 PDF を渡したのに AI が見ていない回答は
  `AI回答.json` に写さず、もう一度変換すると呼び直すこと、PDF を渡せなかった理由ごとの直し方、Claude の出力の途中で別のモデルに切り替わったときに
  text の部をつないで読み、答えたモデルを記録すること、費用の文（`cost_note`）、ノートブックの手順 4・5、回答待ちの文の PDF の添付、見出しの「推奨」。
- `tests/test_ai_stamp.py`: 依頼の番号と段落の先頭の文字での回答の確かめ（修正計画 W8 の手順 17。`ai_assist.request_stamp`・`check_answer`）。
  依頼の番号が同じ docx で同じ・段落の文字を直すと後半だけ・文献を足すと前半が変わる・PDF に合わせる処理の全角・半角の補いで前半が変わらないこと、
  (a) 今の依頼文への回答を使い、ID を書き違えた指定を先頭の文字で読み替えること（短い head・合う段落のない head は不採用）、(b) 段落を足した
  原稿に足す前の回答を入れると placements・links が読み替わり carried に件数が出ること・同じ先頭の段落が 2 つなら読み替えないこと、
  (c) 文献を足した原稿・別の論文・request_id のない回答を 1 件も使わず ai_finish が「失敗」になること、全角の番号・途中で切れた回答の番号。
  テストの回答（`tests/answers.py`）の request_id は目印 `THIS_REQUEST` で、`tests/conftest.py` の自動のフィクスチャが変換のときに
  その変換の依頼の番号に置き換える（本物の番号は `answers.answer(docx=…)`・`answers.request_of`）。
- `tests/test_ai.py`: AI の回答の検証と適用（実際の API は呼ばない。`tests/data/ai_response_sample_full.json` が模擬回答。
  Claude・ChatGPT・Gemini・Sakana AI の呼び出しは、それぞれ偽のクライアントに置き換えて確かめる）。回答の書式で `placements` を
  最初に書かせること（依頼文の「## 回答の形」の見本と文・スキーマ）、途中で切れた回答（`ai_response_sample_float.json` から、`placements` を
  先頭にして書き、文字列の途中・キーの直後・2 つ目の要素の途中・閉じのないコードブロックで切ったもの）から最後まで書かれた
  `placements` の要素だけを読み、`placements` の前で切れた回答・途中に飾りの引用符がある回答は読まないこと、4 社とも出力の上限で
  切れた回答を残すこと、API モードで切れた回答の位置の指定を反映すること。JSON の後ろに文字が続く回答（閉じのない
  コードブロックの後ろの説明など）は最後の `}` までを読み、後ろに `}` があれば読まないこと。最後まで書かれた回答の書き損じ
  （最後の文字列を飾りの引用符で閉じた回答〈飾りの引用符のすぐ後ろが同じ行の `]}` の形と、改行の形〉、閉じの ``` まで書かれた
  コードブロックの中で JSON が終わっている回答）は途中で切れた回答として読まず、切れた文字列の中の「“主張”について」のような飾りの引用符は切れた回答として読むこと。JSON の文字列の
  中の ``` をコードブロックの始まり・閉じとみなさないこと（コードブロックなし・あり・前置きの説明のある回答）。set_role の可否
  （`ai_assist.set_role_problem` の規則ごと。修正計画の N6）と依頼文の「# 出力から除いた段落」に操作の案内を書かないこと（W8 の手順 15 で `set_role_hint` をなくした）、英文要旨の段落への
  `app_heading` で資料が始まること、見出しのスタイルで始めた資料の見出しへの `abstract` で英文要旨に戻ること、「資料」「Appendix」などで
  始まる段落でも AI の `abstract`・`p` を文字の規則より優先すること、最初の資料の見出しへの `p` で見出しのない資料になること（英文要旨に
  入れない）、資料の途中の段落への `abstract`・`p` は提案にして XML を変えないこと、AI が資料の見出しにした段落には文とみなした
  判断を記録しないこと、英文の題目・副題への set_role を採用しないこと（修正計画の D3）。段落の役割の補正（所有者の決定 5。W8 の手順 5）:
  `boundary_problem` の 5 つの kind と提案になる指定、区切り以外の set_role（章見出し・引用・除外・図キャプション・英文要旨）が XML を
  1 バイトも変えず `STYLE_ONLY_WHY` で不採用になり `AIOutcome.style_fixes` にスタイル名つきで入ること、`tests/test_notes.py` で注の始まり・
  注の続きが反映され `AIOutcome.boundaries` に入ること。構造の衝突の守り・組み直した後の不採用の守りのテストは、区切り以外の役割も反映する
  形に `ai_assist.boundary_kind` を差し替えて確かめる。`tests/test_style_check.py`（W8 の手順 8）: 要確認 `style_check`（機械が挙げた
  段落〈`style_suspects` を手で入れた plan〉だけでも出ること、AI の提案が同じ行に添うこと、AI だけの提案は確度 高・中だけが載り低は 2 章
  だけ、「このまま」でも行が消えないこと、10 行と「ほか N か所（2 章）」、`abstract_missing` の段落は載せずそちらに AI の見立てを添える
  こと）と `ai_boundary`（注の区切り・資料の始まり）、どちらも終了コード 0 のこと。
  文字だけのテキストボックス（修正計画の D1。`sample_structure.docx`）: 囲みか図の注記か決められなかったものへの `placements` の
  kind box（指定の段落の直後の boxed-text。2 章の採用の一覧に place_float）・label（AI の判断の理由で除外）、図に重ねた注記と機械的に
  判断したものを kind box で本文の囲みに戻すこと（判断の文に機械的な判定を書く。kind label は採用しない。F の確かめで足した暫定の
  判断）、採用しない指定（after が囲みの中の段落・引用文献・著者表のセル、囲みとして位置を機械的に決めたもの〈浮動配置・行内〉と
  空白だけのもの、位置を推定した囲みと図の注記とみなしたものへの label、caption・body が空でない、items が 1 つでない、kind が
  box・label でない、2 回目、ない ID、浮動配置の図形への kind box。同じ回答の set_role で図キャプションにした
  テキストボックスへの kind label は、set_role が提案になるので採用する）、位置を推定した囲みを kind box で移すこと、
  浮動配置でないテキストボックスの段落への set_role（fig_caption・table_caption・exclude だけが通り、それも提案になって XML を
  変えないこと）、囲みとして位置を機械的に決めたものの段落への set_role は placements を案内せず「機械的に
  決めたので、変更できない」とすること、囲み・図の注記の判断の対象でないテキストボックス（図表の入ったものなど）の段落への set_role も
  placements を案内しないこと、同じ回答で set_role exclude にした段落を after にした kind box は、exclude が提案になるので採用すること、AI が図の注記と判断したものの 10 章の警告と
  2 章の説明、依頼文の 4 つの節（決められないもの・位置を推定した囲み・図の注記とみなしたもの〈中身と
  判定の根拠〉と、答えない「位置が決まっている図・表と囲みの中身」の囲み）と、テキストボックスの段落を「## 本文」に載せないこと、除外の一覧の案内、項目の説明・見本・
  システムプロンプト・スキーマの box・label、
  囲み・注記・決められないもの・位置を決められない図形の中の全角空白だけの段落で不変性チェックに合格すること。
  最上位が一覧（`[ ]`）の回答・`operations` のない回答（操作 1 件だけの回答も）・入れ子が深すぎる回答を、操作 0 件で通さず読めない回答にすること
  （推奨の手順 `ai_finish` の「失敗」。途中で切れた最上位の一覧も反映しない）、`{ }` でない操作を理由付きで不採用に記録すること（0.30.0。A9・A10）。
  同じ第一著者・同じ年の文献が 3 件以上あるときの曖昧さの判定（いちばんよく当てはまる候補が 1 つなら採る。K10）と、文献リストにあるのに「該当なし」になっていた引用の形（和文に続けた欧文の著者・et al. の前のコンマ・区切りなしの著者・2 語の姓・「編」・ひらがなをはさむ団体名。C164 の前後。誤ったリンクを作らない確かめも）は `tests/test_refparse.py`。
- `tests/test_floats.py`: 浮動配置の図表（`tests/fixtures/sample_float.docx` と模擬回答 `tests/data/ai_response_sample_float.json`）。
  AI を使わない設定でも中止しないこと（W8）、機械的な配置、`placements` の検証と適用（位置〈after〉だけを読み、`items` は、あってもなくても、誤っていても
  読まないこと）。`sample_float_text.docx`（ALL_DOCS には入れない）で、図形の中で画像と文字が同じ段落にあるとき、画像を図に入れ、文字を
  図の画像に写るとみなして除外すること（キャプションのない図形では本文の段落のまま）。位置を決められない図表の仮の位置
  （`sample_b3_place.docx`。ALL_DOCS には入れない）: アンカー段落のすぐ後ろ（本文の冒頭に置かない）、同じ段落に結び付いた図表は
  キャプションの番号順、空のアンカー段落は前の段落の名前で示すこと、AI が注・引用文献・英文の部分の段落の後ろを指定した図表と、after が ""
  （本文より後ろ）の答えは、採用して本文の最後に置くこと（題目・図形の中の段落の後ろを指定したものは不採用でアンカー段落の後ろ）、同じ段落の
  後ろに置く図表は回答に書かれた順で、指定のない図形はその後ろ（W8 の手順 11）、途中で切れた回答の位置の指定の反映と知らせ。
  アンカー段落が箇条書きの項目・引用の段落の途中なら、その箇条書き・引用の最後の段落の後ろに置くこと（`make_b3_place` の variant。
  空のアンカー段落が項目の間にあるときも。間の空の段落は飛ばし、別の番号の定義の箇条書き・本文の段落・見出しと推定する段落・画像だけの
  項目・別行数式だけの項目の前で止め、文字だけのテキストボックスの段落は飛ばし〈variant の list_textbox・list_box〉、画像と文字が同じ段落の
  項目は項目として数える。AI の指定はずらさない）、
  3 章の場所の欄は空のアンカー段落なら前の段落の場所にすること、
  AI を使わなくても中止せず、推奨の手順 `ai_finish`（未実行・一部。終了コードに数えない）で知らせ、手作業で XML の中で移させないこと（W8）。
  本文の外の段落に結び付いた図形（修正計画の N7。`make_b3_place(outside=True)` と `sample_outside.docx`。AI 補完が必要なので
  ALL_DOCS には入れない）: 注・引用文献・英文要旨の段落にせず、図表の入った図形は位置を決められない図表として本文の最後に仮に置くこと
  （AI を使わない設定でも止めず本文の最後に置いて要確認 `float_end`、AI の本文の段落の指定は採用、注の段落の指定は不採用で本文の最後）、文字だけの囲みは本文の最後の
  boxed-text（位置を推定。要確認）にすること、資料の中の囲みは資料の中のまま、引用文献の段落そのものの画像は 画像を入れる場所を作れなかった画像の
  まま、組み立ては本文の外の図形があるときだけ 2 回で、判断の番号が重ならず、同じ doc で 2 回呼んでも同じ結果になること。
  引用文献の段落に結び付いたグループ図形の画像を、アンカー段落から集めて図に入れること（画像と図キャプション。画像と注記のグループ図形を
  AI が図として組んだときは、注記の段落を図の後ろに 1 回だけ出し、不変性チェックに合格すること。`test_group_shape_on_reference_keeps_its_image`）。
  文字だけのテキストボックスの判定（`floats.textbox_kind`）のしきい値の境界（`test_textbox_kind_boundaries`）と行数の推定（`box_lines`）。
- `tests/test_figure_body.py`: 図の本体の組み方。表のセルに画像とキャプションが並ぶ図形（`sample_b3_cells.docx`。セルごと・
  画像の行とキャプションの行・キャプション 1 つの図・横 1 行に画像 2 つとキャプション 1 つ）を AI なしで図に組むこと、組み方が一つに
  決まらない表（キャプションでない文字・表キャプション・互い違いの組・キャプションのない画像。`make_b3_cells` の variant。画像と
  キャプションが同じセルにあるセルと画像だけ・キャプションだけのセルがまじる表、結合したセルのある表、セルの「図1は…」の文）は、
  0.21.0 と同じくキャプションのない表として出すこと（位置が機械的に決まる図形は AI なしでも止めずにアンカー段落の前、位置を
  決められない図形は AI に任せる。文字は落とさない）、セルに画像のない表（図キャプションと問題文だけ）は今までどおり表のまま出すこと、
  組んだ図のキャプションと画像と同じ段落の文字をPDF に合わせる処理で直さないこと（0.21.0 と同じ。本文の図キャプションは直す）、AI 依頼文の
  「位置が決まっている図・表と囲みの中身」でセルで組んだ図をキャプションの段落で示すこと。画像のない図キャプションの
  隣のキャプションのない表（`sample_b3_tablefig.docx`）を図の本体にすること、組めない形（間に段落〈1 つ・2 つ〉・表キャプション・逆の
  向き・直後の表の次の表キャプション）は、理由を画像の置き場所の備考（`ImageSlot.note`）に残すこと、表キャプションの付いた表（表の上・
  下の表キャプション）は候補にしないこと、位置を決められない図形（仮の位置）の中身とその外の要素（図キャプション・画像・表・表
  キャプション）は組にしないこと（間に仮に置いた図形があっても、docx で隣り合う画像・表と図キャプションは組にする。本文の図
  キャプションの続き、図キャプションの後ろの本文の画像、図キャプションが図の上か下かの数え方も、同じ置き場所の要素だけで見る。
  手作業で移す図表の知らせには図形の中身だけを出す）、同じ段落に結び付いた画像だけの図形とキャプションだけの図形（どちらも
  位置を決められない）は 1 つの図に組み、別々の段落に結び付いていれば組まないこと（同じ箇条書き・引用の別々の項目に結び付いた図形と、AI がどちらも本文の外の段落の後ろと答えた図形は、同じ位置に仮に置くので組む。この 2 つはテストで守っていない）、手作業で移す知らせ（レポートの冒頭・3 章、
  Colab の枠、コマンドライン）に、図形の中身から本文の段落として出した段落（W1 からは、画像に写らない図形の文字の段落。test_float_units）と、
  キャプションのない図も示すこと、近くに表がなければ今までどおりなこと。
- `tests/test_float_units.py`: 浮動配置の図形の中身の組み方（`Classifier.float_units`。W1 の 2.3 の B1〜B5・B8 と 2.4）。
  `make_fixtures.make_float_figs` の variant で、画像 2 枚・線・白い四角・文字・キャプションのグループ図形（置き場所 1 つ、文字は除外。AI の
  位置の指定の前後で同じ）、図キャプション 2 つの図形（画像の下・上のキャプション）、表キャプション 2 つと表 2 つ（表の上・下）、表で組んだ図と注の文字（本文の段落）、
  組めない表とキャプション（中身をそのまま出して判断の一覧に記録）、キャプションのないグループ図形（`<fig><graphic/></fig>`。中の
  「資料：…」などキャプションの形の段落と続きはその図のキャプション）、
  キャプションもグループの画像もないテキストボックス（本文の要素）、アンカー段落が表キャプション・図キャプション・画像だけの段落の
  図形（本文のキャプションと本体が組まれ、図形の図はその後ろ。AI の指定でも同じ）、機械的に置いた図形・本文の図キャプションの図に含めた
  図形への指定の不採用。
  本文の図キャプションに組む図形（W1 の 2.3 の B6）: キャプションのないグループ図形を結び付けた段落の 3 要素後ろの画像のない図キャプション
  （図形ごとその図に含め、`mode` が caption で位置を決められない図形に入れない。空の段落に結び付いたときも図を 2 つ作らない）と 4 要素後ろ
  （含めない）。図・表の一覧（`structure.figure_rows`）と `FloatInfo.nodes` が、図形ごとの図・表を docx の順に返すこと（中身をそのまま
  出した図形でも）。
- `tests/test_figure_units.py`: 図形の外の図の決め方（`Classifier.figure_units`。W1 の 2.3 の A1〜A5・E・D）。`make_fixtures.make_figs` の
  variant で、続く画像だけの段落と枠の図形（図 1 つ・置き場所 1 つ）、図キャプションの段落の中の画像（`<caption>` に `<inline-graphic>` が
  ない）、近くの段落の浮動の画像（3 要素先は含め、4 要素先・間に別の図キャプションがあれば含めない。キャプションが図の上なら後ろを見て、
  キャプションの続きを数えない）、見出しに結び付いた画像（見出しの後ろの図）、表で組んだ図、飾りだけの段落（置き場所なし・空の `<p>` なし）、
  楕円・グラフ（キャプションなしの置き場所）。
- `tests/test_table_images.py`: 画像で貼った表（W1 の 2.3 の C）・表のセルの図キャプション・資料の図キャプション（2.3 の D）。
  `make_fixtures.make_table_images`・`make_app_figures` の variant で、表キャプションのすぐ後ろの画像（空の段落を飛ばす・続く複数の段落・
  図キャプションの図の画像は取らない・間に段落があれば取らない）、図形（グループ図形・テキストボックス）の中の表キャプションと画像
  （`<table-wrap>` の `<graphic>`、名前 `tab01`、文字の除外）、表のセルの図キャプション（同じセル・上のセル・図キャプションを図の上に置く
  原稿では下のセル・別の列の画像は取らない・1 つのセルに 2 つあれば画像は取らない・画像の見つからない図の置き場所・キャプションの段落に結び付いた浮動の画像より上のセルの画像を取る data17 の形）、幹の規則（`tab`・`tabx`）、資料の図キャプション
  （前・後ろ・段落の中・続く複数・スタイルなし・画像なし）。
- `tests/test_structure.py`: 論文の構造。図形（テキストボックス・グループ図形）の中の段落・表では領域（冒頭・本文・後付け・英文の部分）を
  変えないこと（`sample_structure.docx` の、本文中のテキストボックスにある「英文要旨」スタイルの段落や「注」だけの段落で、章・引用文献・
  英文要旨・注の一覧が、テキストボックスがない場合と同じになること）。和文の冒頭の最後の段落（セクション区切り）に結び付いた図は
  本文の図になること、題目がテキストボックスの中にあっても冒頭の最後で本文に切り替わること。英文要旨の後ろの資料の見出し（修正計画の
  D3）: `structure.RE_APPENDIX`・`appendix_heading` が認識する書き方（括弧の中の「。」、語・番号の後ろの「空白 + 英小文字」の見出しも）・
  認識しない書き方と、形は合うが文の形なので見出しにしない段落（「。」「．」で終わる和文、「.」などで終わる「(Appendix 1) lists ….」。
  `appendix_sentence` の名前も。parametrize の一覧）、`sample_structure.docx` の英文要旨の後ろの
  「資料（授業プリント）」とそれに続く段落が資料になり英文要旨に入らないこと、ローマ数字・丸数字の見出し、括弧の中に「。」がある見出しと
  語・番号の後ろが英小文字の見出し（最初の資料も 2 つ目からの資料も）、英文要旨の中の文と資料の中の
  文を資料の見出しにしないこと、文字の規則で始めた資料も、文とみなした段落も判断の一覧と AI 依頼文の推定に載ること、英文要旨の後ろの章・節見出しの
  スタイルの段落から資料を始めて判断の一覧に記録すること、英文要旨の中の和文の段落を移さずに知らせること（判断の一覧・10 章・要確認。
  英文の論文では知らせない。「資料1　…。」の形の段落には見出しのスタイルを付ける案内にし、そのとおりにすると資料になること）、
  引用文献の後ろの資料の見出しを資料にせず知らせること（決定事項 8(b)。参考文献のスタイルの段落は「資料」で始まっても
  知らせない。本文のスタイルの「資料2　…」「資料3　…（一部抜粋。）」は知らせ、見出しのスタイルの小見出し「＜英文献＞」は知らせない）。
- `tests/test_app_style.py`（0.39.0）: 「資料見出し」スタイル（役割 `app_title`）の資料。`sample_app_style.docx`（`make_fixtures.make_app_style`。部品を
  差し替えて本文の中・和文の冒頭・図形の中・注の節の後ろの形もその場で作る）とテンプレートの 2026-12 の版で、英文要旨の後ろの「資料」で
  始まらない見出し・引用文献の後ろの資料（表・図キャプション・画像。要確認 `app_place`。後付けの見出しのスタイルで終わる）・最初の行の
  セルがそのスタイルの表から始まる資料・本文の中は本文のまま・和文の冒頭は除外・図形の中は資料にしない・文字から推定した注の節は
  そのスタイルで終わる・AI の回答で変えられない・依頼文の印・スタイルを付ける提案（`style_check` の `app_style`。旧版のテンプレートの
  docx では出さない）・テンプレートの 2026-12 の版の資料 1・2 に推定の記録がないこと。点検（1 回目）の指摘: 文字のない（画像だけの）スタイルの
  段落を見出しにしない・画像を落とさないこと、旧テンプレートの依頼文に「資料見出し」を載せない・その提案を受け入れないこと、中身のない資料・
  資料の中の文字だけの後付けの見出しの知らせ、引用文献の後ろの資料の中の「資料2　…」が次の資料を始め、移した docx と XML が同じこと、
  2 つ目からの資料の場所、`fn_guess_span` が資料の中の「注」で数えを再開しないこと。
  文字だけのテキストボックス（修正計画の D1。`sample_structure.docx` の節「囲みと図の注記」）: 図の左上がアンカー段落の左上にある囲みが
  アンカー段落の前の `<boxed-text>` になり（中の自動番号の段落は `<list>`、「(1)」の別行数式は FD1 で本文の「式(1)」からリンク、全角空白
  だけの段落は空白の除外）、行内の囲みはアンカー段落の後ろ、VML の position:absolute の囲みは位置を推定してアンカー段落の後ろ（要確認）、
  画像の近くの小さな「A 点」は図に重ねた注記として除外（10 章の警告。要確認にしない）、幅が広く短い「（ヒント）」と N2 の「注」
  「Area model」は決められないものとして除外して要確認（冒頭（することの一覧と囲み）・3 章・コマンドラインの標準エラー。終了コード 0）、図キャプション
  だけのテキストボックスは今までどおり図のキャプション、空・全角空白だけのテキストボックスは何も知らせないこと。VML の幅が cm・% で
  読めないときは、画像の近くの短い文字でも図の注記にせず、決められないもの（要確認）にすること（pt なら注記。
  `test_vml_width_in_cm_near_image_is_undecided`）。本文の最上位の囲みは
  `<p>` で包むこと（`body/boxed-text` がないこと）。docs/fix_plan_repro_tests.py の文字だけのテキストボックスのテストの逆
  （`test_text_only_textbox_becomes_boxed_text`）。囲みは図表の組み立てで隣の要素として数えず、画像の段落の行内の囲みと本文スタイルの
  「図1」、図キャプションの段落の左上の囲み 2 つ、本文スタイルの「表1」の段落の行内の囲みと表でも、図・表に ID とキャプションが付き、
  本文の「図1」「表1」がリンクになること（`test_boxes_do_not_split_figures`）。図表の入ったテキストボックスの中の、キャプションでない
  文字（出典など）の除外を要確認で知らせ（冒頭（することの一覧と囲み）・Colab の枠・コマンドライン）、AI の set_role・placements では戻せないこと、
  位置を決められない図表の中身も、手動モードで回答を貼り戻す前から数えること（W1 の 2.4。`test_text_in_figure_textbox_is_notified`・
  `test_text_in_unplaced_figure_textbox_is_notified_before_answer`）。浮動配置でないテキストボックスの本文スタイルの「図1　…」は
  図のキャプションのままで、囲み・注記の判定に回さないこと。囲みの中の引用・図の参照もリンクになること（`test_links_inside_box`）。
  「画像の近く」はアンカー段落の前後 2 つ（段落と表で数える）までで、1 章の「テキストボックスの文字」の行は中身のある章だけを示すこと
  （`test_near_image_counts_two_elements`）。
- `tests/test_article.py`: 構造の型（`article.py`）と `structure.py` の分け方（修正計画の U6）。別のプロセスで `jasme_jats.structure`・
  `jasme_jats.pipeline` などを import して循環 import がないこと（循環 import は最初の import で落ちる）、`article.py` が `model.py` の
  ほかに jasme_jats のモジュールを import しないこと、`article.py` で定義する名前（ノード・`ArticlePlan`・`_para_text`）が `structure`
  からも同じものとして import できること。
- `tests/test_names.py`: 著者名の姓と名の分け方（C010・C064・C072）。`builder.split_eastern` の規則（空白が 1 か所・いちばん長い空白〈全角の空白は半角 2 つ分〉・いちばん長い空白が 2 か所以上のときの境目の推定〈論文の中の引用の形の「姓だけ」の表記、なければ字数。「中1」などの一般の語は手がかりにしない〉・注の参照とその前の空白・空白のない氏名。同じ入力なら同じ結果）、変換で字の間・前後の空白を落として姓と名に分け、不変性チェック・最終出力・DTD が合格すること、7 章の理由・4 章の記録、要確認 `name_split` の文（コードの名前を書かない。字数だけの推定はより強い言い方）、AI の `split_name` が字の間に空白のある氏名を受け付けて機械の推定より優先し、「AI が分けた」行として知らせに残ること（機械と同じ位置の指定は今までの知らせのまま。空白が 1 か所の氏名の扱いは変えない）、推定を含むときに枠の見出し・チェック項目・コマンドラインの文に書くこと、依頼文に推定で分けた氏名が載ること、PDF に合わせる処理で `pdfdocx._name_shape` が補完の前後で同じになり、補完の確かめが合格すること。
- `tests/test_lost_images.py`: 画像を入れる場所を作れなかった画像の検出（`pipeline.lost_images()`。要対応 `lost`）。引用文献の段落の画像（画像だけの段落・行内の画像）、
  冒頭の除外した段落の中の画像、本文から参照されていない Word の文末脚注の中の画像が、レポートの冒頭・9 章・
  することの一覧、コマンドライン（終了コード 1）、Colab の枠に出ること（直し方は資料を英文要旨の後ろに移す〈`report.APP_MOVE_HOW`〉・本文に移す・消すで、
  手順 `images` の行と置き場所の備考には出ないこと。参照された文末脚注の中の画像は、注の中に出力すること）。隠し文字の中の
  画像は対象にしないこと（文字スタイルで隠した画像は、スタイルの隠し文字の要確認で知らせ、ランに直接付けた隠し文字の画像は知らせない。
  `test_style_hidden_image_is_noticed`）、既存の fixture（AI の模擬回答・PDF に合わせる処理を含む）では 0 件であること。引用文献の段落に結び付いた図形（画像と
  図キャプション。0.24.1 までは出力漏れ）の画像は、図に入る（位置を決められない図表。AI を使わない設定でも止めず、AI が位置を答えなければ
  本文の最後に置いて要確認 `float_end`。修正計画の N7・W8）こと。0.24.1 までの暫定の知らせ（「テキストボックスの中の文字 N 段落を、XML に
  出力していません」）を出さず、文字だけのテキストボックスの囲みは boxed-text に出し、囲みか図の注記か決められないものだけを要確認で
  知らせること（冒頭（することの一覧と囲み）・コマンドラインの標準エラー。終了コード 0。図表の入ったテキストボックスの中の文字の要確認は
  `tests/test_structure.py` と `tests/test_image_guards.py`）も。
- `tests/test_image_guards.py`: 画像の守りと知らせ（修正計画 W1 の手順 11）。`lost_images()` が置き場所をすべて書いた XML で調べること（「入れない」で
  要素を取り除いた最終の XML で調べると置き場所なしになる）、「入れない」は変換し直して持ち越しても `lost` にならないこと、XML の `xlink:href` を壊すと
  `image_problems()` が挙げて要対応 `image_names` になること、画像を入れる前の ZIP で要対応 `upload` が出ないこと、ZIP に置き場所にない画像を足す・
  入れた画像を ZIP から抜くと `zip_problems()` が挙げること、要確認 `textbox_figure_text` が図形ごとに 1 行で図番号と幹を出すこと（図キャプションの図形・
  図キャプション 2 つの図形・本文の図キャプションに含めた図形・キャプションのないグループの 4 つの形。AI の指定の前後で同じ）、同じ画像を 2 つの図に入れると
  要確認 `image_same`、飾りの図形が 9 章に出て知らせにならないこと、図キャプションのある図形の中の文字の図形だけのグループが「図形で描いた図」に分かれ、
  その図の備考と手順の行に「Word の図形で描いた図です」が出ること。
- `tests/test_cli_images.py`: コマンドラインの `--images`（幹・番号の別名・記事識別子つきの名前で置き場所に合わせる。合わない名前・別の記事の名前・重なる名前は標準エラーに出して続ける。
  PNG・JPEG・GIF でなければ 1 枚も入れず 2）・`--no-image`・図の画像の表（見出しが手順 `images` の `progress`）・終了コード 0・1・2
  （修正計画 W1 の手順 14。`--no-metafile-conversion` は手順 16 で引数ごとなくした）。画面は `tests/test_app.py`（まとめて入れる・「入れない」・31 個目からの案内・変換し直しで画像が残る・次の論文で捨てる）、
  ノートブックは `tests/test_notebook.py`（手順 1 に LibreOffice がない・手順 7 の `NO_IMAGE`・手順 8 が `blocking` で止める）。
- `tests/test_imagelist.py`: 取り違えの確かめの一覧（`imagelist.check_html`・`write_check`。修正計画 W1 の手順 12）。行の数と並びが `report.image_rows` と同じこと、
  キャプション・備考の `<`・`&` のエスケープ、`embed` なしは `Graphics/` への相対リンク・ありは埋め込み、画像を入れるたびに作り直されること、ファイルが記事フォルダの外にあり
  ZIP に入らないこと、1 枚にまとめる図の備考、図形で描いた図と飾りの分かれ方、レポートの 9 章・することの一覧と `image_same` の案内。
- `tests/test_tables.py`: 表の組み立て（修正計画 2026-11 の u3-tables。0.30.0）。すべてのセルが縦の結合の継続の行を出力せず、`rowspan` を出力した行だけで
  数えること、見出し行から本文の行へ結合を延ばさないこと・幅の違う継続を結合しないこと（どちらも 10 章の警告）、横に広いセルで結合が切れること、
  `gridBefore`・`gridAfter` を空のセルで埋めること、削除された結合元の下の継続が新しい結合元になること。表の形の確かめ（`pipeline.table_problems`）の
  単体の判定（誤報しないこと、組み立ての記録がない表）、`w:gridSpan` が 0 の表を変換できること、崩れた表が要対応 `table_shape`（冒頭・12 章・することの一覧・枠・
  コマンドライン）になり、ふつうの表では鳴らないこと、最後の組み立ての木を使うこと。`tests/private` の原稿があれば、形の崩れが 0 件であること。
- `tests/test_table_body.py`: 表の本体の組み立て（修正計画の単位 B。C003 の表の側・C027・C031）。浮動配置の表の印（`Table.floating`。文字と段落 ID は
  変わらない）、続きが 2・3 段落の表キャプションの直後の表を組むこと・続きの後ろが本文なら組まないこと、番号つきの別の表キャプションを飛び越えないこと
  （同じ番号の英文の「Table N」は飛び越える）、続きの後ろの画像で貼った表、本体のない表の理由（`TableNode.why`）と要対応 `table_body`（冒頭・することの一覧・
  3 章・枠・コマンドラインと終了コード 1。浮動配置の表の候補と、浮動配置の表 1 つに 1 つだけの理由 floating。正常な表・画像で貼った表・表で組んだ図では
  出ない）、分かれた表とセルの中のキャプションの記録（`plan.table_parts`。連なりの最初にキャプションがないとき・表で組んだ図・図形の中のセルの図では
  記録しない）と要確認 `table_parts`（終了コードに数えない）。
- `tests/test_pdfdocx_graphics.py`: 図形のある段落の、出版版 PDF に合わせる表記の直し（単位 PQ。C048）。ランの直下の浮動の画像・`mc:AlternateContent` の中の浮動の画像・
  テキストボックスだけの `mc:AlternateContent`・行内の画像・VML の画像の段落で、かっこの全角化と空白の削除が当たり、補った docx の図形の数が元の docx と同じこと、画像のすぐ隣の直し、
  グループの中の画像 2 つ（`OBJ` 2 つ）・削除の変更履歴の中と隠し文字のランの図形（`OBJ` 0）、ルビの段落（`_Complex`）、テスト用の docx のすべての段落で `paragraph_units` の文字列が
  読み取りの `plain()` と同じこと（性質。読み取りの図形の扱いを変えたら、ここが落ちる）。
- `tests/test_pdf_clip.py`: 描かれない PDF の文字（単位 PQ。C022）。英字だけの PDF を手で組み（Helvetica・外部のライブラリなし）、ページの直下・Form の外のクリップ、行列付きの Form、
  Form の中のクリップに拡大と平行移動、掛ける順で結果が変わる 2 段の入れ子、90 度の回転で、クリップの外の文字だけを除くこと、描画モード 3 は残すこと、クリップのない PDF では
  `get_text_range()` と 1 バイトも違わないこと、空白だけがクリップの外の形（`hidden` は 0）、見える層での照合（内容の違いが出る）、`PdfCheck.hidden_chars` と 13.3 の 1 行。
- `tests/test_front.py`: 冒頭部の確かめ（単位 C）。`make_fixtures.front_variant`（架空の冒頭部の変種）で、和文の著者名が 1 人もない形（著者表のセルが標準・本文のスタイル、
  「所属　氏名」の 1 段落、著者表なし）が要対応 `authors_missing`（候補の段落 ID・`excluded_unsure` に重ねない・英文の記事では出ない・既存の fixture では出ない）、
  テンプレートの見本の行（白字・黒字。`name_split` に出ない）、題目の段落が 2 つ以上・題目の段落がない、所属と氏名の入れ替わり（`swap`）・和文の所属がない・
  英文の著者の欠け・和文と英文の著者数の違い、`authors_missing` が出るときの食い違い項目の抑止、`style_check` との重なり、`front_check` の重さ、
  `pdf_findings`（ページの文字を渡す単体の確かめ。号全体の PDF・異体字・英文の所属）、空白だけの段落（本文の役割のスタイル）で和文の冒頭を切り替えないこと。
- `tests/test_body_back_suspects.py`: 本文・後付けの構造（単位 D）。機械が挙げるスタイルを確かめる段落（`plan.style_suspects`）の検出:
  見出しの段落に Shift+Enter で本文が続く `heading_body`（10 章の「改行を消して」に挙げない。短い 2 行目の副題では出ない）、番号の形から推定した見出しの
  `heading_guess`（規則 3 で本文にした段落も）、付記・謝辞の見出しと本文が 1 つの段落の `back_heading`、前の文献の続きの疑いの `ref_cont`（URL・DOI の行は
  いつも挙げ、続く数に数えない。年の読めない段落が 3 件続く所から後ろは資料の中身として要確認 `app_after_refs` に 1 行。3 割を超えると 1 行にまとめる）。
  後付けの見出しの比べ方（「５．引用文献」「【謝　辞】」が `<ref-list>`・`<ack>` になる。本文の途中の「【文献】」〈g1〉と、後ろに同じ見出しがある「【謝辞】」〈g2〉は
  後付けにせず `back_heading` で知らせる。後付けにした段落への AI の古い提案の行の添え書き）、規則 3（章見出しのスタイルの章がある原稿の標準スタイルの「1. …」が
  本文の段落になる。太字なら見出しのまま。自動番号の箇条書きは `<list>` のまま）、引用文献の一覧がないときの要対応 `refs_missing`。
- `tests/test_lost_autonums.py`: 自動番号の出力漏れの守り（`pipeline.lost_autonums`。u3-autonum。0.30.0）。番号を出していない段落を見つけること、
  `actions()` で `autonum_lost` が `lost` のすぐ後ろに出ること、番号を出さないと決めた段落（題目・著者名・所属など）を飛ばすこと、すべての fixture で
  0 件であること、DTD に合わない数式を取り消して組み立て直した後・PDF に合わせる処理で番号を PDF に合わせた後も、最後の木を使うこと。場所ごとの自動番号の
  出し方（表のセル・引用・別行数式・英文要旨・キャプションの `<label>`・注の 1 段落目と 2 段落目以降・題目・著者名・所属の 10 章の警告）は `tests/test_article.py`。
- `tests/test_user_images.py`: 作業する人が入れる図・表の画像の受け取り（修正計画 W1 の手順 8・9）。`check_user_image`（PNG・透過 PNG・GIF・JPEG・
  Exif の向きつき JPEG を受け付けて形式と幅×高さを読む、拡張子でなく中身で決める、PDF・TIFF・BMP・WebP・0 バイトを理由つきで断る）、`match_names`
  （別名・同じ番号が 2 つあるときは別名を受け付けない・ほかの記事識別子の名前・重なり）、`caption_body`、`text_before`・`slot_where`（章の最初・前の段落の
  後ろ・段落の中・図形から組んだ図・付記の見出しの直後）、`apply_images`（拡張子・「入れない」の要素・任意の要素・後ろの文字・DTD）、入れた画像が
  バイト列のまま ZIP に入ること、画像 2 枚の図が 1 枚で済むこと。fixture は `make_fixtures.make_where`。conftest の `fill_images(res)` は、残っている
  置き場所すべてに 1 色の PNG を入れる（画像の手順を済ませて、ほかの知らせを今までどおり確かめるとき）。
- `tests/test_image_carry.py`: 変換し直したときの画像の持ち越しと、キャプションのない画像の「入れない」（修正計画 W1 の手順 10）。本文を直した原稿では同じ図に
  同じバイト列が付くこと、図を消した・足した・番号を入れ替えた原稿では別の図に入らず `images_dropped` に記録され手順 `images` の本文に出ること（短く 1 字違いの
  キャプション〈指摘 4〉、同じ中身のキャプションのない画像が 2 か所のとき〈指摘 17〉、図を消して次の図のキャプションも直したとき・図を足して直したとき・似た図が 2 つで決められないとき〈点検 10〉を含む）、置き場所の並びが同じでも docx の画像の中身が変わった置き場所は通常の照合に回ること、「今の図の画像と思われます」の行がその図に別の画像を入れ直しても済むこと、キャプションが少し変わった図には入れたうえで備考と枠に出て
  手順は済み・終了コード 0 のままなこと、記事識別子が変わると 1 枚も入らないこと、「入れない」で要素が消え「全部で」から除かれ `lost` が出ないこと・変換し直しても残ること・
  図・表の幹は断ること、コマンドラインの `--no-image`、画面の変換し直し。
- `tests/test_sanitize.py`: `tools/sanitize_docx.py`（u1。0.30.0）。入力と同じ出力先を断ること（コマンドラインでも）、失敗したときに既存の出力を壊さないこと、
  個人情報（コメント・変更履歴の作成者・ヘッダー/フッターの文字・customXml・テンプレートのパス・文書のプロパティ）を取り除き本文の文字を変えないこと、
  すべての fixture で本文の文字が変わらないこと、外部のローカルのパスを警告すること、docx でない・壊れた XML の入力、元のファイルの権限を変えないこと。
- 1 画面版の入力の写し（u2。0.30.0）: `tests/test_app.py` で、変換の後に入力を変えると「反映」「画像を入れる」「結果をダウンロード」が断られ、
  同じファイルの選び直しは変わっていない扱いになること、入れた画像を変換し直した結果に同じ図だけ入れ直すこと、変換の後に AI の方法を変えても画面が
  変わらないこと（O3）、確かめで止まった変換が前の写しを残すこと、別の論文で変換すると回答の欄が空になり、前の論文の回答を貼ると
  依頼の番号の確かめ（`check_answer` の (c)）で使わず「失敗」になること（W8 の手順 18 で、画面の「前に反映した回答」の確かめから置き換えた）。`tests/test_notebook.py` で、従来のノートブックの手順が途中で止まったら後ろの手順の「済み」が消えること。
- 位置を決められない除外の知らせと注の節の表（u5-exclusions。0.31.0）: `tests/test_structure.py` で、英文要旨が 1 段落もないときの要対応
  `abstract_missing`（見出しの有無で理由の文が変わる、資料も落ちていることを書く、英文の部分がない原稿では出ない）、英文の部分・冒頭部の
  位置を決められない段落の要確認 `excluded_unsure`（理由ごとの直し方の文）、冒頭部の装飾の判定（`front_decoration`。数式のある段落は装飾にしない）、
  英文要旨のスタイルの別名、fixture では新しい知らせが出ないこと。`tests/test_notes.py` で、注の節の中の表が `<fn><p><table-wrap>` に出ること
  （キャプション・最初の注より前の表・注のない注の節の表は除外して要確認・表のセルの画像・結合と自動番号のあるセル）。`tests/test_pdfmatch.py` で、
  注の表のセルを照合・直しの対象にしないこと。`tests/test_ai.py` で、AI の set_role の abstract が提案になり（XML は変えない）`abstract_missing` が残ること、
  `tests/test_app.py` で、`abstract_missing` のあいだ手動の欄が開いたままであること。
- 構造の衝突（K1・K2）の検出と中止（u6-k1k2。0.31.0）: `tests/test_structure.py` で、`plan.structure_conflicts` の落ちる段落が、pipeline を通さない
  組み立てと不変性チェックの欠落の段落と一致すること（中止しない対照の形では両方とも空）、衝突の種類ごとの記録の中身、すべての箇所を一度に集めること、
  空白だけの見出しは前でも後ろでも空白の除外になること、中止の文のとおりに Word で直した docx が合格すること（間に別の節があるときに見出しだけを
  消すと段落が別の節に入ることも）。`tests/test_pipeline.py` で、中止すると XML・ZIP・レポート・`AI依頼文.txt` を作らないこと、位置を決められない
  図表のある原稿でも出ること、PDF に合わせるときは補った docx を作る前に止まること（O7。位置を決められない図表では中止せず、補った docx が残る。W8）、前の変換の補った docx は消さないこと、
  コマンドラインの終了コード 2。`tests/test_ai.py` で、元の docx の衝突は AI を反映する前に止まること、AI の set_role で衝突ができると 2 段で
  不採用になること（範囲の外の set_role は採用のまま。区切り以外の役割も反映する形に差し替えて確かめる）と `conflict_overrides` の範囲。`tests/test_colab.py`・`tests/test_app.py`・`tests/test_notebook.py` で、
  中止の枠（3 画面で目印が残らない）、1 画面版の状態、ノートブックの手順 5・6 が止まること。
- `tests/test_pipeline.py`（の後半）: アップロード用の ZIP の中身（修正計画の C）。変換の直後は画像がなく（docx の画像は書き出さない。
  `要変換/` も作らない）、作業する人が入れた画像だけが ZIP に加わること、同じ出力フォルダで 2 本目・開始ページを直して変換し直したときに
  前の記事が入らないこと、前の変換の PDF・画像と手で置いたファイルを入れずに `not_zipped`（レポートの 10 章・コマンドライン）に出すこと、
  画像を入れ直した後に計算し直すこと、手作りした ZIP での `zip_problems()`（EMSGM034E・053E・059E・073E・074E と記事フォルダの外・XML がない。
  画像の置き場所を渡したときの 2 つは `tests/test_image_guards.py`）、
  入れた画像（状態 user）だけが ZIP に入ること（`zip_image_names()`）、画像を入れた後も PDF が ZIP に残ること、記事フォルダに残った PDF を
  もう一度指定できること、画像ファイルがない図の 9 章の備考（手順 7・`--images`）、することの一覧の PDF の行。
  書誌情報の入力: 全角の巻・号・ページの正規化とその知らせ、英数字以外の巻などのエラー（コマンドラインは終了コード 2）、
  日付の書き方（`test_dates_accept_common_forms`）。`tests/test_notebook.py` で、手順 3 の表示とエラーも確かめる。
- `tests/test_links.py`: 注・図表へのリンクの規則（修正計画の H。D2・M5）。`sample_links.docx`（注番号が「1)」の書き方の論文）で、
  上付きの指数・単位（「3 cm」＋²・x²+y²・上付きの「−1」・f(x²)）と番号だけの上付きの ² をリンクしないこと、番号の形がはっきりした
  注番号（「1,2)」「1-3)」の 1 も、「註1」は「註」ごと、上付きの「1」＋本文の「)」）と本文の「注」＋上付きの「1」をリンクすること、
  リンクしなかった数字の記録（指数・単位は段落ごとに 1 件、番号だけのものは 1 件ずつ。レポートの 4 章。AI 依頼文の「# 機械がリンクできなかった箇所」には数字ごとに 1 行。
  actions は増えない）と、記録の text・occurrence の `link_note` を貼り戻すとその上付きにリンクが付くこと。`sample_links_bare.docx`
  （番号だけの上付きの論文）で、¹ ² はリンクし m² はリンクしないこと、上付きの「1-3」「1, 2」のリンクに空白を入れないこと、
  文の括弧を閉じる直前の上付き（「（…述べる³）」）はリンクするが、論文の書き方を「1)」の書き方にしないこと。
  その場で作る小さな論文で、指数の形の上付きは注がなくても 3 章に出さないこと、符号で始まる上付き・英字の後ろの「2)」・
  閉じ括弧の後ろの番号だけの上付き・本文の「注 」＋上付き・直前が「注」の上付きだけの論文の書き方・上付きの「1」＋本文の「)」だけの
  論文の書き方・全角の「２）」・番号だけの論文の「＜用語＞¹」（比較の記号は直前の判定に使わない）と「12㎝²」（単位の記号）、
  囲み（boxed-text）の中の上付き、注の一覧と引用文献の上付きを書き方の判定に数えないこと、run を通らない `fn_marks`。
  `_sup_marks` の種類（直前・直後の文字と符号の境界）・`SupMark.shaped`（書き方の判定に数えるもの）と `occurrence_at` の単体テストも。
  PDF に合わせる処理でで番号だけの注の docx を「1)」の形の出版版 PDF で補うときの今の振る舞い（1 つでも直さない段落があると直しがすべて止まる。
  `test_route2_note_style_change`。extract_pages を差し替える。`docs/DESIGN.md` の 4.4・7 章）。語の中の「図1」「表1」（地図1・図表1・発表1回目・
  概念図1・代表1名・付表1）をリンクせず記録し、「図表1と表1」の後ろの表1・「地図1、図2」の図2 をリンクすること、記録の `link_figure`
  を貼り戻せること、`Linker.float_refs` の単体テスト（docs/fix_plan_repro_tests.py の再現テストの逆。英語の参照は直前の文字を見ないこと、
  「図1」＋上付きの注番号「1)」は上付きの手前で切ること〈3 章の「見つからない」の文脈も切った参照。上付きの後ろの並びの番号「、2」は
  リンクしない今の限界も〉）、図・表の番号の直後の上付きの数字（「図1¹」「表2³」、キャプションの形の段落・表のセル）を指数とみなさない
  こと（番号だけの論文では注にリンクし、「1)」の書き方の論文では番号だけの数字として記録する）、式の参照は変えないこと。
  U4（姓と名の区切りがない氏名を `BuildInfo.unsplit_names` から依頼文に載せる。英文 1 語の氏名は依頼文に載せず〈W8 の手順 15 から。
  C043。答えても不採用〉、10 章の警告で知らせる。氏名の中の改行は依頼文で「⏎」と示す）と
  U5（既定の AI モデル名を `ai_assist.DEFAULT_MODEL`、表示名・料金・提供終了の予定を `DEFAULT_MODEL_INFO` の 1 か所にだけ書く）は
  `tests/test_ai.py`、ノートブックがその値を使うことは `tests/test_notebook.py`。
- `tests/test_notes.py`: テンプレートの規定と違う書き方の注（`sample_notes.docx` の本文の大きさの「（注1）」・引用文献の後ろの注の節・
  番号の書き方が想定外の注、`sample_edge.docx` の Word の脚注機能）。AI による注の区切りの指定（`fn_start`）も。Word の脚注・文末脚注
  （修正計画の D4。`sample_structure.docx` の節「Word の脚注と文末脚注」と、その場で作る小さな論文）: 文末脚注を注として出すこと、
  脚注 5 と文末脚注 5 の ID が重なっても別の注になること、本文で最初に参照される順の通し番号（脚注の中から参照される文末脚注も出す）、
  記号を自分で付けた文末脚注（脚注と同じ扱い）、参照のない注・参照が削除された注の除外の理由と空白だけの段落、XML に出力しない段落や、
  題目・副題・所属・引用文献など注の番号をリンクにしない段落の中にだけ参照がある注（リンクのない注。`FnNode.linked` と 1 章のリンクの数が、
  builder が書いた注へのリンクと一致すること〈`test_word_note_links_match_xml`〉も。著者名の中の参照は番号を出さず、DTD に合うこと）、
  手で書いた注と番号が重なる Word の注を 10 章の警告と要確認で知らせること（番号が重ならなければ知らせない）、Word の注の段落への set_role を採用しないこと、
  レポートの 1 章・8 章の表記（脚注だけで、リンクのない注・記号を自分で付けた注もなければ 0.23.1 と同じ）、
  `model.note_key`・`note_label`。
- `tests/test_supplement.py`: 補完の確かめ（`fidelity.verify_supplement`）。`sample_pdfcheck` を PDF に合わせて変換して合格し、数・1 章の行・
  コマンドラインの「補完の確かめ: 合格」が出ること、補った docx が元の docx から変わる形のうち、表記の対の表にない文字への書き換え（直す箇所の
  すり替え）・守り（`pdfdocx.hold`・`check_held`）を外して書き込んだ内容の違い・手で足した対でない置き換え・変更履歴でない書き換えを不合格にすること（不変性チェックは合格のまま
  で、補完の確かめだけが見つける）、数式の後ろの直しと段落記号の削除をまたぐ直しでも合格すること（位置でなく変更履歴の単位で当てる）、
  Word が付ける番号が表にない字形（「●」→「◆」）なら不合格、補完の確かめの対の判定（`fidelity._pair`）と `pdfmatch.typeset_pair` が文字の
  集合のすべての対で同じ答えになること（片方だけ直すと落ちる）、PDF に合わせないとき（`--route docx`）と PDF を読めなかったときは行わない（None）こと。
- `tests/test_pdfmatch.py`: 出版版 PDF との照合（`sample_pdfcheck.docx` と `.pdf`）。`--route docx` で docx の文字を変えずに違いを報告すること、
  PDF に合わせて補った docx（変更履歴を却下すると元の docx に戻る、書式が残る）を作って変換すること、リンクの文字・
  英文の空白を直さないこと、直すと注を認識できなくなるときに注の番号を docx のままにすること、Word が付ける番号（脚注・文末脚注の番号の
  鍵は注の鍵〈`("fnref", "footnote:5")` など〉。PDF に合わせて文末脚注の番号を直し、文末脚注の段落の直しを word/endnotes.xml に
  書き込むこと）。直すと英文要旨と資料の境が動く直し（英文要旨の「資料-1 …」→「資料－1 …」）を直さないこと（`pdfdocx._structure` の領域の比べ）。
  組版で入る文字（`extract_pages` を差し替えた、形だけを本誌の出版版 PDF にまねた架空の文字で）: 段落の途中のページ番号
  （「（1）」「－ 1 －」。ページの最後の行にあり、次のページの最初の行が引用文献の「16」のものも）・柱（8 文字未満のもの、
  2 ページの記事のもの）・投稿受付日（本文の行につながるもの、2 行にわたるもの、古い形。本文の「…日受付分」は直すこと）を
  docx に足さないこと、ページの途中の数字だけの行（表のセル・引用文献の「pp.11-」や「p.」の後の「16」・docx の表を本文に
  書いた段落の数字）を消さないこと、柱の隣の本当の直しは直すこと、PDF の側に柱や表・図の中の文字しかない位置の docx の文字は
  理由付きで直さないこと（PDF の文字は行の変わり目に「⏎」）、照合に使わなかった文字がレポートの 13.3 に行数だけ載ること
  （W2 の手順 7 から一覧は出さない。冒頭の要約・することの一覧には出さない）。表・図の中の文字（整数のセルの表がページの最後にあり、段落の最後の
  短い行が次のページにある形、数字のセルの表が段落の後ろの近くを分断する形、ページの途中の図の点の名前・軸のラベル）を
  docx に足さず、段落の後ろを消さないこと（照合の窓を 0.19.0 より短くしない）、表のセルの数字が docx の直された数字と偶然
  一致してもセルの文字を入れないこと、PDF にだけある 20 文字以上の文字を足さない規則の長さを照合に使わない文字を除く前で
  数えること、ページの途中の何ページにも出る行（引用文献の中のもの）と docx にある受付日は照合に使うこと、記録する行から
  目に見えない文字（U+FFFE など）を除くこと。
  前の行の続きの数字だけの行（`test_reference_digits_*`・`test_digit_lines_after_comma_are_not_inserted`）: 「pp.11-」の改行の後の
  「16」が、ページの途中・次のページの最初・ページの最初の柱（8 文字未満・2 ページの記事・3 ページ以上に出るもの）やページの
  最後の柱の次・ページ番号のない PDF のページの最後や最初にあっても消さないこと（「17」に直っていれば「6」→「7」と直す。2 ページ
  にしか出ないページの最後の柱の次のときは、直さない違いとして 13 章に出す）、本文の行が「，」で終わった直後（次のページの最初を
  含む）の表のセル・図の目盛りや、表の「－」のセルの次の数字のセルは、続きとみなさずに表の数字を docx に入れないこと。段落の
  最後・最初の行が、行全体でしか一致させない行で、出版版で直されているとき（「，」の後の年、「p.」の後のページ、別の行の見出しの
  番号。`test_corrected_*`）は、docx の文字を消さずに直さない違い（`HEAD_WHY`）にし、13.3 に載せること、段落のすぐ後ろの行がほかの段落なら、段落の最後の消された文字を今までどおり消すこと。行全体でしか
  一致させない行を除いて照合すること（よく似た文献〈2018a・2018b〉の間に図の目盛りや柱があっても文献の文字を消さない。行全体で
  一致させた行の後ろを照合し直すときも）、20 文字の規則の長さに行全体でしか一致させない行の文字を数えないこと（表の数字の行・
  柱のすぐ隣の、校正で足された短い文字は足す）、20 文字以上で段落の行にかかるものは直さない違い（`LONG_WHY`）として 13 章に
  出すこと（ほかの段落の行にだけかかるものは照合に使わなかった文字にする）、校正の直しが表とページの区切りで分かれても間の
  キャプションを足さないこと、柱・キャプションの最初（最後）の文字が次（前）の本文の行の最初（最後）の文字と同じでも足さない
  こと（`_slide_inserts`。そろえた先が短い行 1 行だけになる校正の追加は足さない、という限界も
  `test_addition_slid_to_short_line_is_only_listed` で固定している）、表の数字のセルの後ろの見出しの番号「（1）」の行を消さないこと、
  全角の「－」と行末の半角の「-」を全角・半角の違いとして直すこと、行末の本当のハイフンを docx のまま残すこと
  （`test_real_hyphen_at_line_end_is_kept`）、本文の 3 つの段落の最後の行が 3 ページの端に出ても消さないこと
  （`test_repeated_last_line_of_paragraphs_is_compared`）、2 行の受付日の両方が本文の行につながる形
  （`test_received_dates_joined_to_two_body_lines`）。内部の印（`PdfStream` の edge・head・line_only）を確かめるのは
  `test_line_marks` だけにし、ほかは照合の結果（違い・直す箇所・照合に使わなかった文字）で確かめる（内部の作りを変えても、
  守る動きが残るように）。
  まとめての照合（0.21.0。`n10_article` で作る小さな論文と、形だけをまねた架空の PDF の文字で）: PDF の中で表・図・ほかの段落
  （2 段組みの読み順のずれ）・引用文献の後ろなどに分断された段落の後ろ（前）を消したり別の文字に置き換えたりせず、そこにある
  校正の直しは直すこと、表の行の数字・柱と同じ文字・同じ文の段落・ページの最初の年の行・同じ文字の段落の最初の行が何ページにも
  出る形、行末のハイフンをまたぐ 2 つの直し（「pp.45-58」→「pp.46-59」）、段落の最初・最後の直し、行末のダッシュ（en dash・
  em dash・水平線・マイナス・数字幅のダッシュ。「-」に直す。PDF の行末が U+FFFE なら docx のまま。docx にダッシュのない位置の
  行末のハイフネーションは足さない。行の途中のダッシュの違いは PDF の文字に合わせる。docx のハイフンの仲間〈「‐」、Word の改行
  なしハイフン「‑」〉と、PDF の行末の docx と違う「-」「‐」も PDF に合わせる。Word の改行なしハイフンの記号〈w:noBreakHyphen〉は、
  PDF に合わせる処理でで要素ごと削除の変更履歴にして「-」を挿入する〈却下すると元に戻る〉）、表・ほかの段落・小さな図の後ろ（次のページの
  最初を含む。間に 1 ページ目の最後の投稿受付日の行・段の区切りの受付日の行・次のページの最初の柱があっても）に出た段落の
  最後の 3〜9 文字が校正で直されていても、消さずに出版版の文字に直すこと（図の中の行のよく使う文字「時」「を」と並べて図の
  中の文字を足さない。大きく直されていれば docx のまま 13 章に出す。本当に消された最後の文は今までどおり消す。対照）、校正で
  消された段落の最後の文（最初の語「そこで，」）と似た、すぐ後ろ（前）の図の中の行に、一致した文字だけで置かないこと（図の
  中の文字で置き換えない。消された語のすべてを 13 章に出す）、小さな図のキャプションのすぐ前の図の中の行（「時間を見る」
  「時間の表」）や、段落の最初の行のすぐ後ろの図の中の行（「話し合いの場面」）が、段落の最後（最初）の文字とよく似ていても、
  その行の文字を段落に足したり、本文の最後（最初）の行の文字を消したりしないこと（間に受付日の行・柱があっても。対照: 図の
  すぐ前の、本当の最初の行の直しは直す）、書き換えられた段落の最初の文の前の図の中の短い行（「↓」）を、
  柱のように飛ばして探さないこと、校正で足された長い語句の途中の行が語句の文字だけでできている（次のページの最初の行の
  ことも。語句が行の最初から始まる・行の最後で終わるときも）とき、その行を外した残りの文字で置き換えないこと（足された文の
  最初の「なお，」だけ、長い挿入の中の偶然の一致の隣の短い挿入だけも直さない）、段落の行ほどの幅のキャプションの行の隣の
  1 文字の直しでキャプションを足さないこと、PDF の同じ行に 2 つの段落が並ぶ境目（docx の 2 つの段落が PDF では 1 つにつながる
  形、追い込みの見出し）で、直された・足された文字を正しい段落に直し、決められなければ両方の段落を直さない違い（`EDGE_WHY`）に
  すること（前の段落の最後の直しと、前の段落の最後の削除と次の段落の書き出しの挿入は区別できない。次の段落の書き出しの 1 文字が
  前の段落の最後の行の最後にあっても消さない）。照合の守り:
  段落の端に空白をはさんでつながった図の中の
  文字・段落の途中の行まるごと・長い置き換え・受付日との偶然の一致・まとめた直しと全角・半角の直しの重なりを足さない・直さない
  こと、追い込みの見出し（docx の短い段落「付記」が、PDF では次の段落の最初の行の頭にある）を違いにしないこと、ふつうの直しは
  直すこと（対照）。段落を分断する表で組んだ図（docx の表）の中の「。」「…」を本文に足さないこと。文字として取り出せない数式の
  位置（全角の空白を含む空白の並び）の挿入・削除と、docx の数式の間に校正で足された「，」を直さない違い（`MATH_WHY`）にし、
  同じ段落の離れた位置の直しや、両端そろえの空白・英文の字下げのすぐ隣の直しは直すこと。段落の最後の「。」の後ろに空白を
  はさまずにつながった図の中の文字（「…考察した。図３」）を足さないこと（校正で足された文・引用の後ろの「。」は足す）、段落の
  最後に足す文字が次の行にだけある形（行の幅いっぱいの最後の行の次の「。」だけの行、英文の最後の 1 語だけのページの最後の
  行）を黙って捨てずに直さない違い（`EDGE_WHY`）として 13 章に出すこと（見出しの後ろの行や、段落の最後の行のすぐ後ろでない
  行は、文の続きとみなさないこと）、13 章で docx の数式を「〓」で示し、13.3 で PDF にだけある文字の行の docx の欄に
  足す位置の前後の文字を出すこと、表に「〓」があるときは docx の欄と PDF の欄での意味の違いを表の前に添えること（Colab の
  枠も同じ。`tests/test_colab.py`）。段落記号の削除で 2 つの `w:p` に分けた段落（`make_fixtures.make_pdfcheck(split=True)` でテストの中で作る。
  PDF は今の `sample_pdfcheck.pdf`）を、PDF に合わせるときも合わせないときも 1 つの段落として照合し、PDF に合わせる処理で 1 つの段落として直すこと（直した docx の `w:p` の
  数と段落記号の削除はそのまま）、段落記号の削除をまたぐ直しが前と後ろの `w:p` の `w:t` に分かれて入ること（境目に足す文字は前の `w:p`）、
  `paragraph_units()` に隠し文字の規則を渡し、つないだ段落の単位を連結した文字が、`sample_reader.docx` のすべての段落で読み取りと同じこと
  （読み取り・検証・PDF に合わせる処理 の 3 か所が同じ文字ポリシー。修正計画の G）、直す段落の途中に文字スタイルで隠した文字のある docx
  （`make_pdfcheck(hidden=True)`。`split=True` とも組み合わせる。テストの中で作る）でも、隠し文字のない docx と同じ箇所をすべて直し、
  隠した文字は直した docx に残って XML に出ないこと（`write_fixed_docx()` が規則を `paragraph_units()` に渡していること）。
- 段落の中の改行と、読み取りの文字ポリシーの出力（修正計画の G）: `tests/test_pipeline.py` で、段落記号の削除でつないだ段落が 1 つの `<p>`
  （見出し＋本文は `<title>`、文字ごと削除した見出し＋本文は `<p>`）になること、`sample_reader.docx` の節「セルの改行」で、表のセル
  （見出し行の `<th>` も）の改行の前に `<break/>` が入り、改行の文字はその後ろに残ること（太字の中の改行は書式の要素をいったん閉じる、
  リンクの中には入れない、段落の最後の改行の後ろに段落の間の `<break/>` が続いても DTD に合う）、本文・題目・引用文献には入れないこと、
  `emit.Emitter.span` の単体のふるまい（`<xref>` の中の改行には入れず、改行の数には数えて `<break/>` の数には数えない）、レポートの
  6 章（つないだ段落〈つないだ段落の文字の冒頭を添える〉・読み飛ばした行・隠し文字の改行・スタイルで隠した文字）・10 章（改行の一覧。
  セルの段落は表のキャプションで示す）・4 章（スタイルの違う段落をつないだ判断）、スタイル・既定の書式で隠した文字と、題目・引用文献の
  改行の要確認（冒頭（することの一覧と囲み）・Colab の枠・コマンドラインの標準エラー。終了コード 0。スタイルで隠した文字は段落ごとに数え、空白だけの
  段落は数えない。`test_style_hidden_action_counts_paragraphs`）、本文の段落の改行と、ランに直接付けた隠し文字だけの `sample_edge.docx`
  では、10 章の一覧と 6 章の一覧だけで要確認にしないこと。すべての行が変更履歴で削除された表は、キャプションと空の表を
  出力して 10 章の警告に出し、6 章の読み飛ばした行の一覧ではキャプションで示すこと（`test_table_with_all_rows_deleted`）。
- 要対応・要確認の知らせ（`report.actions()`。修正計画の D）: `tests/test_pipeline.py` で、J-STAGE のアップロード時チェックの問題
  （受付日が受理日より後）が要対応としてレポートの冒頭（することの一覧と囲み）とコマンドライン（終了コード 1・標準エラーのメッセージ ID）に出ること、
  `--meta` がないとき（EMSGM230E）・画像が足りないとき・手動モードで回答をまだ指定していないときも 1 で、画像を渡すと 0 になること、
  不変性チェック・DTD 検証の不合格が冒頭に出て要対応になること、指定したファイル・フォルダがないとき（トレースバックにしない）と
  `--images` の画像を読めないときは中止の 2 になること（ファイルの代わりにフォルダを指定したときも 2、プロセス置換の /dev/fd/NN は通すこと）。
  図表の仮置き・途中で切れた回答・AI の失敗は推奨の手順 `ai_finish` で、図の画像を入れれば終了コード 0 になることを、`--meta` を付けて確かめる
  （`tests/test_floats.py`・`tests/test_steps.py`。`--meta` がないと EMSGM230E の要対応でも 1 になるため）。`ai_finish` の 5 つの状態の文・`done`・`failed`・`progress` は `tests/test_steps.py`。`tests/test_colab.py` で、`result_boxes()` にアップロード時チェック・
  DTD・AI の失敗（`ai_finish` の「失敗」。手動モードと API モードの直し方）・回答待ちの枠が出ること、文字だけのテキストボックスの要確認の枠が Action を足した
  だけで出ること（手動モードで回答を貼る前は、`ai_finish` の回答待ちの枠にも決められないテキストボックスのことを書くこと）。`tests/test_notebook.py` で、手順 8 が要対応のある結果で
  一度止まり、もう一度押すとダウンロードすること（要対応がなければ止めないこと。要確認だけでも止めないこと。変換し直して別の要対応が
  残ればもう一度止めること）、手順 5・6 の枠を `result_boxes()` で出すこと（手順 6 はセルを実行して、AI のエラーの枠がレポートより前に
  出ることを確かめる）。
  `tests/test_pdfmatch.py` で、PDF に合わせるときに PDF の文字を読めない（画像だけ・壊れた PDF・pypdfium2 がない）と「出版版 PDF を
  読めませんでした」（要対応 `pdf_fallback`、終了コード 1）、`--route docx` では「照合できませんでした」（要確認 `pdf_unread`、0）、別の記事の PDF の疑いの枠が
  出ること、すべて直せて内容の違いがないときは `pdf_mismatch` がないこと、照合に使わなかった PDF の文字・`--route docx` の PDF との違い・
  直さなかった内容の違いが要確認（終了コード 0）であること、冒頭の並び（することの一覧 → 要対応 → 要確認。文字だけのテキストボックスの
  要確認が要対応の後ろに出ることは `tests/test_lost_images.py`）。`tests/test_ai.py` で、`--ai api` で API キーがないとき・`call_api` が TypeError を
  受けたときに止まらずに知らせること（N5。API キーがあるときの TypeError は「API キーが見つかりません」にしないこと）。
- GitHub Actions（`.github/workflows/test.yml`）で push のたびに実行される。

`tests/fixtures/JASME_template_20261009.docx` は学会のテンプレートから、`tools/sanitize_docx.py` で個人情報を取り除いたもの（本文の文字は同一。
0.30.0 で新しい sanitize で取り除き直し、fixture を作り直した）。`tests/fixtures/JASME_template_20261228.docx` は 2026-12 の版のテンプレート（学会の名前は
JASME_template_20261228.docx。「資料見出し」スタイルが加わり、英文要旨のスタイルの名前が「英文要約見出し」「英文要約」。「注本文」スタイルは旧版と同じく番号を
手で打つ形〈自動番号なし〉で、違いはインデントと基準スタイル〈本文〉だけ。見本の注は「注本文」スタイルの「1) …」「2) …」の 2 件で、本文の上付きの
「1)」「2)」から参照される）を同じく sanitize で整えたもの（0.39.1。コメント・people.xml・customXml・文書のプロパティの作成者と、app.xml の
Template のパスが消えたことを確かめた。0.39.0 で入れた 12 月初めの途中の版 JASME_template_202612.docx は配布されなかったので削除した）。
旧版の原稿も当面来るので両方を残す。
`tests/make_fixtures.py` の fixture は今までどおり旧版から作り（作り直しても既存の fixture の中身が変わらないように）、「資料見出し」スタイルが要る見本
（`make_app_style`）だけ、同じ名前のスタイル（`APP_STYLE`）を styles.xml に足す。sanitize が取り除くのは、コメント、変更履歴の作成者の名前（「作成者」にする。
このツールの作成者名 `pdfdocx.AUTHOR` は残す）、ヘッダー/フッターの文字（ページ番号のフィールドは残す）、customXml、テンプレートのパス
（`w:attachedTemplate`）、文書のプロパティ（作成者・題目など。app.xml の Company・TitlesOfParts も。app.xml の Template はパソコンの中のパスを除いて
ファイル名だけにする〈0.39.1〉）と縮小画像（`docProps/thumbnail.*`）。
入力と同じファイルは出力に指定できず、一時ファイルに書いて本文の文字と画像の名前が同じことを確かめてから置き換える（詳しくはツールの docstring）。
新しい docx をリポジトリに加えるときも、このツールを通すこと。テンプレートを整え直すときの手順:

```bash
python tools/sanitize_docx.py 元のテンプレート.docx /tmp/整えた.docx       # 入力と別の名前に書く
cp /tmp/整えた.docx tests/fixtures/JASME_template_20261009.docx
python tests/make_fixtures.py                                              # テンプレートから fixture を作り直す
git diff --stat tests/fixtures                                             # 変わったファイルを確かめる
git checkout tests/fixtures/sample_pdfcheck.pdf                            # soffice があると PDF も作り直されるので、git で戻す
```

### 実際の論文でのテスト

実際の論文（未公開原稿や著作権のあるもの）は **公開リポジトリに入れない**。`tests/private/`（`.gitignore` 済み）に置いて手元で試す:

```bash
python -m jasme_jats tests/private/論文.docx --meta examples/meta_example.toml --out output
```

出版版 PDF（J-STAGE で公開済みのものも）も `tests/private/`（例: `tests/private/pdf/`）に置く。PDF の組版で入る文字（ページ番号・
誌名の行・柱・投稿受付日。`docs/DESIGN.md` の 4.4）の扱いを確かめるときは、`pdf_stream()` が投稿受付日などとみなした文字と、
柱の候補の行（ページの端の行など。どの段落にも当たらなければ照合に使わない）を出して、ページ番号が除かれていること、本文の行が
柱の候補として除かれすぎていないことを見る:

```bash
python -c "
import sys
from jasme_jats.pdfmatch import extract_pages, pdf_stream
st = pdf_stream(extract_pages(sys.argv[1]))
print('投稿受付日など:', st.dates)
print(*dict.fromkeys(st.lines[st.line[k]] for k in range(len(st.chars)) if st.head[k]), sep='\n')   # 柱の候補の行
print('行全体でしか一致させない行:', list(dict.fromkeys(st.lines[st.line[k]] for k in range(len(st.chars)) if st.line_only[k])))
" tests/private/pdf/記事.pdf
```

docx と組にして確かめるときは、`--pdf` を付けて変換し、レポートの 13.1（PDF と違う箇所。内容の違い。校正の直しが docx に入っているか）・13.2（PDF に合わせた表記と、合わせなかった表記の件数。変更の全件は
補った docx の変更履歴）・13.3（照合できなかった箇所と、PDF に見つからない段落。照合に使わなかった PDF の文字は行数だけで、一覧はない）・
13.4（補完の確かめ）を見る。
照合の処理を変えたときは、変更の前後の版で同じ docx と PDF を変換して、レポートと XML を比べる。
試験用の PDF を LibreOffice で docx から作るときの注意: ぶら下げ組になった行末の「。」「，」が PDF の文字列に含まれないことがあり、
PDF に合わせる処理はそれを校正で消された文字として変更履歴で消すことがあった（`docs/REVIEW_2026-11.md` の P4。W2 以降は内容の違いを書き込まないので消さない）。本誌の出版版 PDF では未確認なので、
LibreOffice の PDF で 13.1・13.3 に句読点の削除だけが並ぶときは、PDF の側の欠落を疑う。

## よくある拡張

- **別の雑誌に使う**: `src/jasme_jats/data/jasme.toml` を複製して書き換え、`--config` で指定する（Colab では `JournalConfig.load(パス)`）。
- **スタイル名の追加**（著者が独自のスタイル名を使った等）: 設定ファイルの `[styles]` に「スタイル名 = 役割」を足す。
- **利用者への知らせを足す**: `report.py` に、条件を満たすときに `Action`（level は `NEEDS_ACTION` か `TO_CHECK`）を返す関数を作り、
  `actions()` の並びに加える（冒頭の順。PDF の知らせは `pdf_actions()`）。レポート・Colab・コマンドラインは自動で出す。
- **AI の依頼内容を変える**: `ai_assist.py` の指示の文の定数（`RULES_TEXT`・`PLACEMENTS_TEXT` など）と、出す節・番号を決める `request_sections`・`request_instructions`。回答の項目を増やすときは `RESPONSE_SCHEMA`（種類ごとのスキーマ）と、種類ごとの検証（`link_ops` など）・`apply_ops()` に検証を加える（リンクの操作なら `TARGET_PREFIX`・`REF_TYPE`・`target_keys()`・`retarget_ops()` も。`pipeline` は `op` が `link_` で始まるものを AI が解決したリンクとして数える）。
- **モデルを変える**: 1 回の変換だけなら、ノートブックの `MODEL`（Claude）・`OTHER_MODEL`（Claude 以外）、コマンドラインの `--ai-model`。
  既定の Claude のモデルを変えるときは、`ai_assist.DEFAULT_MODEL` と `DEFAULT_MODEL_INFO`（表示名・料金・提供終了の予定。どちらも
  リテラルだけで書く）を直し、`python tools/make_notebook.py` でノートブックを作り直す（`pipeline.Options`・コマンドライン・ノートブックの
  既定と説明は、この 2 つから作る。`tests/test_ai.py`・`tests/test_notebook.py` が、ほかの場所に直書きがないことと、ノートブックの値を
  確かめる）。
- **API モードの AI を増やす**: OpenAI 互換の API なら `call_sakana()` と同じく `_openai_client()` に接続先を渡す。それ以外は `ai_assist.call_openai()` などと同じ形（依頼文と画像 → `AIOutcome.raw` に JSON の文字列）の関数を足し、
  `PROVIDERS`・`API_KEY_NAMES`・`call_provider()`、CLI の `--ai-provider`、ノートブックの手順 4 の選択肢に加える。テストは偽のクライアントで書く。

## Colab ノートブック

`notebooks/JASME_docx_to_JSTAGE_XML.ipynb`（従来版。手順 1〜9）と `notebooks/JASME_docx_to_JSTAGE_XML_GUI.ipynb`（1 画面版。1 セルで準備して `app.launch()` を呼ぶ。`cells_gradio`）は、どちらも `tools/make_notebook.py` で生成している（手順 1 の準備の断片 `PREP_*` を共有する）。ノートブックを直すときはこのスクリプトを直して
`python tools/make_notebook.py` を実行する。ノートブックは実行のたびに GitHub の `main` ブランチ（手順 1 の `BRANCH`）からツールを入れる。
開発中の版のノートブック（別のブランチで画面を直しているとき）は `python tools/make_notebook.py --branch <ブランチ名>` で作ると、手順 1 がそのブランチから入れる
（main から入れると、そのブランチにしかない機能を後の手順が呼んで止まる）。main に反映するときは `--branch` なしで作り直す。
手順 1 は、入ったツールの版がノートブックの版と違うとき、main のノートブックなら止めて開き直しを求め、開発版のノートブックなら知らせるだけにする。

- 手順 1 はツール本体を毎回入れ直す（同じ版番号でもコードが新しくなるように）。同じランタイムで前の版を読み込んだ後だと
  入れ直しが反映されないため、その場合はセッションの再起動を求めて止まる。
- LibreOffice は使わない（図・表の画像を docx から書き出さなくなった。修正計画 W1 の手順 14 で `CONVERT_EMF`・`PREP_LO`・`LO_PROC`・
  `app.IO.libreoffice_ready`・`--no-metafile-conversion` をなくした）。ツール本体の pip は確実さを優先して手順 1 の中で済ませる。
- 開発版は手順 1 の `USE_DEV_VERSION` にチェックを入れると `input()` でブランチ名を尋ねる（通常の利用者が誤って変えないように）。
- 手順 7「図の画像を入れる」は、画像の要る図・表の一覧（`imagelist.check_frame`）を出し、まとめてアップロードさせて `images.match_names` で名前を置き場所の幹に
  合わせ、合わなかったファイルを挙げ、残りの置き場所（`report.image_rows` の状態 missing の行）を図ごとにアップロードさせる。`NO_IMAGE`（コンマ区切りの幹）は
  キャプションのない画像を入れないことにする。`pipeline.add_images(res, supplied, skip=…)` で受け取って（中身は変えない）Graphics/ に入れ、XML・ZIP・レポートを作り直し、
  確かめの一覧を出して、残りは手順 `images` の青い枠（`colab.missing_images_box`）が伝える。セルは残りの枚数を数えず、`Action.progress` を使う。手順 5・6 で変換をやり直すときは、その前に `pipeline.kept_images(res)` で入れた画像を覚え、変換の後に
  `pipeline.reapply_images` で同じ図（番号・キャプションの本体・場所が合うもの）だけ入れ直す（変数 `KEPT`。手順 2 で論文を選び直すと捨てる）。手順 8（ダウンロード）は、要対応（`report.actions()` の level が要対応）が残っていれば
  一度止めて赤い枠で示し（止める条件は `report.blocking(actions(res))` だけ。図の画像が残っていれば手順 7 を案内する。止めたかどうかは `_NEEDS_ACTION_OK` に、docx と止める知らせの中身〈枠の見出し・本文〉で記録し、変換し直して中身が変わればもう一度止める）、もう一度押すとダウンロードする。要確認だけなら止めない。
- 手順 9 は、続けて他の論文を変換するための片付け（`DONE = {1}` に戻し、前の論文を `PREVIOUS` に記録する）。手順 3 は `PREVIOUS` と
  比べて書き換え忘れを知らせ（`colab.same_first_page()` / `carried_over()`）。前の論文の AI の回答が手順 6 に残っていても止めず、
  変換の中の依頼の番号の確かめ（`ai_assist.check_answer`）が使わない。手順 5 の API モードは、反映した回答の写し（`AI回答.json`）を変数
  `AI_CACHE` に覚え、`Options.ai_cache` で渡す（同じ依頼・同じモデルなら API を呼ばない。W8 の 4.6）。
- 手動モードの依頼文の表示（コピーボタン付きの枠）とエラーの枠は `src/jasme_jats/colab.py`。手順 5・6 では、要対応（赤）・要確認（黄）の枠
  （`result_boxes()`。`report.actions()` の順）→ 結果の要約の灰色の枠（`summary_box()`。不合格・要対応の行は赤い文字。最後の行は AI による仕上げの方法と状態 `report.ai_summary`〈推奨の手順なので、失敗でも赤くしない〉）→ レポート全文
  （`report_details()`。HTML の details で畳んで出す。Markdown → HTML は `markdown` ライブラリ〈pyproject の `colab` の extra。手順 1 で
  `[ai,images,colab]` を入れる〉。なければそのままの文字）の順に出す（手順 5 の手動モードでは、依頼文の枠があるので回答待ちの枠を
  除く。手順 8 でも、ダウンロードの後にもう一度枠を出す）。知らせを足しても、ノートブックは直さなくてよい。
- ノートブックの説明は、その場で読むべきことだけにする（欄の名前と 1 行の説明）。手順の詳細・結果の見方・できないことは
  `docs/USAGE.md`、API キーの登録・料金・手動モードの手順は `docs/USAGE_AI.md` に書き、ノートブックからはリンクする
  （`make_notebook.py` の `DOCS`）。説明の文字数の目安は、ノートブック全体で 3,000 字まで（0.25.0 は約 1 万字あった。`docs/GUI_PLAN.md`）。
- Colab ではどのセルも押せてしまうため、各手順の最初で前の手順が済んでいるかを確かめる（変数 `DONE`）。
  ある手順をやり直すと、それより後の手順は未実行に戻る。

## バージョン

`src/jasme_jats/__init__.py` と `pyproject.toml` の version を上げ、`python tools/make_notebook.py` でノートブックを作り直す
（ノートブックの冒頭に版が表示される。作り直し忘れは `tests/test_notebook.py` で検出される）。
レポートにはバージョンとコミット ID が記録される（Colab では pip が記録したコミット ID）。

- 0.x: 試用版。出力の形が変わる修正は 0.x の 2 桁目、それ以外は 3 桁目を上げる。
- 1.0.0: 正式リリース。

## 開発を再開するとき

正本は GitHub の `main` ブランチ。Colab のノートブックも、実行のたびに `main` からツールを入れる。
これまでの開発に関わっていない人が引き継ぐときは、先に [HANDOFF.md](HANDOFF.md)（権限の引き継ぎ、所有者に連絡が取れなくなったときの手順、
Claude Code の環境の作り方）を読む。
リポジトリ直下の `CLAUDE.md`（原則の要点・テスト・反映）と `.claude/rules/`（分野ごとの細則。対象のファイルを開いたときに読まれる）は
Claude Code が自動で読むので、原則や手順を変えたらそちらも直す。

### Claude Code で再開する場合

1. Claude Code（claude.ai/code）で、このリポジトリ（`thjpme/jstgxmlcng_JASME`）を選んで新しいセッションを始める。
2. 最初に、例えば次のように頼む。

   > `CLAUDE.md` の「作業の前に読むもの」に従って関係する所を読み、守るべき原則（docx の本文は 1 文字も変えない）を
   > 把握してから、〇〇を直して。修正後はテストを通し、`main` に反映して。

3. 実際の論文で確かめる必要がある作業なら、その docx を渡す（下記）。

### 実際の論文（未公開原稿など）を使うとき

- 公開リポジトリには入れない。原本は手元か Google Drive の開発用資料フォルダに置き、作業のたびに渡す。
- 作業環境では `tests/private/`（`.gitignore` 済み）に置いて試す（上の「実際の論文でのテスト」）。

### 変更から反映までの流れ

1. コードを直す（「守るべき原則」を守る）。
2. `python -m pytest` がすべて通ることを確かめる（GitHub Actions でも Python 3.10 / 3.12 で実行される）。
3. ノートブックを直したら `python tools/make_notebook.py` で作り直す。
4. 版を上げる（「バージョン」）。
5. コミットして `main` に反映する。
6. Colab でノートブックを開き直し、「ランタイム」→「セッションを再起動」してから手順 1 を実行し、版の表示を確かめる。
   反映前の版を Colab で試したいときは、手順 1 の「開発版を使う（USE_DEV_VERSION）」にチェックを入れてブランチ名を入力する。

### J-STAGE の試験登載で分かったこと（2026-10）

詳細は `docs/JSTAGE_NOTES.md`。要点:

- 和文の論文の英文要旨は `<trans-abstract>` にする（`<abstract xml:lang="en">` だと EMSGM102E「タイトル(英)がない」）。
- アップロードの前に、編集登載システムで巻・号・セクションを作っておく（ないと EMSGM181E / EMSGM182E）。
- 注（`<fn>`）の `<label>` は表示されない。番号は `<p>` の先頭に書く。
- 引用文献の DOI を `<pub-id>` に書くと、プレビューではリンクにならなかった（設定 `ref_doi` で `<uri>` に切り替えられる）。
- アップロードする ZIP の名前は `jasme.zip` でなくてもよい（`jasme_巻_開始ページ.zip` で受け付けられた）。確かめられるのは中のフォルダ構成。

### 残っている課題

| 課題 | 状況 |
|---|---|
| ChatGPT・Gemini・Sakana AI の API モード | 0.12.0（ChatGPT・Gemini）・0.13.0（Sakana AI）で対応（推奨は Claude）。偽のクライアントでのテストのみで、実際の API ではまだ試していない（Sakana Fugu のチャットでは、手動モードの依頼文に正しい JSON が返ることを利用者が確認）。試験運用で一度ずつ確かめる |
| 注の番号から本文へ戻るリンク | J-STAGE の仕様上できない（`<xref>` に付けられるのは ref-type と rid だけで、戻り先の目印を付けられない。注の中は `<p>` だけ）。ブラウザの「戻る」で戻れる |
| 引用文献の DOI のリンク | 今は J-STAGE に DOI として登録する `<pub-id>`。公開後に J-STAGE の引用文献リンクが付くかを確認し、画面上のリンクを優先するなら `ref_doi = "uri"` にする |
| 出版版 PDF との照合・ルート2 | 照合は 0.16.0、2 通りの作り方は 0.18.0、組版で入る文字（ページ番号・誌名の行・柱・投稿受付日）の扱いは 0.20.0、まとめての照合と決められない違いを直さない分け方は 0.21.0 で追加（`docs/DESIGN.md` の 4.4）。実際の論文 1 本、LibreOffice で作った試験用の PDF、本誌の出版版 PDF 5 本（PDF の文字から作った確かめ用の docx と組にしたもの）で確かめている。著者の実際の docx と出版版 PDF を組にしたルート2 は、利用者が Colab でテストデータ1〜3 を変換して確かめ、見つかった誤り（段落を分断する表で組んだ図の中の「。」「…」を本文に足す、引用文献の行末の en dash を消す、校正で足された数式を含む語句を数式の欠けた文字で足す）は 0.21.0 で直した（直した後の 13 章も、利用者に見てもらう）。出版社の組版ソフトで作った別の PDF（文字の取り出し方が違う場合）や、英文の論文では、誤検出や照合できない段落が出ないか、試験運用で確かめる。13 章の「照合に使わなかった PDF の文字」には、段落の途中にあった図・表の中の文字（ページの端の行・短い行・ページの途中の数字だけの行・3 ページ以上に出る行。表の見出し・セル、図の中の語句など）も載る（害はないが、一覧が長くなる。段落ごとに 1 行にまとめ、数字だけの行は件数と最初のいくつかにする）。柱の候補の行（ページの端の行・短い行）は、1 文字でも段落に当たると照合に使われるので、docx の直される文字と同じ文字を含む柱・表の短いセルが docx に入ることがある（`docs/DESIGN.md` の 4.4 の「限界」。0.19.0 と同じか、それより少ない）。ルート2 で直した docx は LibreOffice では変更履歴として読めたが、Word で開いて承諾・却下できるかは利用者の環境で確かめる |
| ルート2 の照合で決めきれない形（0.21.0） | 0.21.0 で、PDF の中で分断された段落の後ろを消す・別の文字に直す不具合（0.19.0 から）と、行末のハイフンをまたぐ 2 つの直しの間のハイフンを消す不具合を直し、docx に足すか・docx の文字を消すか決められない違いは理由付きで直さない（0.28.0 から 13.3）ことにした（`docs/DESIGN.md` の 4.4）。残る形: 段落の最後に校正で足された文字が次の行だけに出る形は、docx の段落が文の終わりで終わらず、その行が文の終わりで終わるときだけ直さない違いとして 13 章に出す（そのほかの形〈「。」の後ろに足された一文が次の短い行・ページの端の行に出るなど〉は、直らず 13 章にも出ないことがある）。段落の端に空白をはさまずにつながった図の中の文字は、文の終わりの後ろでなければ足しうる（「…設けた図３」）。消された最後の文の写しが段落のすぐ後ろの小さな図（20 文字ほど）の中にあると、写しと並べて直すことがある。図の中の原稿の写しと並べた部分では、写しの英数字の全角・半角に合わせることがある（0.20.0 と同じ）。段落の最後の 1 行がページの最後にあり、次のページの最初の柱が、校正で直される前の docx の語の文字を順に含むと、その行の直しを直さない（13 章に出る）。段落の最後の行のすぐ前に、キャプションをはさまずに、段落の最後の文字とよく似た図の中の行（段落の文字の写し「説明し合う時間」、最初の数文字が同じ「時間を見る」）があり、段落の最後の語句が校正で直されていると、図の中の文字を足すことがある（0.20.0 と同じ）。段落の最初の行のすぐ前に、キャプションをはさまずに、段落の最初の文字とよく似た 1 行だけの図の中の行（「話し合いの場面」）があり、段落の最初の語句が校正で直されているときも同じ（0.20.0 と同じ）。段落の最後の語句が直され、本当の最後の行が小さな図のキャプションの後ろに出て、キャプションのすぐ前の図の中の行が最後の行と最初の数文字が同じとき、1 ページ目の最後の投稿受付日の行の後ろにその図があると、最後の行の文字を重ねて足すことがある（「…時間を時間を持った。」。0.20.0 は「…時間を見る時間を持った。」）。消された最後の文の一部と同じ文字（「第三時の流れ」「の流れ」など）が段落のすぐ後ろの図・表の中の行にあると、文の一部を残したり（「…取った。以上が第三時の流れ」）、図の中の文字で置き換えたり（「…取った。授業の流れ」）することがある（0.20.0 からの形。0.20.0 は図の中の文字をもっと多く足していた）。隣り合う段落に同じ文がくり返し、その近くに校正の直しがあると、ほかの段落の文字を足したり、段落の最後の行の文字を同じ文で始まる次の段落の文字と並べて消したりすることがある。PDF で数式が文字として取り出されるとき（空白の並びにならないとき）、docx の数式のすぐ隣に校正で足された文字（「（p，p）」→「（p，p，p）」の「，p」）は、docx の数式の文字と区別できず、直らず 13 章にも出ない。PDF で数式の位置が全角の空白を含まない半角の空白の並びになるときは、数式の位置とみなさないので、校正で足された数式を含む語句を数式の欠けた文字で足すことがある（ふつうの直しを取りこぼさないため）。行の最後に全角の空白だけの並びがある行（キャプションの後ろの字詰めなど）の次の行の最初の文字の位置を数式の位置とみなすことがある（その位置の校正の直しは直さない違いになる。足さない側）。段落の途中に行まるごと入った校正の一文と、20 文字以上の校正の文は足さない（13 章に出るので、本文なら docx を手で直す）。段落の行ほどの幅の図・表のキャプションの行が校正の直しのすぐ隣の行の変わり目に入ると、長い語句の途中の行と区別できないので、その直しは直さない（13 章に出る。1 文字の直しでも、キャプションの行がページの最後・次のページの最初の行でも同じ。キャプションは足さない。目に見えて短いキャプションの行なら、外して直す）。次の単位の課題: 足す位置と空白（0.20.0 からの形。足す位置は `pdfdocx.plan_fixes` の「直前の docx の文字の後ろ」）。英文の段落の途中に足す語の前の空白が抜ける（docx「students related」に「carefully」を足すと「studentscarefully related」）、全角の空白 1 つのすぐ後ろに足す文字を空白の前に置く（「図１　記述の例」に「生徒の」を足すと「図１生徒の　記述の例」。箇条の記号「◦　」の後ろも同じ）、全角・半角を直した文字のすぐ隣の docx の全角の空白は、0.28.0 で消さないようにした（PDF にない空白として消すのは半角の空白だけ。0.27 までは「図1　架空」→「図１架空」にしていた）。英文と和文がまじる位置で、足す文字のすぐ隣の全角・半角の句読点も決めきれない（0.20.0 と同じ）。直すときは、これらの形をテストに加え、0.21.0 より悪くしないことを確かめる。PDF の同じ行に 2 つの段落が並び、間の文字がどちらの段落の文字か決められないとき（文の終わりも全角の空白もないとき。前の段落の最後の直しと、前の段落の最後の削除と次の段落の書き出しの挿入は区別できない）は、両方の段落の最初・最後を直さない（13 章に出る）。英文の略語の「.」（「Vol. 3」「et al.」）の後ろに段落の最後に足された語句（「, pp. 45-58」）は、文の終わりの後ろの文字とみなして足さない（13 章に出る）。別の記事の PDF でも、docx と同じ引用文献（ページだけが違うものなど）があれば、その文献を別の記事の版に直す（レポートの冒頭に「別の記事の PDF ではないか確認」と出る。0.20.0 と同じ。記事の一部のページだけの PDF でも直せるように、何も直さないことにはしていない）。PDF の中で段落が分断されていると、13 章の最後の一覧（照合に使わなかった文字）に窓の中の図の中の文字が多く載る（害はない。段落ごとに行数と最初・最後の行にまとめると読みやすい）。照合の定数は、架空の例と本誌の出版版 PDF 5 本、Colab のテストデータ 3 組で決めたので、別の組版ソフトの PDF では試験運用で確かめる |
| テキストボックス・グループ図形の中の図 | 位置を機械的に決められない図表は AI に位置を指定させる（`docs/DESIGN.md` の 6.1。0.14.0。W1 からは、中身の組み合わせ〈`items`〉は読まず、変換ツールが `float_units` で組む）。`placements` は模擬回答でのみ確かめていて、実際の AI（どの会社のものも）ではまだ試していない。表で組んだ図（`fig` の中の `table-wrap`）は、利用者の判断でこのままとする（キャプションが「図1」なら問題ない。修正計画の決定事項 22）が、J-STAGE の画面でどう表示されるかは、試験登載で確認が必要。利用者の Colab での試験（0.20.0）で分かったことは、修正計画（`docs/FIX_PLAN.md`）の B3（0.22.0）で直した: 回答の `placements` を最初に書かせ、途中で切れた回答からも最後まで書かれた位置の指定を読む。AI でも位置を決められない図表はアンカー段落のすぐ後ろ（箇条書き・引用の途中なら、その終わり）、注などの本文の外の段落の後ろと答えた図表は本文の最後に仮に置く（本文の冒頭に置かない。仮に置いた図形の中身は、その外の要素と組にしない）。表のセルに画像とキャプションが並ぶ図形と、画像のない図キャプションの隣のキャプションのない表を、AI なしで図に組む（組み方が決まらないセルの図は、0.21.0 と同じく表のまま。組んだ図のキャプションは、ルート2 でも 0.21.0 と同じく表のセルとして扱い、直さない）。残る課題: 仮の位置は近い位置にすぎない（W8 からは、AI を使わなくても変換を止めず、手作業で XML の中で移させない。AI の仕上げは推奨の手順 `ai_finish`。図形の中身の XML の要素は `structure.float_targets` が図表の ID と、図形の中身から出した本文の段落・キャプションのない図で示す）。本文の画像に重ねたキャプションだけの図形を仮に置くと、本文の画像とは組にならない（同じ段落に結び付いた、画像だけの図形とキャプションだけの図形は組にする）。AI が `placements` を最初に書くかは、Claude・ChatGPT・Gemini・Sakana AI・チャットで試験運用のときに確かめる。本文の外（引用文献・注・付記・謝辞・英文の部分など）の段落に結び付いた図形は、0.25.0（修正計画の F の N7）で、その領域の段落にせず本文の最後に回し、図表の入った図形は位置を決められない図表（W8 からは AI を使わない設定でも止めず、本文の最後に置いて要確認 `float_end`）、文字だけのテキストボックスは囲み・注記の判定（下の行）にした（構造の組み立てを 2 回行う。`docs/DESIGN.md` の 6.1）。架空の docx（`sample_outside.docx`・`sample_b3_place.docx`）でのみ確かめていて、テストデータ1〜3 には本文の外に結び付いた図形がない。浮動配置でない（行内・VML の）テキストボックスで、キャプション・画像・表を含むものは、今までどおりその領域の段落になる（中の画像は出力漏れとして要対応。`docs/DESIGN.md` の 7 章） |
| テンプレートと違う書き方の注 | 0.15.0 で、Word の脚注機能・本文の大きさの「（注1）」・引用文献の後ろの注の節に対応（`docs/DESIGN.md` の 6 章）。番号の書き方が想定外の注（「※1」など）は AI に区切りを指定させる（`fn_start`）が、模擬回答でのみ確かめていて、実際の AI ではまだ試していない。補った見出し「注」と「1)」の番号が J-STAGE の画面でどう表示されるかも、試験登載で確認する |
| 画像を出力できない場所の画像・文字だけのテキストボックス（0.25.0） | 0.19.0 で、XML に入らなかった画像（引用文献の段落の画像など）を要対応として知らせる（`pipeline.lost_images()`）ようにした。文字だけのテキストボックスは、0.25.0（修正計画〈`docs/FIX_PLAN.md`〉の F の D1）で、囲み（本文の `<boxed-text>`）・図に重ねた注記（理由を付けて除外し、10 章の警告にだけ出す。本文の文字なら AI が placements の kind box で囲みに戻せる。暫定の判断）・決められないもの（除外して要確認）に分け（`docs/DESIGN.md` の 6.2）、0.19.0 からの暫定の知らせ（「テキストボックスの中の文字 N 段落を、XML に出力していません」）は、図表の入ったテキストボックス・グループ図形の中の、キャプションでない文字（出典など。今までどおり図の一部として除外）の要確認（`report._textbox_figure_text_action`。暫定の判断）に置き換えた。しきい値（決定事項 9(3)）は手元の実際の論文 3 本で確かめただけで（テストデータ3 の、本文の行内のグループ図形の中の文字だけのテキストボックス 28 件は、図の注記 27 件と空白だけ 1 件。資料の表のセルに結び付いた 3 件は範囲外で、今までどおり表のセルの中に出る。テストデータ1・2 のテキストボックス 10 件は、どれも図表の入った浮動配置の図形で、文字だけのテキストボックスではない）、本文に結び付いた文字だけの囲みの実例はまだなく、囲みの側のしきい値は架空の境界の例でしか確かめていない。試験運用で、要確認（決められないもの・位置を推定した囲み）の件数と、20 字未満の短い問題文の囲みが決められないものになって要確認が増えすぎないかを確かめる。AI の `placements` の kind box・label は模擬回答でのみ確かめていて、実際の AI ではまだ試していない。J-STAGE の画面での `<boxed-text>` の表示（枠で囲まれるか、中の `<list>`・`<disp-formula>` が崩れないか。マニュアルには中の `<p>` について「タグによっては表示が崩れる恐れ」とある。`docs/JSTAGE_NOTES.md`）は、試験登載で確かめる。囲みの文字は出版版 PDF と照合しない（ルート2 でも直さない。0.24.1 と同じ）。最初の章見出しの前に置いた図・表などは、今までどおり `<body>` の直下に出る（囲みだけは `<p>` で包む。J-STAGE で弾かれるかは確かめていない）。Word の文末脚注は 0.24.0（修正計画の E）で注として出力するようにした（下の行） |
| Word の文末脚注と、脚注・文末脚注の通し番号（0.24.0） | 修正計画の E（D4）で、Word の文末脚注を注として出し、脚注と文末脚注をまとめて本文で最初に参照される順の通し番号（「1)」）にした（決定事項 7。`docs/DESIGN.md` の 6 章）。架空の docx（`sample_structure.docx` など）でのみ確かめていて、文末脚注のある実際の原稿はまだない（テストデータ1〜3 には脚注も文末脚注もない）。J-STAGE の試験登載で、文末脚注から作った注と本文の「n)」の表示、記号を自分で付けた注（本文の記号は docx の文字のまま、注の一覧は「n)」）の表示を確かめる。記号を自分で付けた注の扱いは範囲外として残している（利用者に確かめる）。著者名の段落の中の脚注・文末脚注の参照は、番号を出さない（著者名の要素には上付きの文字を置けない。0.23.1 までは DTD 検証が不合格になっていた）。手で書いた注と Word の注が両方ある原稿は、番号が重なることを要確認で知らせるだけで、Word の注の番号を手で書いた注の後ろから続けるかは利用者に確かめる |
| 資料（付録）の見出し（0.24.0） | 修正計画の E（D3）で、「資料（授業プリント）」「【資料1】」「資料Ⅱ（ワークシート）」などの見出しを認識し、英文要旨の後ろの章・節・項見出しのスタイルの段落から資料を始めるようにした（決定事項 8(a)）。`RE_APPENDIX` に合う段落のうち、文の形のもの（「。」か「．」で終わる和文〈「（資料1）に示すように、…。」〉と、語・番号の後ろが英小文字の語で「.」などで終わる英文〈「(Appendix 1) lists ….」〉）は見出しにしない（点検で足した規則。`structure.appendix_sentence`。0.23.1 で見出しだった、括弧の中に「。」がある見出しや「Appendix 1 questionnaire」は見出しのまま。「資料1　授業プリント。」のように「。」で終わる見出しは文とみなす）。どちらの規則で始めた資料も、文とみなした段落も判断の一覧に記録する（文とみなした 2 つ目からの資料の見出しは前の資料につながり、要確認にはならないので、試験運用で 4 章の「資料の見出しにしなかった」の行が出たら確かめる）。英文要旨の中の和文と思われる段落は、移さずに要確認で知らせる（短い和文の行でも出るので、試験運用で出すぎないか確かめる）。引用文献の後ろに置いた資料（決定事項 8(b)）は、資料にせず要確認で知らせるだけにしている（本誌にその形の原稿があれば、資料として扱う規則〈修正計画の E の「扱うなら」〉に広げる）。0.39.0 で、テンプレートの 2026-12 の版の「資料見出し」スタイルのある段落は、引用文献などの後ろでも資料として出す（要確認 `app_place`。スタイルのない文字の形だけの見出しは今までどおり警告だけ）。本文の中・和文の冒頭・図形の中のスタイルの段落は資料にしない（`docs/DESIGN.md` の 6 章・7 章）。試験運用で、新しい版の原稿でスタイルが正しく付くか、図形の中・表のセルに付けた形がどのくらいあるかを確かめる |
| AI 依頼文の set_role（0.24.0） | 修正計画の E（N6・D3）で、set_role の可否を `ai_assist.set_role_problem` の 1 か所にまとめ、依頼文で必ず捨てられる set_role を勧めないようにした。資料の見出しの役割 `app_heading` と、資料の見出しへの `abstract`（英文要旨に戻す）・`p`（資料の中の段落にする。前に資料がなければ見出しのない資料。`abstract` で戻した後ろの、見出しでない段落への `p` は英文要旨のまま）も足した。どれも模擬回答でのみ確かめていて、実際の AI（少なくとも Claude）ではまだ試していない。試験運用で一度確かめる |
| アップロード用 ZIP の中身 | 修正計画（`docs/FIX_PLAN.md`）の C で、ZIP に入れるものを今回の XML・今回指定した PDF・出力できた画像だけにし（W1 からは、画像は作業する人が入れたもの。EMF/WMF を変換して置く `要変換/` はなくした）、作った ZIP を読み直して確かめる（`package.zip_problems`。メッセージ ID は記事アップロードメッセージ一覧から。`docs/JSTAGE_NOTES.md`）ようにした。新しい形の ZIP（前の変換の残りが入らないもの）が J-STAGE で受け付けられることは、試験運用で一度確かめる。Colab の「変換結果」の ZIP（出力フォルダ全体）には、記事フォルダに残った前の変換の残りが入りうる（手順 6 で変換し直したとき。実害は小さい） |
| 要対応・要確認の知らせ（0.23.1） | 修正計画（`docs/FIX_PLAN.md`）の D で、知らせを `report.actions()` の 1 か所にまとめた。コマンドラインの終了コードの意味が変わった（`--meta` がない・画像が足りない・手動モードで回答をまだ指定していない・図の本体が見つからない、なども 1。指定したファイル・フォルダがない、`--images` の画像を読めない、は 2）。手動モードの最初の実行（依頼文を作る段階）も決定事項 5(c) のとおり 1 にした（README に「失敗ではない」と明記）。スクリプトから呼ぶ人に紛らわしければ、コマンドラインだけ 0 にするかを利用者に相談する。別の記事の PDF の疑い（段落の半分以上が見つからない）は、出版社の実際の PDF でまだ試していないので要確認にとどめている。照合に使わなかった PDF の文字の要確認は、実際の出版版 PDF ではほぼ毎回出る（投稿受付日の行など）ので、試験運用で多すぎないかを確かめる |
| 読み取りの文字ポリシー（0.26.0） | 修正計画（`docs/FIX_PLAN.md`）の G で、段落記号の削除を承諾した状態として次の段落とつなぎ（D5）、文字スタイル・段落スタイル・既定の書式の隠し文字も隠し（U8）、表のセルの段落の中の改行の前に `<break/>` を補い（U3。題目・著者・所属・引用文献の改行は要確認で知らせる）、変更履歴で削除された文字のない表の行を読み飛ばす（N8）ようにした（`docs/DESIGN.md` の 4.1）。規則は LibreOffice で承諾・表示した結果と比べた暫定のもの（隠し文字は修正計画の規則のまま。LibreOffice と違う形は `docs/DESIGN.md` の 7 章）で、Word での確認を待っている: (1) `tests/fixtures/sample_reader.docx` を Word で開いて「すべての変更を反映」した後の段落のつながりとスタイル（特に、LibreOffice と違うコンテンツコントロール・カスタム XML の境目、段落記号の `w:moveFrom`、脚注の参照のある段落。書式の元の段落〈前の段落が空なら後ろ。画像だけの段落〉と番号の数え方）、(2) スタイルの隠し文字の表示（特に、修正計画の規則〈ECMA-376 の切り替え〉と LibreOffice の表示が違う 3 つの形: 偽を指定した派生の文字スタイルを隠す段落スタイルの段落で使ったラン〈本ツールは隠す。`sample_reader.docx` の節「スタイルの隠し文字」の「〔表示を指定した派生の文字スタイルでも隠れる文字〕」〉、既定の書式と段落スタイルの両方の `w:vanish`〈本ツールは打ち消し合って見える〉、`w:specVanish` だけのラン〈本ツールは隠す〉）、(3) 変更履歴で削除されたセル（`w:cellDel`）を承諾した後の表の形（LibreOffice は列ごと消す。本ツールはセルを出力して警告）、(4) 隠し文字の
ランの中のテキストボックス（行内・浮動配置）の文字が Word で隠れるか（本ツールは隠さずに出力する。隠し文字の中の画像は出力しない。
0.25.0 と同じ）。規則が Word と違っても不変性チェックでは見つからないので、スタイル・既定の書式で隠した文字・画像は要確認で知らせ
（`report._style_hidden_action`。利用者が Word で表示されないことを確かめ、表示されれば開発者に知らせる）、試験運用で件数と確かめた
結果を記録する。J-STAGE の試験登載で、表のセルの `<break/>`（改行の位置と、セルの中の段落の間。全文 XML 作成マニュアルの td・th の文字修飾の一覧にない）の表示と、アップロードのときのエラーの有無を確かめる（`docs/JSTAGE_NOTES.md`）。手元のテストデータ1〜3 には段落記号の削除・隠し文字・削除された行はなく、出力が変わるのはテストデータ3 のセルの `<break/>` と題目の改行の要確認だけ |
| 注・図表へのリンクの規則（0.27.0） | 修正計画（`docs/FIX_PLAN.md`）の H で、上付きの指数・単位（cm²・x²・s⁻¹）を注にリンクせず、論文ごとに注番号の書き方（「1)」の形か、番号だけの上付きか）を判定し（D2・決定事項 15）、語の中の「図1」「表1」（地図1・付表1・発表1回目など）を図・表にリンクしないようにした（M5・決定事項 16。`docs/DESIGN.md` の 6 章）。リンクしなかったものは、その番号の注・図表があれば判断の一覧（4 章）と AI 依頼文の「# 機械がリンクできなかった箇所」〈W8 の手順 15。前は「推定:」の行〉に載る（要対応・要確認にはしない。ただし 0.29.0 で、同じ種類のキャプションの番号が重なる・キャプションに枝番がある〈図1-1・図1-2、図2.1〉ときの参照は、誤ったリンクを出さないためリンクせず〈その番号の参照と、番号のすぐ後ろに枝番が続く「図1-2」。枝番のキャプションがない論文の「図1-2」は今までどおり範囲〉、判断の一覧と `ArticlePlan.float_unlinked` に記録して要確認 `float_ref` で知らせる。`linker.Linker.float_numbers`・`float_refs`、`report._float_ref_action`）。架空の docx（`sample_links.docx`・`sample_links_bare.docx`）でのみ確かめていて、テストデータ1〜3 には上付きの指数・単位も、番号だけの注も、語の中の図表番号もない（0.26.0 と出力が同じ）。試験運用で、指数の多い論文の記録の件数（上限は置いていない）、番号だけの注の論文、「1)」の注と番号だけの注が混ざった論文、実際の AI（Claude）が記録から `link_note`・`link_figure` を提案するかを確かめる。番号だけの論文で英字・数字の直後の注番号（「Piaget¹」）は指数とみなしてリンクしない、表のセルの中の表の注の印（上付きの「1)」）が 1 つあると番号だけの論文も「1)」の書き方とみなす（セルを判定に数えるかは暫定）、キャプションの番号の直後の上付きの数字（「図1²　…」）は図の番号の一部として読む（structure.py。0.26.0 から。structure.py を触る回で直す）など、残る形は `docs/DESIGN.md` の 7 章（図・表の番号の直後の上付き〈「図1¹」〉は指数とみなさない）。ルート2 で、番号だけの注の docx を「1)」の形の出版版 PDF に合わせるとき、注番号のある段落のうち 1 つでも直さない段落（PDF に見つからない段落・表のセル）があると、直しがすべて止まる（注と関係のない誤字の直しも。要確認 pdf_unfixed。0.26.0 は直していた。`docs/DESIGN.md` の 4.4）。H では pdfdocx.py に触らないので、B2.1 の後に、直した docx の読み直しと最後の変換で元の docx の書き方の判定を使うように直す（修正計画の H の「残る限界」。利用者に、この形の原稿がどのくらいあるかを確かめる）。「1)」の書き方の論文の番号だけの上付きの数字を 1 件ずつ記録すること（決定事項 15 の「段落ごとに 1 行」は明らかな指数だけ）と、論文の書き方の判定に、上付きの文字だけで「1)」「注1」の形になった注番号だけを数えること（上付きの「1」＋本文の「)」は、文の括弧のこともあるので数えない）は暫定。漢字 1 字の後の正しい参照（「上図1」「同図2」「右図1」「本表1」）もリンクしない（決定事項 16）ので、試験運用で実際の論文での頻度を見る。英文 1 語の著者名は、10 章の警告で知らせる（決定事項 17 で AI 依頼文にも載せていたが、AI の姓と名の答えは和文の氏名にしか使えないので、W8 の手順 15 から載せない。C043） |
| ルート2 の主軸の変更と補完の確かめ（0.28.0） | 修正計画（`docs/FIX_PLAN.md`）の J で、ルート2 を「docx から作り、出版版 PDF で補う」に改めた（違いを (A) 組版の違い・(B) 校正の直し・(C) 決められない違いに分け、(A) は PDF に合わせて要確認にしない。`docs/DESIGN.md` の 4.4）。補った docx が元の docx から (A) と報告した (B) 以外に変わっていないことを、照合・直しとは別の実装で確かめる（`fidelity.verify_supplement`）。試験運用で確かめること: 本誌の出版版 PDF 5 本とテストデータ1〜3 で、補完の確かめが偽の不合格にならないか（変更履歴の単位の中で (B) の文字列が `Fix` と違う並びになる形）、実測で出ていない字形（波線・中点・三点リーダなど）が (B) として 13.1 に出る量、英文の著者名・所属の照合の誤検出。補完の確かめの速さ（照合全体の 1.05 倍以内を目安）も測る |
| 出版版 PDF との照合の見直し（W2〜W5。0.34.0 の予定。版は監督が上げる） | 違いを 4 つの区分に分け（`pdfmatch.grade`）、docx に直すのは表記の違い（区分 (1)）だけにした（内容の違いは書き込まない。`pdfdocx.hold`）。知らせは `pdf_mismatch` 1 つ、`meta_pdf`（書誌情報）、別の論文のファイルでの中止（`WrongPaperError`）。作り方の選択をやめ、PDF があれば合わせる（`--route docx` だけが合わせない）。巻・号・ページ・日付は PDF から読んで入力欄に先に入れる（`pdfbiblio.py`）。レポートは 14 章をなくして冒頭に「することの一覧」を置いた。0.28.0 の「(B) を補う」「補った校正の直し」は廃止（設計と実装の記録は `docs/fix_plan_release/units/W2.md`） |
| 2026-11 の点検で見つけた問題 | `docs/REVIEW_2026-11.md`。S1（すぐ直す）6 件のうち、K1（後付けの見出しが同じ種類で 2 つあると先の見出し・節が落ちる）と K2（所属だけの段落・行が続くと所属が落ちる）は、0.31.0 で検出して変換を中止するようにした（2026-11-06 の判断。段落 ID・抜粋・Word での直し方を表示し、終了コード 2。英文要旨の見出しが 2 つある形も同じ。2026-11-04 の「変換の前に人の手で弾く」判断は置き換えた）。P1・P2・A1・A2 と S2 の 14 件は 0.29.0 で直した（直し方は同文書の「対応の記録」）。0.29.0 の最後の点検で見つかり、修正と再点検の上限 3 回に達したため直していなかった 3 件と小さいもの 6 件（レポートの docx の抜粋にタグに見える文字が Colab の全文表示で消える、AI がリンクを付けた参照を `float_unlinked` から除く一致が位置を見ない、`fn_guess` の助言の注意が付く条件、画面ごとの文の細かい食い違い）も、0.29.0 のまま直した（同文書の「0.29.0 の最後の点検の指摘の直し方」）。S3 のうち K10・R6・A9・A10・O3・O5 と、別の AI の点検の指摘 1・3・4・5・6（sanitize の同じ出力先、トリミングした画像、1 画面版の入力の混ざり、
表の縦結合、表のセルの自動番号）は 0.30.0 で直した（`docs/FIX_PLAN_2026-11.md`）。K7（注の節の中の表）・K12（英文の部分の位置を決められない除外に知らせがない）・O7（ルート2 で中止しても補った docx が残る）と別の AI の点検の指摘 2・10 は 0.31.0 で直した。残りの S3・S4 は未対応（件数は同文書の「対応の記録」）。試験運用で確かめること: 枝番つきのキャプションの原稿での `float_ref` の件数と、利用者が手でリンクを付けるか、表の注の見出し「注」の原稿での `fn_guess`（戻した・注の節にしたの両方）の判断が合っているか、付記・謝辞・資料の自動番号の段落（`<list>`・`jx:gen`）の J-STAGE での表示、0.30.0 で出すようにした自動番号（後付け・英文要旨の見出しの `<title>` の先頭の番号、図・表のキャプションの `<label>` の番号）と飛ばしたグリッドを埋めた空のセルの J-STAGE での表示、切り取った画像の位置、0.31.0 で出すようにした注の節の中の表（`<fn><p><table-wrap>`）の J-STAGE での表示。直す順番の案は同文書の最後 |
| 正式リリース | 試験運用で問題がなければ、版を 1.0.0 にする |
