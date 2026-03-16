from pathlib import Path

from forge.config import ForgeConfig


def test_default_llm_config():
    config = ForgeConfig.load(Path("/nonexistent/forge.toml"))
    assert config.llm_model == "claude-sonnet-4-6"
    assert config.llm_max_attempts == 3
    assert config.llm_enabled is True


def test_llm_config_from_toml(tmp_path):
    toml_path = tmp_path / "forge.toml"
    toml_path.write_text("""\
[forge]
version = "0.1.0"

[verify]
max_examples = 500

[llm]
model = "claude-opus-4-6"
max_attempts = 5
enabled = false
""")
    config = ForgeConfig.load(toml_path)
    assert config.llm_model == "claude-opus-4-6"
    assert config.llm_max_attempts == 5
    assert config.llm_enabled is False
