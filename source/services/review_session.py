"""Framework-agnostic Lector & Review Comment presenter (normalized over `review/comments.json`)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import uuid
import xml.etree.ElementTree as ET
import yaml

from source.core.book.models import ReviewComment, can_actor_comment, utc_now
from source.core.living_book import LivingBook
from source.core.parser import (
    CallBlock,
    HeadingBlock,
    LabeledBlock,
    ParagraphBlock,
    extract_translatable_segments,
    parse_document,
)
from source.core.publishing import TypstSubsetError
from source.core.segmentation import SegmentationRule

XLIFF_NS = "urn:oasis:names:tc:xliff:document:1.2"

@dataclass(frozen=True)
class ReviewAnchorItem:
    file_stem: str
    anchor: str
    source_text: str
    target_text: str = ""
    segment_status: str = ""   # "" for source blocks; "new" | "translated" | "approved"
    open_comments: int = 0

@dataclass(frozen=True)
class ResolvedCommentView:
    id: str
    scope: str
    lang: str
    anchor: str
    actor_id: str
    actor_name: str
    body: str
    status: str
    created_at: str

@dataclass
class ReviewState:
    book_id: str
    actor_id: str
    scope: str = "source"          # "source" | "translation"
    source_lang: str = "de"
    target_lang: str = "en"
    permitted_scopes: list[str] = field(default_factory=lambda: ["source", "translation"])
    chapters: list[str] = field(default_factory=list)
    active_stem: str = ""
    items: list[ReviewAnchorItem] = field(default_factory=list)
    selected_anchor: str = ""
    thread: list[ResolvedCommentView] = field(default_factory=list)
    can_comment: bool = False
    can_approve: bool = False
    status_message: str = "Ready"

def _read_xliff_units(xlf_path: Path) -> dict[str, tuple[str, str]]:
    """Returns `{segment_key: (target_text, state)}` from an XLIFF 1.2 file."""
    if not xlf_path.is_file():
        return {}
    tree = ET.parse(xlf_path)
    tag_tu = f"{{{XLIFF_NS}}}trans-unit"
    tag_tgt = f"{{{XLIFF_NS}}}target"
    result: dict[str, tuple[str, str]] = {}
    for tu in tree.getroot().findall(f".//{tag_tu}"):
        uid = tu.attrib.get("id", "")
        tgt_el = tu.find(tag_tgt)
        tgt_txt = (tgt_el.text or "") if tgt_el is not None else ""
        state = tgt_el.attrib.get("state", "translated" if tgt_txt.strip() else "new") if tgt_el is not None else "new"
        result[uid] = (tgt_txt, state)
    return result

def _set_xliff_unit_state(xlf_path: Path, anchor: str, new_state: str) -> None:
    """Updates `<target state="...">` for `anchor` inside an XLIFF 1.2 file."""
    ET.register_namespace("", XLIFF_NS)
    tree = ET.parse(xlf_path)
    tag_tu = f"{{{XLIFF_NS}}}trans-unit"
    tag_tgt = f"{{{XLIFF_NS}}}target"
    for tu in tree.getroot().findall(f".//{tag_tu}"):
        if tu.attrib.get("id") == anchor:
            tgt_el = tu.find(tag_tgt)
            if tgt_el is None:
                tgt_el = ET.SubElement(tu, tag_tgt)
                tgt_el.text = ""
            tgt_el.set("state", new_state)
            break
    tree.write(xlf_path, encoding="utf-8", xml_declaration=True)

class ReviewSession:
    """Normalized review & comment presenter for `source_editor` and `translation_editor`."""

    COMMENTS_REL_PATH = "review/comments.json"

    def __init__(self, book: LivingBook, *, source_lang: str = "de", target_lang: str = "en") -> None:
        self.book = book
        self.state = ReviewState(
            book_id=book.book_id,
            actor_id=book.actor_id,
            source_lang=source_lang,
            target_lang=target_lang,
        )
        self._raw_comments: list[ReviewComment] = []

    def open_book(self, *, online: bool = True) -> ReviewState:
        self.book.startup(online=online)
        members = self.book.get_team_members()
        me = next((m for m in members if m.actor_id == self.book.actor_id), None)
        roles = set(me.roles) if me else set()
        if "translation_editor" in roles and not ({"originator", "author", "source_editor"} & roles):
            self.state.scope = "translation"
            if me and me.allowed_langs and "*" not in me.allowed_langs:
                self.state.target_lang = me.allowed_langs[0]
        return self.refresh()

    def _detect_source_lang(self) -> str:
        cfg_path = self.book.workspace_dir / "config.yaml"
        if cfg_path.is_file():
            cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
            if cfg.get("source_lang"):
                return str(cfg["source_lang"])
            src_dir_cfg = str((cfg.get("project") or {}).get("source_dir", ""))
            if src_dir_cfg.startswith("src_"):
                return src_dir_cfg.removeprefix("src_")
        src_dirs = sorted((self.book.workspace_dir / "typst").glob("src_*"))
        if src_dirs:
            return src_dirs[0].name.removeprefix("src_")
        return self.state.source_lang

    def _apply_role_constraints(self, roles: set[str], allowed_langs: list[str]) -> list[str]:
        can_src = bool({"originator", "author", "source_editor"} & roles)
        can_tgt = bool({"originator", "translator", "translation_editor"} & roles)

        permitted: list[str] = []
        if can_src:
            permitted.append("source")
        if can_tgt:
            permitted.append("translation")
        if not permitted:
            permitted = ["source"]

        if self.state.scope not in permitted:
            self.state.scope = permitted[0]

        if self.state.scope == "translation" and allowed_langs and "*" not in allowed_langs:
            if self.state.target_lang not in allowed_langs:
                self.state.target_lang = allowed_langs[0]

        return permitted


    def _load_comments(self) -> list[ReviewComment]:
        path = self.book.workspace_dir / self.COMMENTS_REL_PATH
        if not path.is_file():
            return []
        data = json.loads(self.book.read_text(self.COMMENTS_REL_PATH))
        return [ReviewComment(**c) for c in data.get("comments", [])]

    def _save_comments(self, comments: list[ReviewComment]) -> None:
        payload = json.dumps({"comments": [asdict(c) for c in comments]}, indent=2)
        self.book.write_text(self.COMMENTS_REL_PATH, payload, actor_id=self.book.actor_id)
        self.book.save_local()

    def _load_seg_rules(self) -> list[SegmentationRule] | None:
        cfg_path = self.book.workspace_dir / "config.yaml"
        if not cfg_path.is_file():
            return None
        cfg = yaml.safe_load(self.book.read_text("config.yaml")) or {}
        raw_rules = (cfg.get("segmentation") or {}).get(self.state.source_lang)
        if not isinstance(raw_rules, list) or not raw_rules:
            return None
        return [
            SegmentationRule.from_dict(r)
            for r in raw_rules
            if isinstance(r, dict) and "before" in r and "after" in r
        ]

    def set_scope(self, scope: str, *, target_lang: str | None = None) -> ReviewState:
        if scope not in ("source", "translation"):
            raise ValueError(f"Unsupported review scope: {scope}")
        members = self.book.get_team_members()
        me = next((m for m in members if m.actor_id == self.book.actor_id), None)
        roles = set(me.roles) if me else set()
        allowed_langs = list(me.allowed_langs) if me else []
        permitted = self._apply_role_constraints(roles, allowed_langs)
        if scope not in permitted:
            raise PermissionError(f"Actor '{self.book.actor_id}' is not permitted for scope '{scope}'.")
        if (
            scope == "translation"
            and target_lang
            and "originator" not in roles
            and "*" not in allowed_langs
            and target_lang not in allowed_langs
        ):
            raise PermissionError(
                f"Actor '{self.book.actor_id}' is not permitted for target language '{target_lang}'."
            )
        self.state.scope = scope
        if target_lang:
            self.state.target_lang = target_lang
        return self.refresh()


    def select_chapter(self, file_stem: str) -> ReviewState:
        self.state.active_stem = file_stem
        self.state.selected_anchor = ""
        return self.refresh()

    def select_anchor(self, anchor: str) -> ReviewState:
        self.state.selected_anchor = anchor
        self._rebuild_thread()
        return self.state

    def refresh(self) -> ReviewState:
        self.state.actor_id = self.book.actor_id
        self.state.source_lang = self._detect_source_lang()
        self._raw_comments = self._load_comments()
        members = self.book.get_team_members()
        me = next((m for m in members if m.actor_id == self.book.actor_id), None)
        roles = set(me.roles) if me else set()
        allowed_langs = list(me.allowed_langs) if me else []

        self.state.permitted_scopes = self._apply_role_constraints(roles, allowed_langs)
        active_lang = self.state.source_lang if self.state.scope == "source" else self.state.target_lang

        try:
            can_actor_comment(members, self.book.actor_id, scope=self.state.scope, lang=active_lang)
            self.state.can_comment = True
        except PermissionError:
            self.state.can_comment = False

        me = next((m for m in members if m.actor_id == self.book.actor_id), None)
        roles = set(me.roles) if me else set()
        self.state.can_approve = (
            self.state.scope == "translation"
            and self.state.can_comment
            and bool({"originator", "translation_editor"} & roles)
        )

        src_dir = self.book.workspace_dir / "typst" / f"src_{self.state.source_lang}"
        chapters = sorted(
            p.stem for p in src_dir.glob("*.typ") if p.stem not in ("main", "01_first_page", "02_toc")
        ) if src_dir.is_dir() else []
        self.state.chapters = chapters
        if not self.state.active_stem or self.state.active_stem not in chapters:
            self.state.active_stem = chapters[0] if chapters else ""

        open_counts: dict[str, int] = {}
        for c in self._raw_comments:
            if c.scope == self.state.scope and c.lang == active_lang and c.status == "open":
                open_counts[c.anchor] = open_counts.get(c.anchor, 0) + 1

        items: list[ReviewAnchorItem] = []
        if self.state.active_stem:
            typ_path = src_dir / f"{self.state.active_stem}.typ"
            if typ_path.is_file():
                try:
                    blocks = parse_document(typ_path.read_text(encoding="utf-8"), filename=typ_path.name)
                except TypstSubsetError as exc:
                    self.state.status_message = f"Syntax error in {typ_path.name}: {exc}"
                if self.state.scope == "source":
                    for b in blocks:
                        if not isinstance(b, LabeledBlock) or b.label.startswith("_"):
                            continue
                        if isinstance(b, (HeadingBlock, ParagraphBlock)):
                            txt = b.text.strip()
                        elif isinstance(b, CallBlock):
                            txt = (b.body or "").strip()
                        else:
                            txt = ""
                        if txt:
                            items.append(
                                ReviewAnchorItem(
                                    file_stem=self.state.active_stem,
                                    anchor=b.label,
                                    source_text=txt,
                                    open_comments=open_counts.get(b.label, 0),
                                )
                            )
                else:
                    extracted = extract_translatable_segments(blocks, rules=self._load_seg_rules())
                    xlf_path = (
                        self.book.workspace_dir
                        / "i18n"
                        / f"target_{self.state.target_lang}"
                        / f"{self.state.active_stem}_{self.state.target_lang}.xlf"
                    )
                    xlf_data = _read_xliff_units(xlf_path)
                    for seg_key, src_txt in extracted:
                        tgt_txt, st = xlf_data.get(seg_key, ("", "new"))
                        items.append(
                            ReviewAnchorItem(
                                file_stem=self.state.active_stem,
                                anchor=seg_key,
                                source_text=src_txt,
                                target_text=tgt_txt,
                                segment_status=st,
                                open_comments=open_counts.get(seg_key, 0),
                            )
                        )

        self.state.items = items
        if items and not any(it.anchor == self.state.selected_anchor for it in items):
            self.state.selected_anchor = items[0].anchor
        self._rebuild_thread()
        return self.state

    def _rebuild_thread(self) -> None:
        members_by_id = {m.actor_id: m.display_name for m in self.book.get_team_members()}
        active_lang = self.state.source_lang if self.state.scope == "source" else self.state.target_lang
        self.state.thread = [
            ResolvedCommentView(
                id=c.id,
                scope=c.scope,
                lang=c.lang,
                anchor=c.anchor,
                actor_id=c.actor_id,
                actor_name=members_by_id.get(c.actor_id, c.actor_id),
                body=c.body,
                status=c.status,
                created_at=c.created_at,
            )
            for c in self._raw_comments
            if c.scope == self.state.scope
               and c.lang == active_lang
               and c.anchor == self.state.selected_anchor
        ]

    def add_comment(self, body: str, *, anchor: str | None = None) -> ReviewState:
        clean_body = body.strip()
        if not clean_body:
            raise ValueError("Comment text must not be empty.")
        target_anchor = anchor or self.state.selected_anchor
        if not target_anchor:
            raise ValueError("No paragraph or segment selected.")

        active_lang = self.state.source_lang if self.state.scope == "source" else self.state.target_lang
        can_actor_comment(
            self.book.get_team_members(),
            self.book.actor_id,
            scope=self.state.scope,
            lang=active_lang,
        )

        comments = self._load_comments()
        comments.append(
            ReviewComment(
                id=f"cmt_{uuid.uuid4().hex[:8]}",
                scope=self.state.scope,
                lang=active_lang,
                anchor=target_anchor,
                actor_id=self.book.actor_id,
                body=clean_body,
                status="open",
                created_at=utc_now(),
            )
        )
        self._save_comments(comments)
        self.state.status_message = f"Added review comment on {target_anchor}."
        return self.refresh()

    def set_comment_status(self, comment_id: str, status: str) -> ReviewState:
        if status not in ("open", "resolved"):
            raise ValueError(f"Invalid comment status: {status}")
        comments = self._load_comments()
        for c in comments:
            if c.id == comment_id:
                c.status = status
                break
        self._save_comments(comments)
        self.state.status_message = f"Comment {comment_id} marked as {status}."
        return self.refresh()

    def set_segment_approval(self, anchor: str, *, approved: bool) -> ReviewState:
        if self.state.scope != "translation":
            raise ValueError("Segment approval applies only to translation scope.")
        if not self.state.can_approve:
            raise PermissionError("Actor lacks `translation_editor` permission for this language.")

        xlf_rel = (
            f"i18n/target_{self.state.target_lang}/"
            f"{self.state.active_stem}_{self.state.target_lang}.xlf"
        )
        xlf_path = self.book.workspace_dir / xlf_rel
        if not xlf_path.is_file():
            raise FileNotFoundError(f"XLIFF file not found: {xlf_rel}")

        xlf_data = _read_xliff_units(xlf_path)
        tgt_txt, _ = xlf_data.get(anchor, ("", "new"))
        new_status = "approved" if approved else ("translated" if tgt_txt.strip() else "new")
        _set_xliff_unit_state(xlf_path, anchor, new_status)
        self.book.write_text(xlf_rel, xlf_path.read_text(encoding="utf-8"), actor_id=self.book.actor_id)
        self.book.save_local()
        self.state.status_message = f"Segment {anchor} set to '{new_status}'."
        return self.refresh()

