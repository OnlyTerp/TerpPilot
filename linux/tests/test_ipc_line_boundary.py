from unittest.mock import Mock

import pytest

from terp.ipc import lines


@pytest.mark.parametrize("chunks", [(b"12345\n",), (b"1234", b"5\n"), (b"12345", b"\n")])
def test_line_limit_is_independent_of_recv_boundaries(chunks):
    sock = Mock()
    sock.recv.side_effect = [*chunks, b""]
    with pytest.raises(ValueError, match="too long"):
        list(lines(sock, 1, most=4))


def test_each_complete_line_has_its_own_limit():
    sock = Mock()
    sock.recv.side_effect = [b"1234\nabcd", b"\n", b""]
    assert list(lines(sock, 1, most=4)) == [b"1234", b"abcd"]
