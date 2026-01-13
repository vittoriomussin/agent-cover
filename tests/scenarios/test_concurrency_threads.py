"""Tests for Registry Thread Safety.

Ensures that the AgentRegistry handles concurrent writes from multiple threads correctly.
"""

import threading

from agent_cover.registry import AgentRegistry

# ==========================================
# 1. REGISTRY STRESS TEST
# ==========================================

def test_registry_thread_safety_stress_test():
    """Verifies that concurrent writes from different threads do not corrupt the registry."""
    registry = AgentRegistry()
    num_threads = 10
    writes_per_thread = 100
    
    def worker(thread_id):
        for i in range(writes_per_thread):
            # Register concurrent definitions and executions
            key = f"THREAD_{thread_id}:ITEM_{i}"
            registry.register_definition(key, "TEST", {})
            registry.register_execution(key)
            
            # Stress internal counters (instruction_map logic simulation)
            # Testing logic on shared keys to check for race conditions
            shared_key = f"SHARED_ITEM_{i}"
            registry.register_execution(shared_key)

    threads = []
    for i in range(num_threads):
        t = threading.Thread(target=worker, args=(i,))
        threads.append(t)
        t.start()
        
    for t in threads:
        t.join()
        
    # Integrity Verification
    # 1. Total unique keys
    expected_unique = num_threads * writes_per_thread
    unique_keys = [k for k in registry.executions if k.startswith("THREAD")]
    assert len(unique_keys) == expected_unique
    
    # 2. Shared keys (All must be present, none lost due to race conditions)
    shared_keys = [k for k in registry.executions if k.startswith("SHARED")]
    assert len(shared_keys) == writes_per_thread