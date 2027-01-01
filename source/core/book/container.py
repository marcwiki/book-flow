"""Packaging and scaffolding of self-contained `.book` archives (`BookContainer`)."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import re
import shutil
import tempfile

from source.core.book.models import TeamMember, sha256_bytes, utc_now, write_zip_atomic


class BookContainer:
    """Packs traditional directory-based books or scaffolds brand-new `.book` archives."""

    @staticmethod
    def pack_from_directory(
        book_dir: Path,
        out_book_path: Path,
        *,
        typst_lib_dir: Path | None = None,
        series_id: str = "",
        team: list[TeamMember] | None = None,
    ) -> Path:
        book_dir = Path(book_dir).resolve()
        out_book_path = Path(out_book_path).resolve()
        book_id = book_dir.name
        now = utc_now()

        with tempfile.TemporaryDirectory(prefix="bf_pack_") as tmp_dir:
            stage = Path(tmp_dir)
            (stage / "governance").mkdir(parents=True)
            (stage / "typst" / "lib").mkdir(parents=True)
            (stage / "i18n").mkdir(parents=True)

            cfg_file = book_dir / "config.yaml"
            if cfg_file.is_file():
                shutil.copy2(cfg_file, stage / "config.yaml")

            for child in book_dir.iterdir():
                if child.is_dir() and child.name.startswith("src_"):
                    shutil.copytree(child, stage / "typst" / child.name, dirs_exist_ok=True)
                elif child.is_dir() and child.name == "lib":
                    shutil.copytree(child, stage / "typst" / "lib", dirs_exist_ok=True)
                elif child.is_dir() and child.name == "images":
                    shutil.copytree(child, stage / "typst" / "images", dirs_exist_ok=True)
                elif child.is_dir() and child.name == "i18n":
                    shutil.copytree(child, stage / "i18n", dirs_exist_ok=True)
                elif child.is_dir() and child.name == "review":
                    shutil.copytree(child, stage / "review", dirs_exist_ok=True)

            if typst_lib_dir and Path(typst_lib_dir).is_dir():
                for typ in Path(typst_lib_dir).glob("*"):
                    if typ.is_file():
                        shutil.copy2(typ, stage / "typst" / "lib" / typ.name)

            existing_gov = book_dir / "governance"
            if team is None and existing_gov.is_dir() and (existing_gov / "team.json").is_file():
                shutil.copytree(existing_gov, stage / "governance", dirs_exist_ok=True)
            else:
                team_members = team or [
                    TeamMember(
                        actor_id="originator@local",
                        display_name="Originator",
                        roles=["originator", "author", "source_editor", "translator", "translation_editor", "publisher"],
                        allowed_langs=["*"],
                        can_delegate=True,
                    )
                ]
                (stage / "governance" / "team.json").write_text(
                    json.dumps({"members": [asdict(m) for m in team_members]}, indent=2),
                    encoding="utf-8",
                )

            file_hashes: dict[str, dict[str, str]] = {}
            for fp in sorted(stage.rglob("*")):
                if fp.is_file():
                    rel = fp.relative_to(stage).as_posix()
                    file_hashes[rel] = {
                        "sha256": sha256_bytes(fp.read_bytes()),
                        "updated_at": now,
                        "updated_by": "pack",
                    }

            manifest = {
                "format_version": 1,
                "book_id": book_id,
                "series_id": series_id or book_id,
                "updated_at": now,
                "subscribers": [],
                "files": file_hashes,
            }
            (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            write_zip_atomic(stage, out_book_path)

        return out_book_path

    @classmethod
    def create_new_book(
        cls,
        title: str,
        *,
        out_path: Path,
        originator_name: str,
        originator_email: str,
        source_lang: str = "de",
        roles: list[str] | None = None,
        book_id: str | None = None,
        series_id: str = "",
        typst_lib_dir: Path | None = None,
    ) -> Path:
        """
        Creates a brand-new, immediately compilable `.book` archive from a title
        and the originator's information (a 1:1 mapping between `actor_id` and `node_id`).
        """
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Book title must not be empty.")
        clean_email = originator_email.strip()
        if not clean_email:
            raise ValueError("Originator email must not be empty.")

        slug = re.sub(r"[^a-z0-9]+", "_", clean_title.lower()).strip("_") or "new_book"
        resolved_book_id = book_id or slug
        resolved_roles = roles or ["originator", "author", "publisher"]
        if "originator" not in resolved_roles:
            resolved_roles = ["originator", *resolved_roles]

        out_path = Path(out_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(prefix="bookflow_new_") as tmp:
            stage = Path(tmp) / resolved_book_id
            src_dir = stage / f"src_{source_lang}"
            src_dir.mkdir(parents=True, exist_ok=True)

            default_lib = typst_lib_dir or (
                Path(__file__).resolve().parents[2] / "assets" / "typst"
            )
            if default_lib.is_dir():
                shutil.copytree(default_lib, stage / "lib", dirs_exist_ok=True)

            safe_title = clean_title.replace('"', '\\"')
            safe_author = (originator_name.strip() or clean_email.split("@")[0]).replace('"', '\\"')
            (stage / "config.yaml").write_text(
                f'book_id: "{resolved_book_id}"\n'
                f'title: "{safe_title}"\n'
                f'author: "{safe_author}"\n'
                "price_cents: 2900\n"
                'currency: "CHF"\n'
                "project:\n"
                f'  book_prefix: "{resolved_book_id}"\n'
                f'  source_lang: "{source_lang}"\n'
                f'  source_dir: "src_{source_lang}"\n'
                '  i18n_source_dir: "i18n/source"\n'
                "targets:\n"
                f'  - lang: "{source_lang}"\n',
                encoding="utf-8",
            )

            (src_dir / "main.typ").write_text(
                '#import "/lib/mod.typ": *\n'
                '#include "01_chapter.typ"\n',
                encoding="utf-8",
            )

            (src_dir / "01_chapter.typ").write_text(
                f"= {clean_title} <sec_title>\n\n"
                "Your new book starts here. <p_intro>\n",
                encoding="utf-8",
            )

            team = [
                TeamMember(
                    actor_id=clean_email,
                    display_name=originator_name.strip() or clean_email.split("@")[0],
                    roles=resolved_roles,
                    allowed_langs=[source_lang, "*"] if "originator" in resolved_roles else [source_lang],
                    can_delegate=True,
                )
            ]

            return cls.pack_from_directory(
                stage,
                out_path,
                series_id=series_id,
                team=team,
            )

