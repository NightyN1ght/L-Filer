from l_filer.core.ordering import move_id, normalize, sort_ids


def test_sort_follows_saved_order():
    assert sort_ids(["a", "b", "c"], ["c", "a", "b"], set()) == ["c", "a", "b"]


def test_pinned_modules_come_first():
    assert sort_ids(["a", "b", "c"], ["c", "a", "b"], {"b"}) == ["b", "c", "a"]


def test_unknown_modules_go_last_alphabetically():
    assert sort_ids(["z", "a", "m"], ["m"], set()) == ["m", "a", "z"]


def test_normalize_keeps_relative_order_but_pins_first():
    assert normalize(["a", "b", "c", "d"], {"c", "d"}) == ["c", "d", "a", "b"]


def test_move_stays_inside_its_group():
    assert move_id(["p", "a", "b"], "b", -1, {"p"}) == ["p", "b", "a"]
    assert move_id(["p", "a", "b"], "a", -1, {"p"}) == ["p", "a", "b"]  # déjà premier du groupe
    assert move_id(["p", "q", "a"], "q", -1, {"p", "q"}) == ["q", "p", "a"]
    assert move_id(["a", "b"], "b", 1, set()) == ["a", "b"]  # déjà dernier