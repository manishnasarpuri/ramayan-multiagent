"""Large photos are made smaller before they are sent."""
import io  # pictures in memory

from PIL import Image  # makes pictures

from ramayana_rag.agents.picture import PictureAgent  # what the engine accepts
from ramayana_rag.streamlit_app import pictures  # unit under test


def photo(kind, size, mode="RGB", **more):  # an invented picture
    """Return a picture full of noise, which cannot be packed well."""
    file = io.BytesIO()  # in memory
    Image.effect_noise(size, 90).convert(mode).save(file, kind, **more)  # noise
    return file.getvalue()  # its bytes


def test_a_small_picture_is_sent_as_it_is():  # nothing is lost
    small = photo("PNG", (40, 30))  # far below the limit
    assert pictures.fitting(small) == small  # untouched


def test_a_large_photo_is_made_smaller(monkeypatch):  # as from a phone
    monkeypatch.setattr(pictures, "MOST_BYTES", 300_000)  # so that the test is quick
    turned = Image.Exif()  # the phone was held upright
    turned[274] = 6  # so the picture has to be turned
    for large in (photo("JPEG", (2600, 1300), quality=95, exif=turned), photo("PNG", (2600, 1300), "RGBA")):  # both kinds, one see-through
        assert len(large) > 300_000  # too large
        fitted = Image.open(io.BytesIO(pictures.fitting(large)))  # what is sent
        assert fitted.format == "JPEG" and max(fitted.size) <= pictures.LONGEST_SIDE  # smaller
        assert (fitted.height > fitted.width) == (large[:2] == b"\xff\xd8")  # the photo stands upright, as it was taken


def test_a_broken_picture_is_refused(monkeypatch):  # with a reason on the page
    monkeypatch.setattr(pictures, "MOST_BYTES", 10)  # everything is too large
    assert pictures.fitting(b"\xff\xd8\xff and nothing more") is None  # cannot be opened


def test_a_fitted_picture_is_accepted_by_the_engine():  # the limits belong together
    import base64  # as it is sent
    assert PictureAgent.usable(base64.b64encode(b"\xff\xd8\xff" + b"0" * (pictures.MOST_BYTES - 3)).decode())  # the largest one
