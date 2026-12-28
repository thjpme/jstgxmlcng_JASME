"""「資料見出し」スタイル（役割 app_title。テンプレートの 2026-12 の版。0.39.0）の資料。

- 英文要旨の後ろでは、文字が「資料」などで始まらなくても、スタイルの段落から資料を始める（判断の一覧に「推定した」と記録しない。
  文の形の判定もしない）。最初の行のセルにスタイルの段落がある表からも、見出しのない資料を始める（セルの文字は表の中のまま）。
- 引用文献などの後ろでは資料として出し（plan.apps に docx の順で合流）、位置がテンプレートと違うことを要確認 app_place で知らせる。
- 本文の中では資料にせず本文の段落として出し、和文の冒頭では位置を決められない除外、図形の中では資料の始まりにしない（どれも文字は
  XML に出るか、理由付きで除外に記録される）。
- AI の回答では、スタイルで決まった資料の見出しを取り消せない・変えられない。
- docx に「資料見出し」スタイルがあるのに資料の見出しを推定で始めたときは、要確認 style_check にスタイルを付ける提案を載せる。
架空の docx（make_fixtures.make_app_style）と、学会のテンプレートの 2026-12 の版（tests/fixtures/JASME_template_20261228.docx）で確かめる。
テンプレートの 2026-12 の版そのものの変換（資料・注。0.39.1）もここで確かめる: 「注本文」スタイルは番号を手で打つ形（旧テンプレートと
同じ。違いはインデントと基準スタイルだけ）で、番号の後ろに空白がない「1)注の…」も空白のある「2) …」も注の始まりになる。
"""
import pytest
from lxml import etree

import answers
import make_fixtures as mf
from conftest import APP_STYLE, FIXTURES, TEMPLATE, TEMPLATE_NEW
from jasme_jats import ai_assist
from jasme_jats.pipeline import Options, convert
from jasme_jats.report import APP_BOTH_TITLE, APP_PLACE_TITLE, APP_SHAPE_TITLE, TO_CHECK, actions
from jasme_jats.structure import APP_TITLE, FRONT_OTHER_EXCLUDED, classify

S, para = mf.S, mf.para
A = mf.APP_STYLE_ID
APP_DOC = APP_STYLE


def _convert(path, meta, journal, out, **kw):
    return convert(path, meta, journal, Options(out_dir=out, **kw))


def _src(plan, text):
    return next(s for s, p in plan.paras.items() if p.text_only().strip() == text)


def _xml(res):
    return etree.parse(str(res.xml_path)).getroot()


def _apps(res):
    """XML の資料ごとの (見出しの文字, 中の文字)。"""
    return [("".join(a.find("title").itertext()), "".join(t for c in a if c.tag != "title" for t in c.itertext()))
            for a in _xml(res).iter("app")]


def _act(res, key):
    return next((a for a in actions(res) if a.key == key), None)


def _ok(res):
    assert res.fidelity.ok and res.fidelity.final_ok
    assert res.dtd_valid, res.dtd_errors
    assert not res.jstage_issues


# ----------------------------------------------------------------------------- 設定
def test_style_maps_to_its_own_role(journal):
    """jasme.toml の「資料見出し」は役割 app_title。AI の区切りの指定の役割 app_heading とは別の名前（AI は指定できない）。"""
    assert journal.styles["資料見出し"] == APP_TITLE == "app_title"
    assert APP_TITLE not in ai_assist.ROLES and "app_heading" in ai_assist.ROLES


def test_based_on_style_is_followed(journal, tmp_path):
    """「資料見出し」を基準にしたスタイル（著者が作った派生のスタイル）も、基準をたどって資料の見出しになる（ほかの役割と同じ照合）。"""
    child = (f'<w:style w:type="paragraph" w:customStyle="1" w:styleId="appChild"><w:name w:val="私の資料見出し"/>'
             f'<w:basedOn w:val="{A}"/></w:style>')
    path = mf.make_app_style(tmp_path / "child.docx", refs=[], appendix=[para("appChild", "付表　架空の一覧"),
                                                                        para(S["body"], "架空の一覧の中身。")], styles=[child])
    from jasme_jats.docx_reader import read_docx
    plan = classify(read_docx(path), journal)
    assert [a.title.text_only() for a in plan.apps] == ["付表　架空の一覧"]
    assert plan.apps[0].styled and plan.app_style_titles == [plan.apps[0].title.src]


# ----------------------------------------------------------------------------- 新しいテンプレート
def test_new_template_appendices_by_style(meta, journal, tmp_path):
    """テンプレートの 2026-12 の版そのもの: 「資料見出し」スタイルの資料 1・2 が app として出て、資料の見出しを推定した記録
    （「資料の見出しとした」）がない。スタイルを付ける提案も、位置の要確認も出ない。"""
    res = _convert(TEMPLATE_NEW, meta, journal, tmp_path)
    plan = res.plan
    assert [t for t, _ in _apps(res)] == ["資料1　テンプレート登載のスタイル一覧", "資料2　引用および参考文献のリストの記載例"]
    assert all(a.styled and not a.place for a in plan.apps)
    assert plan.app_style == "資料見出し"
    assert not [d for d in plan.decisions if "資料の見出しとした" in d.message]
    assert not [s for s in plan.style_suspects if s.kind == "app_style"]
    assert _act(res, "app_place") is None
    assert res.fidelity.ok and res.dtd_valid


def test_old_template_unchanged_rules(meta, journal, tmp_path):
    """旧テンプレート（「資料見出し」スタイルのない docx）では、文字の形から資料を始めても、スタイルを付ける提案を出さない
    （知らせを増やさない）。"""
    from conftest import STRUCTURE
    res = _convert(STRUCTURE, meta, journal, tmp_path)
    assert res.plan.apps and res.plan.app_style == ""
    assert [d for d in res.plan.decisions if "資料の見出しとした" in d.message]
    assert not [s for s in res.plan.style_suspects if s.kind == "app_style"]
    assert not res.plan.app_style_titles
    from jasme_jats.docx_reader import read_docx
    assert "資料見出し" not in {s.name for s in read_docx(TEMPLATE).styles.values()}


def _fn_group(res) -> bytes:
    return etree.tostring(_xml(res).find(".//fn-group"), encoding="utf-8")


def test_new_template_notes(meta, journal, tmp_path):
    """テンプレートの 2026-12 の版そのものの注（0.39.1）: 「注本文」スタイルに自動番号はなく（番号は手で打つ）、「注本文」の 2 段落
    「1) …」「2) …」がそれぞれ注 fn1・fn2 になり、本文の上付きの「1)」「2)」から fn1・fn2 にリンクされる。注の要確認は出ない。"""
    from jasme_jats.docx_reader import read_docx
    doc = read_docx(TEMPLATE_NEW)
    fn_style = next(sid for sid, st in doc.styles.items() if st.name == "注本文")
    assert doc.styles[fn_style].num is None and journal.styles["注本文"] == "fn"
    res = _convert(TEMPLATE_NEW, meta, journal, tmp_path)
    plan = res.plan
    assert [(f.fid, f.number, [(q.style_name, q.text_only()[:9]) for q in f.paras]) for f in plan.fns] == [
        ("fn1", 1, [("注本文", "1) 上付き記号に")]), ("fn2", 2, [("注本文", "2) 注の内容は「")])]
    assert all(not q.autonum for f in plan.fns for q in f.paras)
    fns = _xml(res).findall(".//fn-group/fn")
    assert [(f.get("id"), "".join(f.find("p").itertext())[:9], len(f.findall("p"))) for f in fns] == [
        ("fn1", "1) 上付き記号に", 1), ("fn2", "2) 注の内容は「", 1)]
    xrefs = [(x.get("rid"), "".join(x.itertext())) for x in _xml(res).iter("xref") if x.get("ref-type") == "fn"]
    assert xrefs == [("fn1", "1)"), ("fn2", "2)")]
    assert _act(res, "note_unlinked") is None and _act(res, "note_overlap") is None
    assert res.fidelity.ok and res.fidelity.final_ok and res.dtd_valid


def test_note_marks_with_and_without_space(meta, journal, tmp_path):
    """手で打った注の番号は、後ろに空白がない「1)注…」でも空白のある「2) …」でも注の始まりになり、本文の上付きの「1)」「2)」から
    リンクされる（テンプレートの 2026-12 の版の作りかけの見本にあった 2 つの形）。"""
    def body(b):
        return [para(S["sec1"], "１．はじめに"), para(S["body"], "本文の文である", mf.run("1)", sup=True), "。次の文である",
                                                        mf.run("2)", sup=True), "。"),
                para(S["fn_head"], "注"), para(S["fn_body"], "1)空白のない番号の注。"), para(S["fn_body"], "2) 空白のある番号の注。")]
    path = tmp_path / "marks.docx"
    mf.make_article(path, "注の番号の検証用文書", body)
    res = _convert(path, meta, journal, tmp_path / "o")
    _ok(res)
    assert [(f.fid, f.number) for f in res.plan.fns] == [("fn1", 1), ("fn2", 2)]
    xrefs = [(x.get("rid"), "".join(x.itertext())) for x in _xml(res).iter("xref") if x.get("ref-type") == "fn"]
    assert xrefs == [("fn1", "1)"), ("fn2", "2)")]
    assert _act(res, "note_unlinked") is None


def test_new_and_old_template_notes_are_read_alike(meta, journal, tmp_path):
    """テンプレートの 2026-12 の版と旧版（20261009）の「注本文」の違いは、インデント・基準スタイル（本文 / 標準）・文字の書式だけで、
    注の読み取りは変わらない: 同じ文字の注を旧版の「注本文」で書いた docx の注の一覧（fn-group）は、新しい版のものと同じ XML になる。"""
    new = _convert(TEMPLATE_NEW, meta, journal, tmp_path / "new")
    paras = [q for f in new.plan.fns for q in f.paras]
    assert [q.style_name for q in paras] == ["注本文", "注本文"]

    def body(b):
        return [para(S["sec1"], "１．はじめに"),
                para(S["body"], "本文の文である", mf.run("1)", sup=True), "。次の文である", mf.run("2)", sup=True), "。"),
                para(S["fn_head"], "注")] + [para(S["fn_body"], *[mf.run(a.text, sup="sup" in a.fmt) for a in q.atoms]) for q in paras]
    path = tmp_path / "old.docx"
    mf.make_article(path, "注の読み取りの比べ", body)
    old = _convert(path, meta, journal, tmp_path / "old")
    _ok(old)
    assert _fn_group(old) == _fn_group(new)


# ----------------------------------------------------------------------------- 見本（sample_app_style.docx）
def test_sample_app_style(meta, journal, tmp_path):
    res = _convert(APP_DOC, meta, journal, tmp_path)
    plan = res.plan
    _ok(res)
    apps = _apps(res)
    # 引用文献の後ろの資料 A（docx の順で最初）・英文要旨の後ろの「ワークシート」・文字の形の「資料2」・表から始めた資料
    assert [t for t, _ in apps] == ["資料A　架空の授業記録", "ワークシート", "資料2　架空の調査票", ""]
    a, ws, two, tab = plan.apps
    assert (a.styled, a.place) == (True, "refs") and (ws.styled, ws.place) == (True, "") and not two.styled
    assert tab.styled and tab.title is None and tab.place == ""
    # 引用文献の後ろの資料の中: 表・図キャプションの図（画像の置き場所あり）・段落。引用文献には入らない
    assert len(plan.refs) == 1
    assert "架空の発話" in apps[0][1] and "授業の記録は以上である。" in apps[0][1]
    fig = _xml(res).find(".//app/fig")
    assert fig is not None and "".join(fig.find("caption").itertext()) == "図1　架空の板書"
    assert plan.region[_src(plan, "授業の記録は以上である。")] == "app"
    # 表から始めた資料: 見出しは空で、セルの文字は表の中
    assert "参考資料3：架空の回答者数" in apps[3][1]
    cell = _src(plan, "参考資料3：架空の回答者数")
    assert cell in plan.app_style_titles
    # スタイルの資料は推定の記録をしない。文字の形で始めた「資料2」は記録し、スタイルを付ける提案を出す
    ws_src = ws.title.src
    assert not [d for d in plan.decisions if d.src == ws_src and "資料" in d.message]
    assert [d for d in plan.decisions if d.src == two.title.src and "資料の見出しとした" in d.message]
    sus = [s for s in plan.style_suspects if s.kind == "app_style"]
    assert [s.src for s in sus] == [two.title.src] and "「資料見出し」" in sus[0].how
    assert sus[0].detail.startswith("この段落は「資料見出し」スタイルではないので")
    # 位置の要確認（資料として出したこと・Word での直し方）
    act = _act(res, "app_place")
    assert act.level == TO_CHECK and act.box_title == APP_PLACE_TITLE + "（要確認）"
    assert "XML に資料（付録）として出しています" in act.box_detail and "このままでも登載できます" in act.box_detail
    assert "英文要旨（英文要約）の後ろへ移して" in act.box_detail


def test_back_app_ends_at_back_heading(meta, journal, tmp_path):
    """引用文献の後ろの資料は、後付けの見出しのスタイル（ここでは「注見出し」）で終わる。文字だけの「注」では終わらない。"""
    refs = [para(A, "授業プリント"), para(S["body"], "注"), para(S["body"], "架空のプリントの問い。"),
            para(S["fn_head"], "注"), para(S["body"], "1) 架空の注である。")]
    res = _convert(mf.make_app_style(tmp_path / "end.docx", refs=refs, appendix=[]), meta, journal, tmp_path / "o")
    plan = res.plan
    _ok(res)
    assert len(plan.apps) == 1 and plan.apps[0].place == "refs"
    assert _apps(res)[0] == ("授業プリント", "注架空のプリントの問い。")
    assert len(plan.fns) == 1 and plan.fns[0].paras[0].text_only() == "1) 架空の注である。"


def test_fn_guess_closed_by_app(meta, journal, tmp_path):
    """文字から推定した「注」の節の後ろの「資料見出し」スタイルの段落は資料を始め、資料の中の見出しのスタイルの段落で、注の節と
    資料を本文に戻さない。"""
    body = [para(S["sec1"], "１．はじめに"), para(S["body"], "本文である（試験, 2024）。"), para(S["body"], "注"),
            para(S["body"], "1) 架空の注である。"), para(A, "ワークシートA"), para(S["sec2"], "(1) 架空の問い"),
            para(S["body"], "問いの本文。")]
    res = _convert(mf.make_app_style(tmp_path / "fn.docx", body=body, refs=[], appendix=[]), meta, journal, tmp_path / "o")
    plan = res.plan
    _ok(res)
    assert [t for t, _ in _apps(res)] == ["ワークシートA"] and plan.apps[0].place == "fn"
    assert "(1) 架空の問い" in _apps(res)[0][1]
    assert not [c for c in plan.fn_guess_checks if c[1] == "returned"]
    assert len(plan.fns) == 1


def test_body_style_paragraph_stays_body(meta, journal, tmp_path):
    """本文の中の「資料見出し」スタイルの段落（と、最初の行のセルにそのスタイルの段落がある本文の表）は、資料にせず本文のまま出し、
    要確認 app_place で知らせる（本文の中では資料の終わりを決められないため）。"""
    body = [para(S["sec1"], "１．はじめに"), para(S["body"], "本文である（試験, 2024）。"),
            para(A, "資料B　本文の中の見出し"), para(S["body"], "資料の中身かもしれない段落。"),
            mf.app_table(para(A, "参考資料C：本文の中の表")), para(S["sec1"], "２．おわりに"), para(S["body"], "おわりの本文。")]
    res = _convert(mf.make_app_style(tmp_path / "body.docx", body=body, refs=[], appendix=[]), meta, journal, tmp_path / "o")
    plan = res.plan
    _ok(res)
    assert not plan.apps
    head = _src(plan, "資料B　本文の中の見出し")
    cell = _src(plan, "参考資料C：本文の中の表")
    assert plan.region[head] == "body" and plan.paras[head].role == "p"
    assert plan.app_misplaced == {head: "body", cell: "body"}
    body_text = "".join(_xml(res).find("body").itertext())
    assert "資料B　本文の中の見出し" in body_text and "２．おわりに" in body_text
    act = _act(res, "app_place")
    assert act.level == TO_CHECK and "本文のまま XML に出しています" in act.box_detail
    assert "資料ごと英文要旨（英文要約）の後ろへ移して" in act.box_detail and "本文のスタイルに直して" in act.box_detail
    assert [d for d in plan.decisions if d.src == cell and "資料にせず" in d.message]
    assert [d for d in plan.decisions if d.src == head and "資料にせず" in d.message]


def test_front_ja_style_paragraph_excluded(meta, journal, tmp_path):
    """和文の冒頭の「資料見出し」スタイルの段落は、冒頭を本文に切り替えず（著者表を守る）、位置を決められない除外に理由付きで記録する
    （要確認 excluded_unsure。app_place には載せない）。"""
    path = mf.make_app_style(tmp_path / "front.docx", front=[para(A, "資料D　冒頭の見出し")], refs=[], appendix=[])
    res = _convert(path, meta, journal, tmp_path / "o")
    plan = res.plan
    _ok(res)
    src = _src(plan, "資料D　冒頭の見出し")
    assert {e.src: e.reason for e in plan.exclusions}[src] == FRONT_OTHER_EXCLUDED
    assert plan.authors and plan.authors[0].name_ja is not None
    assert _act(res, "excluded_unsure") is not None and _act(res, "app_place") is None


def test_style_in_shape_not_app(meta, journal, tmp_path):
    """図形（浮動配置のテキストボックス）の中の「資料見出し」スタイルの段落は、資料の始まりにしない（図形の中身は今までどおり）。
    要確認 app_place で、見出しを図形の外の段落にするよう知らせる。"""
    box = mf.textbox(para(A, "資料：図形の中の見出し"), 401, cx=3000000, cy=400000)
    appendix = [para(S["body"], box), para(S["body"], "英文要旨の続きの段落。")]
    res = _convert(mf.make_app_style(tmp_path / "shape.docx", refs=[], appendix=appendix), meta, journal, tmp_path / "o")
    plan = res.plan
    assert res.fidelity.ok and res.dtd_valid
    src = _src(plan, "資料：図形の中の見出し")
    assert plan.app_in_shape == [src]
    assert not plan.apps and not plan.app_style_titles
    act = _act(res, "app_place")
    assert act.box_title == APP_SHAPE_TITLE + "（要確認）" and "図形の外" in act.box_detail


def test_both_titles(meta, journal, tmp_path):
    """位置の違う資料と図形の中の段落の両方があるときの見出し。"""
    box = mf.textbox(para(A, "資料：図形の中"), 402, cx=3000000, cy=400000)
    res = _convert(mf.make_app_style(tmp_path / "both.docx", appendix=[para(S["body"], box)]), meta, journal, tmp_path / "o")
    assert _act(res, "app_place").box_title == APP_BOTH_TITLE + "（要確認）"


def test_abstract_ja_advice_names_style(meta, journal, tmp_path):
    """新しいテンプレートの docx では、英文要旨の中の和文の段落の案内が「資料見出し」スタイルを付けることになる。"""
    path = mf.make_app_style(tmp_path / "ja.docx", refs=[], appendix=[],
                             abstract=["This is a fictional abstract.", "これは英文要旨に入った資料の和文の段落である。"])
    res = _convert(path, meta, journal, tmp_path / "o")
    act = _act(res, "abstract_ja")
    assert "「資料見出し」スタイル" in act.box_detail and "章・節・項見出し" not in act.box_detail


# ----------------------------------------------------------------------------- AI
def _manual(path, bounds, meta, journal, out):
    resp = answers.answer(boundaries=bounds, docx=path)
    return convert(path, meta, journal, Options(out_dir=out, ai_mode="manual", ai_response=resp))


def test_ai_cannot_change_style_apps(meta, journal, tmp_path):
    """スタイルで決まった資料の見出しを、AI の回答では取り消せない・変えられない。引用文献の後ろの資料の中にも区切りを指定できない。
    スタイルの資料の後ろの、文字の形で始めた資料を英文要旨の続きにすることもできない（前の資料の本文にはできる）。"""
    base = _convert(APP_DOC, meta, journal, tmp_path / "base")
    plan = base.plan
    ws, two = plan.apps[1].title.src, plan.apps[2].title.src
    inside = _src(plan, "授業の記録は以上である。")
    after = _src(plan, "架空のワークシートの問い。")
    res = _manual(APP_DOC, [(ws, "英文要旨の続き"), (plan.apps[0].title.src, "資料の本文"), (inside, "資料の見出し"),
                            (after, "英文要旨の続き"), (two, "英文要旨の続き")], meta, journal, tmp_path / "ai")
    why = {op["src"]: w for op, w in res.ai.rejected if op.get("op") == "boundary"}
    assert why[ws] == ai_assist.STYLE_APP_WHY and why[plan.apps[0].title.src] == ai_assist.STYLE_APP_WHY
    assert why[inside] == ai_assist.OUTSIDE_APP_WHY
    assert why[after] == ai_assist.BOUNDARY_PLACE_WHY.format(kind="英文要旨の続き")
    assert why[two] == ai_assist.AFTER_STYLE_APP_WHY
    assert not res.ai.boundaries
    assert _apps(res) == _apps(base)
    # 同じ判断（スタイルの見出しを資料の見出しに）は、変えるものがない
    res2 = _manual(APP_DOC, [(ws, "資料の見出し"), (two, "資料の本文")], meta, journal, tmp_path / "ai2")
    why2 = {op["src"]: w for op, w in res2.ai.rejected if op.get("op") == "boundary"}
    assert why2[ws] == ai_assist.SAME_ROLE_WHY
    assert [b.src for b in res2.ai.boundaries] == [two]           # 文字の形で始めた資料は、前のスタイルの資料の本文にできる
    assert [t for t, _ in _apps(res2)] == ["資料A　架空の授業記録", "ワークシート", ""]
    assert "資料2　架空の調査票" in _apps(res2)[1][1]


def test_ai_request_marks_style_apps(journal):
    """依頼文: スタイルの資料の見出しの前に「変えられません」の行、引用文献の後ろの資料は「## 付記・謝辞・後付けの見出し」の節、
    資料の始まりの説明に変えられないことを添える。"""
    req, plan = answers.request_of(APP_DOC, journal)
    lines = req.data.splitlines()
    assert ai_assist.APP_STYLE_START_TEXT in lines and ai_assist.APP_START_TEXT in lines
    k = lines.index(ai_assist.APP_STYLE_START_TEXT)
    assert lines[k + 1].endswith("資料A　架空の授業記録")
    assert lines.index(ai_assist.BACK_HEADING) < k < lines.index(ai_assist.EN_HEADING)
    assert ai_assist.APPS_STYLED_TEXT in req.instructions
    assert ai_assist.outside_app_srcs(plan) >= {plan.apps[0].title.src, _src(plan, "授業の記録は以上である。")}
    # 新しいテンプレートの見本（資料はすべてスタイル）でも、旧テンプレートの docx では説明を添えない
    req_old, _ = answers.request_of(FIXTURES / "sample_structure.docx", journal)
    assert ai_assist.APPS_STYLED_TEXT not in req_old.instructions


def test_back_table_starts_app(meta, journal, tmp_path):
    """引用文献の後ろの、最初の行のセルが「資料見出し」スタイルの表も、その表から見出しのない資料を始める（セルの文字は表の中。
    引用文献の 1 件にしない）。"""
    refs = [mf.app_table(para(A, "参考資料E：架空の表")), para(S["body"], "表の後ろの段落。")]
    res = _convert(mf.make_app_style(tmp_path / "bt.docx", refs=refs, appendix=[]), meta, journal, tmp_path / "o")
    plan = res.plan
    _ok(res)
    assert len(plan.apps) == 1 and plan.apps[0].title is None and plan.apps[0].place == "refs" and plan.apps[0].styled
    assert len(plan.refs) == 1
    assert _apps(res)[0][0] == "" and "参考資料E：架空の表" in _apps(res)[0][1] and "表の後ろの段落。" in _apps(res)[0][1]
    assert _src(plan, "参考資料E：架空の表") in plan.app_misplaced


# ----------------------------------------------------------------------------- 点検 1 回目の指摘（M1・S1〜S6）
def _image_doc(path, where):
    """文字のない（画像だけの）「資料見出し」スタイルの段落を、英文要旨の後ろ（where="en"）か引用文献の後ろ（"back"）に置いた docx。"""
    b = mf.Builder()
    b.styles_extra.append(mf.APP_STYLE)
    rid = b.add_image("x.png", mf.png_bytes("Img", size=(400, 200)))
    parts = [para(A, mf.drawing(rid, 1800000, 900000, 331)), para(S["body"], "画像の後ろの段落。")]
    out = mf.front_ja(b, "画像だけの見出しの点検", "―架空―", [("架空大学", "試験　六郎")])
    out += [para(S["sec1"], "１．はじめに"), para(S["body"], "本文（試験, 2024）。")]
    out += [para(S["ref_head"], "引用および参考文献"), para(S["ref"], "試験六郎（2024）．「小さな論文」．『架空誌』，第5巻，pp.9-10．")]
    out += parts if where == "back" else []
    out += mf.front_en(b, "Title", "Sub", [("Rokuro SHIKEN", "Fictional University")], ["This is a fictional abstract."])
    out += mf.tail(b, appendix=parts if where == "en" else None)
    b.save(path, out)
    return path


@pytest.mark.parametrize("where", ["en", "back"])
def test_image_only_style_paragraph_not_title(meta, journal, tmp_path, where):
    """M1・N1: 文字のない（画像だけの）「資料見出し」スタイルの段落は資料の見出しにしない。英文要旨の後ろでも引用文献の後ろでも、
    資料の前なら、そこから見出しのない資料を始めて中身の図にする（英文要旨・引用文献に入れない。資料を移しても移さなくても XML の
    資料が同じ）。画像は落とさない。要確認 app_place の「文字のない」項目（場所に合った直し方）。"""
    res = _convert(_image_doc(tmp_path / f"{where}.docx", where), meta, journal, tmp_path / where)
    _ok(res)
    plan = res.plan
    src = next(s for s, p in plan.paras.items() if p.images and plan.region.get(s) in ("front_en", "app"))
    assert plan.app_textless == {src: f"start_{where}"}
    assert not res.lost_images
    assert _xml(res).find(".//app/title/inline-graphic") is None
    assert len(plan.apps) == 1 and plan.apps[0].title is None and plan.apps[0].styled
    assert plan.apps[0].place == ("refs" if where == "back" else "")
    assert _xml(res).find(".//app/fig") is not None and len(plan.refs) == 1
    assert not any(q.src == src for q in plan.abstract)
    assert _apps(res) == [("", "画像の後ろの段落。")]
    act = _act(res, "app_place")
    assert act is not None and "文字のない「資料見出し」スタイルの段落" in act.box_detail
    assert "見出しの文字のある段落に「資料見出し」スタイルを付けて" in act.box_detail
    assert ("そこから後ろが英文要旨に入る" if where == "en" else "そこから後ろが引用文献などの節") in act.box_detail
    # 手順 images の場所: 前の章（Abstract・引用文献）ではなく、見出しのない資料の中
    from jasme_jats.report import slot_where
    assert [slot_where(res, sl) for sl in plan.slots] == ["資料1（見出しのない資料）の最初"]
    # AI の回答でも、この段落の区切りは変えない
    if where == "en":
        res2 = _manual(tmp_path / f"{where}.docx", [(src, "資料の見出し")], meta, journal, tmp_path / "ai")
        why = {op["src"]: w for op, w in res2.ai.rejected if op.get("op") == "boundary"}
        assert why[src] == ai_assist.TEXTLESS_APP_WHY


def test_request_unchanged_for_old_template(journal):
    """S1: 旧テンプレートの docx の依頼文には「資料見出し」を載せない（依頼文と依頼の番号が 0.38.0 と同じ。0.38.0 との比べは手元で
    確かめた）。新しいテンプレートの docx には載せる。"""
    from conftest import STRUCTURE
    req_old, plan_old = answers.request_of(STRUCTURE, journal)
    assert "資料見出し" not in req_old.data and "資料見出し" not in ai_assist.style_names(journal, plan_old)
    assert "資料見出し" not in ai_assist.style_names(journal)
    req_new, _ = answers.request_of(APP_DOC, journal)
    lines = req_new.data.splitlines()
    assert "資料見出し" in lines[lines.index(ai_assist.STYLES_HEADING) + 1].split(" / ")


def test_style_fix_app_style_only_when_defined(journal):
    """S1: docx に「資料見出し」スタイルがない（旧テンプレート）ときは、AI の「資料見出し」の提案のスタイル名を受け入れない。"""
    from conftest import STRUCTURE
    from jasme_jats.ai_assist import AIOutcome, style_fixes
    for path, ok in ((STRUCTURE, False), (APP_DOC, True)):
        _, plan = answers.request_of(path, journal)
        src = next(s for s, p in plan.paras.items() if p.text_only().strip() and plan.region.get(s) == "body")
        out = AIOutcome(mode="manual")
        data = {"style_fixes": [{"src": src, "head": "", "verdict": "直す", "style": "資料見出し", "how": "",
                                 "reason": "x", "confidence": "高"}]}
        style_fixes(data, plan, out, journal)
        assert [f.style for f in out.style_fixes] == (["資料見出し"] if ok else [])


def test_empty_app_reported(meta, journal, tmp_path):
    """S2: スタイルの資料見出しの直後に別の資料見出し（段落・最初の行のセルがスタイルの表）が来て中身が空の資料と、文書の最後の
    中身のない資料見出しは、XML は変えずに要確認 app_place で知らせる。"""
    app = [para(A, "資料1　一つ目"), para(A, "資料2　二つ目"), mf.app_table(para(A, "参考資料3：表")), para(A, "資料4　最後")]
    res = _convert(mf.make_app_style(tmp_path / "e.docx", refs=[], appendix=app), meta, journal, tmp_path / "o")
    _ok(res)
    assert [t for t, _ in _apps(res)] == ["資料1　一つ目", "資料2　二つ目", "", "資料4　最後"]
    act = _act(res, "app_place")
    for t in ("資料1　一つ目", "資料2　二つ目", "資料4　最後"):
        assert f"資料「{t}」" in act.box_detail
    assert act.box_detail.count("に中身がありません") == 3 and "2 行目を本文のスタイル" in act.box_detail
    assert "1 行にまとめる" in act.box_detail and "1 つの段落" not in act.box_detail
    assert "（3 か所。10 章）" in act.checklist      # 項目の数ではなく、中身のない資料の数


def test_back_text_app_same_as_moved(meta, journal, tmp_path):
    """S3(a): 引用文献の後ろのスタイルの資料の中の「資料2　…」（スタイルなし）は、英文要旨の後ろと同じく次の資料を始める
    （推定の記録と app_style の提案も同じ）。資料を英文要旨の後ろに移した docx と XML の資料が同じ。"""
    parts = [para(A, "資料1　後付け"), para(S["body"], "中身1。"), para(S["body"], "資料2　文字の形の見出し"), para(S["body"], "中身2。")]
    back = _convert(mf.make_app_style(tmp_path / "b.docx", refs=parts, appendix=[]), meta, journal, tmp_path / "b")
    moved = _convert(mf.make_app_style(tmp_path / "m.docx", refs=[], appendix=parts), meta, journal, tmp_path / "m")
    _ok(back)
    assert _apps(back) == _apps(moved) == [("資料1　後付け", "中身1。"), ("資料2　文字の形の見出し", "中身2。")]
    assert etree.tostring(_xml(back).find(".//app-group")) == etree.tostring(_xml(moved).find(".//app-group"))
    for res in (back, moved):
        two = res.plan.apps[1].title.src
        assert [d for d in res.plan.decisions if d.src == two and "資料の見出しとした" in d.message]
        assert [s.src for s in res.plan.style_suspects if s.kind == "app_style"] == [two]
    assert [a.place for a in back.plan.apps] == ["refs", "refs"]
    assert back.plan.apps[1].title.src in ai_assist.outside_app_srcs(back.plan)


def test_text_back_heading_in_back_app(meta, journal, tmp_path):
    """S3(b): 引用文献の後ろの資料の中の文字だけの「付記」は資料の中身のまま出し、要確認 app_place で見出しのスタイルを案内する。"""
    refs = [para(A, "資料1　後付け"), para(S["body"], "資料の中身。"), para(S["body"], "付記"), para(S["body"], "付記の本文？")]
    res = _convert(mf.make_app_style(tmp_path / "n.docx", refs=refs, appendix=[]), meta, journal, tmp_path / "o")
    _ok(res)
    assert res.plan.notes is None and "付記の本文？" in _apps(res)[0][1]
    assert res.plan.app_text_heads == [_src(res.plan, "付記")]
    act = _act(res, "app_place")
    assert act.box_title == APP_BOTH_TITLE + "（要確認）"
    assert "資料の中に「付記」という段落があります" in act.box_detail and "「付記見出し」スタイル" in act.box_detail


def test_second_back_app_keeps_place(meta, journal, tmp_path):
    """S5: 引用文献の後ろの 2 つ目からのスタイルの資料も、場所は引用文献（「後付けの後ろに」にならない）。"""
    refs = [para(A, "資料1　一つ目"), para(S["body"], "中身1。"), para(A, "資料2　二つ目"), para(S["body"], "中身2。"),
            mf.app_table(para(A, "参考資料3：表"))]
    res = _convert(mf.make_app_style(tmp_path / "t.docx", refs=refs, appendix=[]), meta, journal, tmp_path / "o")
    plan = res.plan
    assert [a.place for a in plan.apps] == ["refs"] * 3
    assert set(plan.app_misplaced.values()) == {"refs"} and len(plan.app_misplaced) == 3
    assert not [w for w in plan.warnings if "後付けの後ろ" in w]


def test_fn_span_stops_in_back_app(journal, tmp_path):
    """feed_fn_span: 引用文献の後ろの資料の中の文字だけの「注」で、「注見出し」にしたときの数え（plan.fn_guess_span）を再開しない
    （build_back は資料の中の「注」で資料を切らない）。資料の中の「注」は fn_guess_notes に数えない。"""
    from jasme_jats.docx_reader import read_docx
    body = [para(S["sec1"], "１．はじめに"), para(S["body"], "本文である（試験, 2024）。"), para(S["body"], "注"),
            para(S["body"], "1) 架空の注である。")]
    refs = [para(A, "資料1　後付け"), para(S["body"], "注"), para(S["body"], "資料の中の段落。")]
    path = mf.make_app_style(tmp_path / "s.docx", body=body, refs=refs, appendix=[])
    plan = classify(read_docx(path), journal)
    (note,) = plan.fn_guess_span
    assert plan.fn_guess_span[note] == [_src(plan, "1) 架空の注である。")]
    assert plan.fn_guess_notes == [note]


# ----------------------------------------------------------------------------- 点検 2 回目の指摘（N1〜N3）
def test_undo_guidance_really_undoes(meta, journal, tmp_path):
    """N2: 文字の形・見出しのスタイルから推定した資料の始まりを取り消す案内のとおりにすると、本当に取り消せる。
    - 引用文献の後ろの資料の中の「資料2　…」: 案内は「英文要旨の後ろへ移したうえで AI で取り消す」。引用文献の後ろのままでは AI の
      回答は使われず（OUTSIDE_APP_WHY）、移した docx では「資料の本文」で前の資料につながる。
    - 英文要旨の後ろの、見出しのスタイル（章見出し）から推定した最初の資料: 案内は「スタイルを英文要旨のスタイルにする」。そのとおりに
      直した docx では資料にならない。"""
    parts = [para(A, "資料1　後付け"), para(S["body"], "中身1。"), para(S["body"], "資料2　文字の形の見出し"), para(S["body"], "中身2。")]
    back_path = mf.make_app_style(tmp_path / "b.docx", refs=parts, appendix=[])
    back = _convert(back_path, meta, journal, tmp_path / "b")
    two = back.plan.apps[1].title.src
    sus = next(s for s in back.plan.style_suspects if s.kind == "app_style")
    assert "英文要旨（英文要約）の後ろへ移したうえで、AI の仕上げで資料の始まりを取り消す" in sus.how
    d = next(d for d in back.plan.decisions if d.src == two and "資料の見出しとした" in d.message)
    assert "英文要旨（英文要約）の後ろへ移したうえで、AI の仕上げで資料の始まりを取り消す" in d.message
    res = _manual(back_path, [(two, "資料の本文")], meta, journal, tmp_path / "bai")
    assert {op["src"]: w for op, w in res.ai.rejected if op.get("op") == "boundary"}[two] == ai_assist.OUTSIDE_APP_WHY
    moved_path = mf.make_app_style(tmp_path / "m.docx", refs=[], appendix=parts)
    two_m = _convert(moved_path, meta, journal, tmp_path / "m").plan.apps[1].title.src
    res = _manual(moved_path, [(two_m, "資料の本文")], meta, journal, tmp_path / "mai")
    assert [b.src for b in res.ai.boundaries] == [two_m]
    assert _apps(res) == [("資料1　後付け", "中身1。資料2　文字の形の見出し中身2。")]
    # 見出しのスタイルから推定した最初の資料
    sec = _convert(mf.make_app_style(tmp_path / "s.docx", refs=[], appendix=[para(S["sec1"], "ワークシート"), para(S["body"], "問い。")]),
                   meta, journal, tmp_path / "s")
    sus = next(s for s in sec.plan.style_suspects if s.kind == "app_style")
    assert "この段落のスタイルを英文要旨（英文要約）のスタイルにする" in sus.how and "前の資料" not in sus.how
    fixed = _convert(mf.make_app_style(tmp_path / "f.docx", refs=[], appendix=[para(S["abs"], "ワークシート"), para(S["body"], "問い。")]),
                     meta, journal, tmp_path / "f")
    assert not fixed.plan.apps


def test_refs_in_back_app_reported(meta, journal, tmp_path):
    """N3: 引用文献の途中の資料見出しの後ろの「参考文献」スタイルの段落が資料に入るとき、動作は変えず、要確認 app_place のその資料の
    項目に件数と、断定しない直し方を添える。"""
    refs = [para(A, "資料1　途中"), para(S["ref"], "試験次郎（2020）．「後ろの文献」．『架空誌』，第1巻，pp.1-2．"),
            para(S["ref"], "試験三郎（2021）．「さらに後ろ」．『架空誌』，第2巻．")]
    res = _convert(mf.make_app_style(tmp_path / "r.docx", refs=refs, appendix=[]), meta, journal, tmp_path / "o")
    _ok(res)
    assert len(res.plan.refs) == 1 and len(res.plan.app_ref_paras) == 2
    act = _act(res, "app_place")
    assert "資料「資料1　途中」の中に、「参考文献」スタイルの段落が 2 件あります" in act.box_detail
    assert "そのままでよい" in act.box_detail and "最後の文献の後ろ（テンプレートでは英文要旨（英文要約）の後ろ）へ移して" in act.box_detail
    assert "（2 か所。10 章）" in act.checklist


def test_many_misplaced_counted(meta, journal, tmp_path):
    """することの一覧の件数は、項目の数ではなく段落・資料の数（同じ種類を 1 項目にまとめても件数が分かる）。"""
    refs = [x for k in range(1, 4) for x in (para(A, f"資料{k}　後付け"), para(S["body"], f"中身{k}。"))]
    res = _convert(mf.make_app_style(tmp_path / "c.docx", refs=refs, appendix=[]), meta, journal, tmp_path / "o")
    act = _act(res, "app_place")
    assert act.box_detail.count("\n・") == 1 and "（3 か所。10 章）" in act.checklist
