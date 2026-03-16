from forge.verifier.numpy_detect import needs_numpy_strategy


def test_np_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="np.ndarray",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_numpy_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="numpy.ndarray",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="NDArray",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_npt_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="npt.NDArray[np.float64]",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_int_annotation_no_numpy():
    assert needs_numpy_strategy(
        param_annotation="int",
        fn_body="return x + 1",
        imports=set(),
    ) is False


def test_no_annotation_with_numpy_heuristic():
    assert needs_numpy_strategy(
        param_annotation=None,
        fn_body="return np.dot(x, w) + b",
        imports={"numpy"},
    ) is True


def test_no_annotation_no_numpy():
    assert needs_numpy_strategy(
        param_annotation=None,
        fn_body="return x + 1",
        imports=set(),
    ) is False


def test_no_annotation_numpy_import_but_no_ops():
    assert needs_numpy_strategy(
        param_annotation=None,
        fn_body="return x + 1",
        imports={"numpy"},
    ) is False
