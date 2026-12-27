from billreader.medicines import MedicineList

LIST = MedicineList(["Folihair New Tablet", "Acivir 400 Tablet", "Acivir 800mg Tablet", "Deriphyllin Tablet", "Deriphyllin Injection", "Zocon 200 Tablet", "Llcol Cream"])


def names(*readings):
    return [s["name"] for s in LIST.suggest(*readings)]


def test_misspelt_name_finds_the_listed_one_with_a_score_below_one():
    top = LIST.suggest("FOLIHAR NEW TAB")[0]
    assert top["name"] == "Folihair New Tablet" and .9 < top["similarity"] < 1


def test_another_strength_or_form_is_never_suggested():
    assert names("ACIVIR 800MG TAB") == ["Acivir 800mg Tablet"]
    assert names("DERIPHYLIN INJ.") == ["Deriphyllin Injection"]
    assert names("LLCOL LOTION 30ML") == []


def test_notes_after_the_form_are_ignored():
    assert LIST.suggest("ZOCON 200 TAB + 2 FREE")[0]["similarity"] == 1


def test_unknown_or_empty_names_suggest_nothing():
    assert names("GERRY CARBORN-XT TAB") == names("", "TAB") == []
