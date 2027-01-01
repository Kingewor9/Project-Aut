import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

from bson import ObjectId
import pytest
from fastapi import HTTPException

from app.api import channels as channels_api
from app.config.plans import get_plan
from app.core.exceptions import NotFoundException
from app.models.channel import ChannelModel, WritingDNA
from app.models.usage import UsageModel
from app.models.user import UserModel
from app.schemas.channel import (
    BrainOnboardingRequest,
    CorrectivePromptRequest,
    TestGenerationRequest,
)
from app.services import channel_service
from app.services.ai.base import GenerationRequest, GenerationResult
from app.services.ai.prompt_builder import build_prompt
from app.services.posting_service import build_generation_request


class FakeChannelsCollection:
    def __init__(self, document):
        self.document = dict(document)

    async def find_one(self, query):
        if str(self.document.get("_id")) == str(query.get("_id")):
            return dict(self.document)
        return None

    async def find_one_and_update(self, query, update, return_document=True):
        if str(self.document.get("_id")) != str(query.get("_id")):
            return None
        if query.get("user_id") and self.document.get("user_id") != query.get("user_id"):
            return None
        self.document.update(update.get("$set", {}))
        return dict(self.document)


class FakeFeedbackCollection:
    def __init__(self):
        self.inserted = []

    async def insert_one(self, doc):
        self.inserted.append(doc)
        return SimpleNamespace(inserted_id=ObjectId())


class FakeUsersCollection:
    async def find_one_and_update(self, *_args, **_kwargs):
        return {"free_test_posts_used": 1}


class FakeDatabase:
    def __init__(self, channel_doc):
        self.channels = FakeChannelsCollection(channel_doc)
        self.generation_feedback = FakeFeedbackCollection()
        self.users = FakeUsersCollection()


def _make_channel_doc(user_id: str, corrective_prompts=None):
    now = datetime.now(timezone.utc)
    return {
        "_id": ObjectId(),
        "user_id": user_id,
        "telegram_channel_id": "-100123456",
        "username": "testchannel",
        "name": "Test Channel",
        "photo_url": None,
        "brain": {
            "niches": ["Technology"],
            "topics": ["AI"],
            "audience": {"description": "Builders"},
            "writing_dna": {
                "mode": "manual",
                "tone": ["Direct"],
                "corrective_prompts": corrective_prompts or [],
            },
        },
        "schedule": {},
        "publish_mode": "approval",
        "automation_status": "active",
        "is_bot_admin": True,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }


def test_build_prompt_includes_corrective_prompts_section_when_present():
    request = GenerationRequest(
        channel_name="Tech Daily",
        niche="Technology",
        topics=["AI"],
        audience="Developers",
        writing_personality="Direct",
        post_formats=["Educational"],
        content_strategy="Share practical tips",
        products_and_offers="None",
        cta_library=[],
        rules="No fluff",
        goals="Engagement",
        max_post_characters=750,
        corrective_prompts=[
            "Never use hashtags",
            "End every post with one concrete question",
        ],
    )

    prompt = build_prompt(request)

    assert "## Corrective Writing Instructions (HIGHEST PRIORITY)" in prompt
    assert "1. Never use hashtags" in prompt
    assert "2. End every post with one concrete question" in prompt
    assert "Follow all Corrective Writing Instructions above strictly." in prompt


def test_build_prompt_omits_corrective_section_when_empty():
    request = GenerationRequest(
        channel_name="Tech Daily",
        niche="Technology",
        topics=["AI"],
        audience="Developers",
        writing_personality="Direct",
        post_formats=["Educational"],
        content_strategy="Share practical tips",
        products_and_offers="None",
        cta_library=[],
        rules="No fluff",
        goals="Engagement",
        max_post_characters=750,
    )

    prompt = build_prompt(request)

    assert "Corrective Writing Instructions" not in prompt


def test_add_and_remove_corrective_prompt_persists_and_deduplicates(monkeypatch):
    user_id = str(ObjectId())
    channel_doc = _make_channel_doc(user_id, corrective_prompts=["Keep paragraphs short"])
    fake_db = FakeDatabase(channel_doc)
    monkeypatch.setattr(channel_service, "get_db", lambda: fake_db)

    user = UserModel(_id=ObjectId(user_id), telegram_id=123, first_name="Alex")
    channel_id = str(channel_doc["_id"])

    updated = asyncio.run(
        channels_api.add_corrective_prompt(
            channel_id,
            CorrectivePromptRequest(prompt="  Never use emojis  "),
            user,
        )
    )
    assert updated.brain.writing_dna.corrective_prompts == [
        "Keep paragraphs short",
        "Never use emojis",
    ]
    assert len(fake_db.generation_feedback.inserted) == 1
    assert fake_db.generation_feedback.inserted[0]["feedback"] == "Never use emojis"

    # Re-sending an existing prompt (different casing) moves it to the end without duplicating
    reordered = asyncio.run(
        channels_api.add_corrective_prompt(
            channel_id,
            CorrectivePromptRequest(prompt="keep paragraphs short"),
            user,
        )
    )
    assert reordered.brain.writing_dna.corrective_prompts == [
        "Never use emojis",
        "keep paragraphs short",
    ]

    after_delete = asyncio.run(
        channels_api.remove_corrective_prompt(channel_id, 0, user)
    )
    assert after_delete.brain.writing_dna.corrective_prompts == ["keep paragraphs short"]


def test_add_corrective_prompt_rejects_blank_and_oversized():
    user = UserModel(_id=ObjectId(), telegram_id=123, first_name="Alex")

    with pytest.raises(HTTPException) as blank_err:
        asyncio.run(
            channels_api.add_corrective_prompt(
                str(ObjectId()),
                CorrectivePromptRequest(prompt="   "),
                user,
            )
        )
    assert blank_err.value.status_code == 422

    with pytest.raises(HTTPException) as long_err:
        asyncio.run(
            channels_api.add_corrective_prompt(
                str(ObjectId()),
                CorrectivePromptRequest(prompt="x" * 1001),
                user,
            )
        )
    assert long_err.value.status_code == 422


def test_remove_corrective_prompt_out_of_range_raises_not_found(monkeypatch):
    user_id = str(ObjectId())
    channel_doc = _make_channel_doc(user_id, corrective_prompts=["One instruction"])
    fake_db = FakeDatabase(channel_doc)
    monkeypatch.setattr(channel_service, "get_db", lambda: fake_db)

    user = UserModel(_id=ObjectId(user_id), telegram_id=123, first_name="Alex")
    with pytest.raises(NotFoundException):
        asyncio.run(
            channels_api.remove_corrective_prompt(str(channel_doc["_id"]), 5, user)
        )


def test_save_brain_preserves_existing_corrective_prompts(monkeypatch):
    user_id = str(ObjectId())
    channel_doc = _make_channel_doc(user_id, corrective_prompts=["Always write in plain English"])
    fake_db = FakeDatabase(channel_doc)
    monkeypatch.setattr(channel_service, "get_db", lambda: fake_db)

    updated = asyncio.run(
        channel_service.save_brain(
            str(channel_doc["_id"]),
            user_id,
            BrainOnboardingRequest(
                writing_dna=WritingDNA(tone=["Friendly"]),
                content_types=["Tips"],
            ),
        )
    )
    assert updated.brain.writing_dna.corrective_prompts == ["Always write in plain English"]


def test_scheduled_and_test_generation_include_corrective_prompts(monkeypatch):
    user_id = str(ObjectId())
    channel_doc = _make_channel_doc(
        user_id,
        corrective_prompts=["Avoid bullet lists", "Start with a bold claim"],
    )
    channel_doc["_id"] = str(channel_doc["_id"])
    channel = ChannelModel(**channel_doc)

    scheduled_req = build_generation_request(channel, get_plan("free"))
    assert scheduled_req.corrective_prompts == [
        "Avoid bullet lists",
        "Start with a bold claim",
    ]
    assert "1. Avoid bullet lists" in build_prompt(scheduled_req)
    assert "2. Start with a bold claim" in build_prompt(scheduled_req)

    captured = {}

    class FakeGeminiProvider:
        async def generate(self, req: GenerationRequest) -> GenerationResult:
            captured["request"] = req
            captured["prompt"] = build_prompt(req)
            return GenerationResult(content="Updated post", provider="gemini", model="fake")

    async def fake_get_channel(_cid, _uid):
        return channel

    async def fake_get_usage(_cid):
        return UsageModel(user_id=user_id, channel_id=channel.id, month_key="2026-12")

    async def fake_get_plan(_uid):
        return get_plan("free")

    async def fake_consume(*_args):
        return UsageModel(
            user_id=user_id,
            channel_id=channel.id,
            month_key="2026-12",
            test_generations=1,
        )

    import app.services.ai.gemini_provider as gemini_module

    monkeypatch.setattr(gemini_module, "get_gemini_provider", lambda: FakeGeminiProvider())
    monkeypatch.setattr(channels_api.channel_service, "get_channel", fake_get_channel)
    monkeypatch.setattr(channels_api.channel_service, "get_db", lambda: FakeDatabase(channel_doc))
    monkeypatch.setattr(channels_api.usage_service, "get_usage", fake_get_usage)
    monkeypatch.setattr(channels_api, "get_user_plan", fake_get_plan)
    monkeypatch.setattr(channels_api.usage_service, "consume_onboarding_credit", fake_consume)

    user = UserModel(_id=ObjectId(user_id), telegram_id=123, first_name="Alex")
    response = asyncio.run(
        channels_api.test_generation(
            channel.id,
            TestGenerationRequest(content_type="Educational", topic="Async Python", context="Focus on clarity"),
            user,
        )
    )

    assert response.content == "Updated post"
    assert captured["request"].corrective_prompts == [
        "Avoid bullet lists",
        "Start with a bold claim",
    ]
    assert "1. Avoid bullet lists" in captured["prompt"]
    assert "2. Start with a bold claim" in captured["prompt"]
