"""Parse explicitly stated integer rupees and paise without guessing unknown words."""

import re
from decimal import Decimal

SMALL = {
    name: value
    for value, name in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen".split()
    )
}
TENS = {
    name: value * 10
    for value, name in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)
}
SCALES = {
    "thousand": 1000,
    "lakh": 100_000,
    "lac": 100_000,
    "million": 1_000_000,
    "crore": 10_000_000,
    "billion": 1_000_000_000,
}


def _group(words: list[str]) -> int | None:
    if not words:
        return 0
    hundreds = 0
    tail = words
    if len(words) >= 2 and words[1] == "hundred":
        factor = SMALL.get(words[0], 0)
        if not 1 <= factor <= 9:
            return None
        hundreds = factor * 100
        tail = words[2:]
    if not tail:
        return hundreds
    if len(tail) == 1:
        number = SMALL.get(tail[0], TENS.get(tail[0]))
        return hundreds + number if number is not None else None
    if len(tail) == 2 and tail[0] in TENS and 1 <= SMALL.get(tail[1], 0) <= 9:
        return hundreds + TENS[tail[0]] + SMALL[tail[1]]
    return None


def _integer(text: str) -> int | None:
    words = text.replace("-", " ").split()
    group: list[str] = []
    total = 0
    previous = 10**12
    for word in words:
        if word == "and":
            continue
        scale = SCALES.get(word)
        if scale is None:
            group.append(word)
            continue
        number = _group(group)
        if not number or scale >= previous:
            return None
        total += number * scale
        group.clear()
        previous = scale
    tail = _group(group)
    return total + tail if tail is not None else None


def rupees_in_words(raw: str) -> Decimal | None:
    phrase = re.fullmatch(
        r"(?P<rupees>[a-z -]+?) rupees?(?: and (?P<paise>[a-z -]+?) pais[ae])?(?: only)?",
        " ".join(raw.casefold().split()),
    )
    if not phrase:
        return None
    rupees = _integer(phrase["rupees"])
    paise = _integer(phrase["paise"]) if phrase["paise"] else 0
    if rupees is None or paise is None or paise > 99:
        return None
    return Decimal(rupees) + Decimal(paise) / 100
