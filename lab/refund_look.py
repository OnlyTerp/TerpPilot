"""The card before a refund, in the real bar. python lab/aside.py lab/refund_look.py"""
from here import LAB, ROOT, SCRATCH
import os, subprocess, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import app, app_test, bar_test, effects, stage
OUT = Path(SCRATCH) / "refund"
OUT.mkdir(parents=True, exist_ok=True)
server = app.Server(port=app_test.port(47690), logs=OUT / "calls"); server.run()
p = stage.shell(server.port, server.key, OUT / "shell.json", "--show-in-captures=1", "--test", "--force-device-scale-factor=1.5")
edit = lambda label, value: dict(role="Edit", label=label, value=value)
button = dict(role="Button", label="Refund customer")
try:
    end = time.time() + 15
    while not (getattr(server, "windows", None) and server.socket) and time.time() < end: time.sleep(.02)
    server.push(t="ready", learned=9); bar_test.ask(server, window="capsule", js="pc=pc||{};mood='listening';1")
    card = effects.card('Refund customer: "R610"', button, [edit("Amount", "€74.10"), edit("Return number", "R610"), button], "Order #4187", "", "Order total: €99.00", False, "click", "Refund customer")
    server.push(t="job", text="Refund everything that came back"); server.push(**({k: v for k, v in card.items() if v} | dict(t="hold", item="", who="")))
    time.sleep(1.2); bar_test.ask(server, window="capsule", picture=str(OUT / "card.png"))
finally:
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
os._exit(0)
