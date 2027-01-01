"""The interactive installer, before any optional packages are installed. One page and one click: start without an account, or connect what he has.
Which models, which voice and the start phrase have good defaults. They stand behind "More choices", and in the settings later."""
import os
import queue
import re
import threading

import addressed
import parts


def profile(plan):
    if plan == "none":
        return "none", "", "", "local"      # short commands only, until he connects something
    if plan == "local":
        return "local", "", "", "local"      # which model it is, the setup asks after this window, and only if there is a choice
    brain = "chatgpt" if plan == "chatgpt" else "claude"
    steps, hard = parts.MODELS[brain]
    return brain, steps, hard, "local" if plan == "claude" else "chatgpt"


def needed(brain, voice):
    return ([brain] if brain in NAMES else []) + (["chatgpt"] if brain != "chatgpt" and voice == "chatgpt" else [])


def runs(found):
    """What stands on the card for a model of his own: the server that answered, or that setup helps with one."""
    from configure import OWN as COPY
    for name, have in found.get("servers", []):
        if n := len([m for m in have if not m.startswith(COPY) and not parts.cloud(dict(use="local", model=m))]):
            return f"{name} is running here with {n} model{'s' * (n != 1)}. No subscription."
    return "On this PC or in your network: Ollama, LM Studio or another server. Setup helps you with it."


def ready(names, found):
    # Missing programs go through the installer's normal consent and first-launch login.
    return all(found.get(name) in ("in", "missing") for name in names)


INK, DIM, LIME = "#f5f6ef", "#b2b5aa", "#b6ff3b"
BG, PANEL, OVER = "#0e100e", "#1b1e1a", "#282d25"
OWN = "My own model"
NAMES = {"claude": "Claude", "chatgpt": "ChatGPT"}
APIS = {"XAI": "Grok", "DEEPSEEK": "DeepSeek", "ANTHROPIC": "Claude", "OPENAI": "OpenAI",
        "GEMINI": "Gemini", "OPENROUTER": "OpenRouter", "MISTRAL": "Mistral", "GROQ": "Groq"}
VOICES = {"chatgpt": "ChatGPT live voice", "grok": "Grok replies (paid API)", "local": "Whisper + Windows voice", "none": "Typing only"}
LISTENS = {"": "Off", "phrase": "Listens between calls", "windows": "Listens between calls, starts with Windows"}


# How the keys of these services begin. Only what is sure: a key that is sent to the wrong service is known there from then on
KEYS = (("sk-ant-", "ANTHROPIC"), ("sk-or-", "OPENROUTER"), ("sk-proj-", "OPENAI"), ("sk-svcacct-", "OPENAI"), ("xai-", "XAI"), ("gsk_", "GROQ"), ("AIza", "GEMINI"), ("AQ.", "GEMINI"))


def belongs(key):
    """Whose key this is, by its first letters, or "" where several write them like that."""
    return next((who for begins, who in KEYS if key.startswith(begins)), "")


def pasted(text):
    """The key alone. Many copy the whole line: NAME=key, "key", or Bearer and the key. With a remark or a switch behind it, as in "setx NAME key /M", it is the word that begins like one."""
    words = [w.strip("\"'") for w in re.split(r"[\s=,;]+", text.strip("\"'; ")) if w]
    return next(filter(belongs, words), words[-1]) if words else ""


def usual(provider, have):
    """The model that was tested, where this service has one. Else he chooses."""
    from configure import TESTED
    return next((m for want in TESTED for m in have if re.search(rf"(?:^|/){want}$", m)), have[0] if len(have) == 1 else "")


def found_plan(found):
    """What works on this PC without anything more: a plan somebody is signed in to. Nothing if there is none."""
    signed = [who for who in ("claude", "chatgpt") if found.get(who) == "in" and not override(who)]
    return "both" if len(signed) == 2 else signed[0] if signed else ""


def sources(name):
    return parts.as_meant(os.environ.get(name, "")), parts.looked_up(name)


def credential(name):
    """Use one value for discovery and its echo filter. Only the in-memory
    check survives the request. A stale process copy cannot replace a deletion."""
    def current():
        inherited, windows = sources(name)
        if windows and inherited and windows != inherited:
            return "", False   # the installer and the app would use different keys
        return windows or inherited, bool(windows)

    key, registered = current()
    return key, lambda: bool(key) and current() == (key, registered)


def override(brain):
    """The quick picker offers direct Claude access. Leave gateways to advanced setup."""
    if brain not in ("claude", "ANTHROPIC"):
        return ""
    for base in (os.environ.get("ANTHROPIC_BASE_URL", ""), parts.looked_up("ANTHROPIC_BASE_URL")):
        if base and base.rstrip("/") != "https://api.anthropic.com":
            return "Claude has a custom destination. Choose advanced setup to review it."
    alternate = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")
    if brain == "claude" and any(v.lower() not in ("", "0", "false", "no", "off") for name in alternate for v in sources(name)):
        return "Claude is configured for another provider. Choose advanced setup to review it."
    if parts.has("ANTHROPIC_AUTH_TOKEN") or brain == "claude" and any(parts.has(name) for name in (
            "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_CUSTOM_HEADERS")):
        return "Claude has separate credentials or routing. Choose advanced setup to review them."
    return ""


def problem(brain, voice, checks):
    if why := override(brain):
        return why
    required = {brain + "_API_KEY"} if brain in APIS else set()
    if voice == "grok":
        required.add("XAI_API_KEY")
    for name in required:
        if name not in checks or not checks[name]():
            return f"Check {name} in Windows. If it changed, reopen setup and find models again."
    return ""


class Welcome:
    def __init__(self, root, found, accounts):
        import tkinter as tk
        self.tk, self.root, self.found, self.accounts = tk, root, found, accounts
        self.answer = None
        self.listens = ""
        self.checks = {}
        self.busy = False
        self.instead = ()                       # the key that he said may take the place of another one
        self.signing = {}
        root.title("Set up TerpPilot")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.scale = min(1.55, root.winfo_screenheight() / 710, root.winfo_screenwidth() / 795,
                         max(1, root.winfo_fpixels("1i") / 96))
        w, h = self.px(752), self.px(620)
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth()-w)//2}+{(root.winfo_screenheight()-h)//2}")
        root.bind("<Escape>", lambda _: root.destroy())
        self.begin()

    def px(self, n):
        return round(n * self.scale)

    def font(self, n, bold=False):
        return ("Segoe UI" + (" Semibold" if bold else ""), -self.px(n))

    def label(self, parent, text, size=15, color=INK, bold=False, **kw):
        return self.tk.Label(parent, text=text, bg=parent["bg"], fg=color, font=self.font(size, bold),
                             bd=0, padx=0, pady=0, anchor="w", justify="left", **kw)

    def button(self, parent, text, action, primary=False, flat=False):
        base, hover = (LIME, "#caff70") if primary else (BG if flat else PANEL, OVER)
        color = BG if primary else INK
        b = self.tk.Button(parent, text=text, command=action, bg=base, fg=color, activebackground=hover,
                           activeforeground=color, disabledforeground="#73776b", relief="flat", bd=0,
                           highlightthickness=1, highlightcolor=INK, highlightbackground=BG, cursor="hand2",
                           font=self.font(15, True), padx=self.px(20), pady=self.px(10))
        def shade(color):
            b.configure(bg=color)
            for child in b.winfo_children():
                child.configure(bg=color)
        b.bind("<Enter>", lambda _: shade(hover))
        b.bind("<Leave>", lambda _: shade(base))
        b.bind("<Return>", lambda _: b.invoke())
        return b

    def tile(self, parent, title, hint, action, primary=False):
        b = self.button(parent, title, action, primary)
        b.configure(anchor="nw", justify="left", font=self.font(20 if primary else 17, True), padx=self.px(18), pady=self.px(10), height=2)
        sub = self.label(b, hint, 14, "#2c3a12" if primary else DIM, wraplength=self.px(590 if primary else 275))
        sub.place(x=self.px(19), y=self.px(40 if primary else 36))
        sub.bind("<ButtonRelease-1>", lambda _: b.invoke())
        sub.configure(cursor="hand2")
        return b

    def begin(self):
        """All there is to decide. What works at once is the large one, and Enter takes it."""
        plan = found_plan(self.found)
        self.page(0, "How do you want to start?", "You can change this at any time in TerpPilot's settings.")
        if plan:
            who = dict(both="Claude and ChatGPT", claude="Claude", chatgpt="ChatGPT")[plan]
            large = self.tile(self.rows, f"Use my {who} plan{'s' * (plan == 'both')}", f"You are signed in on this PC already. What you ask, and the text of the window it is about, go to {dict(both='Anthropic and OpenAI', claude='Anthropic', chatgpt='OpenAI')[plan]}.", lambda: self.quick(plan), True)
        else:
            large = self.tile(self.rows, "Start without an account", "Opens apps and pages, sets timers, turns the volume, writes what you say. What you say stays on this PC.", lambda: self.quick("none"), True)
        large.pack(fill="x", pady=(0, self.px(14)))
        large.focus_set()
        self.label(self.rows, "Or connect something that thinks along, for longer tasks. Now or later:", 15, DIM).pack(anchor="w", pady=(0, self.px(6)))
        grid = self.tk.Frame(self.rows, bg=BG)
        grid.pack(fill="x")
        others = [("chatgpt", "ChatGPT plan", "Goes to OpenAI. " + self.brings("chatgpt")), ("claude", "Claude plan", "Goes to Anthropic. " + self.brings("claude")),
                  ("key", "API key", "Paste it here. Costs per use."), ("local", OWN, self.serves())]
        if plan:
            others = [("none", "Nothing for now", "Short commands only. No account needed.")] + [o for o in others if o[0] not in (plan, *(("claude", "chatgpt") if plan == "both" else ()))]
        for i, (what, title, hint) in enumerate(others[:4]):
            grid.columnconfigure(i % 2, weight=1, uniform="half")
            self.tile(grid, title, hint, lambda w=what: self.paste() if w == "key" else self.quick(w)).grid(row=i // 2, column=i % 2, sticky="ew", padx=((0, self.px(5)), (self.px(5), 0))[i % 2], pady=self.px(4))
        self.button(self.foot, "More choices: models, voice, start phrase", self.plans, flat=True).pack(side="left")

    def brings(self, who):
        return {"in": "You are signed in.", "missing": f"Setup gets {'Codex' if who == 'chatgpt' else 'Claude Code'} for it. Sign in at the end."}.get(self.found.get(who), "You sign in at the end.")

    def serves(self):
        running = [name for name, have in self.found.get("servers", []) if have]
        return f"{running[0]} is running here." if running else "Ollama, LM Studio or another server."

    def quick(self, plan):
        """One click is the whole answer. What stood on the button is what he agreed to, so the program behind a plan is fetched without another question."""
        self.brain, self.steps, self.hard, self.voice = profile(plan)
        self.checks, self.listens = {}, ""
        if why := next((w for who in needed(self.brain, self.voice) if (w := override(who))), "") or "unfit" in [self.found.get(who) for who in needed(self.brain, self.voice)] and "That program cannot run on this PC's processor. Choose something else.":
            return self.refused(why)
        self.answer = self.brain, self.steps, self.hard, self.voice, self.checks, self.listens, needed(self.brain, self.voice)
        self.root.destroy()

    def refused(self, why):
        self.begin()
        self.label(self.foot, why, 14, LIME, wraplength=self.px(330)).pack(side="right")

    def paste(self, note="", provider="", key=""):
        """The key goes from this box to its service, to see whether it works, and then into his own Windows variables: where Windows' window for that would put it. It never stands in a file of TerpPilot."""
        tk = self.tk
        self.page(0, "Paste your API key", "It is kept in your Windows user variables, never in TerpPilot's files. What you ask, and the text of the window it is about, go to its service. That costs per use.")
        chosen = [provider or belongs(key)]
        box = tk.Entry(self.rows, show="\u2022", font=self.font(18), bg=PANEL, fg=INK, insertbackground=LIME, relief="flat", highlightthickness=1, highlightcolor=LIME, highlightbackground=PANEL)
        box.insert(0, key)
        box.pack(fill="x", ipady=self.px(12))
        row = tk.Frame(self.rows, bg=BG)
        row.pack(fill="x", pady=self.px(10))
        self.label(row, "A key from", 15, DIM).pack(side="left")
        menu = tk.Menubutton(row, bg=PANEL, fg=LIME, activebackground=OVER, activeforeground=LIME, font=self.font(16), padx=self.px(16), pady=self.px(9), takefocus=True, cursor="hand2")
        menu.pack(side="left", padx=self.px(10))
        items = tk.Menu(menu, tearoff=False, font=self.font(15))
        menu.configure(menu=items)

        def name():
            menu.configure(text=(APIS[chosen[0]] if chosen[0] else "choose the service") + "    \u25be")

        def pick(code):
            chosen[0] = code
            name()

        def typed(_=None):
            if who := belongs(pasted(box.get())):
                pick(who)
        for code, label in APIS.items():
            items.add_command(label=label, command=lambda c=code: pick(c))
        name()
        box.bind("<KeyRelease>", typed)
        box.bind("<<Paste>>", lambda _: self.root.after(20, typed))
        there = [code for code in APIS if parts.has(code + "_API_KEY")]
        if there:
            self.button(self.rows, f"Use the {APIS[there[0]]} key that Windows has already", lambda: self.given(there[0], credential(there[0] + "_API_KEY")[0])).pack(anchor="w", pady=self.px(6))
        self.label(self.rows, note, 15, LIME, wraplength=self.px(620)).pack(anchor="w", pady=self.px(8))
        self.button(self.foot, "Back", self.begin, flat=True).pack(side="left")
        go = lambda _=None: self.given(chosen[0] or belongs(pasted(box.get())), pasted(box.get()))
        self.button(self.foot, "Continue", go, True).pack(side="right")
        box.bind("<Return>", go)
        box.focus_set()

    def given(self, provider, key):
        if not key:
            return self.paste("Paste the key into the box first.")
        if not provider:
            return self.paste("Choose which service the key is from: its first letters do not say it.", key=key)
        if why := override(provider):
            return self.paste(why, provider, key)
        had = parts.looked_up(provider + "_API_KEY")
        if had and had != key and self.instead != (provider, key):
            self.instead = provider, key
            return self.paste(f"Windows has another key in {provider}_API_KEY, and other programs may use it. Continue once more puts yours in its place.", provider, key)
        self.page(0, "Trying your key\u2026", f"Asking {APIS[provider]} which models it has. That costs nothing.")
        answers = queue.Queue()

        def ask():
            from configure import preset, tried
            try:
                answers.put(tried(preset(provider), token=key))
            except Exception:
                answers.put((None, "address"))

        def poll():
            if answers.empty():
                return self.root.after(100, poll)
            have, wrong = answers.get()
            if wrong not in ("", "open", "unsure") or not have:
                return self.paste({"key": f"{APIS[provider]} does not accept this key. Copy it once more, or make a new one there.", "silent": f"{APIS[provider]} does not answer. Check the internet connection, then Continue."}.get(
                    wrong, f"{APIS[provider]} lists no models for this key. Is it from another service?"), provider, key)
            try:
                if credential(provider + "_API_KEY")[0] != key:
                    parts.keep_key(provider + "_API_KEY", key)
            except OSError as e:
                return self.paste(f"Windows did not take it: {e}", provider, key)
            self.settle(provider, [m for m in have if isinstance(m, str) and m.isprintable() and 0 < len(m) <= 150 and key not in m])
        threading.Thread(target=ask, daemon=True).start()
        poll()

    def settle(self, provider, have):
        """The key works. With a model that was tested nothing is left to choose."""
        self.brain, self.hard, self.voice, self.listens, self.offered = provider, "", "local", "", have
        self.checks = {provider + "_API_KEY": credential(provider + "_API_KEY")[1]}
        self.steps = usual(provider, have)
        if self.steps:
            self.finish()
        else:
            self.one_model()

    def one_model(self):
        """The key works, and nobody has measured a model of this service here."""
        from tkinter import ttk
        self.page(0, "Which model?", f"Your key works. {APIS[self.brain]} has {len(self.offered)} models. Take one that chats and is quick: you can try others in the settings.")
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Model.TCombobox", padding=self.px(12), arrowcolor=LIME, background=PANEL, bordercolor=PANEL)
        style.map("Model.TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", LIME)], selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", LIME)])
        self.steps = self.offered[0]
        models = ttk.Combobox(self.rows, values=self.offered, state="readonly", font=self.font(16), style="Model.TCombobox")
        models.set(self.steps)
        models.pack(fill="x", pady=self.px(12))
        models.bind("<<ComboboxSelected>>", lambda _: setattr(self, "steps", models.get()))
        models.focus_set()
        self.button(self.foot, "Back", self.paste, flat=True).pack(side="left")
        self.button(self.foot, "Continue", self.finish, True).pack(side="right")

    def page(self, step, title, hint):
        self.page_number = step
        tk, px = self.tk, self.px
        for widget in self.root.winfo_children():
            widget.destroy()
        self.body = body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=px(52), pady=px(34))
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        mark = tk.Canvas(head, width=px(32), height=px(30), bg=BG, highlightthickness=0)
        mark.pack(side="left")
        for i, h in enumerate([4, 8, 13, 7, 3]):
            mark.create_line(px(2+5*i), px(15-h), px(2+5*i), px(15+h), fill=LIME, width=px(3), capstyle="round")
        self.label(head, "TerpPilot", 17, bold=True).pack(side="left")
        meter = tk.Canvas(head, width=px(124), height=px(24), bg=BG, highlightthickness=0)
        meter.pack(side="right")
        for n in range(4 * bool(step)):         # the first page is the only one, for whoever takes it
            meter.create_line(px(8+30*n), px(12), px(30+30*n), px(12),
                              fill=LIME if n < step else "#373c34", width=px(4), capstyle="round")
        self.label(head, f"Step {step} of 4" if step else "", 13, DIM).pack(side="right", padx=px(6))
        self.label(body, title, 33, bold=True).pack(anchor="w", pady=(px(24), px(6)))
        self.label(body, hint, 16, DIM, wraplength=px(645)).pack(anchor="w")
        self.foot = tk.Frame(body, bg=BG)
        self.foot.pack(side="bottom", fill="x")
        self.rows = tk.Frame(body, bg=BG)
        self.rows.pack(fill="both", expand=True, pady=px(18))

    def card(self, title, hint, action):
        b = self.button(self.rows, title, action)
        b.configure(anchor="nw", font=self.font(18, True), pady=self.px(6), height=2)
        b.pack(fill="x", pady=self.px(4))
        sub = self.label(b, hint, 14, DIM)
        sub.place(x=self.px(21), rely=.56)
        arrow = self.label(b, "›", 27, LIME)
        arrow.place(relx=.94, rely=.5, anchor="center")
        for child in (sub, arrow):
            child.bind("<ButtonRelease-1>", lambda _: b.invoke())
            child.configure(cursor="hand2")
        return b

    def plans(self):
        self.page(1, "What do you already use?", "Pick your subscriptions. You can fine-tune the models in the next step.")
        for plan, title, hint in [
            ("both", "ChatGPT + Claude", "Talk with ChatGPT. Sonnet handles tasks and Opus takes hard questions."),
            ("chatgpt", "ChatGPT", "Use one plan for live voice and reasoning."),
            ("claude", "Claude", "Use Claude for reasoning and keep speech on this PC.")]:
            self.card(title, hint, lambda p=plan: self.select(p))
        self.card(OWN, runs(self.found), lambda: self.select("local"))
        self.button(self.foot, "Back", self.begin, flat=True).pack(side="left")
        self.button(self.foot, "Advanced setup", self.manual, flat=True).pack(side="left")
        self.button(self.foot, "Use an API key", self.providers).pack(side="right")

    def providers(self, provider="XAI", note=""):
        self.page(2, "Connect an API key", "Billed separately. Your requests and window content go to the provider you choose.")
        provider_key = provider + "_API_KEY"
        selector = self.tk.Menubutton(self.rows, text=APIS[provider] + "    ▾", bg=PANEL, fg=LIME,
                                      font=self.font(18), padx=self.px(20), pady=self.px(14), takefocus=True)
        selector.pack(fill="x")
        items = self.tk.Menu(selector, tearoff=False, font=self.font(15))
        selector.configure(menu=items)
        for code, label in APIS.items():
            items.add_command(label=label, command=lambda c=code: self.providers(c))
        has = parts.has(provider_key)
        self.label(self.rows, f"Found {provider_key}" if has else
                   f"In Windows, choose New under User variables. Enter {provider_key} as the name and paste your key under Value. Click OK, then Find models.",
                   15, DIM, wraplength=self.px(600)).pack(anchor="w", pady=self.px(14))
        self.button(self.rows, "Open Windows variables", parts.variables).pack(anchor="w")
        self.label(self.rows, note, 14, LIME, wraplength=self.px(600)).pack(anchor="w", pady=self.px(12))
        self.button(self.foot, "Back", self.plans, flat=True).pack(side="left")
        self.button(self.foot, "Find models", lambda: self.discover(provider), True).pack(side="right")

    def discover(self, provider):
        if why := override(provider):
            return self.providers(provider, why)
        name = provider + "_API_KEY"
        token, current = credential(name)
        if not token:
            return self.providers(provider, "Check the variable in Windows. If you replaced it, restart setup in a new window.")
        self.page(2, "Finding models…", "Checking the provider’s model list. Your screen and microphone stay private.")
        answers = queue.Queue()
        def fetch():
            from configure import preset, tried, keyish
            try:
                if not current() or override(provider):
                    return answers.put(([], "address"))
                have, reason = tried(preset(provider), token=token)
                choices = [m for m in have or [] if isinstance(m, str) and m.isprintable()
                           and 0 < len(m) <= 150 and token not in m and not keyish(m)]
                answers.put((choices, reason))
            except Exception:
                answers.put(([], "address"))
        def poll():
            if answers.empty():
                return self.root.after(100, poll)
            choices, reason = answers.get()
            if not current():
                return self.providers(provider, "The key changed. Find models again.")
            if not choices or reason not in ("", "open", "unsure"):
                return self.providers(provider, "Check your key." if reason == "key" else
                                      "No models found. Check the connection or use advanced setup.")
            self.brain, self.steps, self.hard, self.voice = provider, choices[0], "", "local"
            self.checks = {name: current}
            self.offered = choices
            self.models()
        threading.Thread(target=fetch, daemon=True).start()
        poll()

    def manual(self):
        self.answer = "manual"
        self.root.destroy()

    def select(self, plan):
        self.brain, self.steps, self.hard, self.voice = profile(plan)
        self.checks = {}
        self.models()

    def models(self):
        self.page(2, "Make it yours", "Start with these defaults or choose a model for each job.")
        brain = self.brain
        fields = [("Voice", "voice", VOICES)]
        if brain in APIS:
            from tkinter import ttk
            self.label(self.rows, APIS[brain] + " reasoning model · check chat support and pricing", 15, DIM).pack(anchor="w")
            style = ttk.Style(self.root)
            style.theme_use("clam")
            style.configure("Model.TCombobox", padding=self.px(12), arrowcolor=LIME, background=PANEL, bordercolor=PANEL)
            style.map("Model.TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", LIME)],
                      selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", LIME)])
            models = ttk.Combobox(self.rows, values=self.offered, state="readonly", font=self.font(16), style="Model.TCombobox")
            models.set(self.steps)
            models.pack(fill="x", pady=self.px(12))
            models.bind("<<ComboboxSelected>>", lambda _: setattr(self, "steps", models.get()))
        elif brain != "local":
            choices = {m: parts.called(m) for m in parts.MODELS[brain]}
            fields.extend([("Everyday tasks", "steps", choices), ("Hard questions", "hard", choices)])
        for title, field, options in fields:
            row = self.tk.Frame(self.rows, bg=PANEL)
            row.pack(fill="x", pady=self.px(3))
            self.label(row, title, 16, bold=True).pack(side="left", padx=self.px(20))
            menu = self.tk.Menubutton(row, text=options[getattr(self, field)] + "    ▾", bg=PANEL, fg=LIME,
                                      activebackground=OVER, activeforeground=LIME, font=self.font(16),
                                      cursor="hand2", takefocus=True, padx=self.px(20), pady=self.px(19))
            menu.pack(side="right")
            items = self.tk.Menu(menu, tearoff=False, font=self.font(15))
            menu.configure(menu=items)
            def pick(value, f=field, m=menu, names=options):
                setattr(self, f, value)
                m.configure(text=names[value] + "    ▾")
            for value, name in options.items():
                items.add_command(label=name, command=lambda v=value, change=pick: change(v))
        self.label(self.rows, "Live voice sends audio to OpenAI. Grok reads reply text for a fee. "
                   + ("Requests and window content go to your own model. If there is more to choose, the setup window behind this one asks." if brain == "local" else
                      (NAMES | APIS)[brain] + " can receive requests and window content."), 14, DIM,
                   wraplength=self.px(620)).pack(anchor="w", pady=self.px(16))
        self.button(self.foot, "Back", (lambda: self.providers(brain)) if brain in APIS else self.plans, flat=True).pack(side="left")
        self.button(self.foot, "Next", self.without_key, True).pack(side="right")

    def without_key(self):
        """Nothing is chosen for him: one of the three has to be pressed, and the keyboard stands on the no."""
        from configure import open_microphone, preset
        if self.voice == "none":
            self.listens = ""
            return self.review()
        self.page(3, "Call it by its name?", open_microphone(self.voice, "your own model" if self.brain == "local" else parts.goes(preset(self.brain) if self.brain in APIS else dict(use=self.brain))))
        def pick(answer):
            self.listens = answer
            self.review()
        no = self.card("No, I press Ctrl+Alt+L", "The microphone is open only during a call. Settings can change that later.", lambda: pick(""))
        self.card("Yes, listen between calls", f"Say {addressed.named('Hey Terp')} while TerpPilot runs.", lambda: pick("phrase"))
        self.card("Yes, and start with Windows", "The same, and TerpPilot opens when you sign in to Windows.", lambda: pick("windows"))
        no.focus_set()
        self.button(self.foot, "Back", self.models, flat=True).pack(side="left")

    def review(self, note=""):
        names = needed(self.brain, self.voice)
        conflict = override(self.brain)
        if names:
            self.page(4, "Connect your accounts", "Sign in through each provider. TerpPilot never asks for your password.")
        else:
            self.page(4, "Review your setup", "Setup looks for your model next, and says what to do if it finds none." if self.brain == "local" else "API usage may incur charges. Your setup file stores variable names only.")
        if self.brain in APIS or self.brain == "local":
            for label, value in (*((("Reasoning", OWN),) if self.brain == "local" else (("Reasoning", APIS[self.brain]), ("Model", self.steps))), ("Voice", VOICES[self.voice]), ("Start phrase", LISTENS[self.listens])):
                row = self.tk.Frame(self.rows, bg=PANEL)
                row.pack(fill="x", pady=self.px(3))
                self.label(row, label, 15, bold=True).pack(side="left", padx=self.px(18), pady=self.px(9))
                self.label(row, value, 15, LIME, wraplength=self.px(450)).pack(side="right", padx=self.px(18))
        states = {"in": "Signed in", "missing": "Setup will offer installation. Sign in on first launch.",
                  "key": "API billing detected. Use a plan to avoid charges.", "out": "Sign in with your plan.",
                  "unfit": "This PC cannot run this provider. Choose another plan."}
        for name in names:
            row = self.tk.Frame(self.rows, bg=PANEL)
            row.pack(fill="x", pady=self.px(4))
            state = "override" if name == "claude" and conflict else self.found.get(name)
            info = self.tk.Frame(row, bg=PANEL)
            info.pack(side="left", padx=self.px(18), pady=self.px(13))
            self.label(info, NAMES[name], 17, bold=True).pack(anchor="w")
            self.label(info, states.get(state, "Check routing below." if state == "override" else "Couldn’t verify sign-in. Check again."), 14,
                       LIME if state == "in" else DIM).pack(anchor="w")
            if state not in ("in", "missing", "unfit", "override") and not self.busy and name not in self.signing:
                self.button(row, "Sign in", lambda n=name: self.check(n), True).pack(side="right", padx=self.px(12))
        if self.voice == "grok":
            if self.brain != "XAI":
                self.checks["XAI_API_KEY"] = credential("XAI_API_KEY")[1]
            have = self.checks["XAI_API_KEY"]()
            self.label(self.rows, "XAI_API_KEY found. Grok bills spoken replies separately." if have else
                       "In Windows, add XAI_API_KEY as a user variable with your Grok key, then check again.",
                       14, DIM, wraplength=self.px(600)).pack(anchor="w")
            if not have:
                self.button(self.rows, "Open Windows variables", parts.variables).pack(anchor="w")
        summary = "" if self.brain in APIS or self.brain == "local" else " · ".join([VOICES[self.voice], parts.called(self.steps), parts.called(self.hard)]) + "\nStart phrase: " + LISTENS[self.listens]
        why = conflict or problem(self.brain, self.voice, self.checks)
        self.label(self.rows, why or note or summary,
                   14, DIM, wraplength=self.px(630)).pack(anchor="w", pady=self.px(14))
        if self.busy:
            return
        self.button(self.foot, "Back", self.models if self.voice == "none" else self.without_key, flat=True).pack(side="left")
        if ready(names, self.found) and not why:
            self.button(self.foot, "Continue installation", self.finish, True).pack(side="right")
        else:
            self.button(self.foot, "Check again", self.check).pack(side="right")

    def check(self, name=None):
        if self.busy:
            return
        if name:
            try:
                proc = self.accounts.start(name)
                if not proc:
                    return self.review("Couldn’t open sign-in. Check the provider installation.")
            except OSError:
                return self.review("Couldn’t open sign-in. Check the provider installation.")
            self.signing[name] = proc
            def returned():
                if proc.poll() is None:
                    self.root.after(500, returned)
                else:
                    self.signing.pop(name, None)
                    if self.page_number == 4:
                        self.check()
            self.root.after(500, returned)
            return self.review("Finish sign-in in your browser. We'll check again when you return.")
        self.busy = True
        self.review("Checking your accounts…")
        answers = queue.Queue()
        def check():
            try:
                from configure import look
                answers.put(look(welcome=True))
            except Exception:
                answers.put({})
        def poll():
            if answers.empty():
                self.root.after(100, poll)
            else:
                self.busy = False
                self.found = answers.get()
                self.review()
        threading.Thread(target=check, daemon=True).start()
        poll()

    def finish(self):
        if not self.busy and ready(needed(self.brain, self.voice), self.found):
            if why := problem(self.brain, self.voice, self.checks):
                return self.review(why) if self.page_number else self.paste(why, self.brain)
            self.answer = self.brain, self.steps, self.hard, self.voice, self.checks, self.listens
            self.root.destroy()


def choose(found):
    try:
        import tkinter as tk
        import accounts
    except ImportError:
        return "manual"
    try:
        root = tk.Tk()
    except tk.TclError:
        return "manual"
    picker = Welcome(root, found, accounts)
    root.mainloop()
    return picker.answer
