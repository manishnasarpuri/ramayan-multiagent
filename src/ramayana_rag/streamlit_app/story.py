"""What the start page tells: places, people, the leaf of the day, riddles and the walk; no behaviour except choosing the leaf.

Stage 1 of 9: the questions, places and people offered on the start page.
"""
from dataclasses import dataclass  # small records
from datetime import date  # chooses the leaf of the day


@dataclass(frozen=True)  # never changed while the page runs
class Topic:  # a place or a person
    """Something to click, with a line about it and questions to ask."""

    name: str  # shown on the button
    about: str  # one or two short sentences
    questions: tuple[str, ...]  # one click asks them


ABOUT = {  # one line about each book
    "Bala": "Rama's birth, youth and marriage to Sita",  # the beginning
    "Ayodhya": "The promise that sends Rama into exile",  # the exile
    "Aranya": "Life in the forest, and Sita is carried away",  # the loss
    "Kishkindha": "The friendship with Sugriva and Hanuman",  # the allies
    "Sundara": "Hanuman leaps the sea and finds Sita",  # the search
    "Yuddha": "The bridge, the war and the return home",  # the war
    "Uttara": "Rama's reign and the last years",  # the end
}
PLACES = [  # from north to south, as on the map
    Topic("Ayodhya", "King Dasaratha's city. Rama is to be crowned here, until Kaikeyi asks for her two boons.",  # the start
          ("Why did Kaikeyi demand Rama's exile when she had first been pleased?", "Why did King Dasaratha die?", "How do Sita and Lakshmana each persuade Rama to let them go with him?")),  # the exile
    Topic("Mithila", "King Janaka's city, where Rama bends the great bow and marries Sita.",  # the marriage
          ("How was the great bow broken at Janaka's court?", "How did King Janaka find Sita?")),  # bow and birth
    Topic("Chitrakuta", "The mountain where the exiles build their first hut, and where Bharata comes to bring Rama home.",  # the meeting
          ("How do Rama and Bharata each argue about who should rule at Chitrakuta?", "What does Bharata do with Rama's sandals?")),  # the throne
    Topic("Panchavati", "A clearing by the Godaveri. A golden deer appears, and Sita is carried away.",  # the loss
          ("How did Maricha lure Rama away from the hermitage?", "Which bird king fought Ravana in the sky as he carried Sita away?")),  # deer and Jatayu
    Topic("Kishkindha", "The monkey kingdom in the hills. Rama and Sugriva promise to help each other.",  # the alliance
          ("How did Bali die?", "Why did Rama shoot Bali while Bali was fighting someone else?", "How does Hanuman act when Sugriva neglects his promise to help Rama?")),  # Bali and the promise
    Topic("The sea", "Hanuman leaps across it. Later the army crosses on a bridge of rocks and trees.",  # the crossing
          ("Which mountain rose out of the sea to offer Hanuman a place to rest?", "How was the bridge to Lanka built?")),  # leap and bridge
    Topic("Lanka", "Ravana's golden city. Sita waits in the Ashoka grove, and the war is decided at its gates.",  # the end of the journey
          ("Why did Sita refuse to be carried away by Hanuman?", "How does Ravana meet his end?", "What does Sita do after Rama publicly repudiates her in Lanka?")),  # rescue and war
]
PEOPLE = [  # each has an emblem with the same name
    Topic("Rama", "Prince of Ayodhya. He gives up a throne to keep his father's word.",  # the hero
          ("How does Rama speak of Kaikeyi when he takes leave of Bharata?", "Why did Rama tell Sita to go wherever she pleased after winning her back?")),  # his character
    Topic("Sita", "Janaka's daughter and Rama's wife. She chooses the forest over the palace.",  # the heroine
          ("How does Sita show her devotion when Rama tells her to stay behind?", "Why did Sita refuse to be carried away by Hanuman?")),  # her choices
    Topic("Lakshmana", "Rama's brother, loyal and quick to anger. He follows Rama into exile.",  # the brother
          ("What kind of person is Lakshmana shown to be when he hears that Rama's installation is blocked?", "How do Lakshmana and Bharata each react to Rama's exile?")),  # his temper
    Topic("Hanuman", "Son of the Wind God. He leaps the sea and finds Sita.",  # the messenger
          ("How do Mainaka and Surasa each respond to Hanuman during his leap?", "How does Hanuman act when Sugriva neglects his promise to help Rama?")),  # his deeds
    Topic("Bharata", "The brother who is offered the throne and does not want it.",  # the regent
          ("How does Bharata react when he learns what his mother Kaikeyi has done?", "What does Bharata do with Rama's sandals?")),  # his refusal
    Topic("Sugriva", "The exiled monkey king, who gains a throne and nearly forgets his promise.",  # the ally
          ("Why did Rama shoot Bali while Bali was fighting someone else?", "How did Bali die?")),  # his brother
    Topic("Ravana", "The ten-headed King of Lanka, who will not listen to good advice.",  # the enemy
          ("What advice does Vibhishana give his brother Ravana about Sita?", "How does Ravana meet his end?")),  # his fall
    Topic("Kumbhakarna", "Ravana's giant brother. He sleeps for months and wakes to fight.",  # the sleeper
          ("How long can Kumbhakarna sleep at a stretch?", "What does Kumbhakarna's speech to Ravana reveal about his character?")),  # sleep and loyalty
]


SCENES = {  # first and last chapter told at a place, and its position in PLACES; journeys and tales of older times are left out
    "Bala": [(5, 21, 0), (48, 50, 1), (66, 73, 1), (77, 77, 0)],  # city, then Janaka's court
    "Ayodhya": [(1, 48, 0), (56, 56, 2), (57, 82, 0), (93, 112, 2), (114, 115, 0), (116, 117, 2)],  # palace and mountain
    "Aranya": [(15, 30, 3), (42, 53, 3), (54, 56, 6), (57, 66, 3)],  # clearing, and Sita's prison
    "Kishkindha": [(2, 46, 4), (56, 67, 5)],  # monkey kingdom, then the shore
    "Sundara": [(1, 1, 5), (2, 56, 6), (57, 60, 5), (61, 68, 4)],  # leap, city, and the way back
    "Yuddha": [(1, 3, 4), (4, 5, 5), (6, 16, 6), (17, 22, 5), (23, 123, 6), (127, 130, 0)],  # shore, war and return
    "Uttara": [(37, 45, 0), (52, 53, 0), (60, 63, 0), (72, 74, 0), (82, 83, 0), (102, 108, 0)],  # Rama's reign
}


def where(source: str) -> int | None:  # for a mark on the map
    """Return the position in PLACES of the place where a source such as 'Yuddha 22:34' happens, or None."""
    book, _, rest = source.partition(" ")  # book, then chapter and paragraph
    chapter = int(rest.partition(":")[0])  # its number
    return next((place for first, last, place in SCENES.get(book, []) if first <= chapter <= last), None)  # nothing for journeys


@dataclass(frozen=True)  # never changed while the page runs
class Leaf:  # one page of the leaf of the day
    """A short passage that stands on its own, the scene behind it and a question it leads to."""

    place: str  # where it is in the book
    heading: str  # what it shows
    scene: str  # name of the picture
    question: str  # one click asks it


LEAVES = [  # in the order they are turned
    Leaf("Kishkindha 30:31", "A lake under the moon", "lake", "How does Rama describe the autumn while he misses Sita?"),  # night
    Leaf("Kishkindha 1:4", "Spring in the woods", "spring", "How does Rama feel when he sees Lake Pampa in spring?"),  # spring
    Leaf("Kishkindha 28:2", "The first rains", "rain", "How does Rama describe the rainy season to Lakshmana?"),  # rain
    Leaf("Sundara 1:19", "Hanuman in flight", "flight", "How does Hanuman leap across the ocean?"),  # the leap
    Leaf("Aranya 16:9", "A winter dawn", "winter", "How does Lakshmana describe the winter to Rama?"),  # winter
    Leaf("Kishkindha 30:29", "Evening and night", "lake", "How does Rama describe the autumn while he misses Sita?"),  # night
    Leaf("Bala 2:9", "The first verse", "river", "How did Valmiki come to compose the first verse?"),  # the poet
    Leaf("Kishkindha 28:12", "Peacocks and cranes", "rain", "How does Rama describe the rainy season to Lakshmana?"),  # rain
    Leaf("Sundara 5:2", "The moon over Lanka", "lake", "What does Hanuman see when he enters Lanka at night?"),  # night
    Leaf("Kishkindha 30:15", "The coming of autumn", "dawn", "How does Rama describe the autumn while he misses Sita?"),  # autumn
    Leaf("Kishkindha 28:29", "Mountains in the rain", "rain", "How does Rama describe the rainy season to Lakshmana?"),  # rain
    Leaf("Kishkindha 30:32", "Sounds at daybreak", "dawn", "How does Rama describe the autumn while he misses Sita?"),  # daybreak
]


def leaf_for(day: date, turned: int = 0) -> Leaf:  # the same all day until it is turned
    """Return the leaf of a day, or the one reached by turning it a number of times."""
    return LEAVES[(day.toordinal() + turned) % len(LEAVES)]  # round and round


@dataclass(frozen=True)  # never changed while the page runs
class Riddle:  # one round of the game
    """Someone who describes themselves: hard clues first, each with the passage it comes from."""

    name: str  # the answer; an emblem has the same name
    clues: tuple[tuple[str, str], ...]  # what is said, and where it is in the book
    others: tuple[str, ...]  # wrong answers offered beside it


RIDDLES = [  # every clue was checked against its passage
    Riddle("Jatayu", (("I am sixty thousand years old.", "Aranya 50:9"), ("I tore ten arms off a king, and they grew back at once.", "Aranya 51:14"), ("I lost my wings trying to save Sita.", "Aranya 51:15")), ("Sugriva", "Maricha", "Mainaka")),  # the vulture
    Riddle("Kumbhakarna", (("They call me the rampart of all the titans.", "Yuddha 60:8"), ("When the war goes badly, my brother gives orders to wake me.", "Yuddha 60:8"), ("I can sleep for nine days, or for eight months.", "Yuddha 60:8")), ("Ravana", "Bibishana", "Maricha")),  # the sleeper
    Riddle("Manthara", (("I came with my queen from her parents' home.", "Ayodhya 7:1"), ("A prince dragged me across the floor, and my jewels scattered like stars.", "Ayodhya 78:5"), ("I reminded a queen of two promises after an old war.", "Ayodhya 9:4")), ("Shabari", "Sita", "Kaikeyi")),  # the servant
    Riddle("Shabari", (("I spent my life serving the ascetics of a holy wood.", "Aranya 73:8"), ("I am very old, and I waited to see Rama.", "Aranya 73:8"), ("With Rama's leave I stepped into the fire and rose like a bright flame.", "Aranya 74:16")), ("Manthara", "Sita", "Kaushalya")),  # the ascetic
    Riddle("Mainaka", (("Long ago, my kind had wings.", "Sundara 1:38"), ("The Wind God saved me by dropping me into the sea.", "Sundara 1:39"), ("I rose from the water with golden peaks so that Hanuman could rest.", "Sundara 1:33")), ("Jatayu", "Nala", "Sugriva")),  # the mountain
    Riddle("Maricha", (("I can speak in another man's voice.", "Aranya 44:7"), ("I walked up and down before a hermitage until Sita looked at me.", "Aranya 42:15"), ("I wore the shape of a deer until an arrow found my heart.", "Aranya 44:6")), ("Ravana", "Hanuman", "Bibishana")),  # the deer
    Riddle("Bibishana", (("I begged my brother to renounce his resentment.", "Yuddha 9:10"), ("I left my city, friends and possessions to seek refuge with Rama.", "Yuddha 19:3"), ("When the war was over, I was made King of Lanka.", "Yuddha 114:7")), ("Kumbhakarna", "Sugriva", "Bharata")),  # the good brother
    Riddle("Nala", (("My father is Vishvakarma, and I am as skilled as he is.", "Yuddha 22:18"), ("The sea itself recommended me for the work.", "Yuddha 22:18"), ("My bridge was a hundred leagues long.", "Yuddha 22:34")), ("Hanuman", "Mainaka", "Lakshmana")),  # the builder
    Riddle("Bharata", (("I promised to live fourteen years with matted locks and a robe of bark.", "Ayodhya 112:11"), ("All the business of my state was first laid before a pair of sandals.", "Ayodhya 115:13"), ("I kept those sandals on the throne and lived as a servant of Rama.", "Ayodhya 115:12")), ("Lakshmana", "Rama", "Sugriva")),  # the regent
    Riddle("Sugriva", (("I nearly fainted when I saw two brothers carrying great swords.", "Kishkindha 2:1"), ("I offered Rama my hand and a vow of friendship.", "Kishkindha 5:7"), ("Hanuman had to remind me of my duty when I was king.", "Kishkindha 29:4")), ("Bibishana", "Bharata", "Kumbhakarna")),  # the forgetful king
    Riddle("Hanuman", (("I once made myself as small as a cat.", "Sundara 2:17"), ("I carried a ring with Rama's name on it.", "Sundara 36:2"), ("I ran over the roofs of Lanka with my tail on fire.", "Sundara 54:2")), ("Sugriva", "Nala", "Jatayu")),  # the messenger
    Riddle("Sita", (("I came out of the earth, uncovered by the edge of a plough.", "Bala 66:5"), ("I sat in soiled yellow silk, without a single ornament.", "Sundara 15:6"), ("I knew a stranger was a friend when he showed me my husband's ring.", "Sundara 36:3")), ("Shabari", "Manthara", "Kaushalya")),  # the heroine
]


@dataclass(frozen=True)  # never changed while the page runs
class Stop:  # one step of the walk
    """A scene of the journey, where it happens and who is on the way."""

    place: int  # position in PLACES
    picture: str  # shown above the text
    traveller: str  # whose emblem moves on the map
    heading: str  # what happens
    text: str  # one or two sentences
    source: str  # passage it comes from


WALK = [  # the story in thirteen steps, each checked against its passage
    Stop(0, "Ayodhya", "Rama", "A prince is born", "In King Dasaratha's city, Queen Kaushalya gives birth to Rama. Bharata, Lakshmana and Shatrughna are born soon after.", "Bala 18:6"),  # birth
    Stop(1, "Bala", "Rama", "The bow breaks", "Rama lifts the great bow before thousands of people and draws it. It breaks in two.", "Bala 67:12"),  # Mithila
    Stop(0, "Ayodhya", "Rama", "Two old promises", "Kaikeyi claims two boons from the king: the throne for her son Bharata, and fourteen years in the forest for Rama.", "Ayodhya 11:9"),  # exile
    Stop(2, "leaf-spring", "Lakshmana", "A hut of leaves", "Rama wishes to stay by the mountain. Lakshmana cuts wood and builds a hut thatched with leaves.", "Ayodhya 56:8"),  # Chitrakuta
    Stop(3, "Aranya", "Rama", "The golden deer", "A deer never seen before draws Rama away. His arrow strikes it, and it turns back into the titan Maricha.", "Aranya 44:6"),  # deer
    Stop(3, "leaf-dawn", "Sita", "Sita is carried away", "Ravana takes Sita. The old vulture Jatayu fights him in the sky, until Ravana cuts off his wings.", "Aranya 51:15"),  # loss
    Stop(4, "Kishkindha", "Sugriva", "A hand in friendship", "Sugriva, chief of the monkeys, offers Rama his hand. They bind themselves with a vow.", "Kishkindha 5:7"),  # alliance
    Stop(4, "Kishkindha", "Rama", "Bali falls", "With a sound like thunder, Rama's arrow strikes Bali, the powerful king of the monkeys.", "Kishkindha 16:15"),  # Bali
    Stop(5, "leaf-flight", "Hanuman", "The leap", "Hanuman flies over the ocean, covered in blossom, his arms stretched out before him.", "Sundara 1:19"),  # leap
    Stop(6, "Sundara", "Hanuman", "The ring", "Hanuman finds Sita and gives her Rama's ring. She is overcome with joy, as if Rama himself were there.", "Sundara 36:3"),  # Ashoka grove
    Stop(5, "bridge", "Rama", "The bridge", "Nala and the monkeys lay a road across the sea, ten leagues wide and a hundred leagues long.", "Yuddha 22:34"),  # bridge
    Stop(6, "Yuddha", "Rama", "Ravana falls", "Struck by Rama's weapon, Ravana drops his bow and falls lifeless from his chariot.", "Yuddha 110:5"),  # victory
    Stop(0, "Ayodhya", "Rama", "Home", "Rama is crowned at last. The gods sing, the fields are rich with crops, and the trees are full of fruit.", "Yuddha 130:31"),  # return
]
