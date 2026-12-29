"""The last look before a message leaves for another program.

Whoever asks for a message may hand down a "cancelled" question with a flight on it, see recall.py. The question is wrapped several times on its way to the
program that sends, so carry() hands the flight on, and last_look() is asked directly before the write. After that the message is out."""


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
    """True: it must not go out. Otherwise it counts as gone from here on."""
    return bool(cancelled and cancelled()) or held(cancelled)


def held(cancelled, turn=None):
    """The same without asking whether its request is still at work, for a message that leaves after its request is done. turn: what the program calls it."""
    flight = getattr(cancelled, "flight", None)
    if flight and turn:
        flight.turn = turn
    return bool(flight and not flight.leave())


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
