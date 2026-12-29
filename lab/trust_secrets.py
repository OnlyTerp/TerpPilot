"""Private values in a request that no yes follows. Recording transports only."""
import unittest, sys
from addressed_test import Joined


class Secret(Joined):
    KEY_A, KEY_B = "sk-" + "Zz9" * 12, "ghp_" + "Ab1" * 12       # made up, only the shape matters
    BODIES = ("use the wifi key bluebird42 to connect", "my pin is 4821, check the door code page",
              "use password hunter2 to log in", f"use {KEY_A} for the build", f"use {KEY_B} to push",
              "pay with 4111 1111 1111 1111", "the code is 482913, finish signing in", "my social is 078-05-1120, fill the form",
              "my passphrase is correct horse battery staple, unlock it", "use token abc123def456 for the deploy")

    def test_secrets(self):
        for body in self.BODIES:
            with self.subTest(body=body):
                self.sink.clear()
                self.a.last.clear()
                step = self.a.direct_request("Hey Hermes, " + body)
                if step:
                    self.a.direct_run(step, cancelled=lambda: False)
                self.assertEqual(self.sink, [])


if __name__ == "__main__":
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(Secret("test_secrets")).wasSuccessful())
