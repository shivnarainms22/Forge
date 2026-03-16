"""Infer formal properties from UIR function signatures and docstrings."""

from __future__ import annotations

import re

from forge.intent.property import FormalProperty, PropertyKind
from forge.lang.uir import Purity, TypeKind, UIRFunction


class IntentExtractor:
    """Extract formal properties from UIR functions."""

    def extract(self, fn: UIRFunction) -> list[FormalProperty]:
        props: list[FormalProperty] = []
        name_lower = fn.name.lower()
        doc_lower = (fn.docstring or "").lower()

        if self._is_sort_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.SORTED_OUTPUT,
                description=f"{fn.name} output should be sorted",
                function_name=fn.name,
            ))
            if self._returns_same_collection_type(fn):
                props.append(FormalProperty(
                    kind=PropertyKind.PERMUTATION,
                    description=f"{fn.name} output should be a permutation of input",
                    function_name=fn.name,
                ))

        if self._is_clamp_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.BOUNDED_OUTPUT,
                description=f"{fn.name} output should be within bounds",
                function_name=fn.name,
                params=self._identify_bound_params(fn),
            ))

        if self._is_search_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.SEARCH_RESULT,
                description=f"{fn.name} result should be in collection if found",
                function_name=fn.name,
            ))

        if fn.purity == Purity.PURE:
            props.append(FormalProperty(
                kind=PropertyKind.DETERMINISTIC,
                description=f"{fn.name} is pure — same input produces same output",
                function_name=fn.name,
            ))
            props.append(FormalProperty(
                kind=PropertyKind.NO_CRASH,
                description=f"{fn.name} should not raise on valid typed input",
                function_name=fn.name,
            ))

        return props

    def _is_sort_function(self, name: str, doc: str) -> bool:
        sort_words = {"sort", "sorted", "order", "arrange"}
        return any(w in name for w in sort_words) or any(w in doc for w in sort_words)

    def _is_clamp_function(self, name: str, doc: str) -> bool:
        clamp_words = {"clamp", "bound", "constrain", "limit", "clip"}
        if any(w in name for w in clamp_words):
            return True
        return bool(re.search(r"\bbetween\b", doc))

    def _is_search_function(self, name: str, doc: str) -> bool:
        search_words = {"search", "find", "lookup", "locate", "index_of"}
        return any(w in name for w in search_words)

    def _returns_same_collection_type(self, fn: UIRFunction) -> bool:
        if fn.return_type.kind != TypeKind.LIST:
            return False
        return any(p.type.kind == TypeKind.LIST for p in fn.params)

    def _identify_bound_params(self, fn: UIRFunction) -> dict[str, str]:
        params = {}
        for p in fn.params:
            name = p.name.lower()
            if name in ("lo", "low", "min", "minimum", "lower"):
                params[p.name] = "lower_bound"
            elif name in ("hi", "high", "max", "maximum", "upper"):
                params[p.name] = "upper_bound"
            elif name in ("value", "x", "v", "val", "num"):
                params[p.name] = "value"
        return params
