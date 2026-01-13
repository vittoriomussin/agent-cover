"""Test Suite for AgentRegistry.

This module tests the central state store of the AgentCover library.
It verifies:
1. Singleton access patterns.
2. Registration of static definitions (Prompts/Tools).
3. Tracking of runtime executions.
4. Content hashing logic for deduplication (Canonical IDs).
5. Business decision hit tracking.
6. State cleanup and reset mechanisms.
"""

import hashlib

from agent_cover.registry import AgentRegistry, get_registry

# ==========================================
# 1. Initialization and Singleton Pattern
# ==========================================

def test_registry_initialization():
    """Test that a new AgentRegistry initializes with empty data structures."""
    registry = AgentRegistry()
    
    assert registry.definitions == {}
    assert registry.executions == set()
    assert registry.decision_hits == {}
    assert registry.content_map == {}
    assert registry.counters == {}
    assert registry.instruction_map == {}

def test_global_registry_singleton():
    """Test that get_registry() always returns the same global instance."""
    reg1 = get_registry()
    reg2 = get_registry()
    
    # Check identity
    assert reg1 is reg2
    
    # Verify it is an instance of AgentRegistry
    assert isinstance(reg1, AgentRegistry)

# ==========================================
# 2. Definitions and Executions
# ==========================================

def test_register_definition():
    """Test registering a static definition (e.g., a Prompt or Tool)."""
    registry = AgentRegistry()
    key = "file.py:PROMPT:welcome_message"
    kind = "PROMPT"
    metadata = {"line_number": 10, "preview": "Hello user"}

    registry.register_definition(key, kind, metadata)

    assert key in registry.definitions
    entry = registry.definitions[key]
    assert entry["type"] == kind
    assert entry["line_number"] == 10
    assert entry["preview"] == "Hello user"

def test_register_duplicate_definition():
    """Test that registering the same definition key twice updates/maintains it without raising errors."""
    registry = AgentRegistry()
    key = "file.py:TOOL:search"
    
    # First registration
    registry.register_definition(key, "TOOL", {"ver": 1})
    # Second registration
    registry.register_definition(key, "TOOL", {"ver": 2})

    # Should contain the latest data (dictionary behavior)
    assert len(registry.definitions) == 1
    assert registry.definitions[key]["ver"] == 2

def test_register_execution():
    """Test registering a runtime execution."""
    registry = AgentRegistry()
    key = "file.py:PROMPT:welcome_message"

    # Initially empty
    assert key not in registry.executions

    # Register execution
    registry.register_execution(key)
    
    assert key in registry.executions
    assert len(registry.executions) == 1

    # Register again (set behavior: idempotency)
    registry.register_execution(key)
    assert len(registry.executions) == 1

# ==========================================
# 3. Content Mapping (Canonical IDs)
# ==========================================

def test_register_content_map():
    """Test manual registration of content hash to ID mapping."""
    registry = AgentRegistry()
    content = "You are a helpful assistant."
    known_id = "static_file.py:PROMPT:sys_msg"

    # Manually map content to an ID
    registry.register_content_map(content, known_id)

    # Verify MD5 hash storage
    expected_hash = hashlib.md5(content.encode("utf-8")).hexdigest()
    assert expected_hash in registry.content_map
    assert registry.content_map[expected_hash] == known_id

def test_get_canonical_id_new_content():
    """Test retrieving a canonical ID for content never seen before.

    It should register the 'current_id' provided.
    """
    registry = AgentRegistry()
    content = "New template content"
    current_id = "runtime_generated_id"

    # Call get_canonical_id
    returned_id = registry.get_canonical_id(content, current_id)

    # Since it's new, it should return the current_id
    assert returned_id == current_id
    
    # And verify it is now stored in the map
    content_hash = hashlib.md5(content.encode("utf-8")).hexdigest()
    assert registry.content_map[content_hash] == current_id

def test_get_canonical_id_existing_content():
    """Test retrieving a canonical ID for content that already exists.

    It should return the OLD ID (linking runtime usage to static definition).
    """
    registry = AgentRegistry()
    content = "Shared content"
    static_id = "static_file.py:PROMPT:original"
    runtime_id = "runtime_obj:PROMPT:dynamic"

    # 1. Register the static definition hash first
    registry.register_content_map(content, static_id)

    # 2. Try to get ID using a different runtime ID
    returned_id = registry.get_canonical_id(content, runtime_id)

    # It should match the STATIC ID, ignoring the runtime_id
    assert returned_id == static_id
    assert returned_id != runtime_id

# ==========================================
# 4. Business Decisions
# ==========================================

def test_register_decision_hit():
    """Test registering observed values for business decisions."""
    registry = AgentRegistry()
    decision_id = "intent_classification"

    # Register different values
    registry.register_decision_hit(decision_id, "REFUND")
    registry.register_decision_hit(decision_id, "SALES")
    
    # Register a duplicate value
    registry.register_decision_hit(decision_id, "REFUND")

    hits = registry.decision_hits[decision_id]
    
    assert isinstance(hits, set)
    assert len(hits) == 2
    assert "REFUND" in hits
    assert "SALES" in hits

def test_register_decision_hit_types():
    """Test that non-string values are converted to strings when registered."""
    registry = AgentRegistry()
    decision_id = "confidence_score"

    # Register float and int
    registry.register_decision_hit(decision_id, 0.9)
    registry.register_decision_hit(decision_id, 1)

    hits = registry.decision_hits[decision_id]
    
    assert "0.9" in hits
    assert "1" in hits

# ==========================================
# 5. Cleanup and Reset
# ==========================================

def test_clear_registry():
    """Test that clear() wipes all data from the registry."""
    registry = AgentRegistry()
    
    # Populate data
    registry.register_definition("id1", "TOOL", {})
    registry.register_execution("id1")
    registry.register_decision_hit("dec1", "val")
    registry.register_content_map("content", "id1")
    registry.counters["foo"] = 1
    registry.instruction_map[("foo", 1, 0)] = "bar"

    # Verify not empty
    assert len(registry.definitions) > 0
    assert len(registry.executions) > 0

    # Act
    registry.clear()

    # Assert empty
    assert registry.definitions == {}
    assert registry.executions == set()
    assert registry.decision_hits == {}
    assert registry.content_map == {}
    assert registry.counters == {}
    assert registry.instruction_map == {}

def test_reset_alias():
    """Test that reset() is an alias for clear()."""
    registry = AgentRegistry()
    registry.register_execution("id1")
    
    registry.reset()
    
    assert len(registry.executions) == 0