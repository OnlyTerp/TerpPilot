# Give a built-in part more than one way to ask

Use this for a **closed choice**: the answer is the same step every time, such as listing headings. A file name, recipient, amount, account, or words to type are not synonyms. Keep those in the part that reads the original request. Never turn a paraphrase into permission to send, delete, pay, publish, or close without saving.

1. Start with the part's `quick` result in a real target context. Pick one short example that already works. In `src/quickchoices.py`, put a `Choice` in `WEB` for a browser-only command or `GENERAL` for one that works everywhere. For example, the shape of the headings choice is:

   ```python
   Choice('headings', dict(do='headings', kind='heading', act='list', aloud=True, more=True),
          'list the headings', ask=r'list|show|read', ignore='the all')
   ```

   The first argument is the owner. The dictionary is the expected step, not a command to execute. The first example goes to that owner for a live check. `ask` groups equivalent expressions. Ignore only words that cannot change the target or effect: “read all the headings” fits, “read the second heading” must not. For a specific foreground, follow the scoped `Meaning` examples in `src/workwords.py` and register the scope and owner in `src/daywords.py`.
2. Let an open question or a list the user just heard keep its answer. Delegate references to `pointing.quick`. If two meanings fit, an extra instruction remains, or the owner cannot confirm the step, defer the whole request. Don't split it at the first “and”.
3. Add a positive example and its expected key to `NEIGHBOURS` and `KEYS` in `lab/wordsense_test.py`. Add unsafe near misses to `guard`. Test the returned step with the actual owner, and show that the same words don't act on a wrong target. Run `python lab/wordsense_test.py`, `python lab/quick_order_test.py`, and the part's focused tests. The pair test must pass in both orders. Hold back fresh paraphrases for scoring; report correct, deferred and wrong separately. A wrong action isn't a successful match.
