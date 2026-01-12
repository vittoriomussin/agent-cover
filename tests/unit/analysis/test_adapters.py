"""Tests for Data Structure Adapters.

This module validates the logic of the `agent_cover.instrumentation.structures.adapters` module.
It ensures that:
1. Dataclasses are correctly identified, inspected, and converted to dictionaries.
2. Pydantic models (both V1 and V2) are handled gracefully via dependency injection/mocking.
3. The AdapterRegistry correctly manages priorities, registration, and singletons.
"""

from dataclasses import dataclass
from typing import List
from unittest.mock import MagicMock

import pytest

from agent_cover.instrumentation.structures.adapters import (
    AdapterRegistry,
    DataclassAdapter,
    PydanticAdapter,
    get_default_adapter_registry,
)

# ==========================================
# 1. DATACLASS ADAPTER TESTS
# ==========================================

@dataclass
class UserDataclass:
    """Sample dataclass for testing."""
    name: str
    age: int
    tags: List[str]

class PlainClass:
    """Standard class for negative testing."""
    pass

def test_dataclass_adapter_handling():
    """Verifies complete support for standard Python dataclasses."""
    adapter = DataclassAdapter()
    
    # 1. Class Detection
    assert adapter.can_handle_class(UserDataclass) is True
    assert adapter.can_handle_class(PlainClass) is False
    assert adapter.can_handle_class(dict) is False
    
    # 2. Instance Detection
    instance = UserDataclass(name="Alice", age=30, tags=["admin"])
    assert adapter.can_handle_instance(instance) is True
    assert adapter.can_handle_instance({"a": 1}) is False
    assert adapter.can_handle_instance(PlainClass()) is False

    # 3. Field Extraction
    fields = adapter.get_fields(UserDataclass)
    assert "name" in fields
    assert isinstance(fields["name"], str)
    assert isinstance(fields["age"], int)
    assert fields["tags"] == List[str]

    # 4. Conversion to Dict
    data = adapter.to_dict(instance)
    assert data == {"name": "Alice", "age": 30, "tags": ["admin"]}


# ==========================================
# 2. PYDANTIC ADAPTER TESTS (MOCKED)
# ==========================================

def test_pydantic_adapter_missing_module():
    """Verifies graceful degradation when Pydantic is not installed or injection is None.

    The adapter should return False for all checks instead of crashing.
    """
    # Simulate failed initialization (module = None)
    adapter = PydanticAdapter(pydantic_module=None)
    # Force internal BaseModel to None to simulate ImportError caught in __init__
    adapter.BaseModel = None
    
    # Should safely return False
    assert adapter.can_handle_class(UserDataclass) is False
    assert adapter.can_handle_instance(UserDataclass("a", 1, [])) is False

def test_pydantic_adapter_v1_logic():
    """Simulates Pydantic V1 behavior (usage of .dict() and __fields__).
    
    Uses Dependency Injection to avoid needing the real library.
    """
    # 1. Create a Fake Pydantic Module and Base Class
    class FakeBaseModel:
        pass

    mock_module = MagicMock()
    mock_module.BaseModel = FakeBaseModel

    # 2. Define a "V1" Model inheriting from the Fake Base
    class MockV1Model(FakeBaseModel):
        # V1 uses __fields__
        __fields__ = {
            "f1": type("Field", (), {"type_": int}),
            "f2": type("Field", (), {"type_": str})
        }
        def dict(self):
            return {"f1": 100, "f2": "test"}

    # 3. Initialize Adapter with injected mock
    adapter = PydanticAdapter(pydantic_module=mock_module)
    
    # Test Class Detection
    assert adapter.can_handle_class(MockV1Model) is True
    assert adapter.can_handle_class(FakeBaseModel) is False  # Should not handle the base itself

    # Test Instance Detection
    inst = MockV1Model()
    assert adapter.can_handle_instance(inst) is True

    # Test Field Extraction (V1 fallback)
    fields = adapter.get_fields(MockV1Model)
    assert "f1" in fields
    assert "f2" in fields

    # Test Conversion (V1 fallback to .dict())
    data = adapter.to_dict(inst)
    assert data == {"f1": 100, "f2": "test"}

def test_pydantic_adapter_v2_logic():
    """Simulates Pydantic V2 behavior (usage of .model_dump() and model_fields)."""
    # 1. Create a Fake Pydantic Module and Base Class
    class FakeBaseModelV2:
        pass

    mock_module = MagicMock()
    mock_module.BaseModel = FakeBaseModelV2

    # 2. Define a "V2" Model
    class MockV2Model(FakeBaseModelV2):
        # V2 uses model_fields and annotations
        model_fields = {
            "f2": type("FieldInfo", (), {"annotation": str})
        }
        def model_dump(self):
            return {"f2": "val"}
            
    # 3. Initialize Adapter
    adapter = PydanticAdapter(pydantic_module=mock_module)
    
    # Test Class Detection
    assert adapter.can_handle_class(MockV2Model) is True

    # Test Field Extraction (V2 priority)
    fields = adapter.get_fields(MockV2Model)
    assert "f2" in fields

    # Test Conversion (V2 priority to .model_dump())
    inst = MockV2Model()
    data = adapter.to_dict(inst)
    assert data["f2"] == "val"

def test_pydantic_robustness_on_bad_inputs():
    """Verifies that can_handle_class does not raise TypeError when passed non-class objects or incompatible types while Pydantic is loaded."""
    class FakeBase: 
        pass
    mock_module = MagicMock()
    mock_module.BaseModel = FakeBase
    
    adapter = PydanticAdapter(pydantic_module=mock_module)

    # Passing a string or integer should just return False, not crash
    assert adapter.can_handle_class("Not A Class") is False
    assert adapter.can_handle_class(123) is False
    assert adapter.can_handle_class(None) is False


# ==========================================
# 3. REAL INTEGRATION TEST (CONDITIONAL)
# ==========================================

def test_pydantic_real_integration():
    """If Pydantic is actually installed in the environment, verifies that the adapter works with real Pydantic objects."""
    try:
        from pydantic import BaseModel
    except ImportError:
        pytest.skip("Pydantic not installed in the environment.")

    # Define a real model
    class RealModel(BaseModel):
        x: int
        y: int

    # Initialize adapter (will auto-import pydantic internally)
    adapter = PydanticAdapter()

    assert adapter.can_handle_class(RealModel) is True
    
    instance = RealModel(x=10, y=20)
    assert adapter.can_handle_instance(instance) is True
    
    data = adapter.to_dict(instance)
    assert data == {"x": 10, "y": 20}


# ==========================================
# 4. ADAPTER REGISTRY TESTS
# ==========================================

def test_adapter_registry_lifecycle():
    """Verifies registration, retrieval, and clearing of adapters."""
    reg = AdapterRegistry()
    reg.clear()  # Start clean
    
    # Create a mock adapter
    mock_adapter = MagicMock()
    # It says "Yes" to UserDataclass
    mock_adapter.can_handle_class.return_value = True
    
    # 1. Register logic
    reg.register(mock_adapter)
    
    # 2. Retrieval logic
    found = reg.get_adapter_for_class(UserDataclass)
    assert found is mock_adapter
    
    # 3. Negative case
    mock_adapter.can_handle_class.return_value = False
    assert reg.get_adapter_for_class(UserDataclass) is None

def test_adapter_registry_priority():
    """Verifies that the Registry acts as a Stack (LIFO).

    The last registered adapter should be checked first.
    """
    reg = AdapterRegistry()
    reg.clear()

    adapter_low_prio = MagicMock()
    adapter_low_prio.can_handle_class.return_value = True
    
    adapter_high_prio = MagicMock()
    adapter_high_prio.can_handle_class.return_value = True

    # Register low priority first
    reg.register(adapter_low_prio)
    # Register high priority second (inserts at 0)
    reg.register(adapter_high_prio)

    # Should return the one registered last
    found = reg.get_adapter_for_class(UserDataclass)
    assert found is adapter_high_prio

def test_adapter_registry_instance_retrieval():
    """Verifies retrieving an adapter for a specific object instance."""
    reg = AdapterRegistry()
    reg.clear()

    mock_adapter = MagicMock()
    mock_adapter.can_handle_instance.return_value = True

    reg.register(mock_adapter)

    obj = UserDataclass("Bob", 40, [])
    found = reg.get_adapter_for_instance(obj)
    
    assert found is mock_adapter
    mock_adapter.can_handle_instance.assert_called_with(obj)

def test_default_registry_singleton():
    """Verifies that get_default_adapter_registry returns the singleton instance."""
    r1 = get_default_adapter_registry()
    r2 = get_default_adapter_registry()
    
    assert r1 is r2
    assert isinstance(r1, AdapterRegistry)
    # Ensure default adapters are present (Pydantic, Dataclass)
    assert len(r1._adapters) >= 2