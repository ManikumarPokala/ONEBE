"""Game pack loader, schema validator, and knowledge-base lookup (E04-S01 to E04-S04)."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import Request

from onebe_api.schemas import ContractValidationError, resolve_schemas_dir, validate_document


class GamePackError(ValueError):
    """Raised when a game pack file cannot be loaded or violates contract/integrity rules."""


# Categories that hold game facts and may verify a lesson claim (PRD §8). `scope` entries describe
# what a GG Life page says it teaches and `ip_policy` entries summarise publisher legal terms: both
# are reference material and never verify a claim (game-pack.schema.json, knowledgeEntry).
CLAIM_CATEGORIES = frozenset(
    {"mechanics", "weapons", "maps", "economy", "roles", "strategy", "meta", "rules", "edition"}
)

# Minimum number of distinct shared content words before a KB entry counts as a candidate match.
MIN_KB_TOKEN_OVERLAP = 2


@dataclass(frozen=True)
class KnowledgeEntry:
    id: str
    category: str
    title: str
    fact: str
    tags: tuple[str, ...]
    status: str
    source_label: str | None
    source_urls: tuple[str, ...]
    verified_at: str | None

    @property
    def can_verify_claims(self) -> bool:
        return self.category in CLAIM_CATEGORIES


@dataclass(frozen=True)
class GamePack:
    id: str
    name: str
    edition: str
    publisher: str
    trademark_notice: str
    patch_version: str
    patch_status: str
    patch_source_url: str | None
    patch_checked_at: str
    enabled: bool
    regions: tuple[str, ...]
    modes: tuple[str, ...]
    default_module_count: int
    default_lessons_per_module: int
    default_target_video_minutes: float
    knowledge_base: tuple[KnowledgeEntry, ...]
    pronunciation_lexicon: dict[str, str]
    real_maps: tuple[str, ...]
    real_locations: tuple[str, ...]
    generic_map_terms: frozenset[str]
    _document: dict[str, Any] = field(repr=False, compare=False)

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "patch_version": self.patch_version,
            "enabled": self.enabled,
        }

    def to_document(self) -> dict[str, Any]:
        """Return a fresh copy of the validated pack document (callers may mutate it freely)."""
        return copy.deepcopy(self._document)

    def verified_source_ids(self) -> frozenset[str]:
        """Ids of verified game-fact entries a lesson claim may cite (never scope or ip_policy)."""
        return frozenset(
            entry.id
            for entry in self.knowledge_base
            if entry.status == "verified" and entry.can_verify_claims
        )

    def forbidden_map_terms(self) -> frozenset[str]:
        """Every lowercased real map and location name (the full guardrail 3 denylist)."""
        return frozenset(name.lower() for name in (*self.real_maps, *self.real_locations))

    def find_real_map_references(self, texts: Iterable[str]) -> list[str]:
        """Real map/location names found in one diagram's title and labels (guardrail 3, E10-S01).

        Matching is case-insensitive and phrase-aware: a name matches only as whole words, so
        "Bind" does not match "binding" and "A Main" does not match "a maintenance". Names listed in
        the pack's `generic_terms` are ordinary words too ("School", "C Long"), so they count only
        when a distinctive name from the same pack also appears in the same diagram.
        """
        lowered = [text.lower() for text in texts]
        names = (*self.real_maps, *self.real_locations)
        hits = [name for name in names if any(_phrase_in(name, text) for text in lowered)]
        distinctive = [name for name in hits if name.lower() not in self.generic_map_terms]
        if not distinctive:
            return []
        return sorted(set(hits), key=str.lower)


def _phrase_in(name: str, lowered_text: str) -> bool:
    words = name.lower().split()
    pattern = r"(?<![a-z0-9])" + r"\s+".join(re.escape(w) for w in words) + r"(?![a-z0-9])"
    return re.search(pattern, lowered_text) is not None


def resolve_game_packs_dir(override: str | None = None) -> Path:
    """Locate game_packs/ in explicit override, checkout, cwd, or container (/app)."""
    if override:
        path = Path(override).resolve()
        if not path.is_dir():
            msg = f"Game packs directory not found: {path}"
            raise GamePackError(msg)
        return path

    parents = Path(__file__).resolve().parents
    repo_root = parents[4] if len(parents) > 4 else parents[-1]
    for candidate in (
        repo_root / "game_packs",
        Path.cwd() / "game_packs",
        Path("/app/game_packs"),
    ):
        if candidate.is_dir():
            return candidate
    msg = "Unable to locate game_packs directory; set ONEBE_GAME_PACKS_DIR"
    raise GamePackError(msg)


def _parse_pack(path: Path, schemas_dir: Path) -> GamePack:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GamePackError(f"{path.name}: failed to read JSON ({exc})") from exc
    if not isinstance(raw, dict):
        raise GamePackError(f"{path.name}: root value must be a JSON object")

    try:
        validate_document("game-pack", raw, schemas_dir=schemas_dir)
    except ContractValidationError as exc:
        raise GamePackError(f"{path.name}: {exc}") from exc

    pack_id: str = raw["id"]
    if pack_id != path.stem:
        raise GamePackError(f"{path.name}: id {pack_id!r} must match filename stem {path.stem!r}")

    kb_entries: list[KnowledgeEntry] = []
    seen_kb_ids: set[str] = set()
    for item in raw["knowledge_base"]:
        entry_id: str = item["id"]
        if entry_id in seen_kb_ids:
            raise GamePackError(f"{path.name}: duplicate knowledge_base id {entry_id!r}")
        seen_kb_ids.add(entry_id)
        source = item.get("source")
        sources = [source, *item.get("additional_sources", [])] if isinstance(source, dict) else []
        kb_entries.append(
            KnowledgeEntry(
                id=entry_id,
                category=item["category"],
                title=item["title"],
                fact=item["fact"],
                tags=tuple(item["tags"]),
                status=item["status"],
                source_label=source["label"] if isinstance(source, dict) else None,
                source_urls=tuple(s["url"] for s in sources if "url" in s),
                verified_at=item.get("verified_at"),
            )
        )

    lexicon: dict[str, str] = {}
    seen_terms_lower: set[str] = set()
    for lex in raw["pronunciation_lexicon"]:
        term: str = lex["term"]
        key = term.lower()
        if key in seen_terms_lower:
            raise GamePackError(f"{path.name}: duplicate pronunciation_lexicon term {term!r}")
        seen_terms_lower.add(key)
        lexicon[term] = lex["ipa"]

    defaults = raw["defaults"]
    map_data = raw["real_map_and_location_names"]
    listed_names = {name.lower() for name in (*map_data["maps"], *map_data["locations"])}
    generic = frozenset(term.lower() for term in map_data.get("generic_terms", []))
    stray = sorted(generic - listed_names)
    if stray:
        raise GamePackError(f"{path.name}: generic_terms not listed in maps or locations: {stray}")
    patch_source = raw.get("patch_source")
    return GamePack(
        id=pack_id,
        name=raw["name"],
        edition=raw["edition"],
        publisher=raw["publisher"],
        trademark_notice=raw["trademark_notice"],
        patch_version=raw["patch_version"],
        patch_status=raw["patch_status"],
        patch_source_url=patch_source["url"] if isinstance(patch_source, dict) else None,
        patch_checked_at=raw["patch_checked_at"],
        enabled=bool(raw["enabled"]),
        regions=tuple(raw["regions"]),
        modes=tuple(raw["modes"]),
        default_module_count=int(defaults["module_count"]),
        default_lessons_per_module=int(defaults["lessons_per_module"]),
        default_target_video_minutes=float(defaults["target_video_minutes"]),
        knowledge_base=tuple(kb_entries),
        pronunciation_lexicon=lexicon,
        real_maps=tuple(map_data["maps"]),
        real_locations=tuple(map_data["locations"]),
        generic_map_terms=generic,
        _document=raw,
    )


_WORD_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "are", "from", "that", "this", "into", "its", "their",
        "your", "you", "can", "per", "each", "use", "uses", "not", "but", "all", "any", "one",
        "two", "was", "has", "have", "will", "been", "when", "where", "which", "what", "who",
        "how", "than", "then", "them", "they", "our", "out", "off", "over", "under", "also",
        "more", "most", "such", "only", "very",
    }
)  # fmt: skip


def _tokens(text: str) -> set[str]:
    return {
        tok for tok in _WORD_RE.findall(text.lower()) if len(tok) >= 3 and tok not in _STOPWORDS
    }


class GamePackRegistry:
    """Dynamic directory-backed registry of schema-validated Game Packs (E04-S01)."""

    def __init__(
        self,
        packs: dict[str, GamePack],
        *,
        enabled_overrides: Callable[[], dict[str, bool]] | None = None,
    ) -> None:
        self._packs = dict(sorted(packs.items()))
        self._overrides = enabled_overrides

    def set_enabled_overrides_loader(self, loader: Callable[[], dict[str, bool]] | None) -> None:
        """Attach a runtime override loader backed by persistent admin settings."""
        self._overrides = loader

    def _current_overrides(self) -> dict[str, bool]:
        return self._overrides() if self._overrides is not None else {}

    def is_enabled(self, pack: GamePack) -> bool:
        return self._current_overrides().get(pack.id, pack.enabled)

    @classmethod
    def from_dir(
        cls,
        packs_dir: Path | None = None,
        *,
        schemas_dir: Path | None = None,
    ) -> GamePackRegistry:
        directory = packs_dir or resolve_game_packs_dir()
        if not directory.is_dir():
            msg = f"Game packs directory not found: {directory}"
            raise GamePackError(msg)
        schema_root = schemas_dir or resolve_schemas_dir()
        loaded: dict[str, GamePack] = {}
        for path in sorted(directory.glob("*.json")):
            pack = _parse_pack(path, schema_root)
            loaded[pack.id] = pack
        return cls(loaded)

    def list_packs(self, *, include_disabled: bool = False) -> list[GamePack]:
        if include_disabled:
            return list(self._packs.values())
        overrides = self._current_overrides()
        return [p for p in self._packs.values() if overrides.get(p.id, p.enabled)]

    def list_summaries(self, *, include_disabled: bool = False) -> list[dict[str, Any]]:
        overrides = self._current_overrides()
        out: list[dict[str, Any]] = []
        for p in self._packs.values():
            effective = overrides.get(p.id, p.enabled)
            if include_disabled or effective:
                out.append({**p.summary(), "enabled": effective})
        return out

    def get(self, pack_id: str, *, include_disabled: bool = False) -> GamePack | None:
        pack = self._packs.get(pack_id)
        if pack is None:
            return None
        if not include_disabled and not self.is_enabled(pack):
            return None
        return pack

    def find_matching_kb_entries(
        self,
        pack_id: str,
        query_text: str,
        *,
        verified_only: bool = False,
        min_overlap: int = MIN_KB_TOKEN_OVERLAP,
    ) -> list[KnowledgeEntry]:
        """Candidate game-fact entries for a claim, ranked by shared content words.

        Only CLAIM_CATEGORIES entries are considered (never `scope` or `ip_policy`), and an entry
        needs at least `min_overlap` distinct shared words (stopwords and words under three letters
        ignored). This is a shortlist for claim checking, not a verification decision on its own.
        """
        if min_overlap < 1:
            msg = "min_overlap must be at least 1"
            raise ValueError(msg)
        pack = self._packs.get(pack_id)
        if pack is None:
            return []
        q_tokens = _tokens(query_text)
        if len(q_tokens) < min_overlap:
            return []
        scored: list[tuple[int, KnowledgeEntry]] = []
        for entry in pack.knowledge_base:
            if not entry.can_verify_claims:
                continue
            if verified_only and entry.status != "verified":
                continue
            entry_tokens = _tokens(f"{entry.title} {entry.fact} {' '.join(entry.tags)}")
            overlap = len(q_tokens & entry_tokens)
            if overlap >= min_overlap:
                scored.append((overlap, entry))
        scored.sort(key=lambda pair: (-pair[0], pair[1].id))
        return [entry for _, entry in scored]


def get_game_pack_registry(request: Request) -> GamePackRegistry:
    registry: GamePackRegistry = request.app.state.game_packs
    return registry
