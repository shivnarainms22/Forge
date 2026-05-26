from forge.fixers.rules import hardcoded_secret


def _secret_patches(patches):
    # the secret-replacement patch (not the standalone import-os patch)
    return [p for p in patches if "R006" in p.rule_id
            and not p.description.startswith("Add missing")]


def _import_inserted(patches):
    return any("import os" in p.new_code for p in patches)


def test_detects_api_key_pattern():
    patches = hardcoded_secret.detect(
        'API_KEY = "sk-proj-abc123def456ghi789jkl012mno345pqr678"\n', "test.py")
    secret = _secret_patches(patches)
    assert len(secret) >= 1
    assert any('os.environ["API_KEY"]' in p.new_code for p in patches)
    assert any(p.confidence == 0.85 for p in secret)


def test_detects_password_variable():
    source = '''def connect():
    password = "super_secret_password_12345"
    return password
'''
    assert len(_secret_patches(hardcoded_secret.detect(source, "test.py"))) >= 1


def test_detects_github_token():
    patches = hardcoded_secret.detect(
        'TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"\n', "test.py")
    assert len(_secret_patches(patches)) >= 1


def test_ignores_short_strings():
    assert hardcoded_secret.detect('name = "hello"\n', "test.py") == []


def test_ignores_non_secret_variables():
    source = 'description = "This is a long description that happens to be over thirty characters"\n'
    assert hardcoded_secret.detect(source, "test.py") == []


def test_inserts_import_os_when_missing():
    patches = hardcoded_secret.detect(
        'TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"\n', "test.py")
    assert _import_inserted(patches)


def test_no_duplicate_import_when_os_present():
    src = 'import os\nTOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"\n'
    assert not _import_inserted(hardcoded_secret.detect(src, "test.py"))


def test_uses_fail_loud_indexing():
    patches = hardcoded_secret.detect(
        'import os\nAPI_KEY = "sk-proj-abc123def456ghi789jkl012mno"\n', "test.py")
    assert any('os.environ["API_KEY"]' in p.new_code for p in patches)
    assert all(".get(" not in p.new_code for p in patches)
