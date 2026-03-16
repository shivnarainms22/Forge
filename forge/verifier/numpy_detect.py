"""Detect whether a function parameter needs a numpy ndarray strategy."""

from __future__ import annotations

import re

NDARRAY_ANNOTATIONS = {
    "np.ndarray",
    "numpy.ndarray",
    "ndarray",
    "NDArray",
}

NDARRAY_ANNOTATION_PREFIXES = (
    "npt.NDArray",
    "NDArray[",
)

NUMPY_OP_PATTERN = re.compile(r"\bnp\.\w+|\bnumpy\.\w+")


def needs_numpy_strategy(
    param_annotation: str | None,
    fn_body: str,
    imports: set[str],
) -> bool:
    """Return True if this parameter should use a numpy array strategy.

    Detection rules:
    1. Type annotation matches ndarray patterns -> True
    2. No annotation + file imports numpy + body uses numpy ops -> True
    3. Otherwise -> False
    """
    # Rule 1: annotation-based
    if param_annotation is not None:
        clean = param_annotation.strip()
        if clean in NDARRAY_ANNOTATIONS:
            return True
        if any(clean.startswith(prefix) for prefix in NDARRAY_ANNOTATION_PREFIXES):
            return True

    # Rule 2: heuristic — no annotation, numpy imported, numpy ops in body
    if param_annotation is None:
        has_numpy_import = "numpy" in imports or "np" in imports
        has_numpy_ops = bool(NUMPY_OP_PATTERN.search(fn_body))
        return has_numpy_import and has_numpy_ops

    return False
