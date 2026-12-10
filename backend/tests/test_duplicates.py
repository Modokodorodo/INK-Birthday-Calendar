from app.duplicates import Candidate, duplicate_groups, match_reason, normalize_name, similar_to


def c(id, name, m=1, d=1):
    return Candidate(id, name, m, d)


def test_normalize_ignores_case_accents_spaces_and_punctuation():
    assert normalize_name("Opa Jan") == normalize_name("opajan")
    assert normalize_name("Zoë  De-Smet") == normalize_name("zoe desmet")


def test_same_name_matches_regardless_of_birthday():
    assert match_reason(c(1, "Opajan", 12, 24), c(2, "Opa Jan", 3, 3)) == "Zelfde naam"


def test_similar_name_only_matches_on_same_birthday():
    assert match_reason(c(1, "Jef Peters", 5, 1), c(2, "Jef Peeters", 5, 1)) is not None
    assert match_reason(c(1, "Jef Peters", 5, 1), c(2, "Jef Peeters", 5, 2)) is None


def test_different_people_sharing_a_birthday_do_not_match():
    # Twins / same-day birthdays are common and are not duplicates.
    assert match_reason(c(1, "Lander De Boeck", 9, 6), c(2, "Marthe De Boeck", 9, 6)) is None
    assert match_reason(c(1, "Ilse Delait", 12, 24), c(2, "Opajan", 12, 24)) is None


def test_similar_to_excludes_the_person_itself():
    people = [c(1, "Wout Delait"), c(2, "Michiel Delait")]
    assert similar_to(c(1, "wout delait"), people) == []
    assert [p.id for p, _ in similar_to(c(None, "wout delait"), people)] == [1]


def test_groups_are_transitive_and_reasoned():
    people = [c(1, "Opajan"), c(2, "Opa Jan"), c(3, "Opa-jan"), c(4, "Ilse")]
    groups = duplicate_groups(people)
    assert len(groups) == 1
    reason, members = groups[0]
    assert reason == "Zelfde naam"
    assert {m.id for m in members} == {1, 2, 3}

