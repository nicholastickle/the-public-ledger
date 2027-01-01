from api.v1.regulations import _map_procedure


def test_map_procedure_covers_parliament_si_procedures() -> None:
    assert _map_procedure("Made negative") == "negative"
    assert _map_procedure("Draft negative") == "negative"
    assert _map_procedure("Proposed negative statutory instrument") == "negative"
    assert _map_procedure("Draft affirmative") == "affirmative"
    assert _map_procedure("Made affirmative") == "affirmative"
    assert _map_procedure("Enhanced affirmative: Investigatory Powers Act 2016") == "super-affirmative"
    assert _map_procedure("Legislative Reform Order") == "super-affirmative"
    assert _map_procedure("Draft affirmative remedial order") == "super-affirmative"
    assert _map_procedure("Proposed draft remedial order") == "super-affirmative"
    assert _map_procedure("Published draft under European Union (Withdrawal) Act 2018 (Repealed)") == "none"
    assert _map_procedure(None) == "none"
