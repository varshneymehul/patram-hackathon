import pytest
from PIL import Image

from billreader.backends.base import Output
from billreader.export import to_csv
from billreader.images import BadImage, crop_black_bars, crop_blank_margins, load_image
from billreader.reader import bill_from_output, read_bill

def answer(qty="20"):
    return ("Date: 02-10-2021\n\n| Product | Batch | Exp | Qty | MRP | Rate | GST% | Amount |\n|---|---|---|---|---|---|---|---|\n"
            f"| AZI 500 | O71 | 6/24 | {qty} | 71.33 | 37.20 | 12 | 744.00 |\n")


class Fake:
    def __init__(self, text):
        self.text = text

    def generate(self, image, prompt, max_tokens=0):
        self.size = image.size
        return Output(self.text, 1.0)


@pytest.fixture
def photo(tmp_path):
    im = Image.new("RGB", (400, 200), "white")
    im.paste("black", (50, 50, 350, 150))
    exif = Image.Exif()
    exif[0x0112] = 6  # camera held sideways
    im.save(tmp_path / "p.jpg", exif=exif)
    return tmp_path / "p.jpg"


def test_photo_to_flagged_rows(photo):
    bill, _ = read_bill(photo, Fake(answer(qty="26")))
    assert bill.rows[0].status == "CHECK"


def test_sideways_photo_is_turned_upright(photo):
    assert load_image(photo).size == (200, 400)


def test_blank_margins_are_removed():
    im = Image.new("RGB", (1400, 2000), "white")
    im.paste("black", (100, 900, 1300, 1200))
    w, h = crop_blank_margins(im).size
    assert 1200 <= w <= 1240 and 300 <= h <= 340
    blank = Image.new("RGB", (50, 50), "white")
    assert crop_blank_margins(blank).size == (50, 50)


def test_unreadable_file_has_a_clear_error(tmp_path):
    (tmp_path / "x.jpg").write_text("not an image")
    with pytest.raises(BadImage, match="x.jpg"):
        load_image(tmp_path / "x.jpg")


def test_doubt_inside_a_cell_flags_that_cell():
    text = answer()
    at = text.index("O71")
    probs = lambda p: [(text.index("AZI"), 0.1), (at, 0.9), (at + 3, p), (text.index("6/24"), 0.1), (len(text), 0.95)]
    assert bill_from_output(Output(text, 1, token_probs=probs(0.9)), 0.5).rows[0].unsure == []
    row = bill_from_output(Output(text, 1, token_probs=probs(0.3)), 0.5).rows[0]
    assert row.unsure == ["batch"] and row.status == "CHECK"


def test_doubt_about_a_cell_proven_by_arithmetic_is_ignored():
    text = answer()
    at = text.index("| 20 |") + 2
    probs = [(at, 0.99), (at + 2, 0.3), (len(text), 0.95)]
    assert bill_from_output(Output(text, 1, token_probs=probs)).rows[0].unsure == []
    wrong = answer(qty="26")
    assert bill_from_output(Output(wrong, 1, token_probs=probs)).rows[0].unsure == ["qty"]


def test_csv_neutralises_formulas():
    out = to_csv([{"name": "=HYPERLINK(1)", "qty": -2.0}])
    assert "'=HYPERLINK(1)" in out and ",-2.0," in out


def test_black_bars_are_removed():
    im = Image.new("RGB", (900, 600), "black")
    im.paste("white", (200, 0, 700, 600))
    assert crop_black_bars(im).size == (500, 600)
    assert crop_black_bars(Image.new("RGB", (60, 40), "black")).size == (60, 40)


def test_rows_are_held_when_the_model_gives_no_confidence():
    text = ("Supplier: A\nInvoice no: 1\nDate: 01-01-2024\nTotal: 20.00\n\n| Item | Batch | Exp | Qty | MRP | Rate | Amount |\n"
            "|---|---|---|---|---|---|---|\n| AZICIP 500 | B12 | 06/26 | 2 | 15.00 | 10.00 | 20.00 |")
    sure = bill_from_output(Output(text, 1, token_probs=[(len(text), 1.0)]))
    blind = bill_from_output(Output(text, 1, token_probs=[]))
    assert sure.rows[0].status == "OK"
    assert blind.rows[0].status == "CHECK" and "confidence" in blind.rows[0].reasons[0]
