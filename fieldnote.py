"""Small, deterministic field-note dialogue. No account, API, or persistence."""

import re
from dataclasses import dataclass, field
from datetime import date

WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
COUNTS = {s: str(i) for i, s in enumerate(WORDS)}
NUMBER = r"(?<![\w.-])(?:\d{1,5}|" + "|".join(WORDS) + r")(?![\w.-])"
WHEN = r"\b(?:today|yesterday|(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|\d{4}-\d\d-\d\d|(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{1,2}(?:st|nd|rd|th)?)\b"


@dataclass
class Note:
    fields: dict = field(default_factory=dict)
    previous: dict = field(default_factory=dict)
    waiting: str = ""
    confirmed: bool = False

    def summary(self):
        f = self.fields
        parts = [" ".join(f[k] for k in ("count", "subject") if k in f)]
        if f.get("site"):
            parts.append("at " + f["site"])
        if f.get("date"):
            parts.append(f["date"])
        return ", ".join(p for p in parts if p) or "No observation yet"

    def prompt(self):
        for k, q in [
            ("subject", "What did you see?"),
            ("count", "How many did you count?"),
            ("site", "Where was this?"),
            ("date", "When was this?"),
        ]:
            if k not in self.fields:
                self.waiting = k
                return self.summary() + ". " + q
        self.waiting = "confirm"
        return (
            self.summary()
            + ". Is that right? Say yes, or correct the count, site, date or species."
        )

    def answer(self, raw):
        s = " ".join(raw.lower().strip(" .!?").split())[:220]
        if s in ("clear", "start over", "new note"):
            self.fields.clear()
            self.previous.clear()
            self.waiting = ""
            self.confirmed = False
            return "Cleared. Tell me a new observation."
        if s in ("repeat", "read back", "review"):
            if self.confirmed:
                return "Confirmed. " + self.summary() + ". Say new note or goodbye."
            return self.prompt()
        if s in ("undo", "undo correction") and self.previous:
            self.fields = self.previous.copy()
            self.previous.clear()
            self.confirmed = False
            return "Undone. " + self.prompt()
        if self.waiting == "confirm" and s in (
            "yes",
            "correct",
            "confirmed",
            "yes please",
        ):
            self.confirmed = True
            return (
                "Confirmed. "
                + self.summary()
                + ". This note lasts only for this call. Say repeat, new note or goodbye."
            )
        if s in ("no", "nope", "yes", "correct"):
            return "Say count, site, date or species, followed by the correction."
        if re.search(r"@|\b\d{6,}\b|\b(?:password|email|phone number)\b", s):
            return "Please leave private details out and use a short site label."
        if re.search(
            r"(?<!\w)-\d|\b(?:or|plus|between|minus|negative)\b|\d\.\d|\d[-–]\d{1,2}\b(?!-)",
            re.sub(WHEN, "", s),
        ):
            return "Please give one whole count and one observation at a time."
        if len(re.findall(WHEN, s)) > 1:
            return "Please give one date at a time."
        patch = {}
        d = re.search(WHEN, s)
        if d:
            if re.fullmatch(r"\d{4}-\d\d-\d\d", d.group()):
                try:
                    date.fromisoformat(d.group())
                except ValueError:
                    return "Please check that calendar date and try again."
            patch["date"] = d.group()
            s = (s[: d.start()] + s[d.end() :]).strip(" ,")
            if s in ("date is", "date was", "date", "on"):
                s = ""
            s = re.sub(r"\b(?:date|on|was|is)\s*$", "", s).strip()
        loc = re.search(
            r"(?:^|\s)(?:at|near|in|site|location)\s+(?:(?:is|was|to)\s+)?(.+)$", s
        )
        if loc:
            patch["site"] = loc[1][:64]
            s = s[: loc.start()].strip(" ,")
        elif (
            self.waiting == "site"
            and s
            and not re.match(r"(?:actually|count|change|species|correct)", s)
        ):
            patch["site"] = s[:64]
            s = ""
        numbers = list(re.finditer(NUMBER, s))
        if len(numbers) > 1:
            return "I heard several counts. Say count followed by one whole number."
        if numbers:
            n = numbers[0]
            patch["count"] = COUNTS.get(n.group(), n.group())
            s = s[n.end() :].strip(" ,")
        s = re.sub(
            r"^(?:i saw |i counted |we saw |we counted |species (?:is |to )?|subject |actually,? |there (?:are|were) )",
            "",
            s,
        ).strip()
        if s and (
            numbers
            or self.waiting == "subject"
            or "subject" not in self.fields
            or raw.lower().startswith(("species ", "subject "))
        ):
            patch["subject"] = s[:64]
        if not patch:
            return "Please say count, site, species or date followed by its value."
        self.previous = self.fields.copy()
        self.fields.update(patch)
        self.confirmed = False
        return self.prompt()
