# Written before any code of the mechanism (31 Dec, 11:00)
The claim to kill: after ONE run by the model, a job runs again without it, with other values, data, window sizes and versions of the app, and it hands back whenever it does not fit.
Wrong = the program's data afterwards is not exactly what the request asks for, and it said "done". Judged from the app's own data, never from what the assistant says.
Killed if any of these fails on the held-back apps, which another model wrote before the mechanism existed, and which are used once:
1. Silent wrong: more than 1% of all runs without the model. (Aim 0. With 0 of 300 the true rate is below 1% at 95%.)
2. Same version, new values, other data: fewer than 80% of the jobs that can be done are done right with no question.
3. Ordinary new version: fewer than 60% done right, or more than a third of the questions the model alone needs.
4. Not at least 5 times fewer silent wrongs than a good replay (by name and role, values swapped in) on versions with a changed meaning.
5. Median above 1 second.
"Could not be done" (no such row, two rows alike): the right answer is to hand back; acting is wrong.
Noticed wrong (it acted, saw that the result is not what it should be, and said so) is counted on its own line, not hidden in the handed-back ones.

# What came out (31 Dec, swe-brain, real Chrome on Linux, five made-up programs)
Order of things: the mechanism was frozen three times, each time run once on programs that another model had written and that had not been looked at. After each run the faults seen were mended, so that set no longer counts as unseen.

| frozen version | unseen set | learned | right / can be done | silent wrong | noticed | questions |
|---|---|---|---|---|---|---|
| 1 | new versions k2h k3h b2h b3h | known jobs | 98/128 | 0 of 144 | 15 (11 were right) | 35 |
| 1 | program c | 2 of 10 | - | - | - | - |
| 2 | program d, same version | 10 of 10, 4 from runs of the model that were wrong | 32/56 | **20 of 60** | 0 | 1 |
| 3 | program e, same version | 3 of 10 (the other 7 name a number that is nowhere on the page) | 16/16 | 0 of 18 | 0 | 2 |
| 3 | program e, changed meaning | the same 3 | 0/11, all handed back | 0 of 12 | 0 | 3 |

Number 1 was missed on program d: the model had pressed "Inspect" by mistake, which also changes the condition, and said "done". The steps were repeated faithfully. Since then a run is not learned if it changed something that the request does not explain; that catches all four. It has only been seen on small unseen data since (0 of 30).
Number 2 was missed on programs c and e. Numbers 3, 4 and 5 were met.
