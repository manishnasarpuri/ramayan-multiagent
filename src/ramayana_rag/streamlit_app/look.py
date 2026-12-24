"""How the Streamlit page looks: colours, pictures and small pieces of HTML; no behaviour.

Stages 1 and 9 of 9: how the page looks while asking, waiting and reading.
"""
import html  # makes text safe inside HTML
import re  # finds citation tags
from base64 import b64encode  # puts pictures inside the page
from functools import cache  # reads each picture once
from pathlib import Path  # finds the files beside this one

ART = Path(__file__).parent / "art"  # pictures and style sheet
INK, SEA, DEEP, SUN, MIST = "#12303A", "#0B6B75", "#0D2B36", "#F2A52B", "#F2F6F5"  # text, buttons, sidebar, highlights, page
THEME = {  # passed to Streamlit when it starts
    "base": "light", "primaryColor": SEA, "backgroundColor": MIST, "secondaryBackgroundColor": "#FFFFFF", "textColor": INK, "baseRadius": "0.75rem",  # page
    "font": "'Avenir Next', 'Segoe UI', sans-serif", "headingFont": "'Iowan Old Style', Palatino, Georgia, serif",  # fonts already on the computer
    "sidebar.backgroundColor": DEEP, "sidebar.secondaryBackgroundColor": "#17414F", "sidebar.textColor": "#E6F0EF", "sidebar.primaryColor": SUN,  # sidebar
}
SIDEBARS = {"Bala": "#33254F", "Ayodhya": "#143F54", "Aranya": "#0F3A2E", "Kishkindha": "#3A3129", "Sundara": "#0E1A4A", "Yuddha": "#45131A", "Uttara": "#2C2350"}  # one colour per book
SKIES = {"Bala": "#3A2A5C", "Ayodhya": "#174A63", "Aranya": "#0F3A2E", "Kishkindha": "#33424F", "Sundara": "#0B1440", "Yuddha": "#4A1118", "Uttara": "#2C2350"}  # top of each scene, continued above it on narrow screens
SPOTS = [(26.5, 13), (70.7, 15), (38.2, 30), (41.2, 46), (73, 54), (58.7, 71), (70, 89)]  # places on the map in percent, in the order of story.PLACES
STEPS = {"Searching for the best chapters": "Searching for the best chapters", "Finding the parts of the question": "Understanding your question", "Writing the answer": "Writing the answer", "Planning more searches": "Looking further"}  # friendlier wording


@cache  # pictures never change while the page runs
def picture(name: str) -> str:  # for use inside a style
    """Return a picture as an address that holds the picture itself."""
    return "data:image/svg+xml;base64," + b64encode((ART / f"{name}.svg").read_bytes()).decode()  # nothing to fetch


@cache  # one per combination
def style(book: str | None, evening: bool) -> str:  # everything that is not a Streamlit theme setting
    """Return the style sheet for a book and the time of day."""
    sheet = (ART / "look.css").read_text(encoding="utf-8").replace("MAP", picture("map"))  # shapes and colours
    sheet += f"[data-testid='stSidebar']{{background:{SIDEBARS.get(book, DEEP)}}}"  # the book's colour
    return f"<style>{sheet}{(ART / 'evening.css').read_text(encoding='utf-8') if evening else ''}</style>"  # dark colours come last


def hero(book: str | None, about: str) -> str:  # top of an empty conversation
    """Return the scene of the book, or the bridge for all books, with the title on it."""
    return f'<div class="hero" style="background-color:{SKIES.get(book, "#123F4E")};background-image:url({picture(book or "bridge")})"><div><b>{html.escape(book or "Ask the Ramayana")}</b><span>{html.escape(about)}</span></div></div>'  # words over the sky


def strip(book: str | None) -> str:  # top of a conversation
    """Return a low strip of the book's scene."""
    return f'<div class="strip" style="background-image:url({picture(book or "bridge")})"></div>'  # picture only


def scene(book: str | None, place: int | None, name: str) -> str:  # top of a conversation
    """Return the book's scene, with a small map that marks the place when it is known."""
    if place is None:  # nowhere on the map
        return strip(book)  # picture only
    x, y = SPOTS[place]  # in percent
    return (f'<div class="strip scene" style="background-image:url({picture(book or "bridge")})"><div class="spot"><small>Where it happens</small><b>{html.escape(name)}</b></div>'  # name on the picture
            f'<div class="minimap" role="img" aria-label="Map with {html.escape(name)} marked" style="background-image:url({picture("map")})"><i style="left:{x}%;top:{y}%"></i></div></div>')  # map with one mark


def point(number: int, text: str) -> str:  # one point of an answer
    """Return a point with its number."""
    return f'<div class="point"><i>{number}</i><p>{html.escape(re.sub(r"[*]{1,2}", "", text))}</p></div>'  # stars would only be formatting


def label(text: str) -> str:  # small heading
    """Return a quiet heading."""
    return f'<div class="label">{html.escape(text)}</div>'  # above a group


def page(place: str, text: str) -> str:  # a passage below a point
    """Return the passage as a page of an old book."""
    return f'<div class="oldpage"><p>{html.escape(text)}</p><small>{html.escape(place)}</small></div>'  # text, then where it is


def emblem(name: str) -> str:  # sign of a person
    """Return the emblem of a person."""
    return f'<div class="emblem"><img src="{picture(name)}" alt=""></div>'  # the name stands on the button below


def topic(name: str, about: str) -> str:  # above its questions
    """Return the heading and the line about a place or person."""
    return f'<div class="topic"><b>{html.escape(name)}</b><span>{html.escape(about)}</span></div>'  # two lines


def leaf(scene: str, heading: str, place: str, text: str) -> str:  # a page of an old manuscript
    """Return the passage on a palm leaf lying over its scene."""
    return (f'<div class="leafscene" style="background-image:url({picture("leaf-" + scene)})"><div class="leaf"><i></i><i></i>'  # scene, leaf and its two string holes
            f'<b>{html.escape(heading)}</b><p>{html.escape(text)}</p><small>{html.escape(place)}</small></div></div>')  # words on it


PETALS = '<div class="petals">' + "".join(f'<i style="left:{(n * 37) % 100}%;animation-delay:{(n % 7) * .18:.2f}s;animation-duration:{2.4 + (n % 5) * .4:.1f}s"></i>' for n in range(26)) + "</div>"  # fall once after a right guess


def riddle(clues: list[str], answer: str | None) -> str:  # one round of the game
    """Return the card with the clues given so far, and the emblem and name once the answer is known."""
    face = f'<img src="{picture(answer)}" alt="">' if answer else "<em>?</em>"  # who it is, or a question mark
    said = "".join(f"<p>\u201c{html.escape(clue)}\u201d</p>" for clue in clues)  # in their own words
    return f'<div class="riddle">{face}<div><b>{html.escape(answer) if answer else "Who am I?"}</b>{said}</div></div>'  # face beside the words


def stop(scene: str, heading: str, text: str, number: int, total: int) -> str:  # one step of the walk
    """Return the scene of a step with its text and how far the walk has come."""
    dots = "".join(f'<i class="{"on" if n <= number else ""}"></i>' for n in range(total))  # one per step
    return f'<div class="stop"><div style="background-image:url({picture(scene)})"></div><b>{html.escape(heading)}</b><p>{html.escape(text)}</p><span>{dots}</span></div>'  # picture above the words


def walking(before: int, now: int, seen: set[int]) -> str:  # movement on the map
    """Return the style that moves the traveller between two places and marks the places already seen."""
    (x0, y0), (x1, y1) = SPOTS[before], SPOTS[now]  # from and to
    marked = "".join(f".st-key-place-{n} button{{background:#F2A52B}}" for n in sorted(seen - {now}))  # golden behind us
    return f"<style>@keyframes go{before}-{now}{{from{{left:{x0}%;top:{y0}%}}to{{left:{x1}%;top:{y1}%}}}}.st-key-traveller{{left:{x1}%;top:{y1}%;animation:go{before}-{now} 1.4s ease-in-out}}{marked}</style>"  # one move


def waiting(step: str) -> str:  # shown until the first point arrives
    """Return stones being laid one after another, with the step the app is on."""
    stones = "".join(f'<i style="animation-delay:{n * .25:.2f}s"></i>' for n in range(6))  # one after another
    return f'<div class="crossing" role="status">{stones}<span>{html.escape(STEPS.get(step, step))}</span></div>'  # with the step


def reading(chapters: list[str]) -> str:  # shown while the model reads
    """Return the chapters being read, lit one after another."""
    names = "".join(f'<em style="animation-delay:{n * .5:.1f}s;animation-duration:{max(len(chapters), 4) * .5 + 1:.1f}s">{html.escape(name)}</em>' for n, name in enumerate(chapters))  # one label each
    return f'{waiting("Reading these chapters")}<div class="chapters">{names}</div>'  # stones above, names below


def durations(marks: list[tuple[str, float]], end: float) -> list[str]:  # how long each step took
    """Return a line for each step from the moments the steps began and the moment everything ended."""
    ends = [start for _, start in marks[1:]] + [end]  # a step ends when the next one begins
    return [f"{name}: {stop - start:.0f} s" for (name, start), stop in zip(marks, ends)]  # in order


def with_badges(text: str) -> str:  # citations stand back from the sentence
    """Return the answer with each citation drawn as a small label."""
    tag = r"\[[A-Z][a-z]+ \d+:\d+(?:-\d+)?\]"  # one citation
    text = re.sub(rf"[ ]*((?:{tag}[ ]*)+)([.,;])", r"\2 \1", text)  # punctuation belongs to the sentence, not to the label
    return re.sub(rf"({tag})", r" :gray-badge\1", text)  # same words, quieter look


def passage(place: str, text: str) -> str:  # one passage of the book
    """Return the passage set like a page of the book."""
    return f'<div class="place">{html.escape(place)}</div><div class="passage">{html.escape(text)}</div>'  # place, then text


def chapter(paragraphs: list[str], first: int, last: int) -> str:  # a whole chapter
    """Return the chapter with paragraphs first to last marked and everything before them folded away; 0 marks nothing."""
    drawn = [f'<p class="{"cited" if first <= n <= last else ""}"><sup>{n}</sup> {html.escape(text)}</p>' for n, text in enumerate(paragraphs, 1)]  # numbered as in the citations
    before = "".join(drawn[: max(first - 1, 0)])  # what the reader has not asked for
    folded = f"<details><summary>Show the beginning of the chapter</summary>{before}</details>" if before else ""  # one click away
    return f'<div class="passage">{folded}{"".join(drawn[max(first - 1, 0):])}</div>'  # starts at the cited lines


BEGIN = f"<div class='begin'></div><script>{(ART / 'begin.js').read_text(encoding='utf-8')}</script>"  # brings this spot to the top and keeps the window still
FOLLOW = """<script>{ const main = document.querySelector('[data-testid="stAppScrollToBottomContainer"]'); if (main) delete main.scrollTop }</script>"""  # while an answer is written its newest line stays in view


def to_top(place: str) -> str:  # the window would otherwise stay where the button was
    """Return a script that scrolls the chapter window to its title; the place makes it run again for every chapter."""
    return f"<script>/* {html.escape(place)} */ document.querySelector('[data-testid=\"stDialog\"] h3')?.scrollIntoView({{block: 'center'}})</script>"  # our own fixed text
