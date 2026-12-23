"""Acceptance tests for tool registration and authorization gates."""

import unittest

from agentz.tools import ToolError, ToolRegistry, ToolRisk, ToolSpec


class ToolRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry()
        self.registry.register(
            ToolSpec.create(
                "read_file",
                "1.0",
                "Read a file inside the approved workspace",
                required_arguments=("path",),
                allowed_arguments=("path",),
            )
        )
        self.registry.register(
            ToolSpec.create(
                "send_message",
                "1.0",
                "Send an external message",
                required_arguments=("recipient", "body"),
                allowed_arguments=("recipient", "body"),
                risk=ToolRisk.EXTERNAL_SIDE_EFFECT,
            )
        )

    def test_registered_tools_are_versioned_and_listed(self):
        self.assertEqual(self.registry.names(), ("read_file", "send_message"))
        self.assertEqual(self.registry.get("read_file").version, "1.0")

    def test_safe_call_validates_and_returns_intent_without_execution(self):
        call = self.registry.validate_call("read_file", {"path": "notes.txt"})
        self.assertEqual(call.tool_name, "read_file")
        self.assertEqual(call.arguments, {"path": "notes.txt"})
        self.assertFalse(call.requires_approval)

    def test_sensitive_call_requires_explicit_approval(self):
        with self.assertRaisesRegex(ToolError, "approval required"):
            self.registry.validate_call("send_message", {"recipient": "user", "body": "hello"})
        call = self.registry.validate_call(
            "send_message", {"recipient": "user", "body": "hello"}, approved=True
        )
        self.assertTrue(call.requires_approval)

    def test_arguments_are_closed_over_declared_schema(self):
        with self.assertRaisesRegex(ToolError, "required argument"):
            self.registry.validate_call("send_message", {"recipient": "user"}, approved=True)
        with self.assertRaisesRegex(ToolError, "unknown argument"):
            self.registry.validate_call("read_file", {"path": "x", "mode": "r"})

    def test_registry_rejects_duplicates_and_unknown_tools(self):
        with self.assertRaisesRegex(ToolError, "already registered"):
            self.registry.register(ToolSpec.create("read_file", "2.0", "Another declaration"))
        with self.assertRaisesRegex(ToolError, "unknown tool"):
            self.registry.validate_call("missing", {})

    def test_specs_reject_invalid_contracts(self):
        with self.assertRaises(ToolError):
            ToolSpec.create("tool", "1", "desc", required_arguments=("x",), allowed_arguments=())
        with self.assertRaises(ToolError):
            ToolSpec.create("tool", "1", "desc", allowed_arguments=("x", "x"))


if __name__ == "__main__":
    unittest.main()
