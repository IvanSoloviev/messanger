from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, Optional, Set
from uuid import uuid4


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ConversationType(str, Enum):
    DM = "dm"
    GROUP = "group"
    CHANNEL = "channel"


class Role(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MOD = "mod"
    MEMBER = "member"


@dataclass(slots=True)
class User:
    user_id: str
    phone_e164: str
    username: str
    password_hash: str
    created_at: datetime = field(default_factory=utcnow)


@dataclass(slots=True)
class Device:
    device_id: str
    user_id: str
    device_pubkey: str
    device_name: str
    created_at: datetime = field(default_factory=utcnow)


@dataclass(slots=True)
class Conversation:
    conv_id: str
    conv_type: ConversationType
    created_by: str
    epoch: int = 1
    created_at: datetime = field(default_factory=utcnow)


@dataclass(slots=True)
class Membership:
    conv_id: str
    user_id: str
    role: Role
    active: bool = True
    joined_at: datetime = field(default_factory=utcnow)


@dataclass(slots=True)
class Message:
    msg_id: str
    conv_id: str
    sender_device_id: str
    ciphertext_blob: bytes
    header_min: Dict[str, str]
    seq: int
    reply_to_msg_id: Optional[str] = None
    created_at: datetime = field(default_factory=utcnow)


@dataclass(slots=True)
class Reaction:
    reaction_id: str
    msg_id: str
    user_id: str
    emoji: str
    created_at: datetime = field(default_factory=utcnow)


@dataclass(slots=True)
class RateBucket:
    timestamps: list[datetime] = field(default_factory=list)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"
