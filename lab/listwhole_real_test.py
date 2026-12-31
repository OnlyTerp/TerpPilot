"""Lines in another order in real boxes: the writing is broken off on purpose, and there is always the old text or the new one. The lists are those of listwhole_test.py.

    python lab/aside.py lab/listwhole_real_test.py [writer] [notepad] [web]
"""
import testpc

testpc.only()                               # it opens real programs: never on a PC that somebody uses
import listwhole_test

if __name__ == "__main__": listwhole_test.run("notepad", "web", "writer")
