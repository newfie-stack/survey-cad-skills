"""Keep the synthetic test PDFs byte-for-byte repeatable.

PyMuPDF 2.3 names each inserted image or embedded page from the clock and a
random number, so two builds of the same drawing differ. The fixture builders
promise identical bytes on every run, so while they draw, those names come from
a plain counter instead. Test fixtures only; the review engine never uses this.
On versions without the hook (2.2 and earlier) nothing changes.
"""
from contextlib import contextmanager
from itertools import count


@contextmanager
def fixed_pdf_names(module):
    """Use numbered image/form names in ``module`` for the duration of the block."""
    original = getattr(module, "_make_unique_id", None)
    if original is None:
        yield
        return
    counter = count(1)
    module._make_unique_id = lambda: f"fixture-{next(counter)}"
    try:
        yield
    finally:
        module._make_unique_id = original
