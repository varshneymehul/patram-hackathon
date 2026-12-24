import json

import pytest
from PIL import Image

from billreader.backends.base import Output
from billreader.export import to_csv
from billreader.images import BadImage, crop_black_bars, crop_blank_margins, load_image
from billreader.reader import bill_from_output, read_bill

ITEM = dict(name="AZI 500", pack="1*3", batch="O71", expiry="6/24", qty="20", mrp="71.33", rate="37.20", gst="12", amount="744.00")


class Fake:
    def __init__(self, item):
        self.text = json.dumps({"date": "02-10-2021", "items": [item]})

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
    bill, _ = read_bill(photo, Fake({**ITEM, "qty": "26"}))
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


def test_confidence_comes_from_tokens_inside_the_row():
    text = '{"items":[' + json.dumps(ITEM) + '],"total":null}'
    start, end = text.index('{"name"'), text.index('],"total"')
    ok = Output(text, 1, token_probs=[(start, 0.1), (start + 5, 0.9), (end, 0.95), (len(text), 0.1)])
    assert bill_from_output(ok, 0.5).rows[0].status == "OK"
    low = Output(text, 1, token_probs=[(start + 5, 0.3), (end, 0.95)])
    assert bill_from_output(low, 0.5).rows[0].status == "CHECK"


def test_csv_neutralises_formulas():
    out = to_csv([{"name": "=HYPERLINK(1)", "qty": -2.0}])
    assert "'=HYPERLINK(1)" in out and ",-2.0," in out


def test_black_bars_are_removed():
    im = Image.new("RGB", (900, 600), "black")
    im.paste("white", (200, 0, 700, 600))
    assert crop_black_bars(im).size == (500, 600)
    assert crop_black_bars(Image.new("RGB", (60, 40), "black")).size == (60, 40)
