"""Strict zero-budget cost guard, quota tracker, and free provider comparison."""

from __future__ import annotations

import datetime as dt
import shutil
from dataclasses import dataclass
from typing import Any, Dict, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import ApiUsageLog


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    category: str  # llm | video | image | voice | youtube
    is_paid: bool
    has_free_tier: bool
    commercial_use_allowed: bool
    watermark_free: bool
    credit_card_required: bool
    daily_limit: int  # 0 = unlimited local
    monthly_limit: int
    license_summary: str
    notes: str


PROVIDER_CATALOG: Dict[str, ProviderSpec] = {
    "ollama": ProviderSpec(
        name="Ollama (Local LLM)",
        category="llm",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="MIT / Model-dependent (Llama/Qwen/Mistral)",
        notes="100% local, zero cost, unlimited stories.",
    ),
    "gemini_free": ProviderSpec(
        name="Google Gemini API (Free Tier)",
        category="llm",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=settings.GEMINI_DAILY_FREE_LIMIT,
        monthly_limit=settings.GEMINI_DAILY_FREE_LIMIT * 30,
        license_summary="Google AI Studio Free Tier",
        notes="Used only when GEMINI_API_KEY is set and within daily free quota.",
    ),
    "local_story_synth": ProviderSpec(
        name="Local Story Grammar Synthesizer",
        category="llm",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="Project-owned open-source",
        notes="Deterministic + randomized offline fallback; never hits quota.",
    ),
    "gemini_veo_paid": ProviderSpec(
        name="Google Veo / Paid Video API",
        category="video",
        is_paid=True,
        has_free_tier=False,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=True,
        daily_limit=0,
        monthly_limit=0,
        license_summary="Paid Vertex/Gemini API",
        notes="BLOCKED in ZERO_BUDGET_MODE=true / PAID_APIS_ENABLED=false.",
    ),
    "huggingface_free": ProviderSpec(
        name="HuggingFace Inference API (Free Tier)",
        category="image",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=50,
        monthly_limit=1000,
        license_summary="Model-dependent (FLUX.1-schnell Apache-2.0 / SDXL)",
        notes="Optional free token; rate-limited.",
    ),
    "comfyui_local": ProviderSpec(
        name="ComfyUI (Local)",
        category="image",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="GPL-3.0",
        notes="Local image/video workflow if ComfyUI server is running.",
    ),
    "blender_3d": ProviderSpec(
        name="Blender Procedural 3D",
        category="video",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="GPL-2.0+",
        notes="Used automatically when Blender CLI is installed.",
    ),
    "procedural_2d_canvas": ProviderSpec(
        name="Procedural 2.5D Vector Animation (Pillow+OpenCV+FFmpeg)",
        category="video",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="Project-owned open-source",
        notes="Primary guaranteed-free local animation engine (1080x1920, 24fps).",
    ),
    "piper_tts": ProviderSpec(
        name="Piper Neural TTS (Local)",
        category="voice",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="MIT",
        notes="Fast local neural TTS if piper binary + voice models installed.",
    ),
    "edge_tts": ProviderSpec(
        name="Edge TTS (Free Neural Voices)",
        category="voice",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=200,
        monthly_limit=5000,
        license_summary="Free online neural TTS",
        notes="Supports Hindi & English multi-character voices; falls back to macOS say/synth.",
    ),
    "macos_say": ProviderSpec(
        name="macOS Built-in Speech (say)",
        category="voice",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="macOS System Utility",
        notes="Offline local fallback on macOS.",
    ),
    "procedural_voice_synth": ProviderSpec(
        name="Procedural Formant Voice Synth",
        category="voice",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=0,
        monthly_limit=0,
        license_summary="Project-owned open-source",
        notes="Guaranteed offline audio fallback.",
    ),
    "youtube_data_v3": ProviderSpec(
        name="YouTube Data API v3 + Analytics",
        category="youtube",
        is_paid=False,
        has_free_tier=True,
        commercial_use_allowed=True,
        watermark_free=True,
        credit_card_required=False,
        daily_limit=10000,  # 10,000 quota units/day; 1 upload ~ 1600 units
        monthly_limit=300000,
        license_summary="Google API Services Terms",
        notes="Free 10,000 units/day. Video upload uses ~1,600 units.",
    ),
}


class CostGuardError(RuntimeError):
    """Raised when an operation violates strict zero-budget policy."""


class CostManager:
    """Enforces zero-budget rules and tracks API/local resource usage."""

    def __init__(self, db: Session | None = None):
        self.db = db

    @staticmethod
    def is_zero_budget() -> bool:
        return settings.ZERO_BUDGET_MODE or not settings.PAID_APIS_ENABLED

    def can_use_provider(self, provider_key: str, units: int = 1) -> tuple[bool, str]:
        spec = PROVIDER_CATALOG.get(provider_key)
        if not spec:
            return False, f"Unknown provider '{provider_key}' blocked by default."

        if spec.is_paid and self.is_zero_budget():
            self._log_usage(
                provider_key,
                "guard_check",
                units=0,
                cost_inr=0.0,
                is_free=False,
                blocked=True,
                details="Blocked by ZERO_BUDGET_MODE=true / PAID_APIS_ENABLED=false",
            )
            return False, f"Provider '{spec.name}' is paid and blocked in Zero-Budget Mode."

        if not spec.has_free_tier and self.is_zero_budget():
            return False, f"Provider '{spec.name}' has no verified free tier."

        if spec.daily_limit > 0 and self.db is not None:
            today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
            used_today = self.get_daily_usage(provider_key, today)
            if used_today + units > spec.daily_limit:
                return (
                    False,
                    f"Daily free quota reached for '{spec.name}' ({used_today}/{spec.daily_limit}).",
                )

        return True, "OK"

    def require_provider(self, provider_key: str, units: int = 1) -> None:
        allowed, reason = self.can_use_provider(provider_key, units=units)
        if not allowed:
            raise CostGuardError(reason)

    def record_usage(
        self,
        provider_key: str,
        operation: str,
        units: int = 1,
        details: str = "",
    ) -> None:
        spec = PROVIDER_CATALOG.get(provider_key)
        is_free = True if spec is None else not spec.is_paid
        self._log_usage(
            provider_key,
            operation,
            units=units,
            cost_inr=0.0 if is_free else 0.0,
            is_free=is_free,
            blocked=False,
            details=details,
        )

    def _log_usage(
        self,
        provider_key: str,
        operation: str,
        units: int,
        cost_inr: float,
        is_free: bool,
        blocked: bool,
        details: str,
    ) -> None:
        if self.db is None:
            return
        now = dt.datetime.now(dt.timezone.utc)
        entry = ApiUsageLog(
            provider_name=provider_key,
            operation=operation,
            date_str=now.strftime("%Y-%m-%d"),
            month_str=now.strftime("%Y-%m"),
            units_used=units,
            estimated_cost_inr=cost_inr,
            is_free_tier=is_free,
            blocked_by_cost_guard=blocked,
            details=details,
        )
        self.db.add(entry)
        self.db.commit()

    def get_daily_usage(self, provider_key: str, date_str: str | None = None) -> int:
        if self.db is None:
            return 0
        date_str = date_str or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        total = (
            self.db.query(func.coalesce(func.sum(ApiUsageLog.units_used), 0))
            .filter(
                ApiUsageLog.provider_name == provider_key,
                ApiUsageLog.date_str == date_str,
                ApiUsageLog.blocked_by_cost_guard.is_(False),
            )
            .scalar()
        )
        return int(total or 0)

    def get_monthly_usage(self, provider_key: str, month_str: str | None = None) -> int:
        if self.db is None:
            return 0
        month_str = month_str or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
        total = (
            self.db.query(func.coalesce(func.sum(ApiUsageLog.units_used), 0))
            .filter(
                ApiUsageLog.provider_name == provider_key,
                ApiUsageLog.month_str == month_str,
                ApiUsageLog.blocked_by_cost_guard.is_(False),
            )
            .scalar()
        )
        return int(total or 0)

    def get_summary(self) -> Dict[str, Any]:
        today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        month = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")

        providers_status: List[Dict[str, Any]] = []
        for key, spec in PROVIDER_CATALOG.items():
            daily_used = self.get_daily_usage(key, today)
            monthly_used = self.get_monthly_usage(key, month)
            remaining_daily = (
                max(0, spec.daily_limit - daily_used) if spec.daily_limit > 0 else None
            )
            allowed, reason = self.can_use_provider(key, units=0)
            providers_status.append(
                {
                    "key": key,
                    "name": spec.name,
                    "category": spec.category,
                    "is_paid": spec.is_paid,
                    "has_free_tier": spec.has_free_tier,
                    "commercial_use_allowed": spec.commercial_use_allowed,
                    "watermark_free": spec.watermark_free,
                    "credit_card_required": spec.credit_card_required,
                    "daily_limit": spec.daily_limit,
                    "daily_used": daily_used,
                    "remaining_daily": remaining_daily,
                    "monthly_used": monthly_used,
                    "license_summary": spec.license_summary,
                    "status": "blocked_paid" if not allowed and spec.is_paid else ("available" if allowed else "quota_exhausted"),
                    "reason": reason,
                    "notes": spec.notes,
                }
            )

        # Separate local infrastructure tracking
        generated_bytes = sum(
            f.stat().st_size for f in settings.generated_dir.rglob("*") if f.is_file()
        )
        disk_usage = shutil.disk_usage(settings.base_dir)
        return {
            "zero_budget_mode": settings.ZERO_BUDGET_MODE,
            "paid_apis_enabled": settings.PAID_APIS_ENABLED,
            "estimated_api_cost_inr": 0.0,
            "estimated_api_cost_usd": 0.0,
            "infrastructure_metrics": {
                "generated_storage_mb": round(generated_bytes / (1024 * 1024), 2),
                "free_disk_gb": round(disk_usage.free / (1024**3), 2),
                "note": "Local Mac compute/electricity tracked separately from ₹0 API budget.",
            },
            "providers": providers_status,
        }
