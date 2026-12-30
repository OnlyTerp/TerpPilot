"""The notes on what is new: one small file for each change in lab/news, so that two changes never meet in CHANGELOG.md.

    python lab/news.py            are the notes there fit to go out? It changes nothing
    python lab/news.py join       puts them into CHANGELOG.md, under the version at the top, and takes the files away

lab/news/README.md says how such a file looks.
"""
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
HEADS = ["New", "Fixed", "Known gaps", "Thanks"]


def notes(folder=LAB / "news"):
    """{name of the file: its text}"""
    return {p.name: p.read_text("utf-8-sig").replace("\r\n", "\n") for p in sorted(folder.glob("*.md")) if p.name != "README.md"}


def pieces(text):
    """{heading: its lines}. Raises when something stands there that would get lost."""
    out, head = {}, None
    for line in text.strip().split("\n"):
        if m := re.fullmatch(r"### (.+?)\s*", line):
            head = m[1]
            if head not in HEADS:
                raise ValueError(f"there is no heading {head!r}. These are there: {', '.join(HEADS)}")
        elif line.strip():
            if not head:
                raise ValueError(f"it begins without a heading, such as ### New: {line[:60]}")
            if not (line.startswith("- ") or line[:1].isspace() and out.get(head)):
                raise ValueError(f"each note is a line that begins with a hyphen. This one does not: {line[:60]}")
            out.setdefault(head, []).append(line.rstrip())
    if not out:
        raise ValueError("no note stands in it")
    return out


def titles(text):
    return re.findall(r"(?m)^- \*\*([^*]+)\*\*", text)


def joined(changelog, files):
    """CHANGELOG.md with all of these in the part at its top, each at the end of its heading."""
    start = re.search(r"(?m)^## .+\n", changelog)
    if not start:
        raise ValueError("CHANGELOG.md has no version in it")
    end = m.start() if (m := re.compile(r"(?m)^## ").search(changelog, start.end())) else len(changelog)
    cut = re.split(r"(?m)^### (.+)\n", changelog[start.end():end])
    under = {cut[i].strip(): cut[i + 1].strip("\n") for i in range(1, len(cut), 2)}
    for name, text in files.items():
        try:
            for head, lines in pieces(text).items():
                if twice := set(titles("\n".join(lines))) & set(titles("\n".join(under.values()))):
                    raise ValueError(f"{twice.pop()!r} stands there already")
                under[head] = "\n".join(filter(None, (under.get(head), *lines)))
        except ValueError as e:
            raise ValueError(f"lab/news/{name}: {e}") from None
    order = sorted(under, key=lambda h: HEADS.index(h) if h in HEADS else len(HEADS))
    body = "\n\n".join([x for x in [cut[0].strip("\n")] if x] + [f"### {h}\n\n{under[h]}" for h in order])
    return changelog[:start.end()] + "\n" + body + "\n" + ("\n" + changelog[end:] if changelog[end:] else "")


def main(words):
    import release
    top = LAB.parent
    at = next(p for p in (top / "release/public/CHANGELOG.md", top / "CHANGELOG.md") if p.is_file())
    files = notes()
    if words not in ([], ["join"]):
        print(__doc__)
        return 2
    if not files:
        print("No notes lie in lab/news")
        return 0
    try:
        text = joined(at.read_text("utf-8"), files)
    except ValueError as e:
        print(f"WRONG {e}")
        return 1
    if bad := release.problems((top / "VERSION").read_text("utf-8").strip(), text):
        print("\n".join(f"WRONG {b}" for b in bad))
        return 1
    if words:
        at.write_text(text, "utf-8", newline="\n")
        for name in files:
            (LAB / "news" / name).unlink()
    print(f"{len(files)} notes " + (f"are in {at.name} now, and their files are gone. Look at it, and commit" if words else "are fit to go out"))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
