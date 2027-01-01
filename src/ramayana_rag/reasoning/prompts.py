"""Prompt text for every model call; nothing else lives here.

The instructions for the writer, for follow-up questions and for the chapter notes.
"""
import re  # joins printed lines and removes citation tags from earlier answers

REFUSAL_SENTENCE = "The text does not cover this question."  # exact wording the evaluation's phrase check recognises

ANSWER_SYSTEM = (  # instructions for writing the answer
    "Answer the question using only the passages given. Each passage starts with its number in square brackets, under the title of its chapter. "  # grounding and layout
    "First find every passage that bears on the question; some passages will be about something else, so leave those out. "  # ignore noise
    "Then write a complete answer in your own words, in two to six sentences, that covers every part of the question: "  # length and coverage
    "every person it names, and the main events, reasons and motives, not just one of them. "  # key facts
    "Keep straight who does and who says each thing; words in quotation marks belong to the speaker named beside them. "  # speakers
    "Put the number of the passage, such as [3], after each claim, and support the answer with one short quote copied word for word. "  # citation and quote rule
    "If the passages do not contain the answer, reply with exactly this one sentence and nothing else, "  # refusal trigger
    f"and cite nothing: {REFUSAL_SENTENCE}"  # refusal wording
)

SHARED_SYSTEM = (  # the same for both writing steps, so the server can reuse what it has already read
    "You answer questions about the Valmiki Ramayana from the passages given. Follow the task at the end of the message."  # the task itself comes last
)

MOST_POINTS = 4  # more were too much to read; asked for in the prompt and enforced by the answerer

POINTS_TASK = (  # first step: what a complete answer needs
    "Read the passages and answer the question as a list of points. Start with the first point at once, without any sentence before it. "  # no introduction
    "Go through each person, event and reason the question asks about. For each, note what they do or say, what caused it, "  # coverage
    "what they argue and how it ends, whenever the passages say so. "  # causes, arguments and outcomes are what short answers leave out
    "Use only the passages, leave out what does not bear on the question, and put the most important first. "  # grounding and order
    f"Write at most {MOST_POINTS} short points, each ending with the number of its passage in square brackets, such as [3]. Join what belongs together, so that no cause and no outcome is lost. "  # a number is quicker to write than a full reference
    "Keep numbers with their units, names and who does what exactly as in the passage. "  # shortening must not change the meaning
    f"If the passages do not contain the answer, reply with exactly: {REFUSAL_SENTENCE}"  # refusal wording
)

THOUGHTFUL_PARTS = ("The story", "The deeper reason", "What stays with us", "A question for you")  # headings that follow the facts of a thoughtful answer; the page knows them too
INTERPRETATIONS = ("What stays with us",)  # parts that are an opinion, not a fact from the book

THOUGHTFUL_TASK = (  # one call as well: first the facts, then a story made of them
    f"{POINTS_TASK}\n"  # the facts, with the same words as for a plain list, because these gave the most complete answers
    "After the points, tell a friend the story behind them in the evening, warm and simple, like someone who has loved it since childhood. "  # voice
    "Use only the numbered points and their passages; bring in no other event and no other quotation. "  # nothing new after the facts
    "Before you write who promised, asked, did, felt or said something, check it in the passage: the words before a speech, such as \"Rama addressed Lakshmana, saying\", name the speaker and the listener. What somebody wishes or orders has not happened yet. "  # the usual mistakes
    "Tell what people do, say and feel, not what it stands for. "  # shown, not explained
    "Not like this: \"Her grief demonstrates the painful consequences of separation.\" Like this: \"She cooks for two, and only when she sets down the second plate does she remember that he is gone.\" "  # an example says more than rules; it is not from the book
    "Never write \"This teaches us\", \"This shows\" or \"The book suggests\". "  # what made answers sound like a lesson
    "Write these four parts, each on one line that starts with its heading and a colon and goes on with the text on the same line, without bold letters or bullets:\n"  # shape
    "The story: three sentences about what happens to the people and what it does to them: what hurts or gladdens them, and what they do because of it. You may let one of them speak in a short quotation of at most 12 words, copied word for word and put between double quotation marks. End every sentence with the number of its passage.\n"  # heart
    "The deeper reason: one or two sentences on what lies behind it, such as an old promise, a curse, a fear, or a choice between two things somebody holds dear. End every sentence with the number of its passage. Leave this part out when the points tell of nothing like that.\n"  # thought inside the story, never invented
    "What stays with us: two sentences on one ordinary moment from life today, with a mother, a friend, a brother or someone at work, in which somebody feels the same; tell it as a small scene with your own idea, about other people and never about yourself. Then one honest thought, which may be uneasy or without a solution. No advice.\n"  # felt, not taught
    "A question for you: one simple, personal question that a friend might ask after this story.\n"  # something to think about
    "Never invent a feeling, a motive or an event, and never give religious advice."  # grounding
)

POINTS_RULE = (  # second step: how to use the list
    " You are also given a list of key points taken from the passages. "  # what the list is
    "Include every point that helps answer the question, and leave out any that does not."  # complete, without padding
)

NOTES_SYSTEM = (  # instructions for shortening a chapter
    "You write a short summary of one chapter of the Valmiki Ramayana as a list of facts. Each paragraph of the chapter starts with its number in square brackets. "  # the task and the input
    "Write 5 to 8 facts for the whole chapter, never more than 8. Do not go paragraph by paragraph: join paragraphs that belong together and skip scenery, praise and comparisons. "  # length
    "Together the facts must tell what happens, who does or says it to whom, the reasons and motives given, the main arguments of each speech, and how the chapter ends. "  # coverage
    "Each fact is one plain sentence of at most 30 words and ends with the numbers of the one to three paragraphs it comes from, such as [3] or [3, 5]. "  # form and source
    "Always use names instead of he, she or they. Copy numbers with their units and names exactly. Add nothing that is not in the chapter. Write only the facts, one per line, with a dash in front."  # accuracy
)

REWRITE_SYSTEM = (  # instructions for completing a follow-up question
    "Below are earlier questions and answers about the Valmiki Ramayana, then a new question. "  # the input
    "Rewrite the new question so that it can be understood without the earlier ones, by putting in the names or events it refers to. "  # the task
    "Keep its meaning, do not answer it and do not add anything else. If it is already complete, return it unchanged. "  # limits
    "Return JSON {\"question\": \"...\"}."  # output shape
)

HISTORY_WORDS = 150  # most words of one earlier answer shown to the model

def _flowing(text: str) -> str:  # undoes the line breaks of the printed page
    """Return the text on one line, with words split at a line end joined again; fewer tokens to read, the same words."""
    return " ".join(re.sub(r"-\s*\n\s*(?=[a-z])", "", text).split())  # join split words, then every line


def format_evidence(hits, numbered: bool = False) -> str:  # turns hits into a labelled passage list
    """Return the passages as text, each headed by its citation id or its number in the list, under the title of its chapter when it has one."""
    blocks, chapter = [], None  # finished blocks and the chapter being written
    for number, hit in enumerate(hits, 1):  # walk the evidence in the order given
        place = f"{hit.kanda} {hit.sarga}"  # its chapter
        if hit.title and place != chapter:  # a new chapter that has a title
            blocks.append(f"## {place}: {hit.title}")  # heading
        chapter = place  # remember where we are
        paras = f"{hit.para_start}" if hit.para_start == hit.para_end else f"{hit.para_start}-{hit.para_end}"  # one number or a range
        blocks.append(f"[{number if numbered else f'{place}:{paras}'}]\n{_flowing(hit.text)}")  # label line then the text
    return "\n\n".join(blocks)  # blank line between passages


def notes_messages(place: str, title: str, paragraphs: list[str]) -> list[dict]:  # chat messages for the note writer
    """Build the prompt that shortens a chapter to facts."""
    body = "\n\n".join(f"[{number}]\n{_flowing(text)}" for number, text in enumerate(paragraphs, 1))  # numbered as in the citations
    return [{"role": "system", "content": NOTES_SYSTEM}, {"role": "user", "content": f"Chapter: {place}: {title}\n\n{body}"}]  # system then user


def _writing_messages(question: str, hits, task: str) -> list[dict]:  # common start of both writing steps
    """Build a prompt whose passages and question come first and are identical for every task."""
    user = f"Passages:\n{format_evidence(hits, numbered=True)}\n\nQuestion: {question}\n\nTask: {task}"  # only the end differs
    return [{"role": "system", "content": SHARED_SYSTEM}, {"role": "user", "content": user}]  # system then user


def points_messages(question: str, hits, thoughtful: bool = False, feelings=(), sides=(), teachings=()) -> list[dict]:  # first writing step
    """Build the prompt that lists the points a complete answer needs, or explains them thoughtfully."""
    marked = "; ".join(f"[{number}] {' and '.join(names)}" for number, names in feelings)  # found by the feeling agent
    hint = f"\n\nPassages in which the book shows strong feelings, for the story, when they bear on the question: {marked}." if marked else ""  # numbers as in the list of passages
    taught = f"\n\nPassages in which the book itself teaches something, for the part \"The deeper reason\", when they bear on the question: {', '.join(f'[{number}]' for number in teachings)}." if teachings else ""  # found by the wisdom agent
    both = f"\n\nThe question has several sides. Say something about each of them, with its passage, unless the passages are silent on it: {'; '.join(sides)}." if sides else ""  # found by the research agent
    return _writing_messages(question, hits, THOUGHTFUL_TASK + both + hint + taught if thoughtful else POINTS_TASK + both)  # passages, question, task


def answer_messages(question: str, hits, points: str) -> list[dict]:  # second writing step
    """Build the prompt that writes the answer from the passages and the key points."""
    return _writing_messages(question, hits, f"{ANSWER_SYSTEM}{POINTS_RULE}\n\nKey points:\n{points}")  # the list comes last


def _history(turns: list[tuple[str, str]]) -> str:  # earlier questions as text
    """Return the earlier questions and answers without citation tags, long answers cut."""
    blocks = []  # one per question
    for question, answer in turns:  # oldest first
        words = re.sub(r"\s*\[[^\[\]]*\d+:\d+[^\[\]]*\]", "", answer).split()  # tags would be copied into the new answer
        blocks.append(f"Earlier question: {question}\nEarlier answer: {' '.join(words[:HISTORY_WORDS])}")  # question, then answer
    return "\n\n".join(blocks)  # blank line between them


def rewrite_messages(question: str, turns: list[tuple[str, str]]) -> list[dict]:  # chat messages for the rewriter
    """Build the prompt that completes a follow-up question."""
    return [{"role": "system", "content": REWRITE_SYSTEM}, {"role": "user", "content": f"{_history(turns[-3:])}\n\nNew question: {question}"}]  # history, then the question


QUESTION_SYSTEM = (  # instructions for putting a question into English
    "Translate the question about the Valmiki Ramayana into English. "  # the task
    "Write names as they are usual in English, such as Rama, Sita, Lakshmana, Ravana, Hanuman, Dasaratha, Kaikeyi, Vibhishana. "  # the search looks for them
    "In Indian languages a polite plural, such as Hindi \"unhen\" or \"ve\", usually means one respected person: write he, him, she or her, and they or them only when the question clearly means several. "  # otherwise a follow-up asks about the wrong people
    "Do not answer it and add nothing. Return only the English question."  # limits
)


def question_messages(question: str) -> list[dict]:  # chat messages before the search
    """Build the prompt that puts a question into English."""
    return [{"role": "system", "content": QUESTION_SYSTEM}, {"role": "user", "content": question}]  # system then user


def translation_messages(lines: dict[int, str], language, names: str = "", hints: dict[int, list[str]] | None = None) -> list[dict]:  # chat messages after all checks
    """Build the prompt that translates numbered lines, with the spelling of the names and, for a second try, what was wrong."""
    task = (f"You translate lines about the Valmiki Ramayana from English into {language.name}. Each line starts with its number and a bar, such as 3|. "  # the task and the input
            "Translate every line on its own, keep its number and bar, and join or leave out none. "  # one line for one line
            f"Use simple, warm, everyday {language.name} as people speak it, not word for word. Keep who does what to whom exactly. "  # style and meaning
            "Where the English line gives a name, give the same name, not only he or she. Keep numbers as digits. "  # what is checked afterwards
            + ("Keep the names of people and places as they are. " if language.letters == "Latin" else f"Write everything in {language.letters} letters; no English word and no Latin letter may be left. ")  # one script
            + (f"Write these names so, with the endings your sentence needs: {names}. " if names else "")  # the usual spelling
            + "Add nothing and explain nothing. Return only the translated lines.")  # limits
    told = "".join(f"\nIn an earlier translation of line {number}, {'; '.join(found)}. Do not repeat this." for number, found in (hints or {}).items())  # the reasons for a second try
    return [{"role": "system", "content": task + told}, {"role": "user", "content": "\n".join(f"{number}|{line}" for number, line in lines.items())}]  # system then user
