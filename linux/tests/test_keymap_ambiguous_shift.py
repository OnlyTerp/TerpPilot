import pytest

from terp.core import Trouble
from terp.hands.keymap import Keymap


def test_same_physical_key_can_need_different_modifiers():
    try:
        keys = Keymap.named("us,fr")
    except Trouble:
        pytest.skip("requires US and French XKB layouts")
    keys.sure = False
    with pytest.raises(Trouble, match="layout"):
        keys.code("1")
    assert keys.code("c") == 46
    keys.sure = True
    keys.use(1)
    assert keys.code("1") == 2
    assert keys.needs("1") == (42,)
