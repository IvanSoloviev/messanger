from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Dict, Iterable, List, Optional, Set, Tuple

from .models import (
    Conversation,
    ConversationType,
    Device,
    Membership,
    Message,
    RateBucket,
    Reaction,
    Role,
    User,
    new_id,
    utcnow,
)


class RateLimitError(RuntimeError):
    pass


class PermissionError(RuntimeError):
    pass


class MessengerService:
    """In-memory MVP domain service.

    Хранит только ciphertext для сообщений/комментариев и базовые метаданные,
    необходимые для доставки, ролей и антиспама.
    """

    def __init__(self) -> None:
        self.users: Dict[str, User] = {}
        self.devices: Dict[str, Device] = {}
        self.conversations: Dict[str, Conversation] = {}
        self.memberships: Dict[Tuple[str, str], Membership] = {}
        self.messages_by_conv: Dict[str, List[Message]] = defaultdict(list)
        self.reactions_by_msg: Dict[str, List[Reaction]] = defaultdict(list)
        self.user_rate_buckets: Dict[Tuple[str, str], RateBucket] = defaultdict(RateBucket)

    def register_user(self, phone_e164: str, username: str, password_hash: str) -> User:
        if any(u.phone_e164 == phone_e164 for u in self.users.values()):
            raise ValueError("phone already registered")
        if any(u.username == username for u in self.users.values()):
            raise ValueError("username already taken")

        user = User(
            user_id=new_id("usr"),
            phone_e164=phone_e164,
            username=username,
            password_hash=password_hash,
        )
        self.users[user.user_id] = user
        return user

    def add_device(self, user_id: str, device_pubkey: str, device_name: str) -> Device:
        self._require_user(user_id)
        device = Device(
            device_id=new_id("dev"),
            user_id=user_id,
            device_pubkey=device_pubkey,
            device_name=device_name,
        )
        self.devices[device.device_id] = device
        return device

    def create_dm(self, user_a: str, user_b: str) -> Conversation:
        self._require_user(user_a)
        self._require_user(user_b)
        if user_a == user_b:
            raise ValueError("self DM is not allowed")

        self._check_rate_limit(user_a, "new_dm", limit=20, per_minutes=10)

        conv = Conversation(conv_id=new_id("cnv"), conv_type=ConversationType.DM, created_by=user_a)
        self.conversations[conv.conv_id] = conv
        self._set_membership(conv.conv_id, user_a, Role.OWNER)
        self._set_membership(conv.conv_id, user_b, Role.MEMBER)
        return conv

    def create_group(self, owner_id: str, member_ids: Iterable[str]) -> Conversation:
        self._require_user(owner_id)
        conv = Conversation(conv_id=new_id("cnv"), conv_type=ConversationType.GROUP, created_by=owner_id)
        self.conversations[conv.conv_id] = conv
        self._set_membership(conv.conv_id, owner_id, Role.OWNER)
        for member_id in set(member_ids):
            if member_id != owner_id:
                self._set_membership(conv.conv_id, member_id, Role.MEMBER)
        return conv

    def create_channel(self, owner_id: str, admin_ids: Optional[Iterable[str]] = None) -> Conversation:
        self._require_user(owner_id)
        conv = Conversation(conv_id=new_id("cnv"), conv_type=ConversationType.CHANNEL, created_by=owner_id)
        self.conversations[conv.conv_id] = conv
        self._set_membership(conv.conv_id, owner_id, Role.OWNER)
        for admin_id in set(admin_ids or []):
            if admin_id != owner_id:
                self._set_membership(conv.conv_id, admin_id, Role.ADMIN)
        return conv

    def add_member(self, conv_id: str, actor_user_id: str, new_user_id: str, role: Role = Role.MEMBER) -> None:
        conv = self._require_conversation(conv_id)
        self._require_user(new_user_id)
        self._assert_can_manage_members(conv, actor_user_id)
        self._set_membership(conv_id, new_user_id, role)
        if conv.conv_type in (ConversationType.GROUP, ConversationType.CHANNEL):
            conv.epoch += 1

    def remove_member(self, conv_id: str, actor_user_id: str, target_user_id: str) -> None:
        conv = self._require_conversation(conv_id)
        self._assert_can_manage_members(conv, actor_user_id)
        key = (conv_id, target_user_id)
        membership = self.memberships.get(key)
        if not membership or not membership.active:
            raise ValueError("member not active")
        membership.active = False
        if conv.conv_type in (ConversationType.GROUP, ConversationType.CHANNEL):
            conv.epoch += 1

    def send_ciphertext(
        self,
        conv_id: str,
        sender_device_id: str,
        ciphertext_blob: bytes,
        header_min: Dict[str, str],
        reply_to_msg_id: Optional[str] = None,
    ) -> Message:
        conv = self._require_conversation(conv_id)
        device = self._require_device(sender_device_id)
        self._require_active_member(conv_id, device.user_id)

        if conv.conv_type == ConversationType.CHANNEL and header_min.get("type") != "comment":
            role = self.memberships[(conv_id, device.user_id)].role
            if role not in (Role.OWNER, Role.ADMIN):
                raise PermissionError("only channel admins can post")

        if not ciphertext_blob:
            raise ValueError("ciphertext_blob must not be empty")

        msg = Message(
            msg_id=new_id("msg"),
            conv_id=conv_id,
            sender_device_id=sender_device_id,
            ciphertext_blob=ciphertext_blob,
            header_min=header_min,
            reply_to_msg_id=reply_to_msg_id,
            seq=len(self.messages_by_conv[conv_id]) + 1,
        )
        self.messages_by_conv[conv_id].append(msg)
        return msg

    def add_comment(self, channel_conv_id: str, author_device_id: str, ciphertext_blob: bytes) -> Message:
        conv = self._require_conversation(channel_conv_id)
        if conv.conv_type != ConversationType.CHANNEL:
            raise ValueError("comments are only for channels")
        device = self._require_device(author_device_id)
        self._require_active_member(channel_conv_id, device.user_id)
        self._check_rate_limit(device.user_id, "comment", limit=60, per_minutes=5)
        return self.send_ciphertext(
            conv_id=channel_conv_id,
            sender_device_id=author_device_id,
            ciphertext_blob=ciphertext_blob,
            header_min={"type": "comment", "author_ui": "anonymous"},
        )

    def add_reaction(self, conv_id: str, msg_id: str, user_id: str, emoji: str) -> Reaction:
        self._require_active_member(conv_id, user_id)
        reaction = Reaction(reaction_id=new_id("rct"), msg_id=msg_id, user_id=user_id, emoji=emoji)
        self.reactions_by_msg[msg_id].append(reaction)
        return reaction

    def fetch_messages(self, conv_id: str, user_id: str, after_seq: int = 0) -> List[Message]:
        self._require_active_member(conv_id, user_id)
        return [m for m in self.messages_by_conv[conv_id] if m.seq > after_seq]

    def _set_membership(self, conv_id: str, user_id: str, role: Role) -> None:
        self._require_user(user_id)
        self.memberships[(conv_id, user_id)] = Membership(conv_id=conv_id, user_id=user_id, role=role)

    def _assert_can_manage_members(self, conv: Conversation, actor_user_id: str) -> None:
        self._require_active_member(conv.conv_id, actor_user_id)
        role = self.memberships[(conv.conv_id, actor_user_id)].role
        if role not in (Role.OWNER, Role.ADMIN):
            raise PermissionError("insufficient role")

    def _require_active_member(self, conv_id: str, user_id: str) -> None:
        membership = self.memberships.get((conv_id, user_id))
        if not membership or not membership.active:
            raise PermissionError("user is not an active member")

    def _require_user(self, user_id: str) -> User:
        user = self.users.get(user_id)
        if not user:
            raise ValueError(f"unknown user: {user_id}")
        return user

    def _require_device(self, device_id: str) -> Device:
        device = self.devices.get(device_id)
        if not device:
            raise ValueError(f"unknown device: {device_id}")
        return device

    def _require_conversation(self, conv_id: str) -> Conversation:
        conv = self.conversations.get(conv_id)
        if not conv:
            raise ValueError(f"unknown conversation: {conv_id}")
        return conv

    def _check_rate_limit(self, user_id: str, action: str, limit: int, per_minutes: int) -> None:
        key = (user_id, action)
        bucket = self.user_rate_buckets[key]
        now = utcnow()
        window_start = now - timedelta(minutes=per_minutes)
        bucket.timestamps = [ts for ts in bucket.timestamps if ts >= window_start]
        if len(bucket.timestamps) >= limit:
            raise RateLimitError(f"rate limit exceeded for action={action}")
        bucket.timestamps.append(now)
