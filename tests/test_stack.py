import json
import os
import unittest
from unittest.mock import patch

from tests.stack import Stack


class StackTest(unittest.TestCase):
    def test_does_not_reuse_developer_secrets_or_profile(self):
        with patch.dict(os.environ, ADMIN_PASS='unused', DB_PASS='unused',
                        COMPOSE_PROFILES='demo', COMPOSE_PROJECT_NAME='identity-center-local'):
            first, second = Stack(), Stack()
        self.assertNotEqual(first.name, second.name)
        for key in ['ADMIN_PASS', 'DB_PASS']:
            self.assertNotEqual(first.env[key], 'unused')
            self.assertNotEqual(first.env[key], second.env[key])
        self.assertNotIn('COMPOSE_PROFILES', first.env)
        self.assertEqual(first.env['COMPOSE_DISABLE_ENV_FILE'], '1')

    @patch('tests.stack.socket.socket')
    def test_refuses_shared_volume_before_startup_or_cleanup(self, _):
        stack = Stack()
        config = {'name': stack.name, 'volumes': {
            'identity-data': {'name': 'identity-center-local_identity-data'}}}
        with patch.object(stack, 'docker', side_effect=['linux', json.dumps(config)]) as docker:
            with self.assertRaisesRegex(AssertionError, 'isolated project volume'):
                with stack:
                    self.fail('entered unsafe project')
            self.assertEqual(docker.call_count, 2)
