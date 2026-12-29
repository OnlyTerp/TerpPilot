"""Public sites as they are: is a step refused though nobody changed anything it is about? Only the check runs, nothing is pressed. sites.py STEPS"""
import sys, time, random, collections, statistics
from apps import CHROME, DRIVER, Hands, OUT, find, page, subprocess
from cdp import Tab
import stepfresh
N = int(sys.argv[1]); random.seed(7)
SITES = ['https://en.wikipedia.org/wiki/Main_Page', 'https://news.ycombinator.com/', 'https://github.com/python/cpython', 'https://www.bbc.com/news', 'https://www.theguardian.com/international', 'https://www.youtube.com/watch?v=jNQXAC9IVRw', 'https://stackoverflow.com/questions', 'https://www.reddit.com/r/python/', 'https://time.is/', 'https://finance.yahoo.com/quote/AAPL/', 'https://www.coingecko.com/', 'https://edition.cnn.com/', 'https://www.timeanddate.com/worldclock/', 'https://www.amazon.com/s?k=usb+cable']
subprocess.Popen([CHROME, f'--user-data-dir={OUT}/chrome{time.time():.0f}', '--force-renderer-accessibility', '--remote-debugging-port=9333', '--no-first-run', '--no-default-browser-check', '--start-maximized', 'about:blank'])
time.sleep(4); tab = Tab(); h = Hands('sites', driver=DRIVER)
hwnd, pid = find('Google Chrome'); total, refused, ms = collections.Counter(), collections.Counter(), collections.defaultdict(list)
for site in SITES:
    try: tab.go(site)
    except Exception as e: print('SKIP', site, repr(e)[:90]); continue
    time.sleep(6); name = site.split('/')[2]
    for i in range(N):
        try: w = page.Page(h, pid, hwnd).read()
        except Exception as e: print('unread', name, repr(e)[:90]); continue
        rows = [r for r in w.rows.values() if r.get('web') and r['role'] in ('Button', 'Hyperlink', 'CheckBox', 'Edit', 'TabItem') and r['enabled']]
        if not rows: continue
        r = random.choice(rows); wait = random.uniform(.3, 1.5); time.sleep(wait)            # as long as a model takes
        for full in (False, True):
            s = None; t = time.perf_counter()
            try: s = stepfresh.Step(w, dict(do='click', id=r['id']), full=full); s.verify(); out = 'passed'
            except stepfresh.Stale as e: out = 'refused'
            except Exception as e: out = 'ERROR ' + repr(e)[:100]
            took = (time.perf_counter() - t) * 1000; ms[full].append(took); total[name, full] += 1
            if out != 'passed':
                refused[name, full] += 1; now = w.rows.get(r['id'])
                print(name, 'full' if full else 'ordinary', out, repr(r['label'][:50]), 'now', now and repr(now['label'][:50]), [x[1][:40] for x in (s.words if s else [])][:5], [x[1][:40] for x in (s.group(w, now) if s and now else [])][:5], [x['label'][:40] for x in stepfresh.beside(s.row, s.then.body)] if s else '', [(a, b) for a, b in zip(s.words, s.group(w, now) if now else []) if a != b][:3] if s else '', flush=True)
print('TALLY')
for k in sorted(total): print(k, 'refused', refused[k], 'of', total[k])
for f in (False, True): print('full' if f else 'ordinary', 'refused', sum(v for k, v in refused.items() if k[1] == f), 'of', sum(v for k, v in total.items() if k[1] == f), 'median ms', round(statistics.median(ms[f]), 1), 'p95', round(sorted(ms[f])[int(.95 * len(ms[f]))], 1))
h.close()
