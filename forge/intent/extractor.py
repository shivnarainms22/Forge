"""Infer formal properties from UIR function signatures and docstrings."""

from __future__ import annotations

import re

from forge.intent.property import FormalProperty, PropertyKind
from forge.lang.uir import Purity, TypeKind, UIRFunction


# Inverse pair name mappings
INVERSE_PAIRS = {
    "encode": "decode", "decode": "encode",
    "serialize": "deserialize", "deserialize": "serialize",
    "compress": "decompress", "decompress": "compress",
    "encrypt": "decrypt", "decrypt": "encrypt",
    "pack": "unpack", "unpack": "pack",
    "marshal": "unmarshal", "unmarshal": "marshal",
}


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

        if self._is_idempotent_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.IDEMPOTENT,
                description=f"{fn.name} should be idempotent: f(f(x)) == f(x)",
                function_name=fn.name,
            ))

        if self._is_commutative_function(name_lower, doc_lower, fn):
            props.append(FormalProperty(
                kind=PropertyKind.COMMUTATIVE,
                description=f"{fn.name} should be commutative: f(a,b) == f(b,a)",
                function_name=fn.name,
            ))

        if self._is_length_preserving(name_lower, doc_lower, fn):
            props.append(FormalProperty(
                kind=PropertyKind.LENGTH_PRESERVED,
                description=f"{fn.name} should preserve length",
                function_name=fn.name,
            ))

        if self._is_keys_preserving(name_lower, doc_lower, fn):
            props.append(FormalProperty(
                kind=PropertyKind.KEYS_PRESERVED,
                description=f"{fn.name} should preserve dict keys",
                function_name=fn.name,
            ))

        if self._is_dedup_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.NO_DUPLICATES,
                description=f"{fn.name} output should have no duplicates",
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

    def extract_cross_function(self, functions: list[UIRFunction]) -> list[FormalProperty]:
        """Extract properties that require seeing multiple functions (e.g., inverse pairs)."""
        props: list[FormalProperty] = []
        name_map = {fn.name.lower(): fn for fn in functions}

        for fn in functions:
            name_lower = fn.name.lower()
            # Check to_X / from_X pattern
            for prefix in ("to_", "from_"):
                if name_lower.startswith(prefix):
                    suffix = name_lower[len(prefix):]
                    inverse_prefix = "from_" if prefix == "to_" else "to_"
                    inverse_name = inverse_prefix + suffix
                    if inverse_name in name_map:
                        inverse_fn = name_map[inverse_name]
                        props.append(FormalProperty(
                            kind=PropertyKind.INVERSE_PAIR,
                            description=f"{fn.name} and {inverse_fn.name} should be inverses",
                            function_name=fn.name,
                            params={"inverse": inverse_fn.name},
                        ))

            # Check known inverse pairs
            for forward, backward in INVERSE_PAIRS.items():
                if forward in name_lower:
                    # Look for the inverse
                    for other_name, other_fn in name_map.items():
                        if backward in other_name and other_name != name_lower:
                            props.append(FormalProperty(
                                kind=PropertyKind.INVERSE_PAIR,
                                description=f"{fn.name} and {other_fn.name} should be inverses",
                                function_name=fn.name,
                                params={"inverse": other_fn.name},
                            ))
                            break

        # Deduplicate: if (A, B) and (B, A) both found, keep only one direction
        seen: set[tuple[str, ...]] = set()
        deduped = []
        for p in props:
            pair_key = tuple(sorted([p.function_name, p.params.get("inverse", "")]))
            if pair_key not in seen:
                seen.add(pair_key)
                deduped.append(p)

        return deduped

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

    def _is_idempotent_function(self, name: str, doc: str) -> bool:
        idem_words = {"normalize", "clean", "strip", "flatten", "deduplicate", "dedupe",
                      "format", "canonicalize", "simplify", "compact"}
        return any(w in name for w in idem_words) or any(w in doc for w in idem_words)

    def _is_commutative_function(self, name: str, doc: str, fn: UIRFunction) -> bool:
        comm_words = {"add", "merge", "combine", "union", "intersect", "max", "min", "gcd", "lcm"}
        if not any(w in name for w in comm_words):
            return False
        # Must have exactly 2 params of the same type
        if len(fn.params) != 2:
            return False
        return fn.params[0].type.kind == fn.params[1].type.kind

    def _is_length_preserving(self, name: str, doc: str, fn: UIRFunction) -> bool:
        lp_words = {"map", "transform", "replace", "translate", "swap", "double"}
        if not any(w in name for w in lp_words):
            return False
        # Input and output should both be list types
        has_list_input = any(p.type.kind == TypeKind.LIST for p in fn.params)
        has_list_output = fn.return_type.kind == TypeKind.LIST
        return has_list_input and has_list_output

    def _is_keys_preserving(self, name: str, doc: str, fn: UIRFunction) -> bool:
        kp_words = {"transform", "update", "modify", "map_values", "convert"}
        if not any(w in name for w in kp_words):
            return False
        has_map_input = any(p.type.kind == TypeKind.MAP for p in fn.params)
        has_map_output = fn.return_type.kind == TypeKind.MAP
        return has_map_input and has_map_output

    def _is_dedup_function(self, name: str, doc: str) -> bool:
        dedup_words = {"unique", "distinct", "deduplicate", "dedup"}
        return any(w in name for w in dedup_words) or any(w in doc for w in dedup_words)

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
