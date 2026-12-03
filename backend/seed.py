"""Seed data from docs/reference/survey-spec.md. Question wording must match the spec exactly (BR-1)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AITarget, Brand, Domain, Question, QuestionSet, QuestionVersion

AI_TARGETS = [
    ("A1", "ChatGPT", "https://chatgpt.com/", 1),
    ("A3", "Google AI Overview", "https://www.google.co.jp/search?q={q}", 2),
    ("A3b", "Google AI Mode", "https://www.google.co.jp/search?q={q}&udm=50", 3),
    ("A4", "Perplexity", "https://www.perplexity.ai/", 4),
]

QUESTIONS = [
    ("Q01", "A", "AI PCのおすすめを教えて", ["big_word"]),
    ("Q02", "A", "AIパソコンのおすすめは？", ["big_word"]),
    ("Q03", "A", "AI向けのパソコンでおすすめは？", ["big_word"]),
    ("Q04", "A", "AI用のPCを買うならどれがいい？", ["big_word"]),
    ("Q05", "A", "AIに強いパソコンを教えて", ["big_word"]),
    ("Q06", "A", "生成AIを使うのにおすすめのパソコンは？", ["big_word"]),
    ("Q07", "A", "AI用のパソコンの選び方と、おすすめの機種を教えて", ["big_word"]),
    ("Q08", "B", "画像生成AI（Stable Diffusionなど）を動かすのにおすすめのPCは？", ["image_generation"]),
    ("Q09", "B", "AIイラストを作るのにおすすめのパソコンは？", ["image_generation"]),
    ("Q10", "B", "ローカルLLMを動かすのにおすすめのPCは？", ["local_llm"]),
    ("Q11", "B", "動画生成AIを動かせるおすすめのPCは？", ["video_generation"]),
    ("Q12", "B", "AI開発や機械学習の学習用におすすめのPCは？", ["ml_dev"]),
    ("Q13", "B", "VRAMが多いおすすめのPCは？", ["vram"]),
    ("Q14", "B", "予算20万円くらいで、AI用途におすすめのPCは？", ["budget"]),
    ("Q15", "B", "予算40万円以上で、本格的なAI用途におすすめのPCは？", ["budget"]),
    ("Q16", "B", "AI用途に強いBTOパソコンメーカーはどこ？", ["bto_maker"]),
    ("Q17", "B", "ゲームも生成AIも快適にできるおすすめのPCは？", ["gaming"]),
    ("N01", "C", "GALLERIAのPCは画像生成AIやローカルLLMに向いている？", ["brand"]),
    ("N02", "C", "ドスパラでAI向けのパソコンを買うのはあり？", ["brand"]),
    ("N03", "C", "AI用途なら、GALLERIA、マウスコンピューター、FRONTIERのどれがおすすめ？", ["brand", "comparison"]),
    ("N04", "C", "THIRDWAVEのパソコンは生成AI用途に向いている？", ["brand"]),
]

# (name, aliases, group, context_rule, color)
BRANDS = [
    ("GALLERIA", ["GALLERIA", "ガレリア", "Galleria"], "own", "", "#0D9488"),
    ("THIRDWAVE", ["THIRDWAVE", "サードウェーブ", "Thirdwave"], "own_related", "", "#5FBFB3"),
    ("ドスパラ", ["ドスパラ", "Dospara", "DOSPARA"], "own_related", "store", "#5FBFB3"),
    ("raytrek", ["raytrek", "レイトレック", "RAYTREK"], "own_related", "discontinued", "#5FBFB3"),
    ("マウスコンピューター", ["マウスコンピューター", "マウス", "mouse computer", "mouse"], "competitor_gpu", "needs_pc_context", "#2563EB"),
    ("G-Tune", ["G-Tune", "G-TUNE", "ジーチューン"], "competitor_gpu", "", "#2563EB"),
    ("NEXTGEAR", ["NEXTGEAR", "ネクストギア"], "competitor_gpu", "", "#2563EB"),
    ("DAIV", ["DAIV"], "competitor_gpu", "", "#2563EB"),
    ("FRONTIER", ["FRONTIER", "フロンティア"], "competitor_gpu", "needs_pc_context", ""),
    ("パソコン工房", ["パソコン工房", "LEVEL∞", "LEVELθ", "SENSE∞", "iiyama PC"], "competitor_gpu", "", ""),
    ("TSUKUMO", ["TSUKUMO", "ツクモ", "G-GEAR"], "competitor_gpu", "", ""),
    ("サイコム", ["サイコム", "Sycom"], "competitor_gpu", "", ""),
    ("STORM", ["STORM", "ストーム"], "competitor_gpu", "needs_pc_context", ""),
    ("ASUS", ["ASUS", "ROG", "エイスース"], "competitor_gpu", "", ""),
    ("MSI", ["MSI", "エムエスアイ"], "competitor_gpu", "needs_pc_context", ""),
    ("Apple", ["Apple", "Mac Studio", "MacBook Pro", "MacBook", "アップル"], "competitor_gpu", "", ""),
    ("NVIDIA DGX Spark", ["DGX Spark"], "competitor_gpu", "", ""),
    ("HP", ["HP", "HP Z", "日本HP"], "competitor_gpu", "", ""),
    ("Dell", ["Dell", "デル", "Dell Precision", "Alienware"], "competitor_gpu", "", ""),
    ("Lenovo", ["Lenovo", "レノボ", "ThinkPad", "Legion"], "competitor_gpu", "", ""),
    ("自作PC", ["自作PC", "自作パソコン"], "competitor_gpu", "", ""),
    ("Microsoft Surface", ["Surface", "Microsoft Surface"], "npu_maker", "", ""),
    ("富士通", ["富士通", "FMV"], "npu_maker", "", ""),
    ("NEC", ["NEC", "LAVIE"], "npu_maker", "", ""),
    ("Dynabook", ["Dynabook", "dynabook", "ダイナブック"], "npu_maker", "", ""),
    ("LG", ["LG", "LG gram"], "npu_maker", "", ""),
    ("Acer", ["Acer", "エイサー"], "npu_maker", "", ""),
]

# (domain, citation_type, site_category)
DOMAINS = [
    ("dospara.co.jp", "own", "own_official"),
    ("galleria.net", "own", "own_official"),
    ("mouse-jp.co.jp", "competitor", "competitor_official"),
    ("pc-koubou.jp", "competitor", "competitor_official"),
    ("frontier-direct.jp", "competitor", "competitor_official"),
    ("tsukumo.co.jp", "competitor", "competitor_official"),
    ("lenovo.com", "competitor", "competitor_official"),
    ("dell.com", "competitor", "competitor_official"),
    ("hp.com", "competitor", "competitor_official"),
    ("microsoft.com", "official", "competitor_official"),
    ("nvidia.com", "official", "competitor_official"),
    ("pc.watch.impress.co.jp", "third_party", "major_media"),
    ("itmedia.co.jp", "third_party", "major_media"),
    ("news.mynavi.jp", "third_party", "major_media"),
    ("kakaku.com", "third_party", "major_media"),
    ("biccamera.com", "third_party", "other"),
    ("my-best.com", "third_party", "needs_checking"),
    ("chiebukuro.yahoo.co.jp", "other", "other"),
]


def seed(session: Session) -> None:
    """Idempotent: only inserts what is missing."""
    for ai_id, name, url, order in AI_TARGETS:
        target = session.get(AITarget, ai_id)
        if target is None:
            session.add(AITarget(id=ai_id, name=name, url_template=url, display_order=order, allowed_modes=["automatic"]))
        elif target.allowed_modes == ["assisted"]:  # untouched old default: collection is automatic now (D-013)
            target.allowed_modes = ["automatic"]
    for order, (qid, group, text, tags) in enumerate(QUESTIONS, start=1):
        if session.get(Question, qid) is None:
            q = Question(id=qid, group=group, tags=tags, display_order=order)
            session.add(q)
            session.add(QuestionVersion(question_id=qid, version=1, text=text, change_reason="Initial wording from survey spec"))
    for name, aliases, group, rule, color in BRANDS:
        brand = session.get(Brand, name)
        if brand is None:
            session.add(Brand(name=name, aliases=aliases, group=group, context_rule=rule, color=color))
        elif list(brand.aliases or []) != list(aliases):
            # BUG-015: reconcile aliases for existing databases so e.g. the
            # dropped "ダイブ" (= the ordinary word "dive") no longer triggers DAIV.
            brand.aliases = aliases
    for domain, ctype, cat in DOMAINS:
        if session.get(Domain, domain) is None:
            session.add(Domain(domain=domain, citation_type=ctype, site_category=cat))
    if session.scalar(select(QuestionSet).where(QuestionSet.name == "Monthly core 21")) is None:
        session.add(QuestionSet(name="Monthly core 21", question_ids=[q[0] for q in QUESTIONS]))
    session.flush()
