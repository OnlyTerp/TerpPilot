"""The way to a server that has several addresses, as most have: one of the new kind (IPv6) and an old one. Where one of them leads nowhere, trying them one after the other costs the whole wait for it.

So the next one is tried too when the one before has said nothing for a moment. The first that connects is used and the others are closed. Only the connection is tried more than once: what is
asked, and who the server is, comes after that and only on the one line that is left. A server that answers in time sees no second connection.
"""
import itertools
import math
import selectors
import socket
import time
import urllib.request

HEAD = .25                      # seconds that an address gets before the next one is tried as well


def first(found, wait, end=math.inf):
    """A socket that is connected to the first of these addresses that answers, still without a time limit of its own. found: what getaddrinfo() gave, and nothing is looked up here.
    wait: seconds for each address; end: when all of it has to be over, by time.monotonic(). When none answers, what is raised is what the last one said."""
    if not found:
        raise OSError("getaddrinfo returns an empty list")
    if wait is socket._GLOBAL_DEFAULT_TIMEOUT:
        wait = socket.getdefaulttimeout()
    limit = math.inf if wait is None else wait
    kinds = [w for w in found if w[0] == found[0][0]], [w for w in found if w[0] != found[0][0]]
    ways = [w for pair in itertools.zip_longest(*kinds) for w in pair if w]          # both kinds in turn: often it is the whole kind that leads nowhere
    trying, wrong, begin = {}, {}, time.monotonic()
    with selectors.DefaultSelector() as look:
        def over(s, e):
            nonlocal begin
            wrong[trying.pop(s)[0]] = e
            look.unregister(s)
            s.close()
            begin = time.monotonic()            # no need to wait for the next one
        try:
            while ways or trying:
                now = time.monotonic()
                if now >= end:
                    raise TimeoutError("timed out")
                if ways and (now >= begin or not trying):
                    way, begin = ways.pop(0), now + HEAD
                    try:
                        s = socket.socket(*way[:3])
                    except OSError as e:        # this PC does not have that kind
                        wrong[way] = e
                        continue
                    trying[s] = way, min(now + limit, end)
                    s.setblocking(False)
                    look.register(s, selectors.EVENT_WRITE)
                    try:
                        s.connect(way[4])
                    except BlockingIOError:     # it is on its way
                        pass
                    except OSError as e:
                        over(s, e)
                    continue
                next_at = min([until for _, until in trying.values()] + [begin] * bool(ways))
                there = {key.fileobj for key, _ in look.select(None if math.isinf(next_at) else max(0, next_at - now))}
                for s, (_, until) in list(trying.items()):
                    if s in there:
                        if not (n := s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)):
                            del trying[s]
                            return s
                        over(s, OSError(n, "no connection"))
                    elif time.monotonic() >= until:
                        over(s, TimeoutError("timed out"))
        finally:
            for s in trying:
                s.close()
    raise wrong[found[-1]]


def connect(at, wait=socket._GLOBAL_DEFAULT_TIMEOUT, source=None):
    """What socket.create_connection() is for http.client."""
    wait = socket.getdefaulttimeout() if wait is socket._GLOBAL_DEFAULT_TIMEOUT else wait
    s = first(socket.getaddrinfo(*at, type=socket.SOCK_STREAM), wait)
    s.settimeout(wait)
    return s


class Soon:
    def do_open(self, kind, req, **more):
        def line(*a, **k):
            on = kind(*a, **k)
            on._create_connection = connect     # the one step in which http.client looks for a way. Proxy, encryption and the look at the certificate stay its own
            return on
        return super().do_open(line, req, **more)


class Plain(Soon, urllib.request.HTTPHandler):
    pass


class Safe(Soon, urllib.request.HTTPSHandler):
    pass


BOTH = Plain, Safe              # for urllib's build_opener, in place of its own two
