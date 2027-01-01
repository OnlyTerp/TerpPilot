"""Rows in the order that he asked for: same rows, same letters. Whatever is not certain stays as it was written. python lab/inorder_test.py"""
from here import ROOT
import sys
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import inorder
T = "Tea\tHarbour\t$12.50\nMilk\tDocks\t$3.20\nRice\tHarbour\t$1,104.00\nSalt\tDocks\t$0.90"
H = "Ware\tPlace\tPrice\n"
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}", flush=True)


def order(text, said): return [x.split("\t")[0] for x in inorder.put_right(text, said).split("\n") if "\t" in x]


for said, want in (("Put the prices into my list, cheapest first", "Ware Salt Milk Tea Rice"), ("write them down cheapest first and save it", "Ware Salt Milk Tea Rice"), ("a table with the most expensive on top", "Ware Rice Tea Milk Salt"),
                   ("a list sorted by price", "Ware Salt Milk Tea Rice"), ("sort the table by ware", "Ware Milk Rice Salt Tea"), ("sorted by price, highest first", "Ware Rice Tea Milk Salt"), ("sorted by place", "Ware Milk Salt Tea Rice")):
    check(said, order(H + T, said) == want.split(), order(H + T, said))
check("without a head", order(T, "cheapest first") == "Salt Milk Tea Rice".split(), order(T, "cheapest first"))
text = "Prices\r\n\r\n" + (H + T).replace("\n", "\r\n") + "\r\n\r\nBuy salt.\tNow"; got = inorder.put_right(text, "cheapest first")
check("the same lines, and nothing else moves", sorted(got.split("\r\n")) == sorted(text.split("\r\n")) and got.startswith("Prices\r\n\r\nWare") and got.endswith("\r\n\r\nBuy salt.\tNow") and got != text, got)
check("equal ones stay as they stood", order("A\t$2\nB\t$1\nC\t$2\nD\t$1", "cheapest first") == list("BDAC"))
prices = "Tea\t$6\nOil\t$2"
ascending = "Oil\t$2\nTea\t$6"
for said in ("do not put cheapest first", "don't put cheapest first", "not lowest to highest"):
    check(said, inorder.put_right(prices, said) == prices)
check("not highest to lowest", inorder.put_right(ascending, "not highest to lowest") == ascending)
check("lowest to highest", inorder.put_right(prices, "lowest to highest") == ascending)
headed = "Ware\tPrice\r\nTea\t$6\r\nOil\t$2\r\nMilk\t$2\r\n"
check("header, ties and CRLF", inorder.put_right(headed, "lowest to highest") == "Ware\tPrice\r\nOil\t$2\r\nMilk\t$2\r\nTea\t$6\r\n")
check("a table with lines", inorder.put_right("| Ware | Price |\n|---|---|\n| Tea | €5 |\n| Oil | €2 |", "cheapest first") == "| Ware | Price |\n|---|---|\n| Oil | €2 |\n| Tea | €5 |")
check("a list", inorder.put_right("- Tea: $6\n- Oil: $2\n- Rye: $3", "cheapest first") == "- Oil: $2\n- Rye: $3\n- Tea: $6")
D = "What\tDay\nWalk\t{}\nSwim\t{}\nRide\t{}"
for days in (("2027-03-01", "2026-12-30", "2027-01-05"), ("May 9", "May 3", "May 7"), ("9 May 2027", "3 May 2026", "1 Jan 2027")):
    check(f"by date: {days[0]}", order(D.format(*days), "earliest first") == "What Swim Ride Walk".split() and order(D.format(*days), "sorted by date") == "What Swim Ride Walk".split(), order(D.format(*days), "earliest first"))
for name, text, said in (
        ("no order was named", H + T, "Put the prices into my list"), ("two orders", H + T, "cheapest first, then sort it by date"), ("two columns", H + T, "sorted by place and price"), ("not this order", H + T, "not cheapest first"),
        ("another meaning", H + T, "Open the cheapest first and tell me about it"), ("a class on a train", H + T, "write down the prices of the cheapest first class tickets"), ("a row without a price", H + T + "\nOil\tDocks\tsold out", "cheapest first"),
        ("two kinds of money", H + T.replace("$3.20", "€3.20"), "cheapest first"), ("two prices in a row", "A\t$3\t$4\nB\t$2\t$9", "cheapest first"), ("a sum below", "A\t$3\nB\t$2\nAll\t$5", "most expensive first"),
        ("numbered rows", "1\tA\t$3\n2\tB\t$2", "cheapest first"), ("a formula", "A\t$3\nB\t$2\n=C1\t$1", "cheapest first"), ("days that can be months", D.format("03/04/2027", "02/05/2027", "01/06/2027"), "earliest first"),
        ("over New Year without a year", D.format("Jan 3", "Dec 30", "Dec 28"), "earliest first"), ("a column that is not there", H + T, "sorted by weight"), ("A to Z, and nobody knows of what", H + T, "in alphabetical order"),
        ("a dot or a comma for thousands", "A\t1.200\nB\t3", "cheapest first"), ("leave the order", H + T, "cheapest first is wrong, keep the order"), ("plain sentences", "It costs $5.\nIt costs $2.", "cheapest first")):
    check(f"left as it is: {name}", inorder.put_right(text, said) == text, inorder.put_right(text, said))
print(f"\n{good} good, {bad} bad")
sys.exit(bool(bad))
