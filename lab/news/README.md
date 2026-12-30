# What is new, one file for each change

Put yours here as a file of its own, with the name of your branch or of the thing: `lab/news/whole-trips.md`. Then no two changes meet in `CHANGELOG.md`. It looks like a piece of that:

```markdown
### New

- **Whole trips.** What somebody can do now, in a sentence or two. Try this: "Plan Saturday in Ghent."

### Fixed

- What went wrong, and what happens now.
```

The headings are New, Fixed, Known gaps and Thanks, and only those that you need. `python lab/news.py` says whether the notes here are fit to go out. `python lab/news.py join` puts all of them into `CHANGELOG.md`, under the version at the top, and takes the files away: whoever makes the release does that. `lab/release.py` lets nothing out while a note still lies here.
