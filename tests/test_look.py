"""look.py finds every planted slip, says nothing about a clean page, and leaves nothing behind."""

import contextlib
import io
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import look

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "tests" / "pages"
ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><path d="M2 2h20v20H2z"/></svg>'


def size(picture):
    return struct.unpack(">II", picture.read_bytes()[16:24])


class PartsTest(unittest.TestCase):
    def test_frames_of_every_length(self):
        for length, head in ((5, 2), (125, 2), (126, 4), (70000, 10)):
            made = look.frame(b"x" * length)
            mask, body = made[head:head + 4], made[head + 4:]
            self.assertEqual(bytes(b ^ mask[i % 4] for i, b in enumerate(body)), b"x" * length)

    def test_moved(self):
        before = {"a": [0, 0, 10, 10], "b": [0, 20, 10, 10], "c": [0, 40, 5, 5]}
        after = {"a": [0, 0, 10.2, 10], "b": [12, 20, 10, 10], "d": [0, 0, 1, 1]}
        self.assertEqual(look.moved(before, after), ["  b: left 0 to 12", "  gone: c", "  new: d"])

    def test_width_of_an_svg(self):
        with tempfile.TemporaryDirectory() as folder:
            icon = Path(folder) / "a.svg"
            for head, wide in (('<svg viewBox="0 0 24 20">', 24), ('<svg width="16" viewBox="0 0 24 20">', 0), ("<svg>", 0),
                               ('<svg stroke-width="2" viewBox="0 0 32 32">', 32)):
                icon.write_text(head, encoding="utf-8")
                self.assertEqual(look.own_width(icon), wide, head)

    def test_wrong_calls_say_why(self):
        for given in (["missing.html"], [str(PAGES / "clean.html"), str(PAGES / "slips.html")], ["*.nothing"],
                      [str(PAGES / "clean.html"), "--times", "100"]):
            with self.subTest(given=given), contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaises(SystemExit) as end:
                look.main(given)
            self.assertEqual(end.exception.code, 2)
            self.assertIn("error:", said.getvalue())

    def test_browser_by_hand(self):
        self.assertEqual(look.find_browser({"LOOK_BROWSER": "mine"}), "mine")


@unittest.skipUnless(look.find_browser(), "needs Chrome, Edge, Brave or Chromium")
class BrowserTest(unittest.TestCase):
    def look(self, *given, code=0):
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-B", str(ROOT / "look.py"), *map(str, given), "--out", folder],
                                  capture_output=True, text=True, encoding="utf-8", timeout=90, env={**os.environ, "PYTHONUTF8": "1"})
            self.assertEqual(done.returncode, code, done.stderr)
            return done.stdout + done.stderr, {p.name: size(p) for p in Path(folder).glob("*.png")}

    def test_every_planted_slip(self):
        said, _ = self.look(PAGES / "slips.html", "--measure")
        for line in ("left 42: #note", "13 between", "height 38: #copy", "#share \"Share\": what is inside sits", "corner 11",
                     "rgb(238, 238, 238)", "#name \"Copenhagen harbour\"", "cut off at the side",
                     'i "Four nights" starts 3 lower than in the others'):
            with self.subTest(line=line):
                self.assertIn(line, said)

    def test_a_clean_page(self):
        self.assertIn("Nothing almost matches.", self.look(PAGES / "clean.html", "--measure")[0])

    def test_what_is_no_slip(self):
        """Text for screen readers, words in a sentence, a type scale, shortened names and centred text are left alone."""
        self.assertIn("Nothing almost matches.", self.look(PAGES / "decided.html", "--measure")[0])

    def test_web_components_and_frames(self):
        said, _ = self.look(PAGES / "parts.html", "--measure")
        self.assertIn("13 between", said)
        self.assertIn("inside 1 frame.", said)

    def test_the_same_kind_far_apart(self):
        said, _ = self.look(PAGES / "parts.html", "--measure")
        self.assertRegex(said, "#odd .*is 34 high, 36 in others")
        self.assertRegex(said, "#askew .*has 22 inside at the left, 24 in others")

    def test_a_page_that_asks(self):
        said, _ = self.look(PAGES / "parts.html", "--do", "click:#ask", "--moved")
        self.assertIn("The page asked: Sure?", said)
        self.assertIn("#ask: width", said)

    def test_a_broken_picture(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "broken.svg").write_text("not a picture", encoding="utf-8")
            self.assertIn("broken.svg", self.look(Path(folder) / "broken.svg", code=2)[0])

    def test_the_tour(self):
        """Everything the tour is there for, planted once each in one page."""
        said, pictures = self.look(PAGES / "tour.html", "--width", "1000", "--tour")
        for line in ("the page is 125 wider than the window", "no sign of focus on 1\n  #find\n", "pointing at #grow", "#grow: width 80 to 84",
                     "#last \"Three\": its ground sticks out", "#save: width 140 to 90", "the page turned dark or light",
                     "#find, what is typed: contrast 1", "pictures that keep their own colours, enlarge them: #logo", "nothing moved: #find, #quiet"):
            self.assertIn(line, said)
        for start in ("pressed-", "at-375"):
            self.assertTrue([name for name in pictures if name.startswith(start)], start)

    def test_the_tour_presses_nothing_real(self):
        """A page from a server may hold real data."""
        import functools
        import http.server
        import threading
        quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(PAGES))) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            said, _ = self.look(f"http://127.0.0.1:{server.server_address[1]}/tour.html", "--tour")
            server.shutdown()
        self.assertIn("Buttons were not pressed", said)
        self.assertNotIn("#save: width", said)

    def test_words_instead_of_a_selector(self):
        said, _ = self.look(PAGES / "tour.html", "--do", "click:text=Save all", "--moved")
        self.assertIn("#save: width 140 to 90", said)

    def test_what_moves(self):
        said, _ = self.look(PAGES / "slips.html", "--do", "click:#save", "--moved")
        self.assertIn("Moved or changed size: 2", said)
        self.assertIn("#warn: left", said)

    def test_enlarged(self):
        _, made = self.look(PAGES / "clean.html", "--zoom", "40,40,100,50", "--zoom", ".bar", "--times", "8", "--grid", "--pixels")
        self.assertEqual(made["zoom-1.png"], (800, 400))
        self.assertLessEqual(max(made["zoom-2.png"]), look.LONGEST)
        self.assertEqual(made["real-1.png"], (100, 50))
        self.assertIn("pixels-1.png", made)

    def test_icons_and_a_name_with_spaces(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("one icon.svg", "two#2.svg"):
                (Path(folder) / name).write_text(ICON, encoding="utf-8")
            _, made = self.look(Path(folder) / "*.svg")
        self.assertIn("sheet-1.png", made)

    def test_a_wrong_selector(self):
        self.assertIn("nothing matches #nowhere", self.look(PAGES / "clean.html", "--zoom", "#nowhere", code=2)[0])


if __name__ == "__main__":
    unittest.main()
