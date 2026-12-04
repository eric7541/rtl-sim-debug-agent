"""Checks the real Anthropic SDK code path (request building, thinking-block round trip,
tool_result format) against a mocked HTTP transport. No network, no API key, no real model.
Skipped when the SDK is not installed."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import anthropic
    try:
        import httpx2 as httpx_mod          # SDK 2.x
    except ImportError:
        import httpx as httpx_mod           # SDK 0.x / 1.x
except ImportError:                         # pragma: no cover
    anthropic = None

from rtlagent.agent import Console, run_agent      # noqa: E402
from rtlagent.workspace import Project             # noqa: E402

SCRIPT = [
    [{"type": "thinking", "thinking": "look at the count", "signature": "sig"},
     {"type": "text", "text": "Probing."},
     {"type": "tool_use", "id": "toolu_1", "name": "probe_signals",
      "input": {"signals": ["tb.dut.nnz_total"], "sample_on": "tb.clk", "t_start": 600000, "t_end": 700000}}],
    [{"type": "tool_use", "id": "toolu_2", "name": "edit_file",
      "input": {"path": "rtl/csr_encoder.v", "old_text": "row_ptr <= nnz_total;", "new_text": "row_ptr <= nnz_next;"}},
     {"type": "tool_use", "id": "toolu_3", "name": "run_simulation", "input": {}}],
    [{"type": "tool_use", "id": "toolu_4", "name": "finish",
      "input": {"status": "fixed", "symptom": "s", "root_cause": "r", "fix_summary": "f",
                "bug_class": "off-by-one", "lesson": "l", "confidence": "high"}}],
]


@unittest.skipIf(anthropic is None, "anthropic SDK not installed")
class SDKShape(unittest.TestCase):
    def test_messages_roundtrip(self):
        os.environ.setdefault("ANTHROPIC_API_KEY", "dummy-not-a-real-key")
        from rtlagent.llm import AnthropicLLM
        bodies = []

        def handler(request):
            body = json.loads(request.content)
            bodies.append(body)
            return httpx_mod.Response(200, json={
                "id": f"msg_{len(bodies)}", "type": "message", "role": "assistant", "model": body["model"],
                "content": SCRIPT[len(bodies) - 1], "stop_reason": "tool_use", "stop_sequence": None,
                "usage": {"input_tokens": 1000, "output_tokens": 200}})

        llm = AnthropicLLM()
        llm.client = anthropic.Anthropic(
            api_key="dummy-not-a-real-key",
            http_client=httpx_mod.Client(transport=httpx_mod.MockTransport(handler)))
        with tempfile.TemporaryDirectory() as tmp:
            r = run_agent(Project.load(ROOT / "examples" / "05_csr_encoder"), llm, Path(tmp) / "run",
                          log=Console(enabled=False))
        self.assertTrue(r.verified)
        self.assertEqual((r.steps, r.sim_runs, r.input_tokens), (3, 2, 3000))
        echoed = bodies[1]["messages"][1]["content"]
        self.assertEqual(echoed[0]["type"], "thinking")           # thinking block preserved
        self.assertEqual(echoed[0]["signature"], "sig")
        self.assertEqual(bodies[1]["messages"][2]["content"][0]["type"], "tool_result")
        self.assertEqual(len(bodies[2]["messages"][-1]["content"]), 2)   # two results for two calls


if __name__ == "__main__":
    unittest.main(verbosity=2)
