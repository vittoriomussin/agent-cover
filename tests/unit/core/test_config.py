"""Tests for the configuration management module (config.py).

This test suite covers:
1. Data structures (DecisionConfig, AgentCoverConfig).
2. Parsing logic (dict to object conversion).
3. File I/O (loading YAML, handling missing files).
4. Error handling (exceptions during loading).
5. Global state management (Singleton pattern).
"""

from unittest.mock import MagicMock, mock_open, patch

# Target module imports
import agent_cover.config as config_module
from agent_cover.config import (
    AgentCoverConfig,
    DecisionConfig,
    _default_file_reader,
    get_config,
    load_config,
    parse_config_from_dict,
)

# ==========================================
# 1. Dataclass Tests
# ==========================================

def test_decision_config_defaults():
    """Test that DecisionConfig initializes with correct defaults."""
    decision = DecisionConfig(
        id="test_id",
        description="desc",
        target_field="field",
        expected_values=["A", "B"]
    )
    
    assert decision.id == "test_id"
    # Defaults checking
    assert decision.file_path is None
    assert decision.line_number == 0

def test_agent_cover_config_defaults():
    """Test that AgentCoverConfig initializes with an empty list by default."""
    config = AgentCoverConfig()
    assert isinstance(config.decisions, list)
    assert len(config.decisions) == 0

# ==========================================
# 2. Parsing Logic Tests
# ==========================================

def test_parse_config_full():
    """Verify parsing of a complete configuration dictionary."""
    data = {
        "decisions": [
            {
                "id": "d1",
                "description": "Ensure intent matches",
                "target_field": "intent",
                "expected_values": ["REFUND", "SALES"]
            }
        ]
    }
    config_obj = parse_config_from_dict(data)
    
    assert len(config_obj.decisions) == 1
    decision = config_obj.decisions[0]
    
    assert decision.id == "d1"
    assert decision.target_field == "intent"
    assert decision.expected_values == ["REFUND", "SALES"]

def test_parse_config_minimal():
    """Verify parsing resilience when optional fields are missing.
    
    The parser should handle dictionaries that only have partial data
    without raising KeyError.
    """
    data = {
        "decisions": [
            {"id": "d2"}  # Missing target_field, description, etc.
        ]
    }
    config_obj = parse_config_from_dict(data)
    
    assert len(config_obj.decisions) == 1
    decision = config_obj.decisions[0]
    
    assert decision.id == "d2"
    # Check fallback values based on .get() in source code
    assert decision.expected_values == []  # Default empty list
    assert decision.description == ""      # Default empty string
    assert decision.target_field is None   # Default None

def test_parse_config_empty_input():
    """Verify parsing works with empty input dictionaries."""
    config_empty = parse_config_from_dict({})
    assert len(config_empty.decisions) == 0

    config_empty_list = parse_config_from_dict({"decisions": []})
    assert len(config_empty_list.decisions) == 0

# ==========================================
# 3. Default File Reader Tests (Mocked IO)
# ==========================================

def test_default_file_reader_success():
    """Test reading a valid YAML file returns a dictionary."""
    yaml_content = "decisions: []"
    
    with patch("builtins.open", mock_open(read_data=yaml_content)), \
         patch("os.path.exists", return_value=True):
        
        data = _default_file_reader("agent-cover.yaml")
        assert "decisions" in data

def test_default_file_reader_not_found():
    """Test that the reader returns an empty dict if file does not exist."""
    with patch("os.path.exists", return_value=False):
        data = _default_file_reader("ghost.yaml")
        assert data == {}

def test_default_file_reader_empty_file():
    """Test that an existing but empty file returns an empty dict (not None).
    
    yaml.safe_load returns None for empty strings, the code should handle this
    via `or {}`.
    """
    with patch("builtins.open", mock_open(read_data="")), \
         patch("os.path.exists", return_value=True):
        
        data = _default_file_reader("empty.yaml")
        assert data == {}

# ==========================================
# 4. Load Config Integration Tests (Real File System)
# ==========================================

def test_load_config_missing_file(tmp_path):
    """If the file does not exist on disk, return empty config, do not crash."""
    # Reset global state to ensure clean test
    config_module._config = None
    
    cfg = load_config(str(tmp_path))
    
    assert isinstance(cfg, AgentCoverConfig)
    assert cfg.decisions == []

def test_load_config_valid_file(tmp_path):
    """Integration test: Write a real YAML file and load it."""
    # Reset global state
    config_module._config = None

    f = tmp_path / "agent-cover.yaml"
    f.write_text("""
decisions:
  - id: integration_test
    target_field: output
    expected_values: [1, 2]
    """, encoding="utf-8")
    
    cfg = load_config(str(tmp_path))
    
    assert len(cfg.decisions) == 1
    assert cfg.decisions[0].id == "integration_test"
    # Ensure global singleton is updated
    assert config_module._config is cfg

# ==========================================
# 5. Dependency Injection & Error Handling
# ==========================================

def test_load_config_with_mock_reader():
    """Test load_config using dependency injection for the reader function.
    
    This avoids touching the disk and isolates logic testing.
    """
    mock_data = {
        "decisions": [{"id": "mocked", "expected_values": ["x"]}]
    }
    
    # Define a simple reader that returns static data
    mock_reader = MagicMock(return_value=mock_data)
    
    cfg = load_config("/any/path", reader_func=mock_reader)
    
    assert len(cfg.decisions) == 1
    assert cfg.decisions[0].id == "mocked"
    mock_reader.assert_called_once()

def test_load_config_error_handling(caplog):
    """Ensure exceptions in the reader function are caught and logged.
    
    The function should return an empty config instead of crashing.
    """
    def exploding_reader(path):
        raise ValueError("Simulated filesystem permission error")
    
    # Caplog captures logging output
    with caplog.at_level("WARNING"):
        config = load_config("/app", reader_func=exploding_reader)
    
    assert isinstance(config, AgentCoverConfig)
    assert len(config.decisions) == 0
    assert "Error loading config: Simulated filesystem permission error" in caplog.text

# ==========================================
# 6. Singleton / Global State Tests
# ==========================================

def test_get_config_singleton_behavior():
    """Test that get_config returns the global instance or creates a new one."""
    # 1. Reset global state manually
    config_module._config = None
    
    # 2. First call should create a new default instance
    cfg1 = get_config()
    assert isinstance(cfg1, AgentCoverConfig)
    assert cfg1.decisions == []
    
    # 3. Modify the instance
    cfg1.decisions.append(DecisionConfig(id="singleton_test", description="", target_field="f", expected_values=[]))
    
    # 4. Second call should return the EXACT same object
    cfg2 = get_config()
    assert cfg2 is cfg1
    assert len(cfg2.decisions) == 1
    assert cfg2.decisions[0].id == "singleton_test"

def test_load_config_updates_singleton():
    """Test that load_config updates the global singleton accessed by get_config."""
    config_module._config = None
    
    # 1. get_config is empty initially
    assert len(get_config().decisions) == 0
    
    # 2. load_config puts data in
    mock_reader = lambda p: {"decisions": [{"id": "updated"}]} # noqa: E731
    load_config("/path", reader_func=mock_reader)
    
    # 3. get_config now returns the loaded data
    assert len(get_config().decisions) == 1
    assert get_config().decisions[0].id == "updated"