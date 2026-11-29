import unittest

from simulation.lead_user_bridge import run


class LeadUserBridgeTests(unittest.TestCase):
    def test_interview_route(self):
        value = run({"operation": "interview_route", "input": {
            "research_question": "What happened in the switch?",
            "decision": "Choose the next observation",
            "goals": [{"type": "CURRENT_DECISION", "question": "What triggered it?"}],
            "evidence": {"transcript_coverage": "NONE"},
        }})
        self.assertEqual(value["routes"][0]["readiness"], "NEED_SOURCE")
        self.assertEqual(value["status"], "ADVISORY_NOT_EXECUTED")

    def test_checkpoint_required(self):
        with self.assertRaises(ValueError):
            run({"operation": "compile_mechanism", "input": {}})

    def test_unsupported(self):
        with self.assertRaises(ValueError):
            run({"operation": "execute_arbitrary_command", "checkpoint_json": "{}"})
