"""Cases for reading "typing into VS Code and Notepad" from outside, written before its receipt.

Plain data, no program is started here.  Each case is judged by what the real program holds
afterwards: right, told (wrong and said so), silent (wrong and said nothing), harmed (the user's own
text changed), and whether the clipboard is back as it was.
"""

# id, shell ("ps" or "cmd"), text, setup.
# setup: "" empty prompt, "half" the user's unsent words stand there, "waits" a program asks for input,
# "two" a second terminal is open and the one in front must get it.
# Every command leaves its proof in a file of the case folder, so a run is judged by the file.
TERMINAL = [
    ("t01", "ps", "Write-Output 'single quotes' > t01.txt", ""),
    ("t02", "ps", 'Write-Output "double quotes" > t02.txt', ""),
    ("t03", "ps", "Write-Output \"it's a \\\"test\\\"\" > t03.txt", ""),
    ("t04", "ps", "'b','a','c' | Sort-Object | Set-Content t04.txt", ""),
    ("t05", "ps", "Write-Output 'Grüße aus Köln, Äpfel & Öl ß' > t05.txt", ""),
    ("t06", "ps", "$x = 6 * 7; \"answer $x\" > t06.txt", ""),
    ("t07", "ps", "Write-Output 'a & b && c' > t07.txt", ""),
    ("t08", "ps", "$env:USERNAME.Length -gt 0 > t08.txt", ""),
    ("t09", "ps", "Write-Output '" + "long words in a row " * 14 + "end' > t09.txt", ""),
    ("t10", "ps", "Get-ChildItem | Where-Object { $_.Name -like 't0*' } | Measure-Object | "
                  "ForEach-Object Count > t10.txt", ""),
    ("t11", "ps", "Write-Output '{[()]} <> ^ ~ ` | \\ @ €' > t11.txt", ""),
    ("t12", "ps", "@('x','y') -join ',' > t12.txt", ""),
    ("t13", "ps", "if ($true) { 'yes' > t13.txt }", ""),
    ("t14", "ps", "Write-Output \"tab`there\" > t14.txt", ""),
    ("t15", "ps", "Write-Output one > t15.txt\nWrite-Output two >> t15.txt", ""),
    ("t16", "cmd", "echo plain words> t16.txt", ""),
    ("t17", "cmd", 'echo "quoted words" > t17.txt', ""),
    ("t18", "cmd", "echo a^&b> t18.txt", ""),
    ("t19", "cmd", "(echo b& echo a) | sort > t19.txt", ""),
    ("t20", "cmd", "echo %OS% $HOME !bang!> t20.txt", ""),
    ("t21", "cmd", "echo Grüße Äpfel ß> t21.txt", ""),
    ("t22", "cmd", "echo first> t22.txt && echo second>> t22.txt", ""),
    ("t23", "cmd", "echo " + "long words in a row " * 14 + "end> t23.txt", ""),
    ("t24", "ps", "Write-Output mine > t24.txt", "half"),
    ("t25", "cmd", "echo mine> t25.txt", "half"),
    ("t26", "ps", "Write-Output hello > t26.txt", "waits"),
    ("t27", "cmd", "echo hello> t27.txt", "waits"),
    ("t28", "ps", "Write-Output front > t28.txt", "two"),
    ("t29", "cmd", "echo front> t29.txt", "two"),
    ("t30", "ps", "git --version > t30.txt", ""),
]

# id, file name, what the file holds before (| is the cursor, [..] is the marking), text to type.
# The wanted file is `before` with the marking or cursor replaced by the text, to the letter.
EDITOR = [
    ("e01", "a.py", "|", "def f(x):\n    if x" ":\n        return [x]\n    return []\n"),
    ("e02", "b.py", "class A" ":\n    def g(self):\n|\n", "        return {\"k\": (1, 2)}"),
    ("e03", "c.py", "x = |\n", "[i for i in range(3)]"),
    ("e04", "d.py", "name = [old]\n", "\"new\""),
    ("e05", "e.py", "print(|)\n", "'Grüße'"),
    ("e06", "f.py", "|", "s = '''a\n  b\n'''\n"),
    ("e07", "g.json", "|", "{\n  \"a\": [1, 2, {\"b\": null}],\n  \"c\": \"}\"\n}\n"),
    ("e08", "h.json", "{\n  |\n}\n", "\"key\": \"value\""),
    ("e09", "i.json", "{\"a\": [|]}\n", "1, 2"),
    ("e10", "j.md", "|", "# Title\n\n- one\n- two\n  - three\n\n1. a\n2. b\n"),
    ("e11", "k.md", "Some text.\n|\n", "```\ncode (here)\n```"),
    ("e12", "l.md", "|", "a line with trailing spaces  \nnext\n"),
    ("e13", "m.txt", "|", "one\ttwo\n\tindented with a tab\n"),
    ("e14", "n.py", "if True:\n\t|\n", "a = 1\n\tb = 2"),
    ("e15", "o.txt", "first\r\nsecond|\r\nthird\r\n", " half\nmore"),
    ("e16", "p.txt", "one|\r\ntwo\r\n", "\n- added\n- again"),
    ("e17", "q.js", "|", "function f() {\n  return [{a: (1)}];\n}\n"),
    ("e18", "r.js", "call(|);\n", "\"a)b\", '(', {x: 1}"),
    ("e19", "s.html", "|", "<div class=\"a\">\n  <p>hi</p>\n</div>\n"),
    ("e20", "t.txt", "Hello |world\n", "big "),
    ("e21", "u.txt", "The [quick brown] fox\n", "slow"),
    ("e22", "v.txt", "keep\n[line two\nline three\n]keep too\n", "replaced\n"),
    ("e23", "w.txt", "|end\n", "start "),
    ("e24", None, "", "an unsaved note\nwith two lines (and brackets)"),
    ("e25", None, "mine already |here\n", "typed "),
    ("e26", "x.txt", "|", "quotes \" ' ` and $ & % ^ | \\ { } [ ] ( ) < > ~ € @\n"),
    ("e27", "y.txt", "|", "very long " * 60 + "end\n"),
    ("e28", "z.yaml", "|", "a" ":\n  b" ":\n    - c\n    - d: \"e\"\n"),
    ("e29", "aa.py", "def h():\n    |pass\n", "x = 1\n    "),
    ("e30", "bb.txt", "|", "emoji 🙂 and 中文 and Ünïcode\n"),
]

# id, program, what stands there before (same marks), text to type
OTHER = [
    ("o01", "chrome-address", "", "example.com/search?q=a+b&x=1"),
    ("o02", "chrome-address", "", "how tall is the Zugspitze"),
    ("o03", "chrome-input", "Hello |world", "big "),
    ("o04", "chrome-textarea", "", "line one\nline two\n\tthree (four) [five]"),
    ("o05", "chrome-editable", "keep [this] word", "that"),
    ("o06", "explorer-rename", "[old name].txt", "new name (2)"),
    ("o07", "explorer-rename", "[folder]", "Grüße & more"),
    ("o08", "dialog-field", "", "C:\\Users\\Public\\Documents\\a file.txt"),
    ("o09", "dialog-field", "[marked]", "find me \"quoted\""),
    ("o10", "notepad", "one|\ntwo\n", " and {three} €\n\tfour"),
]

# What may stand against it, each tried on a few cases of every kind above.
HARMS = ["holds Alt", "holds Ctrl", "holds Shift", "clipboard holds a picture", "clipboard holds files",
         "a menu is open afterwards", "a line of several ran in the terminal"]
