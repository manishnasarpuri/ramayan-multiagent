"""Prompt text for every model call; nothing else lives here.

Stages 3, 5, 6 and 7 of 9: the instructions sent with each model call.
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

MOST_POINTS = 8  # asked for in the prompt and enforced by the answerer

POINTS_TASK = (  # first step: what a complete answer needs
    "Read the passages and list the points a complete answer to the question needs, before anyone writes the answer. "  # plan before writing
    "Go through each person, event and reason the question asks about. For each, note what they do or say, what caused it, "  # coverage
    "what they argue and how it ends, whenever the passages say so. "  # causes, arguments and outcomes are what short answers leave out
    "Use only the passages, leave out what does not bear on the question, and put the most important first. "  # grounding and order
    f"Write at most {MOST_POINTS} short points, each ending with the number of its passage in square brackets, such as [3]. "  # a number is quicker to write than a full reference
    "Keep numbers with their units, names and who does what exactly as in the passage. "  # shortening must not change the meaning
    f"If the passages do not contain the answer, reply with exactly: {REFUSAL_SENTENCE}"  # refusal wording
)

THOUGHTFUL_PARTS = ("Short answer", "What happens", "What they feel", "The hard choice", "The deeper reason", "What stays with us", "A question for you")  # headings of a thoughtful answer; the page knows them too
INTERPRETATIONS = ("What stays with us",)  # parts that are an opinion, not a fact from the book

THOUGHTFUL_TASK = (  # one call as well, but it tells instead of listing
    "Tell the answer like someone who has loved this story since childhood and tells it to a friend in the evening: warm, simple, and close to the people. "  # voice
    "Tell what people do, say and feel, not what it stands for. "  # shown, not explained
    "Not like this: \"Her grief demonstrates the painful consequences of separation.\" Like this: \"She cooks for two, and only when she sets down the second plate does she remember that he is gone.\" "  # an example says more than rules; it is not from the book
    "Never write \"This teaches us\", \"This shows\" or \"The book suggests\".\n"  # what made answers sound like a lesson
    "Write these seven parts, each on one line of its own that starts with its heading and a colon, without bold letters or bullets:\n"  # shape
    "Short answer: one or two sentences that answer the question directly.\n"  # the point first
    "What happens: four or five sentences that tell the story in its order, from the first moment the question asks about, with a detail from the passages that one can see or hear.\n"  # story
    "What they feel: three or four sentences about one or two people: what hurts or gladdens them, what they do because of it, and how it changes. Let one of them speak in a short quotation of at most 12 words, copied word for word from the passage; always put it between double quotation marks.\n"  # heart
    "The hard choice: two or three sentences on a moment in which the passages show a person torn between two things they hold dear, or warned before choosing: what they would lose on either side, what they choose, and who pays for it. Leave this part out when the passages show no such moment.\n"  # thought inside the story, never invented
    "The deeper reason: two or three sentences on what lies behind it, such as an old promise, a curse, a fear or a threat, when the passages tell of one. Does each person act freely, or are they forced, threatened or deceived? When two people see it differently, let both be heard.\n"  # causes and views
    "What stays with us: first one sentence on what a person in the passages does or says, with its passage. Then two or three sentences on one ordinary moment from life today, with a mother, a friend, a brother or someone at work, in which somebody feels the same; tell it as a small scene, as in the example above, but with your own idea. Then one honest thought, which may be uneasy or without a solution. No advice.\n"  # felt, not taught
    "A question for you: one simple, personal question that a friend might ask after this story.\n"  # something to think about
    "End every sentence of the first five parts with the number of its passage in square brackets, such as [3]. "  # source for every fact
    "Use only the passages for the story. Never invent a feeling, a motive or an event in it, and never give religious advice. "  # grounding
    "Before you write who promised, asked, did or said something, check it in the passage: the words before a speech, such as \"Rama addressed Lakshmana, saying\", name the speaker and the listener. What somebody wishes or orders has not happened yet. "  # the usual mistakes
    "Do not say the same thing in two parts, and leave out a middle part for which the passages tell nothing. "  # no padding
    f"If the passages do not contain the answer, reply with exactly: {REFUSAL_SENTENCE}"  # refusal wording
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
    hint = f"\n\nPassages in which the book shows strong feelings, for the part \"What they feel\", when they bear on the question: {marked}." if marked else ""  # numbers as in the list of passages
    taught = f"\n\nPassages in which the book itself teaches something, for the parts \"The deeper reason\" and \"What stays with us\", when they bear on the question: {', '.join(f'[{number}]' for number in teachings)}." if teachings else ""  # found by the wisdom agent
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
