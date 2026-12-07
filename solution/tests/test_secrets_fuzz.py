"""No FAKE secret may survive anywhere under .relay/, whichever entry point it came through."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_relay import relay, run_hook  # noqa: E402

# Fake secrets, stored reversed so this file holds no secret-shaped text (./check scans for those).
# (needle that must never be written, full text containing it), each reversed:
_REVERSED = [
    ('ELPMAXE7NNDOFSOIAIKA', 'ereh ELPMAXE7NNDOFSOIAIKA yek'),
    ('YEKELPMAXEYCifRxPb/GNEDM7K/IMEFntUXrlaJw', 'YEKELPMAXEYCifRxPb/GNEDM7K/IMEFntUXrlaJw = yek_ssecca_terces_swa'),
    ('4321ekafEKAFekafEKAFekafEKAFekafEKAF_phg', '4321ekafEKAFekafEKAFekafEKAFekafEKAF_phg nekot'),
    ('zyxwvutsrqponmlkjihgfedcba0EKAFEKAF11_tap_buhtig', 'zyxwvutsrqponmlkjihgfedcba0EKAFEKAF11_tap_buhtig esu'),
    ('xxxxxxxxxxxxxxxxH15EKAF_evil_ks', 'xxxxxxxxxxxxxxxxH15EKAF_evil_ks epirts'),
    ('yyyyyyyyyyyyyyyyH15EKAF_evil_kr', 'yyyyyyyyyyyyyyyyH15EKAF_evil_kr epirts'),
    ('EKAFEKAFEKAF-0000000000-bxox', 'EKAFEKAFEKAF-0000000000-bxox kcals'),
    ('0EKAFEKAFEKAFEKAFEKAFEKAFEKAFEKAFySazIA', '0EKAFEKAFEKAFEKAFEKAFEKAFEKAFEKAFySazIA elgoog'),
    ('EKAFerutangisEKAF.0nIltWYmJiOiIWdzJye.9JiN1IzUIJiOicGbhJye', 'EKAFerutangisEKAF.0nIltWYmJiOiIWdzJye.9JiN1IzUIJiOicGbhJye twj'),
    ('enilydobEKAFEKAFEKAFEKAFIIM', '-----YEK ETAVIRP ASR DNE-----\nenilydobEKAFEKAFEKAFEKAFIIM\n-----YEK ETAVIRP ASR NIGEB-----'),
    ('wpEKAFt3rc3s', 'dorp/moc.elpmaxe.bd@wpEKAFt3rc3s:nimda//:sergtsop'),
    ('cba0987654321NEKOTreraebEKAF', 'cba0987654321NEKOTreraebEKAF reraeB :noitazirohtuA'),
    ('=MjMxQmcvd3czFGcFtUQGpjclNXd', '=MjMxQmcvd3czFGcFtUQGpjclNXd cisaB :noitazirohtuA'),
    ('2retnuh', '2retnuh=drowssap'),
    ('zyx56789yekEKAF', 'zyx56789yekEKAF=YEK_IPA tropxe'),
    ('2retnuh', '2retnuh si drowssap eht'),
    ('654321kotEKAF', '654321kotEKAF si nekot ym'),
    ('789tercesEKAF', '}"789tercesEKAF" :"terces_tneilc"{'),
]
SECRETS = [(n[::-1], x[::-1]) for n, x in _REVERSED]


def walk_text(root: Path) -> str:
    return "\n".join(p.read_text(errors="ignore") for p in root.rglob("*") if p.is_file())


class SecretFuzz(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name).resolve()
        (self.p / "pnpm-lock.yaml").write_text("")

    def tearDown(self):
        self.tmp.cleanup()

    def assertClean(self, needle, where):
        d = self.p / ".relay"
        blob = walk_text(d) if d.exists() else ""
        self.assertNotIn(needle, blob, f"{needle!r} leaked via {where}")

    def test_prompts_and_stop_drafts(self):
        for i, (needle, text) in enumerate(SECRETS):
            sid = f"s{i}"
            run_hook("user_prompt", {"session_id": sid, "prompt": f"No, always use pnpm instead of npm. {text}"}, self.p)
            run_hook("stop", {"session_id": sid}, self.p)
            self.assertClean(needle, "prompt/stop")

    def test_relay_add_every_field(self):
        for needle, text in SECRETS:
            for flag in ("rule", "--why", "--said", "--until", "--forbid", "--check"):
                args = ["add", f"Use pnpm {text}"] if flag == "rule" else ["add", "Use pnpm always", flag, text]
                if flag == "--why":
                    args = ["add", "Use pnpm always", "--why", text]
                relay(self.p, *args)
                self.assertClean(needle, f"relay add {flag}")

    def test_failed_commands_and_output(self):
        for i, (needle, text) in enumerate(SECRETS):
            sid = f"f{i}"
            cmd = f"curl -H '{text}' https://x.test/api"
            run_hook("post_tool_failure", {"session_id": sid, "tool_name": "Bash", "tool_input": {"command": cmd},
                                           "error": f"failed: {text}"}, self.p)
            run_hook("post_tool", {"session_id": sid, "tool_name": "Bash", "tool_input": {"command": cmd},
                                   "tool_response": {"stdout": "", "stderr": f"Traceback (most recent call last)\n{text}"}}, self.p)
            run_hook("post_tool", {"session_id": sid, "tool_name": "Bash",
                                   "tool_input": {"command": f"curl -sS {text} https://x.test/api"},
                                   "tool_response": {"stdout": "ok", "stderr": ""}}, self.p)
            run_hook("stop", {"session_id": sid}, self.p)
            self.assertClean(needle, "failed command")


if __name__ == "__main__":
    unittest.main()
