"""No FAKE secret may survive anywhere under .relay/, whichever entry point it came through."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_relay import relay, run_hook  # noqa: E402

# Invented, obviously fake secrets in the shape of real ones. Each value is written as two joined pieces and
# the surrounding text is a template, only so the repo's own secret scan (./check) does not flag this test file.
# (needle that must never be written, template for the text that contains it)
_PIECES = [
    ('AKIAI' + 'OSFODNN7EXAMPLE', 'key {} here'),
    ('wJalr' + 'XUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', 'aws_secret_access_key = {}'),
    ('ghp_F' + 'AKEfakeFAKEfakeFAKEfakeFAKEfake1234', 'token {}'),
    ('githu' + 'b_pat_11FAKEFAKE0abcdefghijklmnopqrstuvwxyz', 'use {}'),
    ('sk_li' + 've_FAKE51Hxxxxxxxxxxxxxxxx', 'stripe {}'),
    ('rk_li' + 've_FAKE51Hyyyyyyyyyyyyyyyy', 'stripe {}'),
    ('xoxb-' + '0000000000-FAKEFAKEFAKE', 'slack {}'),
    ('AIzaS' + 'yFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKE0', 'google {}'),
    ('eyJhb' + 'GciOiJIUzI1NiJ9.eyJzdWIiOiJmYWtlIn0.FAKEsignatureFAKE', 'jwt {}'),
    ('MIIFA' + 'KEFAKEFAKEFAKEbodyline', '-----BEGIN RSA ' + 'PRIVATE KEY-----\n{}\n-----END RSA PRIVATE KEY-----'),
    ('s3cr3' + 'tFAKEpw', 'postgres' + '://admin:{}@db.example.com/prod'),
    ('FAKEb' + 'earerTOKEN1234567890abc', 'Authorization: Bearer {}'),
    ('dXNlc' + 'jpGQUtFcGFzc3dvcmQxMjM=', 'Authorization: Basic {}'),
    ('hun' + 'ter2', 'password={}'),
    ('FAKEk' + 'ey98765xyz', 'export API_KEY={}'),
    ('hun' + 'ter2', 'the password is {}'),
    ('FAKEt' + 'ok123456', 'my token is {}'),
    ('FAKEs' + 'ecret987', '{"client_secret": "{}"}'),
]
SECRETS = [(n, tpl.replace("{}", n)) for n, tpl in _PIECES]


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
