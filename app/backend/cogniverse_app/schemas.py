"""Request bodies exposed by the local API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class RecognitionRequest(BaseModel):
    image_id: str = Field(min_length=1, max_length=64)
    models: list[str] = Field(min_length=1, max_length=4)

    @field_validator("models")
    @classmethod
    def unique_models(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("模型列表不能重复")
        return value


class NoteCreate(BaseModel):
    name: str = Field(default="未命名笔记", min_length=1, max_length=120)
    content_md: str = Field(default="", max_length=200_000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("笔记名称不能为空")
        return value


class NoteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    content_md: str | None = Field(default=None, max_length=200_000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("笔记名称不能为空")
        return value

    @model_validator(mode="after")
    def at_least_one(self):
        if self.name is None and self.content_md is None:
            raise ValueError("至少提供 name 或 content_md")
        return self


class NoteItemCreate(BaseModel):
    job_id: str = Field(default="", max_length=64)
    model_id: str = Field(default="", max_length=32)
    edited_latex: str = Field(min_length=1, max_length=8192)
    source: Literal["model", "manual"] = "model"


class NoteItemPatch(BaseModel):
    edited_latex: str | None = Field(default=None, min_length=1, max_length=8192)
    sort_order: int | None = Field(default=None, ge=0, le=1_000_000)


class PhotoSampleUpdate(BaseModel):
    writer_id: str | None = Field(default=None, min_length=1, max_length=64)
    status: Literal["uploaded", "approved", "rejected"] | None = None
    notes: str | None = Field(default=None, max_length=2000)
    capture_meta: dict | None = None

    @field_validator("writer_id")
    @classmethod
    def clean_writer(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("writer_id 不能为空")
        if any(ord(char) < 32 for char in value):
            raise ValueError("writer_id 含非法字符")
        return value


class PhotoExportRequest(BaseModel):
    overwrite: bool = False


class E3ReviewUpdate(BaseModel):
    reviewer: str = Field(default="reviewer1", min_length=1, max_length=64)
    error_types: list[str] = Field(default_factory=list, max_length=6)
    simplification_or_correction: Literal["not_observed", "candidate", "confirmed", "unsure"] = "not_observed"
    script_attachment: Literal["not_observed", "candidate", "confirmed", "unsure"] = "not_observed"
    denominator_scope: Literal["not_observed", "candidate", "confirmed", "unsure"] = "not_observed"
    data_issue: Literal["", "none", "photo_mismatch", "label_error", "unreadable", "unsure"] = ""
    notes: str = Field(default="", max_length=4000)
    review_status: Literal["pending", "reviewed"] = "reviewed"

    @field_validator("reviewer")
    @classmethod
    def clean_reviewer(cls, value: str) -> str:
        value = value.strip()
        if not value or any(ord(char) < 32 for char in value):
            raise ValueError("复核人名称必须为 1–64 个可见字符")
        return value
