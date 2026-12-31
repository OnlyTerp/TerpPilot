"""The last look before a message leaves for another program.

Whoever asks for a message may hand down a "cancelled" question with a flight on it, see recall.py. The question is wrapped several times on its way to the
program that sends, so carry() hands the flight on, and last_look() is asked directly before the write. After that the message is out."""


class Undecided(Exception):
    """He has said something, and what it does to this message is not known yet: listen() once more, and ask again."""


def carry(check, source):
    """check is asked instead of source from here on, about the same message."""
    if flight := getattr(source, "flight", None):
        check.flight = flight
    return check


def listen(cancelled):
    """If he is saying something at this moment, his words come first. Never call this while holding a lock."""
    if flight := getattr(cancelled, "flight", None):
        flight.listen(cancelled)


def last_look(cancelled):
    """True: it must not go out. Otherwise it counts as gone from here on. If he is saying something, his words come first, so never call this while holding a lock."""
    while not (cancelled and cancelled()):
        listen(cancelled)
        try:
            return held(cancelled)
        except Undecided:
            pass
    return True


def held(cancelled, turn=None):
    """The same for whoever holds a lock: raises Undecided instead of waiting for his words. turn: what the program calls it."""
    flight = getattr(cancelled, "flight", None)
    if not flight:
        return False
    if turn:
        flight.turn = turn
    if (goes := flight.leave()) is None:
        raise Undecided
    return not goes


def kept(cancelled):
    """He took it back while it still waited here."""
    flight = getattr(cancelled, "flight", None)
    return bool(flight and flight.withdrawn)


def waits(cancelled, withdraw):
    """The flight stays recallable. Remove its saved copy even if it is not at the front."""
    if flight := getattr(cancelled, "flight", None):
        with flight.lock:
            if not flight.withdrawn:
                flight.waits = withdraw
                return
        withdraw()


def join(cancelled, first, text):
    """This message goes out as the end of another one that still waits here. From now on they are one."""
    flight, whole = getattr(cancelled, "flight", None), getattr(first, "flight", None)
    if flight and whole:
        whole.body, flight.along = f"{whole.body} {text}", whole


def wanted_back(cancelled):
    """He took it back after the last look. Only of use where a message can still be fetched back."""
    flight = getattr(cancelled, "flight", None)
    return bool(flight and flight.late)


def came_back(cancelled):
    """It was fetched back for certain."""
    if flight := getattr(cancelled, "flight", None):
        flight.came_back()
