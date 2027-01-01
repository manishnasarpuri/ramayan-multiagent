"""Makes a large photo small enough to be sent to the engine.

On the page: used when a picture is added to a question. The picture stays on this computer unless OpenAI or Cloudflare was chosen.
"""
import io  # pictures in memory

from PIL import Image, ImageOps  # opens and changes pictures

from ramayana_rag.agents.picture import LARGEST_PICTURE  # what the engine accepts, in letters

MOST_BYTES = LARGEST_PICTURE // 4 * 3  # four letters carry three bytes, so about 9 MB
LONGEST_SIDE = 2000  # points; more shows the model nothing new
MOST_POINTS = 50_000_000  # width times height, more than phones usually save; a small file can unfold to a gigantic picture
KINDS = ("JPEG", "PNG")  # other kinds are not even opened, because their readers are rarely tested
QUALITY = 85  # of a JPEG; the loss cannot be seen


def fitting(data: bytes) -> bytes | None:  # pure function
    """Return the picture as it is when it is small enough, otherwise a smaller copy; None when it cannot be opened."""
    try:  # the file may be broken
        with Image.open(io.BytesIO(data), formats=KINDS) as opened:  # reads only the size
            if opened.width * opened.height > MOST_POINTS:  # it would fill the memory
                return None  # not unfolded
            if len(data) <= MOST_BYTES and max(opened.size) <= LONGEST_SIDE:  # small in every way
                opened.load()  # a broken one fails here and not in the model
                return data  # untouched
            picture = ImageOps.exif_transpose(opened).convert("RGB")  # upright, and without see-through parts
        picture.thumbnail((LONGEST_SIDE, LONGEST_SIDE))  # keeps its shape
        smaller = io.BytesIO()  # in memory
        picture.save(smaller, "JPEG", quality=QUALITY)  # a few hundred kilobytes
        return smaller.getvalue()  # its bytes
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):  # everything a broken or gigantic picture may cause
        return None  # it cannot be used
