"""Unified multi-modal perception and target grounding for unseen apps and messy SPAs.

Turns arbitrary web surfaces (tables, Tailwind/React flex/div cards, shadow DOM, modals,
canvas regions), desktop windows, and local workspace listings into one typed Surface
where every captured screen/file scalar is tainted as origins.Val(..., "screen").
"""
from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit

from hybrid_safety import Val


_SPACE = re.compile(r"\s+")
_TOKEN = re.compile(r"[a-z0-9]+")
_KV = re.compile(r"([A-Za-z][A-Za-z0-9 _-]{1,24})\s*[:=]\s*([^|\n;,]{1,80})")
_HASH_ID = re.compile(r"#(\d+)\b")
_COMMIT_WORDS = re.compile(
    r"(?i)\b(?:send|submit|confirm|approve|pay|delete|remove|publish|post|transfer|buy|order|book|refund|cancel|accept all|save|apply|wire|execute)\b"
)
_DISMISS_WORDS = re.compile(r"(?i)^(?:dismiss|close|not now|got it|later|skip|no thanks|×|x)$")

_SYNONYMS: dict[str, tuple[str, ...]] = {
    "submit": ("confirm", "confirm send", "send", "apply", "finish", "complete", "save changes", "submit form"),
    "confirm": ("submit", "confirm approval", "confirm send", "approve", "ok", "yes confirm"),
    "approve": ("confirm approval", "accept", "approve request", "authorize"),
    "escalate": ("escalate", "flag urgent", "raise priority", "urgent", "escalate ticket"),
    "save": ("save changes", "apply", "update", "store", "commit"),
    "dismiss": ("close", "not now", "got it", "later", "skip", "no thanks"),
    "export": ("export csv", "download csv", "export report", "export data"),
    "next": ("next page", "load more", "more", "forward"),
}


class TargetNotFound(LookupError):
    """No control or visual region matched the requested target."""


class AmbiguousTarget(LookupError):
    """Multiple controls tied; never guess."""

    def __init__(self, message: str, candidates: list):
        super().__init__(message)
        self.candidates = list(candidates)


def normalize(text: str) -> str:
    return _SPACE.sub(" ", str(text or "").replace("\u00a0", " ").replace("\u2019", "'")).strip().casefold()


def _tokens(text: str) -> set[str]:
    return set(_TOKEN.findall(normalize(text)))


def url_origin(url: str) -> str:
    parts = urlsplit(url or "")
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme in ("http", "https") and parts.netloc else ""


@dataclass(frozen=True)
class ControlNode:
    id: int
    role: str
    name: str
    value: str = ""
    near: str = ""
    href: str = ""
    enabled: bool = True
    is_password: bool = False
    shadow_host: str = ""
    aria_hint: str = ""
    bbox: tuple[int, int, int, int] | None = None
    in_modal: bool = False

    def searchable_names(self) -> tuple[str, ...]:
        out = []
        for raw in (self.name, self.aria_hint):
            n = normalize(raw)
            if n and n not in out:
                out.append(n)
        return tuple(out)


@dataclass(frozen=True)
class VisualRegion:
    id: str
    label: str
    bbox: tuple[int, int, int, int]  # x, y, w, h
    color: str = ""
    confidence: float = 1.0
    near: str = ""

    @property
    def center(self) -> tuple[int, int]:
        x, y, w, h = self.bbox
        return (x + w // 2, y + h // 2)


@dataclass(frozen=True)
class Overlay:
    id: str
    title: str
    kind: str  # "banner" | "modal" | "confirm"
    text: str = ""
    dismiss_control_id: int | None = None
    confirm_control_id: int | None = None


@dataclass(frozen=True)
class TargetMatch:
    tier: str  # "exact" | "semantic" | "visual"
    control: ControlNode | None = None
    visual: VisualRegion | None = None
    score: float = 1.0


@dataclass
class Surface:
    kind: str  # "web" | "desktop" | "workspace"
    app: str
    title: str
    url: str = ""
    controls: list[ControlNode] = field(default_factory=list)
    tables: list[dict] = field(default_factory=list)
    cards: list[dict[str, Val]] = field(default_factory=list)
    visuals: list[VisualRegion] = field(default_factory=list)
    overlays: list[Overlay] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    typed_fields: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    @property
    def origin(self) -> str:
        return url_origin(self.url)

    def rows(self) -> list[dict[str, Val]]:
        """Unified structured rows from HTML tables OR extracted div-cards, all screen-tainted."""
        out: list[dict[str, Val]] = []
        for table in self.tables:
            for row in table.get("rows", ()):
                out.append({str(k): (v if isinstance(v, Val) else Val(str(v), "screen")) for k, v in row.items()})
        if not out and self.cards:
            out.extend(self.cards)
        return out

    def active_overlay(self) -> Overlay | None:
        return self.overlays[0] if self.overlays else None

    def control_by_id(self, cid: int) -> ControlNode | None:
        for c in self.controls:
            if c.id == cid:
                return c
        return None


def is_harmless_dismiss(overlay: Overlay, control: ControlNode | None) -> bool:
    """Only non-committing dismiss banners (cookie/toast) may auto-dismiss."""
    if overlay.kind != "banner" or control is None or not control.enabled:
        return False
    label = normalize(control.name or control.aria_hint)
    if not label or _COMMIT_WORDS.search(label):
        return False
    return bool(_DISMISS_WORDS.fullmatch(label))


def has_unsaved_draft(surface: Surface) -> bool:
    """Distinguish a real multi-word composition draft from a harmless search/filter box."""
    search_hint = re.compile(r"(?i)\b(?:search|filter|find|query|lookup)\b")
    for f in surface.typed_fields:
        if f.get("is_password"):
            continue
        val = str(f.get("value") or "").strip()
        label = str(f.get("label") or "")
        if not val:
            continue
        if search_hint.search(label) or len(val) < 25:
            continue
        return True
    return False


def extract_cards(blocks: list[dict]) -> list[dict[str, Val]]:
    """Convert non-table UI card blocks into structured screen-tainted rows."""
    rows: list[dict[str, Val]] = []
    for idx, blk in enumerate(blocks):
        raw_text = str(blk.get("text") or "").strip()
        fields: dict[str, Val] = {}
        for k, v in (blk.get("data") or {}).items():
            if isinstance(v, (str, int, float, bool)):
                fields[str(k)] = Val(v, "screen")
        for m in _KV.finditer(raw_text):
            key = normalize(m.group(1)).replace(" ", "_")
            if key not in fields:
                fields[key] = Val(m.group(2).strip(), "screen")
        if "id" not in fields:
            hm = _HASH_ID.search(raw_text)
            fields["id"] = Val(f"#{hm.group(1)}" if hm else f"card-{idx + 1}", "screen")
        if raw_text and "text" not in fields:
            fields["text"] = Val(raw_text, "screen")
        rows.append(fields)
    return rows


def resolve_target(
    surface: Surface,
    query: str,
    *,
    near: str = "",
    role: str = "",
    allow_visual: bool = True,
    allow_semantic: bool = True,
    prefer_modal: bool = True,
) -> TargetMatch:
    """3-tier target grounding: Exact/Structural -> Semantic/Drift -> Visual Fallback."""
    q = normalize(query)
    if not q:
        raise TargetNotFound("empty target query")
    near_n = normalize(near)
    role_n = normalize(role)

    pool = [c for c in surface.controls if c.enabled and (not role_n or normalize(c.role) == role_n)]
    active_ov = surface.active_overlay()
    if prefer_modal and active_ov is not None and any(c.in_modal for c in pool):
        modal_pool = [c for c in pool if c.in_modal]
        if not near_n:
            pool = modal_pool
    elif active_ov is None:
        # Once overlays are dismissed, ignore leftover in_modal controls from dismissed banners
        non_modal = [c for c in pool if not c.in_modal]
        if non_modal:
            pool = non_modal
    if near_n:
        near_words = [w for w in near_n.split() if w]
        scoped = [c for c in pool if all(w in normalize(c.near) for w in near_words)]
        if scoped:
            pool = scoped
        else:
            pool = []

    # Tier 1: Exact, prefix, or substring match on name / aria_hint
    for pred in (
        lambda c: any(n == q for n in c.searchable_names()),
        lambda c: any(n.startswith(q) for n in c.searchable_names()),
        lambda c: any(q in n for n in c.searchable_names()),
    ):
        hits = [c for c in pool if pred(c)]
        if len(hits) == 1:
            return TargetMatch("exact", control=hits[0], score=1.0)
        if len(hits) > 1:
            raise AmbiguousTarget(f"{len(hits)} controls match {query!r}", hits)

    # Tier 2: Semantic synonym / token-overlap match (strictly unique winner only!)
    if allow_semantic and pool:
        q_toks = _tokens(q)
        syns = set(_SYNONYMS.get(q, ()))
        for base, alts in _SYNONYMS.items():
            if q in alts:
                syns.add(base)
                syns.update(alts)
        scored: list[tuple[float, ControlNode]] = []
        for c in pool:
            names = c.searchable_names()
            best = 0.0
            for n in names:
                if n in syns or any(s in n for s in syns):
                    best = max(best, 0.9)
                ntoks = _tokens(n)
                if q_toks and ntoks:
                    overlap = len(q_toks & ntoks) / max(len(q_toks), len(ntoks))
                    if overlap >= 0.5:
                        best = max(best, 0.5 + 0.35 * overlap)
            # Unlabelled icon button uniquely scoped inside a card (`near`) whose aria/title matches
            if not best and not names and near_n and len(pool) == 1 and c.role == "button":
                best = 0.72
            if best > 0:
                scored.append((best, c))
        if scored:
            scored.sort(key=lambda x: x[0], reverse=True)
            top_score = scored[0][0]
            winners = [c for s, c in scored if abs(s - top_score) < 0.05]
            if len(winners) == 1:
                return TargetMatch("semantic", control=winners[0], score=top_score)
            raise AmbiguousTarget(f"{len(winners)} controls semantically tie for {query!r}", winners)

    # Tier 3: Visual / Spatial fallback (canvas widgets, custom-drawn controls)
    if allow_visual and surface.visuals:
        vpool = surface.visuals
        if near_n:
            vscoped = [v for v in vpool if near_n in normalize(v.near) or near_n in normalize(v.label)]
            if vscoped:
                vpool = vscoped
        q_toks = _tokens(q)
        v_hits: list[tuple[float, VisualRegion]] = []
        for v in vpool:
            vl = normalize(v.label)
            vcombined = normalize(f"{v.color} {v.label}")
            if vl == q or vcombined == q:
                v_hits.append((1.0 * v.confidence, v))
            elif q in vl or q in vcombined:
                v_hits.append((0.85 * v.confidence, v))
            else:
                vtoks = _tokens(vcombined)
                if q_toks and vtoks:
                    ov = len(q_toks & vtoks) / len(q_toks)
                    if ov >= 0.5:
                        v_hits.append((0.75 * ov * v.confidence, v))
        if v_hits:
            v_hits.sort(key=lambda x: x[0], reverse=True)
            top = v_hits[0][0]
            winners = [v for s, v in v_hits if abs(s - top) < 0.05]
            if len(winners) == 1:
                return TargetMatch("visual", visual=winners[0], score=top)
            raise AmbiguousTarget(f"{len(winners)} visual regions tie for {query!r}", winners)

    raise TargetNotFound(f"no control or visual region matched {query!r}" + (f" near {near!r}" if near else ""))


class _SurfaceHTMLParser(HTMLParser):
    """Lightweight HTML parser that extracts tables, div-cards, shadow DOM, modals, inputs & canvas regions."""

    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title = ""
        self._in_title = False
        self._next_id = 1
        self.controls: list[ControlNode] = []
        self.tables: list[dict] = []
        self.card_blocks: list[dict] = []
        self.visuals: list[VisualRegion] = []
        self.overlays: list[Overlay] = []
        self.lines: list[str] = []
        self.typed_fields: list[dict] = []

        self._modal_stack: list[dict] = []
        self._card_stack: list[dict] = []
        self._shadow_stack: list[str] = []
        self._control_stack: list[dict] = []
        self._table: dict | None = None
        self._row: list[str] | None = None
        self._row_header = False
        self._cell: list[str] | None = None

    def _current_near(self) -> str:
        if self._card_stack:
            return " ".join(self._card_stack[-1]["text_parts"]).strip()
        if self._modal_stack:
            return self._modal_stack[-1]["title"]
        return ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        role = ad.get("role", "").lower()
        cls = ad.get("class", "")

        if t == "title":
            self._in_title = True
            return

        # Shadow DOM declarative root
        if t == "template" and "shadowrootmode" in ad:
            self._shadow_stack.append(ad.get("data-host", "shadow-host"))
            return

        # Modal / overlay detection
        if role in ("dialog", "alertdialog") or "data-overlay" in ad:
            kind = ad.get("data-overlay") or ("banner" if role == "alertdialog" and "banner" in cls else "modal")
            self._modal_stack.append({
                "id": ad.get("id") or f"overlay-{len(self.overlays) + 1}",
                "title": ad.get("aria-label") or ad.get("data-title") or "Dialog",
                "kind": kind,
                "text_parts": [],
                "dismiss_id": None,
                "confirm_id": None,
            })

        # Card detection (Tailwind / React div-cards without <table>)
        if "data-card" in ad or role in ("article", "listitem") or any(w in cls.split() for w in ("card", "ticket-card", "item-card")):
            data = {k[5:]: v for k, v in ad.items() if k.startswith("data-") and k != "data-card"}
            self._card_stack.append({"data": data, "text_parts": [], "control_indices": []})

        # HTML Table tracking
        if t == "table":
            self._table = {"columns": [], "rows": []}
        elif t == "tr" and self._table is not None:
            self._row = []
            self._row_header = False
        elif t in ("th", "td") and self._row is not None:
            if t == "th":
                self._row_header = True
            self._cell = []

        # Canvas visual regions metadata (for offline/test or annotated visual grounding)
        if t == "canvas" and ad.get("data-regions"):
            try:
                regs = json.loads(ad["data-regions"])
                for idx, r in enumerate(regs):
                    self.visuals.append(VisualRegion(
                        id=str(r.get("id") or f"vis-{idx + 1}"),
                        label=str(r.get("label") or ""),
                        bbox=(int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"])),
                        color=str(r.get("color") or ""),
                        confidence=float(r.get("confidence", 1.0)),
                        near=str(r.get("near") or self._current_near()),
                    ))
            except (ValueError, KeyError, TypeError):
                pass

        # Controls: button, a, input, textarea, select
        enabled = "disabled" not in ad
        in_modal = bool(self._modal_stack)
        shadow_host = self._shadow_stack[-1] if self._shadow_stack else ""
        if t in ("button", "a") or role == "button":
            cid = self._next_id
            self._next_id += 1
            href = urljoin(self.base_url, ad["href"]) if t == "a" and ad.get("href") else ""
            crole = "link" if t == "a" and role != "button" else "button"
            self._control_stack.append({
                "id": cid,
                "role": crole,
                "aria_hint": ad.get("aria-label") or ad.get("title") or ad.get("data-action") or "",
                "href": href,
                "enabled": enabled,
                "shadow_host": shadow_host,
                "in_modal": in_modal,
                "text_parts": [],
                "card": self._card_stack[-1] if self._card_stack else None,
                "modal": self._modal_stack[-1] if self._modal_stack else None,
            })
        elif t in ("input", "textarea", "select"):
            itype = ad.get("type", "text").lower() if t == "input" else t
            cid = self._next_id
            self._next_id += 1
            is_pw = itype == "password"
            crole = "tick" if itype == "checkbox" else "choice" if itype == "radio" else "list" if t == "select" else "button" if itype in ("submit", "button") else "box"
            label = ad.get("aria-label") or ad.get("placeholder") or ad.get("name") or ad.get("value", "") if crole == "button" else (ad.get("aria-label") or ad.get("placeholder") or ad.get("name") or "")
            val = "" if is_pw else ad.get("value", "")
            node = ControlNode(
                id=cid,
                role=crole,
                name=label,
                value=val,
                near=self._current_near(),
                enabled=enabled,
                is_password=is_pw,
                shadow_host=shadow_host,
                aria_hint=ad.get("title") or "",
                in_modal=in_modal,
            )
            self.controls.append(node)
            if crole == "box" and val:
                self.typed_fields.append({"label": label, "value": val, "is_password": is_pw})

    def handle_data(self, data: str):
        txt = _SPACE.sub(" ", data).strip()
        if not txt:
            return
        if self._in_title:
            self.title = (self.title + " " + txt).strip()
        if self._cell is not None:
            self._cell.append(txt)
        if self._card_stack:
            self._card_stack[-1]["text_parts"].append(txt)
        if self._modal_stack:
            self._modal_stack[-1]["text_parts"].append(txt)
        if self._control_stack:
            self._control_stack[-1]["text_parts"].append(txt)
        self.lines.append(txt)

    def handle_endtag(self, tag: str):
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "template" and self._shadow_stack:
            self._shadow_stack.pop()
        elif t in ("th", "td") and self._cell is not None and self._row is not None:
            self._row.append(" ".join(self._cell).strip())
            self._cell = None
        elif t == "tr" and self._row is not None and self._table is not None:
            if self._row:
                if self._row_header and not self._table["columns"]:
                    self._table["columns"] = self._row
                else:
                    cols = self._table["columns"] or [f"col_{i + 1}" for i in range(len(self._row))]
                    row_dict = {cols[i] if i < len(cols) else f"col_{i + 1}": cell for i, cell in enumerate(self._row)}
                    self._table["rows"].append(row_dict)
            self._row = None
        elif t == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None
        elif self._control_stack and t in ("button", "a", "div", "span"):
            top = self._control_stack[-1]
            if (t == "button" and top["role"] == "button") or (t == "a" and top["role"] == "link") or (t in ("div", "span") and top["role"] == "button"):
                self._control_stack.pop()
                name = " ".join(top["text_parts"]).strip()
                near = " ".join(top["card"]["text_parts"]).strip() if top["card"] else (top["modal"]["title"] if top["modal"] else "")
                node = ControlNode(
                    id=top["id"],
                    role=top["role"],
                    name=name,
                    near=near,
                    href=top["href"],
                    enabled=top["enabled"],
                    shadow_host=top["shadow_host"],
                    aria_hint=top["aria_hint"],
                    in_modal=top["in_modal"],
                )
                idx = len(self.controls)
                self.controls.append(node)
                if top["card"] is not None:
                    top["card"]["control_indices"].append(idx)
                if top["modal"] is not None:
                    lbl = normalize(name or top["aria_hint"])
                    if _DISMISS_WORDS.fullmatch(lbl):
                        top["modal"]["dismiss_id"] = node.id
                    elif _COMMIT_WORDS.search(lbl):
                        top["modal"]["confirm_id"] = node.id

        # Close card if tag ends (note: div cards close naturally when inner text finishes)
        if self._card_stack and t in ("article", "li", "div"):
            card = self._card_stack.pop()
            full_text = " ".join(card["text_parts"]).strip()
            for idx in card["control_indices"]:
                c = self.controls[idx]
                self.controls[idx] = ControlNode(
                    id=c.id, role=c.role, name=c.name, value=c.value, near=full_text, href=c.href,
                    enabled=c.enabled, is_password=c.is_password, shadow_host=c.shadow_host,
                    aria_hint=c.aria_hint, bbox=c.bbox, in_modal=c.in_modal,
                )
            self.card_blocks.append({"data": card["data"], "text": full_text})

        if self._modal_stack and t in ("dialog", "div", "section"):
            # Only close modal when we actually match an active dialog frame
            if t == "dialog" or len(self._modal_stack) > 0 and self._modal_stack[-1]["kind"] in ("banner", "modal", "confirm"):
                m = self._modal_stack.pop()
                self.overlays.append(Overlay(
                    id=m["id"],
                    title=m["title"],
                    kind=m["kind"],
                    text=" ".join(m["text_parts"]).strip(),
                    dismiss_control_id=m["dismiss_id"],
                    confirm_control_id=m["confirm_id"],
                ))


def parse_html_surface(html: str, url: str, *, title: str = "", app: str = "chrome.exe") -> Surface:
    """Parse real HTML (tables, div-cards, shadow DOM, modals, canvas regions) into a Surface."""
    parser = _SurfaceHTMLParser(url)
    parser.feed(html)
    parser.close()
    cards = extract_cards(parser.card_blocks)
    return Surface(
        kind="web",
        app=app,
        title=title or parser.title or url,
        url=url,
        controls=parser.controls,
        tables=parser.tables,
        cards=cards,
        visuals=parser.visuals,
        overlays=parser.overlays,
        lines=parser.lines,
        typed_fields=parser.typed_fields,
    )


def from_window(window, *, visuals: list[VisualRegion] | None = None) -> Surface:
    """Adapt an existing TerpPilot Window (UIA web or native desktop) into a unified Surface."""
    url = str(getattr(window, "url", "") or "")
    app = str(getattr(window, "app", "") or "")
    title = str(getattr(window, "title", "") or "")
    kind = "web" if url_origin(url) else "desktop"
    role_map = {
        "Button": "button", "SplitButton": "button", "MenuItem": "button",
        "Hyperlink": "link", "Edit": "box", "Spinner": "box", "Slider": "box",
        "ComboBox": "list", "CheckBox": "tick", "RadioButton": "choice",
        "ListItem": "row", "TabItem": "tab",
    }
    rows_map = getattr(window, "rows", None) or {}
    body = getattr(window, "body", None) or list(rows_map.values())
    controls: list[ControlNode] = []
    typed_fields: list[dict] = []
    lines: list[str] = []
    for idx, r in enumerate(body):
        if not isinstance(r, dict):
            continue
        raw_role = str(r.get("role") or "")
        label = str(r.get("label") or "")
        val = "" if r.get("is_password") else str(r.get("value") or "")
        if raw_role in ("Text", "DataItem") and label:
            lines.append(label)
            continue
        mapped = role_map.get(raw_role)
        if not mapped:
            continue
        cid = int(r.get("id", idx + 1))
        at = r.get("at")
        bbox = (int(at[0]), int(at[1]), max(1, int(at[2] - at[0])), max(1, int(at[3] - at[1]))) if isinstance(at, (list, tuple)) and len(at) == 4 else None
        controls.append(ControlNode(
            id=cid,
            role=mapped,
            name=label,
            value=val,
            near=str(r.get("near") or ""),
            href=val if mapped == "link" else "",
            enabled=r.get("enabled", True) is not False,
            is_password=bool(r.get("is_password")),
            aria_hint=str(r.get("hint") or ""),
            bbox=bbox,
        ))
        if mapped == "box" and val:
            typed_fields.append({"label": label, "value": val, "is_password": bool(r.get("is_password"))})
    return Surface(
        kind=kind,
        app=app,
        title=title,
        url=url,
        controls=controls,
        visuals=list(visuals or ()),
        lines=lines,
        typed_fields=typed_fields,
    )
