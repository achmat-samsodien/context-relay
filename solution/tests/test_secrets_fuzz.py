"""No FAKE secret may survive anywhere under .relay/, whichever entry point it came through."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_relay import relay, run_hook  # noqa: E402

# (needle that must never be written, full text containing it)
SECRETS = [
    ("AKIAIOSFODNN7EXAMPLE", "key AKIAIOSFODNN7EXAMPLE here"),
    ("wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "aws_secret_access_key = wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"),
    ("ghp_FAKEfakeFAKEfakeFAKEfakeFAKEfake1234", "token ghp_FAKEfakeFAKEfakeFAKEfakeFAKEfake1234"),
    ("github_pat_11FAKEFAKE0abcdefghijklmnopqrstuvwxyz", "use github_pat_11FAKEFAKE0abcdefghijklmnopqrstuvwxyz"),
    ("sk_live_FAKE51Hxxxxxxxxxxxxxxxx", "stripe sk_live_FAKE51Hxxxxxxxxxxxxxxxx"),
    ("rk_live_FAKE51Hyyyyyyyyyyyyyyyy", "stripe rk_live_FAKE51Hyyyyyyyyyyyyyyyy"),
    ("xoxb-0000000000-FAKEFAKEFAKE", "slack xoxb-0000000000-FAKEFAKEFAKE"),
    ("AIzaSyFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKE0", "google AIzaSyFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKE0"),
    ("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJmYWtlIn0.FAKEsignatureFAKE", "jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJmYWtlIn0.FAKEsignatureFAKE"),
    ("MIIFAKEFAKEFAKEFAKEbodyline", "-----BEGIN RSA PRIVATE KEY-----\nMIIFAKEFAKEFAKEFAKEbodyline\n-----END RSA PRIVATE KEY-----"),
    ("s3cr3tFAKEpw", "postgres://admin:s3cr3tFAKEpw@db.example.com/prod"),
    ("FAKEbearerTOKEN1234567890abc", "Authorization: Bearer FAKEbearerTOKEN1234567890abc"),
    ("dXNlcjpGQUtFcGFzc3dvcmQxMjM=", "Authorization: Basic dXNlcjpGQUtFcGFzc3dvcmQxMjM="),
    ("hunter2", "password=hunter2"),
    ("FAKEkey98765xyz", "export API_KEY=FAKEkey98765xyz"),
    ("hunter2", "the password is hunter2"),
    ("FAKEtok123456", "my token is FAKEtok123456"),
    ("FAKEsecret987", '{"client_secret": "FAKEsecret987"}'),
]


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
