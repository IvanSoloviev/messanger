import unittest

from backend.messenger.models import Role
from backend.messenger.service import MessengerService, PermissionError, RateLimitError


class MessengerServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.svc = MessengerService()
        self.alice = self.svc.register_user("+10000000001", "alice", "hash_a")
        self.bob = self.svc.register_user("+10000000002", "bob", "hash_b")
        self.carl = self.svc.register_user("+10000000003", "carl", "hash_c")
        self.d_alice = self.svc.add_device(self.alice.user_id, "pub_a", "alice_phone")
        self.d_bob = self.svc.add_device(self.bob.user_id, "pub_b", "bob_phone")
        self.d_carl = self.svc.add_device(self.carl.user_id, "pub_c", "carl_phone")

    def test_dm_message_flow_ciphertext_only(self) -> None:
        dm = self.svc.create_dm(self.alice.user_id, self.bob.user_id)

        msg = self.svc.send_ciphertext(
            conv_id=dm.conv_id,
            sender_device_id=self.d_alice.device_id,
            ciphertext_blob=b"\x00\x01ciphertext",
            header_min={"type": "text"},
        )

        msgs_for_bob = self.svc.fetch_messages(dm.conv_id, self.bob.user_id)
        self.assertEqual(1, len(msgs_for_bob))
        self.assertEqual(msg.msg_id, msgs_for_bob[0].msg_id)
        self.assertEqual(b"\x00\x01ciphertext", msgs_for_bob[0].ciphertext_blob)

    def test_group_rekey_on_membership_change(self) -> None:
        group = self.svc.create_group(self.alice.user_id, [self.bob.user_id])
        epoch_1 = group.epoch

        self.svc.add_member(group.conv_id, self.alice.user_id, self.carl.user_id)
        self.assertEqual(epoch_1 + 1, group.epoch)

        self.svc.remove_member(group.conv_id, self.alice.user_id, self.bob.user_id)
        self.assertEqual(epoch_1 + 2, group.epoch)

    def test_channel_post_permissions(self) -> None:
        channel = self.svc.create_channel(self.alice.user_id)
        self.svc.add_member(channel.conv_id, self.alice.user_id, self.bob.user_id, role=Role.MEMBER)

        with self.assertRaises(PermissionError):
            self.svc.send_ciphertext(
                conv_id=channel.conv_id,
                sender_device_id=self.d_bob.device_id,
                ciphertext_blob=b"forbidden",
                header_min={"type": "post"},
            )

        post = self.svc.send_ciphertext(
            conv_id=channel.conv_id,
            sender_device_id=self.d_alice.device_id,
            ciphertext_blob=b"post_ciphertext",
            header_min={"type": "post"},
        )
        self.assertEqual(1, post.seq)

    def test_comment_rate_limit(self) -> None:
        channel = self.svc.create_channel(self.alice.user_id)
        self.svc.add_member(channel.conv_id, self.alice.user_id, self.bob.user_id, role=Role.MEMBER)

        for _ in range(60):
            self.svc.add_comment(channel.conv_id, self.d_bob.device_id, b"comment_ciphertext")

        with self.assertRaises(RateLimitError):
            self.svc.add_comment(channel.conv_id, self.d_bob.device_id, b"comment_ciphertext")


if __name__ == "__main__":
    unittest.main()
