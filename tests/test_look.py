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
        before = {"a": [0, 0, 10, 10, 1], "b": [0, 20, 10, 10, 1], "c": [0, 40, 5, 5, 1], "box": [0, 0, 50, 50, 0], "lit": [0, 0, 9, 9, 0]}
        after = {"a": [0, 0, 10.2, 10, 1], "b": [12, 20, 10, 10, 1], "d": [0, 0, 1, 1, 1], "box": [9, 0, 50, 50, 0], "e": [0, 0, 9, 9, 0], "lit": [0, 0, 9, 9, 1]}
        self.assertEqual(look.moved(before, after), ["  b: left 0 to 12", "  gone: c", "  new: d"])

    def test_reading_a_picture(self):
        """Every way a row can be packed, by hand: 2 by 5, all rows the same colours."""
        import struct
        import zlib
        a, b = (10, 20, 30), (200, 100, 50)
        step = [y - x for x, y in zip(a, b)]
        rows = [[0, *a, *b], [1, *a, *step], [2] + [0] * 6, [3, *(v - v // 2 for v in a), *(y - (x + y) // 2 for x, y in zip(a, b))], [4] + [0] * 6]
        part = lambda kind, body: struct.pack(">I", len(body)) + kind + body + bytes(4)
        png = bytes(8) + part(b"IHDR", struct.pack(">IIBBBBB", 2, 5, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(bytes(v & 255 for row in rows for v in row)))
        self.assertEqual(look.pixels_of(png), [a, b] * 5)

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
        for line in ("the page is 125 wider than the window", "no sign of focus on 1.\n  #find\n", "pointing at #grow", "#grow: width 80 to 84",
                     "#last \"Three\": its ground sticks out", "#save: width 140 to 90", "the page turned dark or light",
                     "#find, what is typed: contrast 1", "#logo: hardly visible now, 0% of it stands out", "nothing moved: #quiet"):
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

    def page(self, body, *given):
        """The same look at a small page written here."""
        with tempfile.TemporaryDirectory() as folder:
            made = Path(folder) / "page.html"
            made.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Page</title>{body}', encoding="utf-8")
            return self.look(made, *given)[0]

    def test_a_page_that_is_dark_by_itself(self):
        self.assertNotIn("Hard to read", self.page("<style>:root{color-scheme:dark}</style><p>Light words on what the browser paints", "--measure"))
        self.assertIn("contrast 1,", self.page("<style>p{color:#fff}</style><p>White words on white", "--measure"))

    def test_the_last_link_of_each_card(self):
        cards = """<style>main{display:flex;gap:16px}section{width:200px;border:1px solid #999;padding:16px}p,a{display:block;margin:0 0 8px}</style>
            <main><section><p>One line</p><a href="#a">More</a></section><section><p>%s</p><a href="#b">More</a></section></main>"""
        self.assertIn("higher than in the card beside it", self.page(cards % "Words that need more than one line in here", "--measure"))
        self.assertNotIn("in the card beside it", self.page(cards % "Also one", "--measure"))

    def test_a_style_that_is_missing(self):
        self.assertIn("The look is not complete, /style.css did not load", self.page('<link rel="stylesheet" href="/style.css"><p>Bare', "--measure"))

    def test_the_tour_in_a_page_that_misbehaves(self):
        """No button may leave the page, save a file, or end the tour without a word."""
        said = self.page("""<style>button,div{height:40px;width:90px}.on{width:99px}</style>
            <div role="button" tabindex="0" id="own" onclick="this.style.width='150px'">Own</div>
            <button class="tab on" onclick="swap(this)">A</button><button class="tab" onclick="swap(this)">B</button>
            <button id="save" onclick="window.open('page.html?2') ? this.remove() : this.style.width='140px'">Save</button>
            <button id="away" onclick="location.href='page.html?1'">Away</button><button id="shy" onfocus="this.remove()">Shy</button>
            <button id="stuck" onclick="while(true){}">Stuck</button><button id="late">Late</button>
            <script>function swap(b){for(const x of document.querySelectorAll('.tab'))x.classList.toggle('on',x===b)}</script>""", "--tour")
        for line in ("#own: width 90 to 150", "#save: width 90 to 140", "leads to another page", "gone: #shy", "button.tab.on: width 99 to 90",
                     "the page hangs. Not pressed after that: #late"):
            self.assertIn(line, said)
        self.assertNotIn("gone: body > button.tab", said)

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
