import unittest

from agent import parse_topic


class RoutingTest(unittest.TestCase):
    def test_reads_supported_topic_and_no_tool_decision(self):
        self.assertEqual(parse_topic('{"topic":"readiness"}'), "readiness")
        self.assertEqual(parse_topic('{"topic":"unknown"}'), "unknown")

    def test_rejects_bad_json_and_unapproved_actions(self):
        for content in (
            "not JSON",
            '["readiness"]',
            '{"topic":"run_command"}',
            '{"topic":"readiness","command":"unexpected"}',
        ):
            with self.subTest(content=content), self.assertRaises(ValueError):
                parse_topic(content)
