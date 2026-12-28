"""Texts to look at a font with: a sentence per language, spacing and kerning strings.

The sentences are the pangrams printers and type designers have long used, or plain short sentences. Every letter in
them is checked against the CLDR alphabet of its language (tests/test_bench.py), which catches a slipped accent; they
are samples to look at, not copy to publish. A language without a sentence is shown by its alphabet.
"""

import unicodedata

from . import languages

SENTENCES = {
    "ar": "نص حكيم له سر قاطع وذو شأن عظيم مكتوب على ثوب أخضر ومغلف بجلد أزرق.",
    "be": "У Іўі худы жвавы чорт у зялёнай камізэльцы пабег пад’есці фаршу з юшкай.",
    "bg": "Ах, чудна българска земьо, полюшвай цъфтящи жита.",
    "ca": "Això és una plaça il·luminada: l’avi hi beu cafè amb gel i mou una butaca antiga.",
    "cs": "Příliš žluťoučký kůň úpěl ďábelské ódy.",
    "da": "Quizdeltagerne spiste jordbær med fløde, mens cirkusklovnen Wolther spillede på xylofon.",
    "de": "Zwölf Boxkämpfer jagen Viktor quer über den großen Sylter Deich.",
    "el": "Ξεσκεπάζω την ψυχοφθόρα βδελυγμία.",
    "en": "The quick brown fox jumps over the lazy dog.",
    "es": "El pingüino Wenceslao hizo kilómetros bajo exhaustiva lluvia y frío, añoraba a su querido cachorro.",
    "et": "Põdur Zagrebi tšellomängija-följetonist Ciqo külmetas kehvas garaažis.",
    "fi": "Törkylempijävongahdus.",
    "fr": "Portez ce vieux whisky au juge blond qui fume. Où êtes-vous, garçon ? Là-bas, près du cœur de la forêt.",
    "he": "דג סקרן שט בים מאוכזב ולפתע מצא חברה.",
    "hr": "Gojazni đačić s biciklom drži hmelj i finu vatu u džepu nošnje.",
    "hu": "Árvíztűrő tükörfúrógép.",
    "is": "Kæmi ný öxi hér, ykist þjófum nú bæði víl og ádrepa.",
    "it": "Ma la volpe, col suo balzo, ha raggiunto il quieto Fido. Perché? Così è più facile, però non sarà lunedì.",
    "ja": "いろはにほへと ちりぬるを",
    "ko": "키스의 고유조건은 입술끼리 만나야 하고 특별한 기술은 필요치 않다.",
    "lt": "Įlinkdama fechtuotojo špaga sublykčiojusi pragręžė apvalų arbūzą.",
    "lv": "Glāžšķūņa rūķīši dzērumā čiepj Baha koncertflīģeļu vākus.",
    "mk": "Ѕидарски пејзаж: шугав билмез со чудење џвака ќофте и кељ на туѓ цех.",
    "nl": "Pa’s wijze lynx bezag vroom het fikse aquaduct. Eén reünie met geïnteresseerde coördinatoren.",
    "no": "Vår sære Zulu fra badeøya spilte jo whist og quickstep i min taxi.",
    "pl": "Pchnąć w tę łódź jeża lub ośm skrzyń fig.",
    "pt": "À noite, vovô Kowalsky vê o ímã cair no pé do pinguim queixoso e vovó põe açúcar no chá de tâmaras do jabuti feliz.",
    "ro": "Muzicologă în bej vând whisky și tequila, preț fix.",
    "ru": "Съешь же ещё этих мягких французских булок, да выпей чаю.",
    "sk": "Kŕdeľ šťastných ďatľov učí pri ústí Váhu mĺkveho koňa obhrýzať kôru a žrať čerstvé mäso.",
    "sl": "V kožuščku hudobnega fanta stopiclja mizar.",
    "sr": "Љубазни фењерџија чађавог лица хоће да ми покаже штос.",
    "sv": "Flygande bäckasiner söka hwila på mjuka tuvor.",
    "th": "เป็นมนุษย์สุดประเสริฐเลิศคุณค่า",
    "tr": "Pijamalı hasta yağız şoföre çabucak güvendi.",
    "uk": "Чуєш їх, доцю, га? Кумедна ж ти, прощайся без ґольфів!",
    "vi": "Do bạch kim rất quý nên sẽ dùng để lắp vô xương.",
    "zh-Hans": "天地玄黄，宇宙洪荒。日月盈昃，辰宿列张。",
    "zh-Hant": "天地玄黃，宇宙洪荒。日月盈昃，辰宿列張。",
}

ROUND_AND_STRAIGHT = {  # script: (straight, round) capitals and lowercase between which every letter is set
    "Latn": (("H", "O"), ("n", "o")), "Cyrl": (("Н", "О"), ("п", "о")), "Grek": (("Η", "Ο"), ("η", "ο")),
}
FIXED = [
    ("Kerning", "Capitals", "AVATAR LTAY PAWN TOY VOYAGE WAX YOKE FJORD", "Latn"),
    ("Kerning", "Capital and lowercase", "Ta Te To Tr Tu Tw Ty Va Ve Vo Wa We Wo Ya Ye Yo Fa Fo Pa Po", "Latn"),
    ("Kerning", "Quotes and punctuation", "“Quoted.” ‘Said,’ L’ T. V, W. Y; F. P, r. y, (Tf) f] {j} 7. 7/ “A” ‘J’", "Latn"),
    ("Kerning", "Cyrillic", "ГАД ТОРТ УДАР РАД ЬЪ Га Го Та То Уд Ра Рд г. т, у. „Л“ «А»", "Cyrl"),
    ("Kerning", "Greek", "ΑΥΤΟ ΤΑΔΕ ΓΑ ΡΑ Τα Το Υπ Γα ρ. γ, «Α»", "Grek"),
    ("Figures", "Figures in a column", "0123456789 1111 7777 0808 1974 2026 €1,250.40 $17.09 £4,711", None),
    ("Figures", "Fractions, ordinals, units", "1/2 3/4 5/8 10/25 1st 2nd H2O 20 °C 50 % 6×8 −7 +3 =9", None),
]


def samples(view):
    """What this font can be looked at with: [{"group", "name", "text", "lang"}]."""
    cmap = set(view.cmap)
    feats = ((view.facts.get("layout") or {}).get("GPOS") or {}).get("features", [])
    out = []
    supported = sorted(languages.coverage(cmap, compose="mark" in feats)["supported"], key=lambda x: (-(x["speakers"] or 0), x["name"]))
    for lang in supported:
        text = SENTENCES.get(lang["tag"])
        if text and all(ord(c) in cmap for c in text):
            out.append({"group": "Languages", "name": lang["name"], "text": text, "lang": lang["tag"]})
    for script, pairs in ROUND_AND_STRAIGHT.items():
        for (straight, bowl), case in zip(pairs, ("capitals", "lowercase")):
            letters = _letters(script, case == "capitals", cmap)
            if len(letters) > 9 and ord(straight) in cmap and ord(bowl) in cmap:
                name = f"{languages.database()['scripts'].get(script, script)} {case} between {straight} and {bowl}"
                out.append({"group": "Spacing", "name": name, "text": " ".join(f"{straight}{c}{straight}{bowl}{c}{bowl}" for c in letters), "lang": ""})
    if all(ord(c) in cmap for c in "Hn0123456789"):
        out.append({"group": "Spacing", "name": "Figures between H and n", "text": " ".join(f"H{d}Hn{d}n" for d in "0123456789"), "lang": ""})
    scripts = view.facts["glyphs"]["scripts"]
    for group, name, text, script in FIXED:
        if script is None or scripts.get(script, 0) > 20:
            out.append({"group": group, "name": name, "text": text, "lang": ""})
    for lang in supported:
        forms = [lo if up is None else f"{up}{lo}" for lo, up in lang["letters"]]
        if len(forms) <= 200:
            out.append({"group": "Alphabets", "name": lang["name"], "text": " ".join(forms), "lang": lang["tag"]})
    return out


def _letters(script, upper, cmap):
    """The basic letters of a script the font has, in alphabet order."""
    spans = {"Latn": (0x41, 0x5A), "Cyrl": (0x410, 0x42F), "Grek": (0x391, 0x3A9)}
    lo, hi = spans[script]
    caps = [chr(c) for c in range(lo, hi + 1) if unicodedata.category(chr(c)) == "Lu"]
    return [c for c in (caps if upper else [c.lower() for c in caps]) if ord(c) in cmap]
