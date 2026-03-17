from forge.intent.extractor import IntentExtractor
from forge.intent.property import PropertyKind
from forge.lang.uir import (
    Purity,
    UIRBlock,
    UIRFunction,
    UIRParam,
    UIRType,
    TypeKind,
)


def _make_fn(name, params, return_type, docstring=None):
    return UIRFunction(
        name=name,
        params=params,
        return_type=return_type,
        body=UIRBlock(stmts=[]),
        purity=Purity.PURE,
        source_file="test.py",
        source_start=1,
        source_end=5,
        docstring=docstring,
    )


def test_sort_function_infers_sorted_output():
    fn = _make_fn(
        "sort_list",
        [UIRParam("xs", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]))],
        UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.SORTED_OUTPUT in kinds
    assert PropertyKind.PERMUTATION in kinds


def test_sort_docstring_infers_sorted():
    fn = _make_fn(
        "process",
        [UIRParam("data", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]))],
        UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]),
        docstring="Sort the data in ascending order.",
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.SORTED_OUTPUT in kinds


def test_clamp_infers_bounds():
    fn = _make_fn(
        "clamp",
        [
            UIRParam("value", UIRType(kind=TypeKind.INT)),
            UIRParam("lo", UIRType(kind=TypeKind.INT)),
            UIRParam("hi", UIRType(kind=TypeKind.INT)),
        ],
        UIRType(kind=TypeKind.INT),
        docstring="Clamp value between lo and hi.",
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.BOUNDED_OUTPUT in kinds


def test_search_infers_membership():
    fn = _make_fn(
        "binary_search",
        [
            UIRParam("xs", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)])),
            UIRParam("target", UIRType(kind=TypeKind.INT)),
        ],
        UIRType(kind=TypeKind.OPTIONAL, params=[UIRType(kind=TypeKind.INT)], nullable=True),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.SEARCH_RESULT in kinds


def test_pure_function_gets_deterministic():
    fn = _make_fn(
        "double",
        [UIRParam("x", UIRType(kind=TypeKind.INT))],
        UIRType(kind=TypeKind.INT),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.DETERMINISTIC in kinds


def test_pure_function_gets_no_crash():
    fn = _make_fn(
        "transform",
        [UIRParam("xs", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]))],
        UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.NO_CRASH in kinds


def test_idempotent_detected():
    fn = _make_fn(
        "normalize_text",
        [UIRParam("text", UIRType(kind=TypeKind.STRING))],
        UIRType(kind=TypeKind.STRING),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.IDEMPOTENT in kinds


def test_commutative_detected():
    fn = _make_fn(
        "add_values",
        [
            UIRParam("a", UIRType(kind=TypeKind.INT)),
            UIRParam("b", UIRType(kind=TypeKind.INT)),
        ],
        UIRType(kind=TypeKind.INT),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.COMMUTATIVE in kinds


def test_commutative_not_detected_different_types():
    fn = _make_fn(
        "add_values",
        [
            UIRParam("a", UIRType(kind=TypeKind.INT)),
            UIRParam("b", UIRType(kind=TypeKind.STRING)),
        ],
        UIRType(kind=TypeKind.INT),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.COMMUTATIVE not in kinds


def test_length_preserved_detected():
    fn = _make_fn(
        "double_each",
        [UIRParam("xs", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]))],
        UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.LENGTH_PRESERVED in kinds


def test_keys_preserved_detected():
    fn = _make_fn(
        "transform_values",
        [UIRParam("data", UIRType(kind=TypeKind.MAP))],
        UIRType(kind=TypeKind.MAP),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.KEYS_PRESERVED in kinds


def test_no_duplicates_detected():
    fn = _make_fn(
        "unique_items",
        [UIRParam("xs", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]))],
        UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.NO_DUPLICATES in kinds


def test_inverse_pair_detected():
    fn_encode = _make_fn(
        "encode_text",
        [UIRParam("text", UIRType(kind=TypeKind.STRING))],
        UIRType(kind=TypeKind.STRING),
    )
    fn_decode = _make_fn(
        "decode_text",
        [UIRParam("text", UIRType(kind=TypeKind.STRING))],
        UIRType(kind=TypeKind.STRING),
    )
    extractor = IntentExtractor()
    props = extractor.extract_cross_function([fn_encode, fn_decode])
    kinds = [p.kind for p in props]
    assert PropertyKind.INVERSE_PAIR in kinds
