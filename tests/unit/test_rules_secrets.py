from forge.fixers.rules import hardcoded_secret


def test_detects_api_key_pattern():
    source = '''API_KEY = "sk-proj-abc123def456ghi789jkl012mno345pqr678"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.85
    assert "os.environ" in patches[0].new_code or "environ" in patches[0].description


def test_detects_password_variable():
    source = '''def connect():
    password = "super_secret_password_12345"
    return password
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 1


def test_detects_github_token():
    source = '''TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_short_strings():
    source = '''name = "hello"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_non_secret_variables():
    source = '''description = "This is a long description that happens to be over thirty characters"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 0
