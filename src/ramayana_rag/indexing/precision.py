"""Picks the number format for the local search models, which share memory with the answering model.

Before stage 1: used when the search models of stage 6 are loaded.
"""
from threading import Lock  # one search at a time on the graphics chip

import torch  # reports which device is available

CHIP = Lock()  # searches run in parallel, but the chip takes one piece of work at a time; two at once may crash it


def model_options() -> dict:  # passed to sentence-transformers when a model is loaded
    """Return half precision on a GPU, which halves the memory, and the default elsewhere because CPUs run it slowly."""
    on_gpu = torch.backends.mps.is_available() or torch.cuda.is_available()  # Apple or NVIDIA GPU
    return {"torch_dtype": torch.float16} if on_gpu else {}  # nothing to change on a CPU
