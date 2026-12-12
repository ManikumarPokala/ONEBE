"""Admin-managed game pack toggles, model configuration, and monthly cost telemetry (E20)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, cast
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.audit import build_entry
from onebe_api.config import ModelApiStyle, Settings
from onebe_api.game_packs import GamePackRegistry
from onebe_api.models import (
    CourseRow,
    GamePackOverrideRow,
    PlatformSettingRow,
    RunRow,
    utcnow,
)
from onebe_api.security import User

_MODEL_CONFIG_KEY = "model_config"
_MONTH_RE = re.compile(r"^([0-9]{4})-(0[1-9]|1[0-2])$")
_ENDPOINT_PATHS = ("/v1", "/chat/completions", "/api/chat", "/api/generate")

# Hostname suffix pairs blocked under CLAUDE.md Rule 1 without storing literal vendor API hosts.
_DENIED_DOMAIN_PAIRS: frozenset[tuple[str, str]] = frozenset(
    {
        ("openai", "com"),
        ("anthropic", "com"),
        ("cohere", "ai"),
        ("cohere", "com"),
        ("mistral", "ai"),
        ("groq", "com"),
        ("elevenlabs", "io"),
        ("replicate", "com"),
        ("together", "xyz"),
        ("fireworks", "ai"),
        ("deepgram", "com"),
        ("assemblyai", "com"),
        ("openrouter", "ai"),
        ("deepseek", "com"),
        ("x", "ai"),
        ("perplexity", "ai"),
        ("ai21", "com"),
        ("voyageai", "com"),
        ("stability", "ai"),
        ("runwayml", "com"),
        ("play", "ht"),
        ("lmnt", "com"),
        ("murf", "ai"),
    }
)
_DENIED_GOOGLE_SUBS = frozenset({"generativelanguage", "aiplatform", "texttospeech", "speech"})
_DENIED_AZURE_SUBS = frozenset({"openai", "cognitiveservices", "services"})


def _is_denied_paid_ai_host(hostname: str) -> bool:
    host = hostname.strip().lower().rstrip(".")
    labels = [part for part in host.split(".") if part]
    if len(labels) < 2:
        return False
    if (labels[-2], labels[-1]) in _DENIED_DOMAIN_PAIRS:
        return True
    if (
        len(labels) >= 3
        and labels[-2:] == ["azure", "com"]
        and (
            any(lbl in _DENIED_AZURE_SUBS for lbl in labels[:-2])
            or (len(labels) >= 4 and labels[-3:] == ["ai", "azure", "com"])
        )
    ):
        return True
    if (
        len(labels) >= 3
        and labels[-2:] == ["googleapis", "com"]
        and any(
            lbl == sub or lbl.endswith(f"-{sub}")
            for lbl in labels[:-2]
            for sub in _DENIED_GOOGLE_SUBS
        )
    ):
        return True
    if (
        len(labels) >= 3
        and labels[-2:] == ["amazonaws", "com"]
        and any(lbl.startswith("bedrock-runtime") or lbl.startswith("polly") for lbl in labels[:-2])
    ):
        return True
    return (
        len(labels) >= 3 and labels[-2:] == ["huggingface", "co"] and "api-inference" in labels[:-2]
    )


def validate_model_base_url(url: str, *, deployed: bool) -> str:
    cleaned = url.strip()
    parts = urlsplit(cleaned)
    try:
        _ = parts.port
    except ValueError as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "model_base_url contains an invalid port number",
        ) from exc
    path = parts.path.rstrip("/")
    valid = (
        parts.scheme in {"http", "https"}
        and bool(parts.hostname)
        and not parts.username
        and not parts.password
        and not parts.query
        and not parts.fragment
        and not path.endswith(_ENDPOINT_PATHS)
        and not any(c.isspace() for c in cleaned)
    )
    if not valid:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "model_base_url must be an http(s) server root without credentials, query, or /v1 path",
        )
    if deployed and parts.scheme != "https":
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "model_base_url must use https in deployed environments",
        )
    hostname = parts.hostname or ""
    if _is_denied_paid_ai_host(hostname):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Hosted paid AI vendor APIs are forbidden by ONEBE policy (Rule 1)",
        )
    return cleaned


def _month_bounds(month: str | None) -> tuple[str, datetime, datetime]:
    if month is None:
        now = utcnow()
        year, mon = now.year, now.month
    else:
        matched = _MONTH_RE.fullmatch(month.strip())
        if matched is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "month must use YYYY-MM format (e.g. 2026-12)"
            )
        year = int(matched.group(1))
        mon = int(matched.group(2))
    start = datetime(year, mon, 1, tzinfo=UTC)
    end = datetime(year + (1 if mon == 12 else 0), 1 if mon == 12 else mon + 1, 1, tzinfo=UTC)
    return f"{year:04d}-{mon:02d}", start, end


class AdminSettingsService:
    """Manages persistent Admin settings, game pack overrides, and monthly cost telemetry."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        *,
        settings: Settings,
        game_packs: GamePackRegistry,
    ) -> None:
        self._factory = session_factory
        self._settings = settings
        self._packs = game_packs

    def get_game_pack_overrides(self) -> dict[str, bool]:
        with self._factory() as session:
            rows = list(session.scalars(select(GamePackOverrideRow)).all())
            return {row.pack_id: bool(row.enabled) for row in rows}

    def set_game_pack_enabled(
        self,
        pack_id: str,
        *,
        enabled: bool,
        actor: User,
    ) -> dict[str, Any]:
        pack = self._packs.get(pack_id, include_disabled=True)
        if pack is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Game pack not found")
        now = utcnow()
        with self._factory() as session:
            existing = session.get(GamePackOverrideRow, pack.id)
            if existing is None:
                session.add(
                    GamePackOverrideRow(
                        pack_id=pack.id,
                        enabled=enabled,
                        updated_by=actor.id,
                        updated_at=now,
                    )
                )
            else:
                existing.enabled = enabled
                existing.updated_by = actor.id
                existing.updated_at = now
            session.add(
                build_entry(
                    action="game_pack.updated",
                    target_kind="game_pack",
                    target_id=pack.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={
                        "name": pack.name,
                        "patch_version": pack.patch_version,
                        "enabled": enabled,
                    },
                )
            )
            session.commit()
        return {
            "id": pack.id,
            "name": pack.name,
            "patch_version": pack.patch_version,
            "enabled": enabled,
        }

    def _effective_model_config(self, session: Session) -> dict[str, Any]:
        default_doc: dict[str, Any] = {
            "model_api_style": self._settings.model_api_style.value,
            "model_base_url": self._settings.model_base_url,
            "model_id": self._settings.model_id,
            "monthly_budget_usd": 500.0,
            "platform_monthly_usd": 42.0,
            "gpu_rate_usd_per_hour": 1.05,
        }
        stored = session.get(PlatformSettingRow, _MODEL_CONFIG_KEY)
        if stored is None or not isinstance(stored.value_doc, dict):
            return default_doc
        merged = {**default_doc, **stored.value_doc}
        return merged

    @staticmethod
    def _build_models_in_use(cfg: dict[str, Any], *, is_deployed: bool) -> list[dict[str, str]]:
        style = str(cfg.get("model_api_style") or ModelApiStyle.OPENAI.value)
        configured_id = str(cfg.get("model_id") or "").strip()
        if configured_id:
            llm_name = f"Self-hosted {style.upper()} endpoint"
            llm_model = configured_id
            llm_licence = "Open-weight (self-hosted)"
        elif is_deployed:
            llm_name = "Unconfigured (model endpoint not set)"
            llm_model = "unconfigured"
            llm_licence = "Pending self-hosted model config"
        else:
            llm_name = "Local deterministic fake client (dev/test)"
            llm_model = "fake-deterministic-v1"
            llm_licence = "Internal test double"
        return [
            {
                "role": "Curriculum & content LLM",
                "name": llm_name,
                "model_id": llm_model,
                "licence": llm_licence,
            },
            {
                "role": "Video & motion graphics",
                "name": (
                    "Multi-scene 1080p Pillow + FFmpeg assembly "
                    "(Manim CE standalone in services/media)"
                ),
                "model_id": "pillow-ffmpeg-1080p / manim-ce",
                "licence": "MIT-CMU / GPL-2.0+ (self-hosted)",
            },
            {
                "role": "Narration TTS (pluggable)",
                "name": (
                    "Kokoro-82M neural TTS via ONNX Runtime "
                    "(CPU-only, game-pack IPA lexicon, espeak-ng subprocess G2P)"
                ),
                "model_id": "hexgrad/Kokoro-82M (ONNX v1.0)",
                "licence": "Apache-2.0 (weights) / MIT (onnxruntime)",
            },
        ]

    def get_model_settings(self) -> dict[str, Any]:
        with self._factory() as session:
            cfg = self._effective_model_config(session)
        return {
            **cfg,
            "models_in_use": self._build_models_in_use(cfg, is_deployed=self._settings.is_deployed),
        }

    def update_model_settings(
        self,
        *,
        model_api_style: ModelApiStyle,
        model_base_url: str | None,
        model_id: str | None,
        monthly_budget_usd: float,
        platform_monthly_usd: float,
        gpu_rate_usd_per_hour: float,
        actor: User,
    ) -> dict[str, Any]:
        if self._settings.is_deployed and model_api_style in {
            ModelApiStyle.FAKE,
            ModelApiStyle.OLLAMA,
        }:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"model_api_style={model_api_style.value} is not allowed in deployed environments",
            )
        clean_url = (
            validate_model_base_url(model_base_url, deployed=self._settings.is_deployed)
            if model_base_url is not None
            else None
        )
        clean_model_id: str | None = None
        if model_id is not None:
            stripped = model_id.strip()
            if not stripped or stripped != model_id:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    "model_id must be a non-blank string without surrounding whitespace",
                )
            clean_model_id = stripped

        payload: dict[str, Any] = {
            "model_api_style": model_api_style.value,
            "model_base_url": clean_url,
            "model_id": clean_model_id,
            "monthly_budget_usd": round(float(monthly_budget_usd), 2),
            "platform_monthly_usd": round(float(platform_monthly_usd), 2),
            "gpu_rate_usd_per_hour": round(float(gpu_rate_usd_per_hour), 4),
        }
        now = utcnow()
        with self._factory() as session:
            row = session.get(PlatformSettingRow, _MODEL_CONFIG_KEY)
            if row is None:
                session.add(
                    PlatformSettingRow(
                        key=_MODEL_CONFIG_KEY,
                        value_doc=payload,
                        updated_by=actor.id,
                        updated_at=now,
                    )
                )
            else:
                row.value_doc = payload
                row.updated_by = actor.id
                row.updated_at = now
            session.add(
                build_entry(
                    action="settings.models_updated",
                    target_kind="settings",
                    target_id=_MODEL_CONFIG_KEY,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={
                        "model_api_style": model_api_style.value,
                        "model_base_url": clean_url,
                        "model_id": clean_model_id,
                        "monthly_budget_usd": payload["monthly_budget_usd"],
                    },
                )
            )
            session.commit()
        return {
            **payload,
            "models_in_use": self._build_models_in_use(
                payload, is_deployed=self._settings.is_deployed
            ),
        }

    def get_cost_summary(self, *, month: str | None = None) -> dict[str, Any]:
        month_str, start_dt, end_dt = _month_bounds(month)
        all_pack_ids = [pack.id for pack in self._packs.list_packs(include_disabled=True)]
        with self._factory() as session:
            cfg = self._effective_model_config(session)
            gpu_rate = float(cfg.get("gpu_rate_usd_per_hour", 1.05))
            platform_usd = round(float(cfg.get("platform_monthly_usd", 42.0)), 2)
            budget_usd = round(float(cfg.get("monthly_budget_usd", 500.0)), 2)

            courses = list(session.scalars(select(CourseRow)).all())
            courses_by_id = {c.id: c for c in courses}
            courses_per_pack: dict[str, int] = dict.fromkeys(all_pack_ids, 0)
            for c in courses:
                courses_per_pack[c.game] = courses_per_pack.get(c.game, 0) + 1

            runs = list(
                session.scalars(
                    select(RunRow).where(
                        RunRow.created_at >= start_dt,
                        RunRow.created_at < end_dt,
                    )
                ).all()
            )

        agg: dict[str, dict[str, Any]] = {}
        for run in runs:
            course = courses_by_id.get(run.course_id)
            label = str(course.title or course.topic) if course is not None else run.course_id
            tel = run.telemetry if isinstance(run.telemetry, dict) else {}
            gpu_sec = max(0.0, float(tel.get("gpu_seconds") or 0.0))
            tokens_in = int(tel.get("tokens_in") or 0)
            tokens_out = int(tel.get("tokens_out") or 0)
            recorded_cost = tel.get("estimated_cost_usd")
            run_cost = (
                float(recorded_cost)
                if isinstance(recorded_cost, int | float)
                and not isinstance(recorded_cost, bool)
                and float(recorded_cost) > 0.0
                else (gpu_sec / 3600.0) * gpu_rate
            )

            bucket = agg.get(run.course_id)
            if bucket is None:
                bucket = {
                    "course_id": run.course_id,
                    "course": label,
                    "runs": 0,
                    "gpu_seconds": 0.0,
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "est_cost_usd": 0.0,
                }
                agg[run.course_id] = bucket
            bucket["runs"] += 1
            bucket["gpu_seconds"] = round(float(bucket["gpu_seconds"]) + gpu_sec, 2)
            bucket["tokens_in"] += tokens_in
            bucket["tokens_out"] += tokens_out
            bucket["est_cost_usd"] = round(float(bucket["est_cost_usd"]) + run_cost, 4)

        rows = sorted(
            agg.values(),
            key=lambda item: (
                -float(item["est_cost_usd"]),
                -int(item["runs"]),
                str(item["course"]),
            ),
        )
        course_total = round(sum(float(r["est_cost_usd"]) for r in rows), 2)
        total_usd = round(course_total + platform_usd, 2)
        return {
            "month": month_str,
            "budget_usd": budget_usd,
            "platform_usd": platform_usd,
            "course_total_usd": course_total,
            "total_usd": total_usd,
            "rows": rows,
            "courses_per_pack": courses_per_pack,
        }


def get_admin_settings_service(request: Request) -> AdminSettingsService:
    """FastAPI dependency returning the app-scoped AdminSettingsService."""
    return cast(AdminSettingsService, request.app.state.admin_settings)
