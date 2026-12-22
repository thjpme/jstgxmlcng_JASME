---
paths:
  - "src/jasme_jats/report.py"
  - "src/jasme_jats/pipeline.py"
  - "src/jasme_jats/cli.py"
  - "src/jasme_jats/colab.py"
  - "src/jasme_jats/app.py"
  - "src/jasme_jats/frontcheck.py"
  - "tools/make_notebook.py"
  - "tests/test_steps.py"
  - "tests/test_meta_dates.py"
  - "tests/test_app.py"
  - "tests/test_colab.py"
---

# 利用者への知らせと終了コード

- 利用者に知らせること（要対応・要確認）と、毎回の手順（`report.STEP`。必須と推奨の別を持つ。図の画像を入れるのは必須、AI の仕上げは推奨）は
  `report.actions()` に `Action` を足すだけで、レポートの冒頭（することの一覧と囲み）・Colab の枠（要対応は赤、要確認は黄、手順は青）・コマンドラインの標準エラーに出る
  （個別の表示を render・colab・cli・app・make_notebook.py に足さない。画面の操作は手順番号や欄の名前を直接書かず、目印 `report.step()` で書く）。
  コマンドラインの終了コードは、0 が要対応も残っている必須の手順もなし、1 がどちらかあり（`Result.needs_action`。`report.blocking()`）、2 が中止（別の論文のファイルなど）。
  推奨の手順は、残っていても失敗しても終了コードに数えない。
  することの一覧の行の頭の印（必須・推奨・要対応・要確認）は `report.checklist_line` の 1 か所で付ける（各 `Action` の文に手で書かない）。
  発行日・受付日・受理日は必須の入力で、空のまま変換すると要対応 `meta_dates` で知らせる（変換は止めない）。
