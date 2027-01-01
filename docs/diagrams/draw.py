"""Draws the architecture pictures as SVG files and the one-page overview. Run from the project folder: python docs/diagrams/draw.py

Every box and arrow has a fixed place. The script stops when an arrow crosses another one, runs through a box, or a text is too wide.
"""
import html  # makes text safe inside the picture
from pathlib import Path  # where the files go

HERE = Path(__file__).parent  # the pictures lie beside this script
FONT = "Avenir Next, Segoe UI, Helvetica, Arial, sans-serif"  # already on the computer
INK, SOFT, LINE = "#12303A", "#46626B", "#5B7680"  # text, small text, arrows
KINDS = {"plain": ("#FFFFFF", "#B9CBC9"), "cloud": ("#F0E8F6", "#7A5299"), "code": ("#E3F1EF", "#0B6B75"), "gemma": ("#FCE9C4", "#D98A12"), "store": ("#E6ECF7", "#5570A8"), "end": ("#DFF0DD", "#4C8A46"), "ask": ("#F9E3DD", "#C8452D")}  # fill and border by meaning
LEGEND = {"code": "Program code", "gemma": "Language model", "store": "Stored on this Mac", "end": "Result", "ask": "Decision", "cloud": "Outside this Mac"}  # what the colours say


def width(text: str, size: float) -> float:  # good enough for a check
    """Return about how wide a text is."""
    return sum(0.33 if c in "ilIjtf.,:;'| " else 0.86 if c in "mwMW" else 0.66 if c.isupper() else 0.55 for c in text) * size  # by kind of letter


class Picture:  # one file
    """Collects boxes and arrows, checks them and writes the SVG."""

    def __init__(self, name: str, title: str, says: str, w: int, h: int) -> None:  # size in points
        """Start an empty picture."""
        self.name, self.title, self.says, self.w, self.h = name, title, says, w, h  # file, heading, one sentence, size
        self.boxes, self.arrows, self.bands, self.texts = {}, [], [], []  # what is drawn
        self.kinds = []  # colours used, for the legend

    def band(self, x, y, w, h, text) -> None:  # a quiet area behind boxes
        """Draw an area with a heading."""
        self.bands.append((x, y, w, h, text))  # drawn first

    def box(self, key, x, y, w, h, title, lines=(), kind="plain", number=None) -> None:  # one part
        """Place a box; key names it for the arrows."""
        for text, size in [(title, 16), *((line, 13) for line in lines)]:  # every line of text
            if text and width(text, size) > w - 16:  # sticks out
                raise ValueError(f"{self.name}: '{text}' is too wide for its box by {width(text, size) - w + 16:.0f}")  # make it shorter
        self.boxes[key] = (x, y, w, h, title, lines, kind, number)  # remember it
        if kind != "plain" and kind not in self.kinds:  # a new colour
            self.kinds.append(kind)  # explain it below

    def arrow(self, *points, label="", at=None, both=False) -> None:  # corner points from start to end
        """Draw an arrow along straight lines; at says where the label stands."""
        self.arrows.append((points, label, at, both))  # checked later

    def side(self, key, where, shift=0):  # a point on the edge of a box
        """Return the middle of a side of a box, moved along that side by shift."""
        x, y, w, h = self.boxes[key][:4]  # its place
        return {"l": (x, y + h / 2 + shift), "r": (x + w, y + h / 2 + shift), "t": (x + w / 2 + shift, y), "b": (x + w / 2 + shift, y + h)}[where]  # left, right, top, bottom

    def check(self) -> None:  # nothing may overlap
        """Stop with a message when an arrow crosses a box or another arrow, or two boxes overlap."""
        if width(self.says, 14) > self.w - 56:  # the sentence below the heading sticks out
            raise ValueError(f"{self.name}: the sentence below the heading is too wide")  # make it shorter
        rects = {k: b[:4] for k, b in self.boxes.items()}  # places only
        keys = list(rects)  # to compare each pair once
        for i, a in enumerate(keys):  # every box
            for b in keys[i + 1:]:  # with the later ones
                (x, y, w, h), (p, q, r, s) = rects[a], rects[b]  # both places
                if x < p + r and p < x + w and y < q + s and q < y + h:  # they share an area
                    raise ValueError(f"{self.name}: boxes {a} and {b} overlap")  # move one
        parts = [(n, a, b) for n, (points, *_) in enumerate(self.arrows) for a, b in zip(points, points[1:])]  # straight pieces
        for n, a, b in parts:  # every piece
            if a[0] != b[0] and a[1] != b[1]:  # slanted
                raise ValueError(f"{self.name}: arrow {n} is not straight: {a} {b}")  # only right angles
            lo, hi = (min(a[0], b[0]), min(a[1], b[1])), (max(a[0], b[0]), max(a[1], b[1]))  # its extent
            for key, (x, y, w, h) in rects.items():  # against every box
                if lo[0] < x + w - 1 and hi[0] > x + 1 and lo[1] < y + h - 1 and hi[1] > y + 1:  # goes inside
                    raise ValueError(f"{self.name}: arrow {n} runs through box {key}")  # lead it around
            for m, c, d in parts:  # against every other arrow
                if m <= n:  # the same one, or compared already
                    continue  # next
                l2, h2 = (min(c[0], d[0]), min(c[1], d[1])), (max(c[0], d[0]), max(c[1], d[1]))  # its extent
                if lo[0] <= h2[0] and l2[0] <= hi[0] and lo[1] <= h2[1] and l2[1] <= hi[1]:  # they touch
                    raise ValueError(f"{self.name}: arrows {n} and {m} cross")  # change one

    def svg(self) -> str:  # the finished picture
        """Return the picture as SVG text."""
        self.check()  # refuse a tangled picture
        t = lambda x, y, text, size, color=INK, weight=400, anchor="middle": f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(text)}</text>'  # one line of text
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" font-family="{FONT}" role="img" aria-label="{html.escape(self.says)}">',  # the reader's version for people who cannot see it
               f'<defs><marker id="{self.name}-tip" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{LINE}"/></marker></defs>',  # arrow tip
               f'<rect width="{self.w}" height="{self.h}" rx="14" fill="#FFFFFF"/>', t(28, 40, self.title, 22, INK, 700, "start"), t(28, 64, self.says, 14, SOFT, 400, "start")]  # white ground, so it is readable on dark pages too
        for x, y, w, h, text in self.bands:  # behind everything
            out += [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#F2F6F5"/>', t(x + 14, y + 22, text, 13, SOFT, 600, "start")]  # area and heading
        for points, label, at, both in self.arrows:  # below the boxes
            path = "M" + "L".join(f"{x:g} {y:g}" for x, y in points)  # its corners
            out.append(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="2" stroke-linejoin="round" marker-end="url(#{self.name}-tip)"{f""" marker-start="url(#{self.name}-tip)" """ if both else ""}/>')  # line with its tip
            if label:  # something to say
                out.append(t(*at, label, 13, SOFT, 600))  # beside the line
        for x, y, w, h, title, lines, kind, number in self.boxes.values():  # on top
            fill, edge = KINDS[kind]  # by meaning
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{edge}" stroke-width="1.8"/>')  # the box
            top = y + h / 2 - len(lines) * 9 + 5.5  # texts stand in the middle
            out += [t(x + w / 2, top, title, 16, INK, 700), *(t(x + w / 2, top + 20 + 18 * n, line, 13, SOFT) for n, line in enumerate(lines))]  # name and explanation
            if number:  # part of a sequence
                out += [f'<circle cx="{x + w / 2:g}" cy="{y}" r="13" fill="{INK}"/>', t(x + w / 2, y + 5, str(number), 14, "#FFFFFF", 700)]  # on the upper edge
        x = 28  # legend from the left
        for kind in self.kinds:  # colours used here
            fill, edge = KINDS[kind]  # its look
            out += [f'<rect x="{x}" y="{self.h - 32}" width="16" height="16" rx="4" fill="{fill}" stroke="{edge}" stroke-width="1.5"/>', t(x + 23, self.h - 19, LEGEND[kind], 13, SOFT, 400, "start")]  # sample and meaning
            x += 52 + width(LEGEND[kind], 13)  # next one
        out += [t(x, y, text, size, INK, 400, anchor) for x, y, text, size, anchor in self.texts]  # single words beside boxes
        return "\n".join([*out, "</svg>\n"])  # one file


def ingestion() -> Picture:  # the first step of all
    """How the book gets into the app, once."""
    p = Picture("1-ingestion", "1. Ingestion: how the book is prepared, once", "From one scanned text file to a book that can be searched on three levels. Only the notes need the language model.", 1180, 470)  # wide
    p.box("text", 28, 186, 140, 110, "Book text", ("scanned, from", "archive.org"), "store")  # start
    p.box("clean", 202, 186, 150, 110, "Clean", ("page headers and", "scan errors out"), "code", 1)  # first step
    p.box("cut", 386, 186, 160, 110, "Split", ("7 books, 647", "chapters, 10,085", "paragraphs"), "code", 2)  # second step
    p.box("out", 580, 98, 14, 316, "", (), "code")  # hands the chapters on
    p.box("sec", 632, 98, 220, 84, "Sections", ("3,227, about 200 words,", "overlapping"), "code", 3)  # lower level
    p.box("note", 632, 214, 220, 84, "Notes", ("Gemma writes 5 to 8 facts", "for every chapter"), "gemma", 4)  # needs hours
    p.box("full", 632, 330, 220, 84, "Full chapters", ("the text that is read,", "cited and checked"), "code", 5)  # as they are
    p.box("sv", 930, 98, 222, 84, "Level 2: sections", ("numbers for the meaning,", "and lists of words"), "store")  # stored
    p.box("cv", 930, 214, 222, 84, "Level 1 and 2: notes", ("one card for each chapter,", "and 5,134 single facts"), "store")  # stored
    p.box("fv", 930, 330, 222, 84, "Level 3: paragraphs", ("all chapters, numbered", "paragraph by paragraph"), "store")  # stored
    for one, two in (("text", "clean"), ("clean", "cut")):  # straight on
        p.arrow(p.side(one, "r"), p.side(two, "l"))  # one after the other
    p.arrow((546, 241), (580, 241))  # chapters and paragraphs
    for y, one, two in ((140, "sec", "sv"), (256, "note", "cv"), (372, "full", "fv")):  # three rows
        p.arrow((594, y), (632, y)); p.arrow(p.side(one, "r"), p.side(two, "l"))  # made, then stored
    return p  # ready


def agents() -> Picture:  # for the first minute of an explanation
    """The whole app: what comes in, who works on it, and what goes on at the same time."""
    p = Picture("2-agents", "2. The orchestrator and its agents", "Coverage, Feeling and Wisdom work at the same time, and so do Writer, Checker, Critic and Speaker. Yellow: the language model, which is Gemma or OpenAI.", 1340, 560)  # wide
    p.box("speak", 28, 130, 130, 76, "Speak", ("microphone",), "plain")  # first way in
    p.box("type", 28, 236, 130, 76, "Type", ("a question",), "plain")  # second way in
    p.box("show", 28, 342, 130, 76, "Show", ("a picture",), "plain")  # third way in
    p.box("hear", 202, 130, 160, 76, "Mac hears", ("speech to text; names", "corrected by sound"), "code")  # no language model
    p.box("see", 202, 342, 160, 76, "Picture agent", ("who is in it, and", "which scene it is"), "gemma")  # only with a picture
    p.box("in", 396, 130, 14, 288, "", (), "code")  # all three become one question
    p.arrow(p.side("speak", "r"), p.side("hear", "l")); p.arrow(p.side("show", "r"), p.side("see", "l"))  # to their helpers
    p.arrow((362, 168), (396, 168)); p.arrow((158, 274), (396, 274)); p.arrow((362, 380), (396, 380))  # as text
    p.box("find", 448, 212, 176, 124, "Research agent", ("one search for each side", "of the question, in", "parallel: chapters,", "sections, paragraphs"), "code")  # the search
    p.arrow((410, 274), (448, 274))  # the question
    p.box("fork", 658, 130, 14, 288, "", (), "code")  # hands the paragraphs to three agents
    p.box("gap", 710, 130, 176, 84, "Coverage agent", ("Is everybody in the", "question there?"), "ask")  # may send back
    p.box("feel", 710, 232, 176, 84, "Feeling agent", ("marks grief, love,", "anger, joy, fear"), "code")  # heart
    p.box("wise", 710, 334, 176, 84, "Wisdom agent", ("marks where the book", "itself teaches"), "code")  # learnings
    p.box("join", 924, 130, 14, 288, "", (), "code")  # waits for all
    p.arrow((624, 274), (658, 274))  # paragraphs
    for y in (172, 274, 376):  # all three
        p.arrow((672, y), (710, y)); p.arrow((886, y), (924, y))  # in and out
    p.box("write", 976, 212, 150, 124, "Writer", ("one call: facts,", "then a story made", "of them; or the", "facts alone"), "gemma")  # the main call
    p.arrow((938, 274), (976, 274))  # everything it needs
    p.box("check", 1180, 130, 132, 100, "Checker", ("Quotes from the", "book? Story from", "the facts?"), "code")  # every finished part
    p.box("who", 1180, 256, 132, 76, "Critic", ("Does the right", "person say it?"), "code")  # speakers
    p.box("say", 1180, 346, 132, 72, "Speaker", ("reads it aloud,", "part by part"), "code")  # for the ears
    p.arrow((1126, 274), (1153, 274), (1153, 180), (1180, 180))  # part by part
    p.arrow((1246, 230), (1246, 256)); p.arrow((1246, 332), (1246, 346))  # only what stood both checks
    p.arrow((798, 130), (798, 98), (536, 98), (536, 212), label="somebody is missing: look again, once", at=(667, 88))  # the way back
    p.box("board", 448, 456, 864, 56, "Orchestrator, with the shared board", ("decides who works next; every agent reads from the board and leaves its result there",), "code")  # leads
    for key in ("find", "wise", "write"):  # the lowest box of every column
        x, y, w, h = p.boxes[key][:4]  # its place
        p.arrow((x + w / 2, y + h), (x + w / 2, 456), both=True)  # read and write
    return p  # ready


def levels() -> Picture:  # the search
    """How the search goes down from chapters to paragraphs."""
    p = Picture("3-levels", "3. The hierarchical search", "From the whole book down to the paragraphs that are read. No language model takes part.", 1180, 350)  # wide
    p.box("q", 28, 140, 130, 100, "Question", ("as 1,024", "numbers"), "plain")  # start
    p.box("top", 202, 140, 206, 100, "Level 1: chapters", ("647 cards: title and all", "notes of a chapter;", "about 40 go on"), "store")  # upper level
    p.box("mid", 452, 140, 220, 100, "Level 2: inside them", ("3,227 sections and", "5,134 facts; the best may", "still move their chapter"), "store")  # middle level
    p.box("rank", 716, 140, 190, 100, "Final order", ("bge-reranker-v2-m3", "reads the question", "with every candidate"), "code")  # careful look
    p.box("low", 950, 140, 202, 100, "Level 3: paragraphs", ("up to 1,200 words of a", "chapter, 8,000 in all", ), "end")  # what is read
    for one, two in (("q", "top"), ("top", "mid"), ("mid", "rank"), ("rank", "low")):  # downwards
        p.arrow(p.side(one, "r"), p.side(two, "l"))  # straight on
    return p  # ready


def together() -> Picture:  # what asynchronous means here
    """Who works when, measured with one real question."""
    p = Picture("4-together", "4. What happens at the same time", "Measured on 2026-12-24: \u201cHow do Sita and Lakshmana each persuade Rama to let them go into exile with him?\u201d", 1180, 440)  # wide
    left, scale = 210, 13  # where second 0 is, and points for one second
    rows = [("3 parallel searches", [(0, 7.0, "Research", "code")]), ("Coverage agent", [(7.0, 7.4, "", "ask")]), ("Feeling and Wisdom", [(7.0, 7.4, "", "code")]), ("Writer", [(7.0, 45.3, "Gemma reads 7,761 words and writes part 1", "gemma"), (45.3, 71.6, "Gemma writes parts 2 to 6", "gemma")]), ("Checker and Critic", [(45.3, 71.6, "checks every finished part", "code")]), ("Speaker", [(46.3, 71.6, "reads aloud, and goes on after it", "code")])]  # from the log; the last two follow the writer
    for n, (name, pieces) in enumerate(rows):  # one line for each agent
        y = 96 + n * 48  # its height
        p.texts.append((left - 14, y + 23, name, 15, "end"))  # who
        for k, (start, end, text, kind) in enumerate(pieces):  # when
            p.box(f"{name}{k}", left + start * scale, y, max((end - start) * scale - 2, 5), 36, text, (), kind)  # as long as it took
    for second in range(0, 71, 10):  # a ruler
        p.texts.append((left + second * scale, 396, f"{second} s", 13, "middle"))  # below the bars
    return p  # ready


def switch() -> Picture:  # who writes
    """How the reader changes between the local model, OpenAI and Cloudflare."""
    p = Picture("5-switch", "5. Who writes the answers: the switch", "The switch moves only after a good connection test. Search, checks and voice stay on this Mac in all positions.", 1180, 430)  # wide
    p.box("page", 28, 160, 166, 90, "Switch on the page", ("Local, OpenAI", "or Cloudflare"), "plain")  # the reader's click
    p.box("test", 222, 160, 190, 90, "Connection test", ("Does it answer? Key,", "credit, model, internet"), "ask")  # before anything changes
    p.box("no", 222, 300, 190, 56, "Stays as it was", ("and says why",), "end")  # nothing breaks
    p.box("now", 466, 160, 180, 90, "Model in use", ("every start begins", "with Local"), "code")  # one for the engine
    p.box("team", 466, 300, 180, 56, "Writer, pictures,", ("follow-up questions",), "code")  # who needs a model
    p.box("fork", 690, 84, 14, 290, "", (), "code")  # one of three ways
    p.box("local", 748, 84, 404, 84, "Local: Gemma 4 12B in Ollama", ("runs on this Mac, costs nothing, works offline;", "about a minute for an answer"), "gemma")  # the usual way
    p.box("cloud", 748, 187, 404, 84, "OpenAI: gpt-6-luna", ("question, picture and passages are sent to OpenAI;", "costs a little, about 12 seconds for an answer"), "cloud")  # the paid way
    p.box("free", 748, 290, 404, 84, "Cloudflare: Gemma 4 26B", ("question, picture and passages are sent to Cloudflare;", "free up to a daily amount, then it stops"), "cloud")  # the free way
    p.arrow(p.side("page", "r"), p.side("test", "l")); p.arrow(p.side("test", "b"), p.side("no", "t"), label="no", at=(334, 280)); p.arrow(p.side("test", "r"), p.side("now", "l"), label="yes", at=(438, 196))  # the test decides
    p.arrow(p.side("team", "t"), p.side("now", "b")); p.arrow(p.side("now", "r"), (690, 205))  # every call goes through it
    p.arrow((704, 126), (748, 126)); p.arrow((704, 229), (748, 229)); p.arrow((704, 332), (748, 332))  # to one of them
    return p  # ready


def main() -> None:  # writes everything
    """Write the pictures and the page that holds all of them."""
    pictures = [make() for make in (ingestion, agents, levels, together, switch)]  # in reading order
    for p in pictures:  # one file each
        (HERE / f"{p.name}.svg").write_text(p.svg(), encoding="utf-8")  # beside this script
        print(p.name, "no crossings,", len(p.boxes), "boxes,", len(p.arrows), "arrows")  # what was checked
    figures = "\n".join(f"<figure>{p.svg()}</figure>" for p in pictures)  # inside the page, so it needs no internet
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Ramayana Multimodal RAG: Overview</title>
<style>body{{font-family:{FONT};margin:0;color:{INK};background:#F2F6F5}}main{{max-width:1180px;margin:0 auto;padding:32px 20px}}h1{{margin:0 0 4px}}p{{color:{SOFT};margin:0 0 24px}}figure{{margin:0 0 24px}}svg{{display:block;width:100%;height:auto;border:1px solid #D3E0DE;border-radius:14px}}@media(max-width:760px){{figure{{overflow-x:auto}}svg{{min-width:760px}}}}@media print{{figure{{break-inside:avoid}}}}</style></head>
<body><main><h1>Ramayana Multimodal RAG: Overview</h1><p>How the book is prepared, the agents, the search that the research agent uses, and what happens at the same time, and who writes the answers. Drawn by docs/diagrams/draw.py.</p>
<p><b>Models:</b> Gemma 4 12B (gemma4:12b-it-qat, in Ollama) looks at pictures and writes, unless the reader has switched to OpenAI (gpt-6-luna) or Cloudflare (Gemma 4 26B). All others run on this Mac: Qwen3-Embedding-0.6B searches by meaning; bge-reranker-v2-m3 puts the results in order.</p>
{figures}
</main></body></html>
"""  # self-contained
    (HERE.parent / "architecture-overview.html").write_text(page, encoding="utf-8")  # the one-page version


if __name__ == "__main__":  # run as a script
    main()  # draw
