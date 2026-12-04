"""Tests for everything that does not need a real LLM.

The agent loop is exercised with ScriptedLLM, a test double that replays canned
tool calls. These tests check the harness (simulation, waveform query, patching,
verification, journal); they say nothing about how well a real model debugs.

Run:  python -m unittest discover -s tests -v      (needs iverilog on PATH)
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rtlagent.agent import Console, run_agent          # noqa: E402
from rtlagent.baseline import run_baseline             # noqa: E402
from rtlagent.evalbench import selfcheck               # noqa: E402
from rtlagent.journal import Journal                   # noqa: E402
from rtlagent.llm import ScriptedLLM                   # noqa: E402
from rtlagent.simulator import run_sim                 # noqa: E402
from rtlagent.tools import ToolBox                     # noqa: E402
from rtlagent.vcd import VCD                           # noqa: E402
from rtlagent.workspace import EditError, Project, Workspace  # noqa: E402

EX = ROOT / "examples"
QUIET = Console(enabled=False)


def call(name, **kw):
    return {"type": "tool_use", "id": f"toolu_{name}_{len(kw)}", "name": name, "input": kw}


CSR_FIX = dict(path="rtl/csr_encoder.v",
               old_text="                    row_ptr <= nnz_total;",
               new_text="                    row_ptr <= nnz_next;")
FINISH = dict(status="fixed", symptom="row_ptr one too small on some rows",
              root_cause="row_ptr latched the registered count, missing a non-zero last element",
              fix_summary="latch nnz_next instead of nnz_total", bug_class="off-by-one",
              lesson="When latching a running count at an end-of-frame strobe, include the element "
                     "arriving in the same cycle.", confidence="high")


class Benchmark(unittest.TestCase):
    def test_selfcheck(self):
        self.assertTrue(selfcheck(EX, QUIET))


class Simulation(unittest.TestCase):
    def test_verdicts_and_compile_error(self):
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(p, tmp)
            r = run_sim(ws.dir, ws.sources, p.top, p.sim_args)
            self.assertEqual(r.verdict, "FAIL")
            self.assertTrue(r.fail_lines and "row_ptr" in r.fail_lines[0])
            self.assertTrue(r.vcd_path)
            ws.edit("rtl/csr_encoder.v", "wire          is_nz ", "wire          is_nz_typo ")
            r2 = run_sim(ws.dir, ws.sources, p.top, p.sim_args)
            self.assertEqual(r2.verdict, "COMPILE_ERROR")
            self.assertIn("is_nz", r2.compile_log)


class Waveform(unittest.TestCase):
    def test_probe(self):
        p = Project.load(EX / "01_sync_fifo")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(p, tmp)
            r = run_sim(ws.dir, ws.sources, p.top, p.sim_args)
            v = VCD(r.vcd_path)
            self.assertIn("tb.dut.count", v.signals)
            self.assertEqual(v.signals["tb.dut.count"].width, 4)
            table = v.probe(["tb.dut.count", "tb.wr_en", "tb.rd_en"], 0, 400000, sample_on="tb.clk", radix="dec")
            self.assertIn("count", table.splitlines()[1])
            self.assertGreater(len(table.splitlines()), 10)
            # cycle-accurate view: the first edge samples the power-up value (x), reset is
            # still low at the second edge, so the flops then hold 0
            rows = [ln.split() for ln in table.splitlines()[2:4]]
            self.assertEqual((rows[0][1], rows[1][1]), ("x", "0"))
            self.assertTrue(v.probe(["nope"]).startswith("ERROR"))
            self.assertIn("tb.dut.count", v.list_signals("tb.dut.*"))

    def test_buggy_count_drifts(self):
        """The waveform really shows the seeded bug: count exceeds the true occupancy."""
        p = Project.load(EX / "01_sync_fifo")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(p, tmp)
            r = run_sim(ws.dir, ws.sources, p.top, p.sim_args)
            v = VCD(r.vcd_path)
            cnt, wp, rp = (v.signals[f"tb.dut.{n}"] for n in ("count", "wr_ptr", "rd_ptr"))
            t = v.end_time
            true_occ = (int(wp.value_at(t), 2) - int(rp.value_at(t), 2)) % 8
            self.assertNotEqual(int(cnt.value_at(t), 2) % 8, true_occ)


class Patching(unittest.TestCase):
    def test_edit_rules(self):
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(p, tmp)
            with self.assertRaises(EditError):                      # testbench is read-only
                ws.edit("tb/tb_csr_encoder.v", "errors = errors + 1;", "")
            with self.assertRaises(EditError):                      # ambiguous
                ws.edit("rtl/csr_encoder.v", "<= 0;", "<= 1;")
            with self.assertRaises(EditError):                      # not found
                ws.edit("rtl/csr_encoder.v", "this text is not there", "x")
            ws.edit(CSR_FIX["path"], CSR_FIX["old_text"], CSR_FIX["new_text"])
            self.assertIn("+                    row_ptr <= nnz_next;", ws.diff())
            # the user's file is untouched
            self.assertIn("row_ptr <= nnz_total;", (p.root / "rtl/csr_encoder.v").read_text())

    def test_golden_never_copied(self):
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(p, tmp)
            self.assertFalse(any("golden" in str(f) for f in ws.dir.rglob("*")))
            box = ToolBox(ws)
            out, err = box.dispatch("read_file", {"path": "golden/csr_encoder.v"})
            self.assertTrue(err)


class JournalTest(unittest.TestCase):
    def test_roundtrip_and_ranking(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = Journal(Path(tmp) / "j.jsonl")
            j.add({"project": "a", "bug_class": "signedness", "symptom": "negative scores kept by threshold compare",
                   "root_cause": "port not declared signed so comparison is unsigned",
                   "lesson": "check signed declarations on every operand of a comparison"})
            j.add({"project": "b", "bug_class": "handshake", "symptom": "word lost under back-pressure",
                   "root_cause": "ready asserted while skid register full", "lesson": "one owner per beat"})
            hits = j.search("out_sum wrong for negative operands, signed product")
            self.assertTrue(hits)
            self.assertEqual(hits[0][1]["bug_class"], "signedness")
            self.assertEqual(j.search("completely unrelated query about clocks xyz"), [])
            self.assertEqual([e["id"] for _, e in j.search("please open J002")], ["J002"])
            # the index always lists the journal (the LLM judges relevance), best lexical match first
            idx = j.index("out_sum wrong for negative operands, signed product")
            self.assertEqual([e["id"] for _, e in idx], ["J001", "J002"])
            self.assertIn("class: signedness", Journal.render_index(idx))


class AgentLoop(unittest.TestCase):
    def test_scripted_fix_is_verified_and_remembered(self):
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            j = Journal(Path(tmp) / "j.jsonl")
            llm = ScriptedLLM([
                [{"type": "text", "text": "Reading the RTL."}, call("read_file", path="rtl/csr_encoder.v")],
                [call("probe_signals", signals=["tb.dut.nnz_total", "tb.dut.row_ptr", "tb.in_last", "tb.in_data"],
                      t_start=600000, t_end=700000, sample_on="tb.clk", radix="dec")],
                [call("edit_file", **CSR_FIX)],
                [call("run_simulation")],
                [call("finish", **FINISH)],
            ])
            r = run_agent(p, llm, Path(tmp) / "run1", journal=j, log=QUIET)
            self.assertEqual(r.initial_verdict, "FAIL")
            self.assertTrue(r.verified)
            self.assertEqual((r.heldout_passed, r.heldout_total), (3, 3))
            self.assertEqual((r.steps, r.sim_runs, r.probes, r.edits), (5, 2, 1, 1))
            self.assertEqual(r.journal_saved, "J001")
            probe = next(e for e in r.events if e.get("name") == "probe_signals")
            self.assertFalse(probe["is_error"], probe["output"])
            self.assertTrue((Path(r.run_dir) / "report.md").exists())
            # tool results were fed back to the LLM in the Messages API format
            last_user = llm.calls[-1]["messages"][-1]
            self.assertEqual(last_user["content"][0]["type"], "tool_result")
            # a second session on the same symptom retrieves the stored lesson
            llm2 = ScriptedLLM([[call("finish", **dict(FINISH, status="not_fixed"))]])
            r2 = run_agent(p, llm2, Path(tmp) / "run2", journal=j, log=QUIET)
            self.assertEqual(r2.journal_hits, ["J001"])
            self.assertIn("J001", llm2.calls[0]["messages"][0]["content"])
            self.assertFalse(r2.verified)

    def test_false_claim_is_caught(self):
        """The LLM says 'fixed' after a wrong edit: the harness must not believe it."""
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            j = Journal(Path(tmp) / "j.jsonl")
            wrong = dict(path="rtl/csr_encoder.v", old_text="col + 1'b1;", new_text="col + 2'd1;")
            llm = ScriptedLLM([[call("edit_file", **wrong)], [call("finish", **FINISH)]])
            r = run_agent(p, llm, Path(tmp) / "run", journal=j, log=QUIET)
            self.assertEqual(r.status, "fixed")
            self.assertFalse(r.verified)
            self.assertEqual(j.entries(), [])           # unverified lessons are not stored

    def test_step_budget(self):
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            llm = ScriptedLLM([[call("run_simulation")] for _ in range(10)])
            r = run_agent(p, llm, Path(tmp) / "run", max_steps=3, log=QUIET)
            self.assertEqual((r.steps, r.stop_reason, r.verified), (3, "max_steps", False))

    def test_no_waveform_ablation_hides_tools(self):
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            llm = ScriptedLLM([[call("finish", **FINISH)]])
            run_agent(p, llm, Path(tmp) / "run", use_waveform=False, log=QUIET)
            names = {t["name"] for t in llm.calls[0]["tools"]}
            self.assertNotIn("probe_signals", names)
            self.assertNotIn("search_journal", names)   # journal disabled as well
            self.assertIn("run_simulation", names)


class DataFiles(unittest.TestCase):
    def test_golden_vectors_are_readonly_and_heldout_hidden(self):
        p = Project.load(EX / "07_requant_golden")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(p, tmp)
            self.assertTrue((ws.dir / "tb/vectors/exp.hex").exists())
            self.assertFalse((ws.dir / "tb/vectors/exp_b.hex").exists())      # held-out set not visible
            self.assertFalse(any(f.name == "gen_vectors.py" for f in ws.dir.rglob("*")))
            with self.assertRaises(EditError):                                # cannot edit the golden vectors
                ws.edit("tb/vectors/exp.hex", "81\n81\n", "80\n80\n")
            self.assertIn("test data, read-only", ws.read("tb/vectors/in.hex", 1, 3))
            box = ToolBox(ws)
            r = box.simulate()
            self.assertEqual(r.verdict, "FAIL")
            self.assertEqual(len(r.fail_lines), 2)                            # bench stops at first mismatch

    def test_baseline_prompt_names_but_does_not_paste_vectors(self):
        p = Project.load(EX / "07_requant_golden")
        with tempfile.TemporaryDirectory() as tmp:
            llm = ScriptedLLM([[{"type": "text", "text": "no patch"}]])
            r = run_baseline(p, llm, Path(tmp) / "run", log=QUIET)
            prompt = llm.calls[0]["messages"][0]["content"]
            self.assertIn("tb/vectors/in.hex (2000 lines)", prompt)
            self.assertNotIn("ff6e\nff05", prompt)
            self.assertEqual((r.stop_reason, r.verified), ("no_patch", False))

    def test_partial_lut_fix_passes_visible_but_fails_heldout(self):
        """Coverage hole: the visible stimulus never reads the third stale ROM entry."""
        p = Project.load(EX / "08_exp_lut")
        with tempfile.TemporaryDirectory() as tmp:
            j = Journal(Path(tmp) / "j.jsonl")
            llm = ScriptedLLM([
                [call("edit_file", path="rtl/exp_lut.mem", old_text="86 // 021", new_text="84 // 021")],
                [call("edit_file", path="rtl/exp_lut.mem", old_text="1c // 070", new_text="1d // 070")],
                [call("run_simulation")],
                [call("finish", **FINISH)],
            ])
            r = run_agent(p, llm, Path(tmp) / "run", journal=j, log=QUIET)
            self.assertTrue(r.verified)
            self.assertEqual((r.heldout_passed, r.heldout_total), (0, 3))
            self.assertIs(r.heldout_ok, False)
            self.assertEqual(j.entries(), [])           # a fix that fails held-out is not remembered


class BaselineTest(unittest.TestCase):
    def test_one_shot(self):
        p = Project.load(EX / "05_csr_encoder")
        with tempfile.TemporaryDirectory() as tmp:
            llm = ScriptedLLM([[call("submit_patch", root_cause="off by one", edits=[CSR_FIX])]])
            r = run_baseline(p, llm, Path(tmp) / "run", log=QUIET)
            self.assertTrue(r.verified)
            self.assertTrue(r.heldout_ok)
            self.assertEqual(len(llm.calls), 1)
            self.assertIn("row_ptr <= nnz_total", llm.calls[0]["messages"][0]["content"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
