import hashlib
import json
from datetime import date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from clientradar import obscura_linux as mod

DAY = date(2026, 12, 27)
HTML = '<!DOCTYPE html><html lang="en"><head><title>Static radar fixture</title></head><body><h1>Synthetic</h1><p>Static</p></body></html>'
def snapshot(**changes):
    return dict(url="https://synthetic.example.org/", checked_date=DAY.isoformat(), status_code=200,
                format="html", content=HTML, blocked=False) | changes


class LinuxRenderer(unittest.TestCase):
    def test_passive_and_authorized_only(self):
        self.assertEqual(mod.prepare_snapshot(snapshot(), authorized=True, today=DAY), HTML.encode())
        with self.assertRaises(ValueError):
            mod.prepare_snapshot(snapshot(), authorized=False, today=DAY)
        for markup in (
            '<script>alert(1)</script>', '<img src="https://example.org/a">', '<div onclick="x()">x</div>',
            '<iframe src="file:///etc/passwd"></iframe>', '<link rel="stylesheet" href="x">',
            '<meta http-equiv="refresh" content="0;url=https://x.example.org/">',
            '<style>body{background:url(file:///etc/passwd)}</style>', '<a href="https://example.org">x</a>',
            '<form></form>', '<svg><a></a></svg>', '<!--<script>x</script>-->'
        ):
            with self.subTest(markup=markup), self.assertRaises(ValueError):
                mod.prepare_snapshot(snapshot(content=HTML.replace("</body>",markup+"</body>")),authorized=True,today=DAY)
        for other in (snapshot(format="text"), snapshot(blocked=True), snapshot(status_code=404),
                      snapshot(checked_date="2026-11-20"), snapshot(content=HTML.replace("Static</p>","é"*30000+"</p>"))):
            with self.subTest(other=other.get("format")), self.assertRaises(ValueError):
                mod.prepare_snapshot(other, authorized=True, today=DAY)

    def test_command_fixed_non_shell_and_no_network(self):
        command = mod.build_command(Path("/tmp/isolated-bin"),1000,1000)
        self.assertEqual(command[:5],["/usr/bin/unshare","--user","--map-current-user","--net","/usr/bin/bwrap"])
        self.assertIn("--unshare-all",command)
        self.assertIn("--share-net",command)
        self.assertIn("--clearenv",command)
        self.assertIn("--cap-drop",command)
        self.assertNotIn("/home",command)
        self.assertNotIn("/workspace",command)
        self.assertNotIn("--allow-private-network",command)
        self.assertNotIn("--stealth",command)
        self.assertNotIn("--proxy",command)

    def test_pinned_binary_copy_refuses_modified_file(self):
        data = b"synthetic binary stub"
        expected={"obscura":(len(data),hashlib.sha256(data).hexdigest())}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); src=root/"src"; src.mkdir(); (src/"obscura").write_bytes(data)
            one=root/"one"; one.mkdir(); mod.stage_verified_binaries(src,one,expected=expected)
            self.assertEqual((one/"obscura").read_bytes(),data)
            (src/"obscura").write_bytes(b"X"+data[1:])
            two=root/"two"; two.mkdir()
            with self.assertRaises(ValueError):
                mod.stage_verified_binaries(src,two,expected=expected)
            (src/"obscura").unlink()
            (src/"obscura").symlink_to(one/"obscura")
            three=root/"three";three.mkdir()
            with self.assertRaises(OSError):
                mod.stage_verified_binaries(src,three,expected=expected)

    def test_stub_process_only_metadata_and_fail_closed(self):
        metadata={"png_bytes":12345,"width":1280,"height":720,"png_sha256":"a"*64}
        with patch.object(mod,"_platform_guard"),patch.object(mod,"stage_verified_binaries"), \
                patch.object(mod,"_run_sandbox",return_value=metadata) as mocked:
            result=mod.render_snapshot(snapshot(),Path("/synthetic/bins"),authorized=True,today=DAY)
            self.assertEqual(result["render_metadata"],metadata)
            self.assertEqual(mocked.call_args.args[1],HTML.encode())
            self.assertNotIn(HTML,json.dumps(result))
            self.assertFalse(result["ownership_verified"])
            self.assertFalse(result["eligible"])
            self.assertFalse(result["outreach_allowed"])
            self.assertEqual(result["network_requests"],0)
            mocked.side_effect=RuntimeError("Sandbox unavailable")
            with self.assertRaises(RuntimeError):
                mod.render_snapshot(snapshot(),Path("/synthetic/bins"),authorized=True,today=DAY)

    def test_invalid_renderer_metadata(self):
        good={"png_bytes":12345,"width":1280,"height":720,"png_sha256":"a"*64}
        self.assertEqual(mod._validate_result(good),good)
        for obj in (good|{"content":HTML},good|{"width":True},good|{"png_bytes":2**30},
                    good|{"height":9000},good|{"png_sha256":"wrong"}):
            with self.subTest(obj=obj), self.assertRaises(RuntimeError):
                mod._validate_result(obj)


if __name__ == "__main__":
    unittest.main()
