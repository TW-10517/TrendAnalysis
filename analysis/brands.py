"""Brand detection and ranking (T-008).

Rank counts recommended items only (list items or headings that name a brand), never a passing
mention in prose (BR-2). Text is NFKC-normalised so full-width and half-width forms match.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Sub-brands counted under their maker for share of voice (survey spec, competitor list).
PARENT = {"G-Tune": "マウスコンピューター", "NEXTGEAR": "マウスコンピューター", "DAIV": "マウスコンピューター"}
PC_CONTEXT = re.compile(r"(コンピュータ|コンピューター|PC|パソコン|BTO|DAIV|G-?Tune|NEXTGEAR|ゲーミング|ワークステーション|ノート|デスクトップ)", re.I)
URL = re.compile(r"https?://\S+|\b[\w.-]+\.(?:co\.jp|com|jp|net)\S*", re.I)
ITEM = re.compile(r"^\s*(?:[-*・●■◆▶︎]|\d{1,2}[.)．、]|[①-⑳]|#{1,4}\s|【|第\d+位|\d+位)")
CONTEXT_WINDOW = 12
DEVICE_CONTEXT = re.compile(r"(キーボード|マウスパッド|クリック|ホイール|ワイヤレスマウス|ゲーミングマウス|マウス操作|マウスで)")
HOMEPAGE = re.compile(r"(公式\s?HP|ホームHP|HP\s?(で|を|に|から|上|より|参照|確認|をご覧))")
TOP_PICK = re.compile(r"(最もおすすめ|一番おすすめ|イチオシ|最有力|ベストバイ|第一候補|特におすすめ|最初に検討)")
NEGATIVE = re.compile(r"(おすすめしません|おすすめできない|避け(た|る)方が|不向き|向いていない|注意が必要|やめた方|候補から外)")


def norm(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "")


# BUG-015: katakana aliases must match as whole words. Otherwise "デル" (Dell)
# matches inside "モデル" (the common word 'model') and inflates Dell's numbers.
# After NFKC, half-width kana become full-width, so this range covers both.
_KATAKANA_RUN = r"[゠-ヿ]"


@dataclass
class BrandDef:
    name: str
    aliases: list[str]
    group: str
    context_rule: str = ""

    @property
    def parent(self) -> str:
        return PARENT.get(self.name, self.name)


@dataclass
class Mention:
    brand: str  # canonical (parent) brand name
    group: str
    rank: int | None = None  # position among recommended items, 1-based
    recommended: bool = False
    top_pick: bool = False
    negative: bool = False
    products: list[str] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)

    @property
    def score(self) -> int:
        """BR-2: −1 negative (overrides), 3 first/top pick, 2 top 3, 1 other mention."""
        if self.negative:
            return -1
        if self.top_pick or (self.recommended and self.rank == 1):  # top pick counts in prose too (BR-2)
            return 3
        if self.recommended and self.rank is not None and self.rank <= 3:
            return 2
        return 1


class BrandMatcher:
    def __init__(self, brands: list[BrandDef]):
        self.brands = brands
        self._pats: list[tuple[BrandDef, re.Pattern]] = []
        for brand in brands:
            for alias in sorted({norm(x) for x in brand.aliases}, key=len, reverse=True):
                # latin aliases match on word boundaries; all-katakana aliases
                # match as whole katakana words; other Japanese aliases match
                # as substrings (mixed hiragana/kanji is rarely ambiguous).
                if re.fullmatch(r"[\w\s.+-]+", alias, flags=re.ASCII):
                    flags = re.I if len(alias) > 3 else 0
                    pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(alias)}(?![A-Za-z0-9])", flags)
                elif re.fullmatch(_KATAKANA_RUN + r"+", alias):
                    pat = re.compile(rf"(?<!{_KATAKANA_RUN}){re.escape(alias)}(?!{_KATAKANA_RUN})")
                else:
                    pat = re.compile(re.escape(alias))
                self._pats.append((brand, pat))

    def brands_in(self, line: str, *, in_ranked_item: bool = False) -> list[BrandDef]:
        return [b for _, b in self.hits(line, in_ranked_item=in_ranked_item)]

    def hits(self, line: str, *, in_ranked_item: bool = False) -> list[tuple[int, BrandDef]]:
        """Brands named in one line, in order of appearance, applying context rules.

        in_ranked_item: True when the line starts with a ranking marker
        ("2位 FRONTIER", "1. ..."). On such lines the ranking itself is PC
        context, so brands flagged needs_pc_context are accepted without an
        explicit keyword on the line.
        """
        line = URL.sub(" ", norm(line))
        first_hit: dict[str, tuple[int, BrandDef]] = {}  # parent brand -> earliest match
        for brand, pat in self._pats:
            m = pat.search(line)
            if not m:
                continue
            near = line[max(0, m.start() - CONTEXT_WINDOW): m.end() + CONTEXT_WINDOW]
            if brand.context_rule == "needs_pc_context" and (
                DEVICE_CONTEXT.search(near) or (not in_ranked_item and not PC_CONTEXT.search(near))
            ):
                continue  # the PC word must be next to the name, and "マウスとキーボード" is a device (review P3-4 #7)
            if brand.name == "HP" and HOMEPAGE.search(line[max(0, m.start() - 4): m.end() + 6]):
                continue  # "公式HP" / "HPで確認" means homepage, not the maker (review P3-4 #7)
            key = brand.parent
            if key not in first_hit or m.start() < first_hit[key][0]:
                first_hit[key] = (m.start(), brand)
        return sorted(first_hit.values(), key=lambda hit: hit[0])

    def analyse(self, text: str) -> list[Mention]:
        mentions: dict[str, Mention] = {}
        rank = 0
        for raw in norm(text).splitlines():
            line = raw.strip()
            if not line:
                continue
            is_item = bool(ITEM.match(line))
            hits = self.hits(line, in_ranked_item=is_item)
            found = [b for _, b in hits]
            if not found:
                continue
            if is_item:
                rank += 1
            # "最もおすすめ" belongs to the brand named closest to it, not to every brand on the line
            tp = TOP_PICK.search(line)
            top_brand = min(hits, key=lambda h: abs(h[0] - tp.start()))[1].parent if tp else None
            # a warning only applies when it names a single brand
            negative = len(found) == 1 and bool(NEGATIVE.search(line))
            for brand in found:
                m = mentions.get(brand.parent)
                if m is None:
                    m = mentions[brand.parent] = Mention(brand=brand.parent, group=brand.group)
                m.lines.append(line[:300])
                if is_item and m.rank is None:
                    m.rank, m.recommended = rank, True
                if brand.parent == top_brand:
                    m.top_pick = True
                if negative:
                    m.negative = True
                m.products += [p for p in products_in(line, brand) if p not in m.products]
        return sorted(mentions.values(), key=lambda m: (m.rank is None, m.rank or 0, m.brand))


def products_in(line: str, brand: BrandDef) -> list[str]:
    """Model names written right after a brand alias, e.g. 'GALLERIA XA7C-R57'."""
    out = []
    for alias in brand.aliases:
        for m in re.finditer(re.escape(norm(alias)) + r"\s*([A-Z0-9][A-Za-z0-9-]{2,}(?:\s?[A-Z0-9-]{2,})?)", line):
            model = m.group(1)
            if re.search(r"\d", model):
                out.append(f"{brand.name} {model.strip()}")
    return out


def load_matcher(session) -> BrandMatcher:
    from sqlalchemy import select

    from backend.models import Brand

    return BrandMatcher([BrandDef(b.name, b.aliases, b.group, b.context_rule)
                         for b in session.scalars(select(Brand).where(Brand.approved.is_(True)))])


def reconcile(llm_brands: list[str], matcher: BrandMatcher) -> list[str]:
    """Names the model found that the dictionary does not know: candidates for the approval queue."""
    unknown: list[str] = []
    for raw in llm_brands:
        name = norm(raw).strip()
        if name and name not in unknown and not matcher.brands_in(name + " PC"):
            unknown.append(name)
    return unknown
