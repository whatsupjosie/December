import unittest
from dataclasses import replace
from modules.user_cartridge_access import DisclosureGate, Request, Snapshot
from modules.user_cartridge_policy import Access, Ask, Decision, Grant, Record, Visibility


class GateTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.request = Request('u', 'a', '2i', 'local', 'room-a', 'r', 'v1')
        self.snapshot = Snapshot(self.request, 'policy-1', Record('u', 'r', Visibility.PRIVATE,
                                 frozenset({'a'}), True), Grant('u', 'a', Access.PUBLIC, Ask.NEW),
                                 True, False, True, True)
        self.gate = DisclosureGate('u', lambda request: self.snapshot, clock=lambda: self.now)

    def approval(self):
        review = self.gate.review(self.request)
        self.assertEqual(review.decision, Decision.ASK)
        self.assertTrue(self.gate.approve(review.challenge, authenticated_owner='u'))
        return review.challenge

    def test_one_use(self):
        challenge = self.approval()
        self.assertTrue(self.gate.authorize(self.request, challenge=challenge))
        self.assertFalse(self.gate.authorize(self.request, challenge=challenge))
        self.assertFalse(self.gate.authorize(self.request))

    def test_context_binding(self):
        for name in ('owner', 'recipient', 'program', 'provider', 'context', 'record_id', 'record_version'):
            with self.subTest(name=name):
                challenge = self.approval()
                wrong = replace(self.request, **{name: 'other'})
                self.assertFalse(self.gate.authorize(wrong, challenge=challenge))
                self.assertFalse(self.gate.authorize(self.request, challenge=challenge))

    def test_expiry(self):
        challenge = self.approval()
        self.now += 120
        self.assertFalse(self.gate.authorize(self.request, challenge=challenge))

    def test_wrong_owner_and_unapproved(self):
        challenge = self.gate.review(self.request).challenge
        self.assertFalse(self.gate.approve(challenge, authenticated_owner='other'))
        self.assertFalse(self.gate.authorize(self.request, challenge=challenge))

    def test_revocation(self):
        for change in (dict(revision='policy-2'), dict(lockdown=True), dict(unlocked=False),
                       dict(provider_allowed=False), dict(sources_allowed=False),
                       dict(grant=replace(self.snapshot.grant, ask=Ask.NEVER))):
            original = self.snapshot
            challenge = self.approval()
            self.snapshot = replace(original, **change)
            self.assertFalse(self.gate.authorize(self.request, challenge=challenge))
            self.snapshot = original

    def test_change_before_approval(self):
        challenge = self.gate.review(self.request).challenge
        self.snapshot = replace(self.snapshot, revision='policy-2')
        self.assertFalse(self.gate.approve(challenge, authenticated_owner='u'))

    def test_close(self):
        challenge = self.approval()
        self.gate.close()
        self.assertFalse(self.gate.authorize(self.request, challenge=challenge))
        self.assertEqual(self.gate.review(self.request).decision, Decision.DENY)

    def test_existing_grant(self):
        self.snapshot = replace(self.snapshot, grant=Grant('u', 'a', Access.SHARED))
        self.assertTrue(self.gate.authorize(self.request))
        self.snapshot = replace(self.snapshot, unlocked=False)
        self.assertFalse(self.gate.authorize(self.request))

    def test_dedup_review(self):
        self.assertEqual(self.gate.review(self.request), self.gate.review(self.request))

    def test_invalid_snapshot(self):
        self.snapshot = None
        self.assertFalse(self.gate.authorize(self.request))
        self.assertEqual(self.gate.review(self.request).decision, Decision.DENY)


if __name__ == '__main__':
    unittest.main()
