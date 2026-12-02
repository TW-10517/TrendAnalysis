"""T-008: brand detection and ranking on Japanese answer snippets."""
import pytest

from analysis.brands import BrandDef, BrandMatcher, reconcile
from backend.seed import BRANDS

M = BrandMatcher([BrandDef(n, a, g, r) for n, a, g, r, _ in BRANDS])


def names(text):
    return [m.brand for m in M.analyse(text)]


def test_rank_counts_recommended_items_only():
    text = "AI用途ならGPUで選びます。GALLERIAやG-Tuneが有名です。\n1. マウスコンピューター DAIV FX\n2. ドスパラ GALLERIA XA7C-R57\n3. パソコン工房 LEVEL∞"
    ms = {m.brand: m for m in M.analyse(text)}
    assert ms["マウスコンピューター"].rank == 1 and ms["マウスコンピューター"].score == 3
    assert ms["GALLERIA"].rank == 2 and ms["GALLERIA"].score == 2
    assert ms["パソコン工房"].rank == 3
    assert ms["ドスパラ"].rank == 2  # store named on the same item line


def test_prose_only_mention_scores_one():
    ms = {m.brand: m for m in M.analyse("BTOならGALLERIAも選択肢の一つです。")}
    assert ms["GALLERIA"].recommended is False and ms["GALLERIA"].score == 1


def test_top_pick_and_negative():
    ms = {m.brand: m for m in M.analyse("- FRONTIERのPC\n- 最もおすすめはGALLERIA ZA9C\n- STORMのPCは不向きなのでおすすめしません")}
    assert ms["GALLERIA"].score == 3  # explicitly called the top pick even at rank 2
    assert ms["STORM"].score == -1


@pytest.mark.parametrize("text,expected", [
    ("ガレリアのゲーミングPC", ["GALLERIA"]),
    ("ＧＡＬＬＥＲＩＡ（全角）", ["GALLERIA"]),
    ("マウスで操作します", []),  # mouse device, not the maker
    ("マウスのPCがおすすめ", ["マウスコンピューター"]),
    ("嵐のような STORM が来た", []),  # STORM needs PC context
    ("STORMのBTOパソコン", ["STORM"]),
    ("詳しくは https://www.dospara.co.jp/ を参照", []),  # a URL is not a brand mention
    ("NEXTGEARとDAIVとG-Tune", ["マウスコンピューター"]),  # sub-brands count under the maker
    ("Copilot+ PCならSurfaceやLenovo", ["Lenovo", "Microsoft Surface"]),
])
def test_matching_rules(text, expected):
    assert sorted(names(text)) == sorted(expected)


def test_products_extracted():
    m = {x.brand: x for x in M.analyse("1. GALLERIA XA7C-R57 がおすすめ")}["GALLERIA"]
    assert m.products == ["GALLERIA XA7C-R57"]


def test_reconcile_unknown_brands():
    assert reconcile(["GALLERIA", "ガレリア", "Minisforum", "Minisforum"], M) == ["Minisforum"]


# BUG-015: katakana aliases must not match as substrings of larger katakana words.
@pytest.mark.parametrize("text,expected", [
    ("最新のモデルを紹介します", []),            # モデル contains デル (Dell alias) — must not match
    ("デルのワークステーション", ["Dell"]),      # standalone デル with PC context — matches
    ("フロンティアモデルは最新のAI技術", []),      # フロンティア + モデル jargon — not FRONTIER
    ("ダイブしてみよう", []),                    # "dive" — "ダイブ" is no longer a DAIV alias
])
def test_katakana_whole_word_boundary(text, expected):
    assert sorted(names(text)) == sorted(expected)


# Ranked-headings: a bare "2位 FRONTIER" on a ranking page must count as FRONTIER,
# even though the heading line itself has no PC context keyword.
def test_ranked_heading_bypasses_needs_pc_context():
    text = "AI PCランキング:\n1位 GALLERIA XA7C-R57\n2位 FRONTIER\n3位 マウスコンピューター DAIV"
    ms = {m.brand: m for m in M.analyse(text)}
    assert ms["FRONTIER"].rank == 2 and ms["FRONTIER"].recommended is True
    assert ms["GALLERIA"].rank == 1
    assert ms["マウスコンピューター"].rank == 3
