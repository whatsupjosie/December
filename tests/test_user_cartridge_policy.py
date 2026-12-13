import unittest
from dataclasses import replace
from modules.user_cartridge_policy import Access, Ask, Decision, Grant, Record, Visibility, decide_read


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.record = Record('u', 'r', Visibility.PRIVATE, frozenset({'a'}), True)
        self.grant = Grant('u', 'a', Access.SHARED)

    def check(self, expected, **changes):
        args = dict(owner='u', recipient='a', authenticated=True, unlocked=True,
                    lockdown=False, record=self.record, grant=self.grant,
                    provider_allowed=True, sources_allowed=True)
        args.update(changes)
        self.assertEqual(decide_read(**args), expected)

    def test_shared(self):
        self.check(Decision.ALLOW)
        self.check(Decision.DENY, record=replace(self.record, participants=frozenset({'b'})))

    def test_hard_denials(self):
        for key, value in [('authenticated', False), ('unlocked', False), ('lockdown', True),
                           ('provider_allowed', False), ('sources_allowed', False), ('owner', 'v'), ('recipient', 'b')]:
            with self.subTest(key=key):
                self.check(Decision.DENY, approved_this_request=True, **{key: value})
        for record in [replace(self.record, visibility=Visibility.SEALED), replace(self.record, provenance_verified=False), replace(self.record, visibility='private')]:
            self.check(Decision.DENY, record=record, approved_this_request=True)

    def test_selected(self):
        grant = replace(self.grant, access=Access.SELECTED)
        self.check(Decision.DENY, grant=grant)
        self.check(Decision.ALLOW, grant=replace(grant, selected=frozenset({'r'})))

    def test_prompt_modes(self):
        for mode, expected in [(Ask.ALWAYS, Decision.ASK), (Ask.NEW, Decision.ASK),
                               (Ask.BATCH, Decision.REVIEW), (Ask.EXISTING, Decision.DENY), (Ask.NEVER, Decision.DENY)]:
            self.check(expected, grant=replace(self.grant, access=Access.PUBLIC, ask=mode))
        self.check(Decision.ASK, grant=replace(self.grant, ask=Ask.ALWAYS))

    def test_public_general(self):
        for visibility in [Visibility.PUBLIC, Visibility.GENERAL]:
            self.check(Decision.ALLOW, record=replace(self.record, visibility=visibility))
        self.check(Decision.DENY, grant=replace(self.grant, access=Access.NONE), approved_this_request=True)

    def test_revocation(self):
        self.check(Decision.ALLOW)
        self.check(Decision.DENY, grant=replace(self.grant, access=Access.NONE))


if __name__ == '__main__':
    unittest.main()
