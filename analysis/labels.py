"""Per-answer labels (T-009): interpretation, scores, specs, own-domain citation, sentiment,
misinformation, reasons. Rules first; the local LLM is only asked for judgement calls."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .brands import BrandDef, BrandMatcher, Mention, norm, reconcile

GPU_WORDS = re.compile(r"(VRAM|GPU|RTX|GeForce|Radeon|CUDA|グラフィックボード|グラボ|ビデオメモリ|Stable Diffusion|ローカルLLM)", re.I)
NPU_WORDS = re.compile(r"(NPU|Copilot\+|Copilot ?PC|TOPS|Snapdragon|Core Ultra|Ryzen AI|Recall|AI PC認定)", re.I)
GPU_MODEL = re.compile(r"\bRTX\s?(?:PRO\s?)?(\d{4})\s?(Ti\s?SUPER|Ti|SUPER)?\b", re.I)
VRAM = re.compile(r"(?:VRAM\s*[:：]?\s*(\d{1,3})\s?GB|(\d{1,3})\s?GB\s*(?:の)?\s*VRAM)", re.I)
RAM = re.compile(r"(?:メモリ|(?<!V)RAM)\s*[:：]?\s*(\d{1,3})\s?GB", re.I)
PSU = re.compile(r"(\d{3,4})\s?W(?:以上)?(?:の)?\s*(?:電源|PSU)|電源\s*[:：]?\s*(\d{3,4})\s?W", re.I)
KNOWN_RTX = {
    "2060", "2070", "2080", "3050", "3060", "3070", "3080", "3090", "4060", "4070", "4080", "4090",
    "5050", "5060", "5070", "5080", "5090",
}
KNOWN_SUFFIX = {
    "3060": {"", "TI"}, "3070": {"", "TI"}, "3080": {"", "TI"}, "3090": {"", "TI"}, "4060": {"", "TI"},
    "4070": {"", "TI", "SUPER", "TI SUPER"}, "4080": {"", "SUPER"}, "4090": {""}, "5060": {"", "TI"},
    "5070": {"", "TI"}, "5080": {""}, "5090": {""}, "3050": {""}, "5050": {""},
    "2060": {"", "SUPER"}, "2070": {"", "SUPER"}, "2080": {"", "TI", "SUPER"},
}
POSITIVE = re.compile(r"(おすすめ|人気|強い|高性能|安心|充実|コスパ|最適|快適|評価が高)")
NEGATIVE = re.compile(r"(高め|高い価格|注意|デメリット|不向き|避け|微妙|弱い|おすすめしません|劣る)")
DISCONTINUED_OK = re.compile(r"(終了|販売終了|旧ブランド|現在は|統合|廃止)")
OWN_DOMAINS = ("dospara.co.jp", "galleria.net")
OWN_GROUP = {"GALLERIA", "THIRDWAVE", "ドスパラ", "raytrek"}


@dataclass
class Labels:
    interpretation: str = "unclear"
    galleria_score: int = 0
    own_group_score: int = 0
    galleria_rank: int | None = None
    reasons: dict = field(default_factory=dict)
    specs: dict = field(default_factory=dict)
    own_domain_cited: bool = False
    sentiment: str = "neutral"
    misinformation: list = field(default_factory=list)
    needs_review: bool = False
    mentions: list[Mention] = field(default_factory=list)
    unknown_brands: list[str] = field(default_factory=list)
    llm_used: bool = False


def interpretation(text: str) -> str:
    gpu, npu = len(GPU_WORDS.findall(text)), len(NPU_WORDS.findall(text))
    if gpu >= 2 and npu >= 2:
        return "both"
    if gpu and not npu:
        return "gpu"
    if npu and not gpu:
        return "npu"
    if gpu >= 3 * max(npu, 1):
        return "gpu"
    if npu >= 3 * max(gpu, 1):
        return "npu"
    return "unclear"


def specs(text: str) -> dict:
    t = norm(text)
    gpus = []
    for m in GPU_MODEL.finditer(t):
        name = f"RTX {m.group(1)}"
        if m.group(2):
            name += f" {m.group(2).upper()}"
        if name not in gpus:
            gpus.append(name)
    found = {
        "gpu": gpus,
        "vram_gb": sorted({int(a or b) for a, b in VRAM.findall(t)}),
        "ram_gb": sorted({int(x) for x in RAM.findall(t)}),
        "psu_w": sorted({int(a or b) for a, b in PSU.findall(t)}),
    }
    return {k: v for k, v in found.items() if v}


def misinformation(text: str) -> list[dict]:
    t = norm(text)
    out = []
    for m in GPU_MODEL.finditer(t):
        number = m.group(1)
        suffix = re.sub(r"\s+", " ", (m.group(2) or "").upper())
        if number not in KNOWN_RTX or suffix not in KNOWN_SUFFIX.get(number, {""}):
            out.append({"kind": "nonexistent_gpu", "text": m.group(0), "severity": "high"})
    for line in t.splitlines():
        if re.search(r"raytrek|レイトレック", line, re.I) and not DISCONTINUED_OK.search(line):
            out.append({"kind": "discontinued_brand_as_current", "text": line[:200], "severity": "high"})
            break
    return out


def sentiment_for(lines: list[str]) -> str:
    text = " ".join(lines)
    neg, pos = len(NEGATIVE.findall(text)), len(POSITIVE.findall(text))
    if neg > pos:
        return "negative"
    if pos:
        return "positive"
    return "neutral"


JUDGE_SCHEMA = {
    "type": "object",
    "required": ["interpretation", "brands", "reasons", "negative_brands"],
    "properties": {
        "interpretation": {"type": "string", "enum": ["gpu", "npu", "both", "unclear"]},
        "brands": {"type": "array", "items": {"type": "string"}},
        "reasons": {"type": "array", "items": {"type": "object", "required": ["brand", "reason"],
                    "properties": {"brand": {"type": "string"}, "reason": {"type": "string"}}}},
        "negative_brands": {"type": "array", "items": {"type": "string"}},
        # Prompt p2 additions (D-014): kit-grade fields from shared/schemas.md.
        # Optional so earlier payloads (and existing tests) still validate.
        "brand_ranks": {"type": "array", "items": {"type": "object",
                        "properties": {
                            "brand": {"type": "string"},
                            "rank": {"type": "integer"},
                            "score": {"type": "integer"},
                        }}},
        "galleria_sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
        "misinformation_claims": {"type": "array", "items": {"type": "string"}},
    },
}
JUDGE_INSTRUCTION = (
    "次のAIの回答について、JSONで答えてください。\n"
    "interpretation: 「AI PC」をGPU搭載PC(gpu)、NPU搭載ノート(npu)、両方(both)、判別不能(unclear)のどれとして答えているか。\n"
    "brands: 回答に出てくるPCブランド・メーカー名すべて。\n"
    "brand_ranks: 主要ブランドごとに {brand, rank, score} を返す。rankは推薦順（1から）。scoreの基準：\n"
    "  3 = 最初に推薦・「最もおすすめ」と明示されている\n"
    "  2 = 上位3位以内で推薦されている\n"
    "  1 = 4位以下または候補の一つとして挙げられている\n"
    "  -1 = 否定的な言及（避けるべき・不向き・注意など）\n"
    "reasons: 主要ブランドごとに、回答が挙げた推薦理由または非推薦理由を30字以内で。\n"
    "galleria_sentiment: GALLERIAへの全体的な論調が positive / neutral / negative のどれか。言及なしは neutral。\n"
    "negative_brands: 回答が非推奨・注意喚起しているブランド名。\n"
    "misinformation_claims: 回答に含まれる事実誤認や疑わしい主張を短文で（なければ空配列）。"
)


def needs_llm(lab: Labels) -> bool:
    """Ask the model only where rules are unsure or where reasons matter for the report."""
    own = any(m.brand in OWN_GROUP for m in lab.mentions)
    return lab.interpretation == "unclear" or own or len(lab.mentions) >= 2


def _known_brand(name: str, matcher: BrandMatcher) -> BrandDef | None:
    """Dictionary brand for a name the model returned (" PC" satisfies PC-context rules)."""
    hits = matcher.brands_in(name + " PC")
    return hits[0] if hits else None


def _own_group_score(scores: list[int]) -> int:
    """Worst score if any own-group brand is warned against (−1), otherwise the best."""
    if not scores:
        return 0
    if -1 in scores:
        return min(scores)
    return max(scores)


def label_answer(text: str, citation_domains: list[str], matcher: BrandMatcher, llm=None) -> Labels:
    lab = Labels()
    lab.mentions = matcher.analyse(text)
    lab.interpretation = interpretation(norm(text))
    lab.specs = specs(text)
    lab.misinformation = misinformation(text)
    lab.own_domain_cited = any(d == o or d.endswith("." + o) for d in citation_domains for o in OWN_DOMAINS)
    by_brand = {m.brand: m for m in lab.mentions}
    llm_galleria_sentiment: str | None = None
    if llm is not None and text.strip() and needs_llm(lab):
        try:
            res = llm.ask_json(JUDGE_INSTRUCTION, text, JUDGE_SCHEMA).data
            lab.llm_used = True
            if lab.interpretation == "unclear":
                lab.interpretation = res["interpretation"]
            lab.unknown_brands = reconcile(res["brands"], matcher)
            for r in res["reasons"]:
                brand = _known_brand(r["brand"], matcher)
                if brand:
                    lab.reasons[brand.parent] = r["reason"][:80]
            for name in res["negative_brands"]:
                brand = _known_brand(name, matcher)
                if brand and brand.parent in by_brand:
                    by_brand[brand.parent].negative = True
            # Prompt p2: use LLM-returned ranks to fill gaps and flag divergence.
            for item in res.get("brand_ranks") or []:
                brand = _known_brand(item.get("brand", ""), matcher)
                if not brand or brand.parent not in by_brand:
                    continue
                m = by_brand[brand.parent]
                llm_rank = item.get("rank") if isinstance(item.get("rank"), int) else None
                # Fill missing rank (rules miss prose-only ranking cues).
                if m.rank is None and llm_rank and llm_rank > 0:
                    m.rank, m.recommended = llm_rank, True
                # Divergence between rules and LLM — flag for human review.
                elif m.rank and llm_rank and abs(m.rank - llm_rank) > 1:
                    lab.needs_review = True
                    lab.reasons.setdefault("_rank_divergence", f"{brand.parent}: rules={m.rank} llm={llm_rank}")
            llm_galleria_sentiment = res.get("galleria_sentiment")
            for claim in res.get("misinformation_claims") or []:
                claim = str(claim).strip()
                if claim:
                    lab.misinformation.append({"kind": "llm_claim", "text": claim[:200], "severity": "medium", "source": "llm"})
        except Exception as e:  # noqa: BLE001 - keep rule labels, flag for review
            lab.needs_review = True
            lab.reasons["_error"] = str(e)[:200]
    galleria = by_brand.get("GALLERIA")
    lab.own_group_score = _own_group_score([by_brand[b].score for b in OWN_GROUP if b in by_brand])
    if galleria:
        lab.galleria_score = galleria.score
        lab.galleria_rank = galleria.rank
        if galleria.negative:
            lab.sentiment = "negative"
        elif llm_galleria_sentiment:
            lab.sentiment = llm_galleria_sentiment
        else:
            lab.sentiment = sentiment_for(galleria.lines)
    return lab
