"""Conversation openers: the buttons on a new chat that show what the assistant can do.

Picking one adds two messages without calling the model or spending credit: the button's
words as the user's message, then a fixed reply saying what to send next. The model sees
both on the next turn, so it knows what the person asked for. The history must start
with a user message, which is why the button's words are kept as one.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Opener:
    key: str
    label: str  # the button
    prompt: str  # kept as the user's message
    reply: str  # the fixed reply


OPENERS: list[Opener] = [
    Opener(
        "explain",
        "Explain an old record",
        "I'd like help understanding an old record.",
        "Paste in an old record (a census line, a will, a workhouse or parish register "
        "entry), or ask me what something in one means. I'll explain what it says, what "
        "its words meant at the time, what it may tell you, and where to find out more. "
        "If you know the year and place, add them.",
    ),
    Opener(
        "tree",
        "Build my family tree",
        "I want to build my family tree.",
        "Let's start with what you know. Tell me about yourself, your parents and your "
        "grandparents: names, roughly when and where they were born, married and died. "
        "Gaps are fine. If you already have a tree from another site, you can upload its "
        "GEDCOM file to your Archive and I'll help you check it.",
    ),
    Opener(
        "find",
        "Find records about someone",
        "I want to find records about someone in my family.",
        "Who are you looking for? Give me their name, roughly when they were born or "
        "died, and where they lived. I'll tell you which records could mention them, "
        "where those are kept, and give you ready search links.",
    ),
    Opener(
        "dates",
        "Read an old date",
        "I've found an old date I can't make sense of.",
        'Type the date as it\'s written, such as "10 Feb 1723/4", "Michaelmas 1730" '
        "or \"5 Geo. III\", and say which country it's from. I'll work out the date it "
        "means today, including the old style year that began on 25 March.",
    ),
    Opener(
        "age",
        "A birth year from an age",
        "A record gives someone's age. When were they born?",
        "Tell me the age, the year or date of the record, and which record it is (a "
        "census, a burial, a marriage). I'll give you the range their birth falls in, "
        "and what to watch for, such as the 1841 census rounding adults' ages down.",
    ),
    Opener(
        "names",
        "Spellings of a name",
        "I can't find someone and think their name was spelt differently.",
        "Give me the name as you know it. I'll list the spellings and forms to search "
        "for: sound-alike spellings, pet names, abbreviations and the Latin forms used "
        "in parish registers, such as Gulielmus for William.",
    ),
    Opener(
        "place",
        "A place as it was",
        "I want to know what a place was called, and who ran it, in the past.",
        "Which place, and which year? I'll tell you what it was called then, which "
        "country and region it belonged to, and which archives are likely to hold its "
        "records now. Borders and names have changed a lot in many parts of the world.",
    ),
    Opener(
        "related",
        "How are we related?",
        "I want to work out how two people in my family are related.",
        "Name the two people in your family tree and I'll work out exactly how they're "
        "related, such as second cousin once removed, and show you the line between "
        "them. Open a chat from your project first so I can see its tree.",
    ),
    Opener(
        "times",
        "Life in their time",
        "I want to know what life was like for someone in my family.",
        "Tell me the year and place, and what you know about them, such as their work. "
        "I'll tell you what things cost then compared with now, what was happening "
        "around them, and the records that describe everyday life there.",
    ),
    Opener(
        "terms",
        "Old money and words",
        "I've found an old word or amount of money I don't understand.",
        'Type the word or amount, such as "9/6", "a guinea", "pauper" or '
        '"relieving officer", and the year if you know it. I\'ll explain what it meant '
        "then and, for money, roughly what it would be worth now.",
    ),
    Opener(
        "handwriting",
        "Read old handwriting",
        "I have an old handwritten document I'd like to read.",
        "Upload a photo or scan of it to your Archive. ArchiveHub will offer to read the "
        "handwriting and shows you the cost before anything runs. Words that can't be "
        "read are marked [unread], never guessed, so you can check the original.",
    ),
    Opener(
        "memories",
        "Record a relative's memories",
        "I'd like to record a relative's memories.",
        "There are two ways. Sit with them and press the microphone button beside the "
        "message box: I'll record and transcribe them and suggest questions as they talk. "
        "Or, from your "
        'project, send them a link to "Stories from relatives" so they can record or '
        "type answers on their own phone, with no account.",
    ),
    Opener(
        "letter",
        "Write to an archive",
        "I'd like to write to an archive or record office.",
        "Tell me who the letter is about and what you want to know, and which archive "
        "you're writing to if you know it. I'll draft a clear letter or email with the "
        "details they'll need. You check it and send it yourself.",
    ),
    Opener(
        "search",
        "Search the records",
        "I want to search the records for something.",
        "What are you looking for: a person, a place, a building or an event? Give me "
        "names, rough dates and places. I'll search the records ArchiveHub holds, the "
        "connected sources and your own files, and tell you where else to look. To browse "
        "and save results yourself, use Open Explorer at the top of the chat.",
    ),
    Opener(
        "lineage",
        "Who ran this place?",
        "I want to know who held a role at a place over the years.",
        "Name the place (a pub, a house, a parish, a school or a town) and the role if you "
        "know it, such as licensees, owners, vicars or headteachers. I'll list who held it, "
        "one after another, each from a record. Years with nobody recorded stay as gaps, "
        "and recent holders who may still be living aren't named.",
    ),
    Opener(
        "local",
        "Research a local place",
        "I want to research the history of a place.",
        "Which place: a town, a street, a building or a pub? Tell me what you already "
        "know. I'll look at the records and maps that cover it and suggest where to "
        "search next.",
    ),
    Opener(
        "record",
        "Keep my family's history",
        "I want to record my family's history. Where should I start?",
        "Start with what you have. Upload family trees, letters, diaries, photos and "
        "videos to your Archive, or just tell me what you remember. Make a project for "
        "your family and everything stays private to you unless you choose to share it.",
    ),
    Opener(
        "historian",
        "Publish my research",
        "I'm a local historian and I'm looking for a home for my work.",
        "Welcome. You can keep your research in projects, then publish chosen pieces on "
        "your own homepage and share them to other sites. Tell me what you work on and "
        "I'll help you set it up.",
    ),
    Opener(
        "services",
        "Offer talks or research",
        "I offer talks and research and want people to be able to find me.",
        "You can list yourself in the ArchiveHub directory so people can find you, send "
        "enquiries and book talks or research. Tell me what you offer and where, and "
        "I'll help you write your listing.",
    ),
]

BY_KEY = {o.key: o for o in OPENERS}
