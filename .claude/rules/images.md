---
paths:
  - "src/jasme_jats/images.py"
  - "src/jasme_jats/imagelist.py"
  - "src/jasme_jats/package.py"
  - "src/jasme_jats/article.py"
  - "src/jasme_jats/structure.py"
  - "src/jasme_jats/pipeline.py"
  - "tests/test_image*.py"
  - "tests/test_lost_images.py"
  - "tests/test_slots.py"
  - "tests/test_table_images.py"
---

# 図・表の画像とアップロード用 ZIP

- 図・表の画像は作業する人が用意する。ツールは docx の中の画像を書き出さない（変換・切り取りもしない。AI にも渡さない）。XML には画像の置き場所
  （`article.ImageSlot`。図キャプション 1 つに 1 枚、キャプションのない画像は docx の画像の位置ごとに 1 枚。表で組んだ図は例外で、表を文字で出す）だけを書き、
  名前は図番号から決める（`Classifier.assign_slots`）。入れた画像は中身を変えずに入れ（`images.check_user_image`。`pipeline.add_images`）、変換し直したときは
  同じ図だと確かめられた画像だけ入れ直し（`pipeline.kept_images`・`reapply_images`。別の図の画像を入れない。記事識別子は号を含まないので、号も比べる）、XML は
  `package.apply_images()` の 1 か所で作り直す（置き場所をすべて書いた XML は `Result.xml_base`）。不変性チェックは文字しか見ないので、
  置き場所を作れなかった画像は `pipeline.lost_images()` が検出し、要対応として知らせる。
- アップロード用 ZIP に入れるものは `package.upload_entries()` だけで決め（この記事の XML・今回の PDF・作業する人が入れた画像）、`package.zip_problems()` で読み直して確かめる。
  入れなかったファイルはレポートの 10 章で知らせる（`Result.not_zipped`）。
