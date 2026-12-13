from referee.players import parse
from referee.match import schedule
from referee.mame import A, B, LEFT, UP
from referee.jaws_facts import facts


def test_parse_good():
    b, why, err = parse('{"buttons": ["B", "left"], "why": "shoot"}')
    assert b == ["left", "b"] and why == "shoot" and not err


def test_parse_bad():
    assert parse('{"buttons": ["start"], "why": ""}')[2]
    assert parse('nothing')[2]


def test_schedule_taps_fire():
    plan = schedule(["up", "b"], 12)
    assert all(p & UP for p in plan)
    assert [bool(p & B) for p in plan[:6]] == [True, True, False, False, False, False]
    assert not any(p & A for p in plan)


def test_facts():
    ram = bytearray(2048)
    ram[0x380:0x386] = bytes([0, 0, 0, 1, 1, 7]); ram[0x387] = 2; ram[0x5B5] = 0xEA
    f = facts(bytes(ram))
    assert f == {"score": 1170, "lives": 2, "scene": "dive", "out": False}
