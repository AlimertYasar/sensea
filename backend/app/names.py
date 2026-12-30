"""Names other people may see: next to a Discover share and on the "ask your friends" page.

An account may be called anything; a name that is a swear word, an address or looks like us is only never shown to others.
Whole words are compared, never parts of them, because real names contain almost everything ("Assad", "Götze", "Sikandar").
"""
from __future__ import annotations

import itertools
import re
import unicodedata
from functools import lru_cache

# `\w*` after a word = its endings count too; without it only the word itself. Written without Turkish letters and accents.
_TR = """
orospu\\w* orosbu\\w* siktir\\w* siktig\\w* siktim\\w* sikey\\w* sikerim sikerler sikis\\w* sikici sikik sikim sikimi sikime sikko
amcik\\w* amcig\\w* amk amq aminakoy\\w* aminakoi\\w* aminako aminiyim anansikey\\w* ananisik\\w* ananiskm
yarrak\\w* yarak\\w* yarrag\\w* tasak\\w* tassak\\w* dassak\\w* gotveren\\w* gotlek\\w* gotoglani got pic piclik pickurusu
ibne\\w* pezevenk\\w* pezeveng\\w* kahpe\\w* kaltak\\w* kancik\\w* kevase\\w* surtuk\\w* fahise\\w* gavat\\w* pust pustluk yavsak\\w*
serefsiz\\w* gerizekali\\w* salak aptal dangalak dallama hassiktir\\w* boktan sicarim sicayim sicmik sakso\\w* kerhane\\w*
""".split()
_EN = """
fuck\\w* fucker\\w* motherfuck\\w* shit shitty shithead bullshit bitch bitches bitchy cunt cunts whore whores slut sluts slutty
asshole\\w* arsehole\\w* ass dickhead\\w* cocksuck\\w* wanker\\w* twat twats pussy pussies penis vagina porn\\w* sex sexy seks
nigger\\w* nigga\\w* faggot\\w* retard rapist hitler cum cumshot dildo\\w* blowjob\\w* boobs tits bastard
""".split()
_OFFICIAL = "sensea\\w* admin\\w* sysadmin administrator\\w* moderator\\w* destek\\w* support official yonetici yonetim sistem system".split()


def _loose(word: str) -> str:
    """The word's pattern with any letter held down: "siiiktir". A double letter needs at least two."""
    out = []
    for ch, run in itertools.groupby(word.removesuffix("\\w*")):
        n = len(list(run))
        out.append(f"{ch}+" if n == 1 else f"{ch}{{{n},}}")
    return "".join(out) + ("[a-z]*" if word.endswith("\\w*") else "")


_WORDS = re.compile("|".join(map(_loose, _TR + _EN + _OFFICIAL)))
_LONG = re.compile("|".join(_loose(w) for w in _TR + _EN + _OFFICIAL if w != "sikim" and len(w.removesuffix("\\w*")) >= 5 or w.startswith("fuck")))
_SENSEA = re.compile(_loose("sensea"))  # ours: nobody's name has it inside, so here a part is enough
_PHRASES = re.compile(r"\b(amina+ (k|g)o\w*|musteri hizmetleri|got (veren|oglani)|geri zekali|(ana|anne|baci)n[iı]? sik\w*|piece of shit|son of a bitch)\b")

# "sik" is a syllable of Korean given names (Hyun-sik, Yong Sik): only then it is one
_KOREAN = set("bong byung chan chang chul chun dae dong doo du eun gun gyu hak han hee ho hong hyeon hyuk hyun ik il in jae jin jong joo "
              "joon ju jun jung ki kwan kwang kyu kyung min moon mun myung nam pil sang seok seong seung shin soo soon su sun sung tae won "
              "woo ye yeon yong yoo yoon young yun".split())

_LETTER = str.maketrans({"0": "o", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g", "@": "a", "$": "s", "€": "e", "¡": "i", "£": "l"})
_LOOKALIKE = str.maketrans("асеіорхукмтвнѕјαοερικνυτ", "aceiopxykmtbhsjaoepikvut")  # Cyrillic and Greek letters that look Latin

CONTACT = re.compile(
    r"https?:|www\.|@\w|\w@|\b[\w-]{2,}\s?(\.|\(dot\)|\bdot\b|\bnokta\b)\s?(com|net|org|info|biz|xyz|link|site|online|shop|store|style|app|dev|io|gg|tv|ly)\b"
    r"|\bt\.me\b|\b[\w-]{2,}\.(co|me|tr|to|uk|de)\b|(?:\d[\s().+-]*){7,}", re.IGNORECASE)


def _plain(name: str) -> str:
    """Lower case, without accents, Turkish letters, invisible characters and letters of other alphabets that look Latin."""
    s = unicodedata.normalize("NFKC", name).replace("İ", "i").replace("ı", "i").lower()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    s = s.replace("ß", "ss").replace("ø", "o").replace("đ", "d").replace("ł", "l")
    return s.translate(_LOOKALIKE) if re.search("[a-z]", s) else s


def _readings(s: str):
    """The ways a disguised name can be read: signs for letters ("s1kt!r", "f*ck"), 1 as i or l."""
    s = s.translate(_LETTER)
    for one in "il":
        r = re.sub(r"[1!|]", one, s)
        if "*" in r or "#" in r:
            yield from (re.sub(r"(?<=[a-z])[*#]+(?=[a-z])", v, r) for v in ("a", "e", "i", "o", "u", "uc"))
        yield r


def _bad_words(tokens: list[str]) -> bool:
    for i, w in enumerate(tokens):
        if _WORDS.fullmatch(w):
            return True
        if re.fullmatch("s+i+k+", w) and not (i and tokens[i - 1] in _KOREAN):
            return True
    # letters spread out: "s i k", "a.d.m.i.n"
    for single, run in itertools.groupby(tokens, key=lambda w: len(w) == 1):
        word = "".join(run)
        if single and len(word) >= 3 and (_WORDS.fullmatch(word) or word == "sik"):
            return True
    # a long word cut in pieces: "or.ospu", "sik tir"
    return any(_LONG.fullmatch("".join(tokens[i:j])) for i in range(len(tokens)) for j in range(i + 2, len(tokens) + 1))


@lru_cache(4096)
def ok(name: str) -> bool:
    """Whether others may see this name."""
    if CONTACT.search(unicodedata.normalize("NFKC", name)):
        return False
    for s in set(_readings(_plain(name))):
        tokens = re.findall("[a-z]+", s)
        if _bad_words(tokens) or _PHRASES.search(" ".join(tokens)) or _SENSEA.search("".join(tokens)):
            return False
    return True


def shown(u: dict) -> str:
    """The name others see for an account: '' (anonymous) when it isn't suitable or the admin has hidden it."""
    name = " ".join((u.get("name") or "").split())[:40]
    return name if name and not u.get("name_hidden") and ok(name) else ""


def refusal(u: dict) -> tuple[int, str] | None:
    """Why this account can't share under its name right now: (HTTP status, code), or None."""
    if not (u.get("name") or "").strip():
        return 422, "NAME_MISSING"
    if u.get("name_hidden"):
        return 403, "NAME_HIDDEN"
    return None if shown(u) else (422, "NAME_NOT_ALLOWED")
