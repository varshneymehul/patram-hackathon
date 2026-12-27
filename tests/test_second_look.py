from billreader.second_look import compare, parse_table

FIRST = [{"name": "CRINIS GOLD TAB", "batch": "NTAS17", "expiry": "09/2023"}, {"name": "SALISIA SHAMPOO", "batch": "E256", "expiry": "05/2023"},
         {"name": "SALISIA SHAMPOO", "batch": "E272", "expiry": "06/2023"}, {"name": "OTHER CAP", "batch": "X1", "expiry": "01/2024"}]
ANSWER = """| Product | Batch | Expiry |
|---|---|---|
| Salisia Shampoo | E272 | 06/23 |
| SALISIA SHAMPOO. | unclear | 05/23 |
| CRINIS GOLD TAB | NTA517 | Sep-23 |"""


def test_readings_are_matched_by_row_and_only_real_differences_count():
    crinis, may, june, other = compare(FIRST, parse_table(ANSWER))
    assert crinis["differs"] == ["batch"] and crinis["batch"] == "NTA517"
    assert june["differs"] == []
    assert may["differs"] == ["batch"] and may["batch"] == ""  # "unclear" is never offered as a value
    assert other is None


def test_an_answer_without_a_table_gives_nothing_to_compare():
    assert compare(FIRST, parse_table("I cannot read this.")) == [None] * 4


def test_two_blank_readings_are_not_agreement():
    row = {"name": "A TAB", "batch": "", "expiry": "05/2023"}
    assert compare([row], [{**row, "batch": "unclear"}])[0]["differs"] == ["batch"]
