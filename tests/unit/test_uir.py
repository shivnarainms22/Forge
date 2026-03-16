from forge.lang.uir import (
    Purity,
    UIRBlock,
    UIRExpr,
    UIRFunction,
    UIRParam,
    UIRStmt,
    UIRType,
    TypeKind,
)


def test_uir_type_int():
    t = UIRType(kind=TypeKind.INT)
    assert t.kind == TypeKind.INT
    assert t.params == []
    assert t.nullable is False


def test_uir_type_list_of_int():
    inner = UIRType(kind=TypeKind.INT)
    t = UIRType(kind=TypeKind.LIST, params=[inner])
    assert t.kind == TypeKind.LIST
    assert len(t.params) == 1
    assert t.params[0].kind == TypeKind.INT


def test_uir_type_optional():
    inner = UIRType(kind=TypeKind.STRING)
    t = UIRType(kind=TypeKind.OPTIONAL, params=[inner], nullable=True)
    assert t.nullable is True


def test_uir_param():
    p = UIRParam(name="x", type=UIRType(kind=TypeKind.INT))
    assert p.name == "x"
    assert p.type.kind == TypeKind.INT


def test_uir_function_pure():
    fn = UIRFunction(
        name="add",
        params=[
            UIRParam(name="a", type=UIRType(kind=TypeKind.INT)),
            UIRParam(name="b", type=UIRType(kind=TypeKind.INT)),
        ],
        return_type=UIRType(kind=TypeKind.INT),
        body=UIRBlock(stmts=[]),
        purity=Purity.PURE,
        source_file="test.py",
        source_start=1,
        source_end=3,
    )
    assert fn.name == "add"
    assert fn.purity == Purity.PURE
    assert len(fn.params) == 2


def test_uir_function_side_effecting():
    fn = UIRFunction(
        name="save",
        params=[],
        return_type=UIRType(kind=TypeKind.VOID),
        body=UIRBlock(stmts=[]),
        purity=Purity.SIDE_EFFECTING,
        source_file="test.py",
        source_start=1,
        source_end=5,
    )
    assert fn.purity == Purity.SIDE_EFFECTING


def test_uir_stmt_return():
    stmt = UIRStmt(
        kind="return",
        expr=UIRExpr(kind="binary_op", op="+", operands=["a", "b"]),
    )
    assert stmt.kind == "return"
    assert stmt.expr.op == "+"


def test_uir_block():
    block = UIRBlock(
        stmts=[
            UIRStmt(kind="return", expr=UIRExpr(kind="name", value="x")),
        ]
    )
    assert len(block.stmts) == 1
