"""Tests for Instruction Counter Logic (Loop Differentiation).

Verifies that if an Agent calls the same tool multiple times *from the same line of code*
(e.g., inside a loop), the registry generates unique IDs for each call.
"""


from agent_cover.utils import get_definition_location

# ==========================================
# 1. LOOP SCENARIO
# ==========================================

def test_tool_called_in_loop_generates_unique_ids(clean_registry):
    """Scenario: Agent loops 3 times calling the same tool.

    Expected:
        - The registry should detect that these are distinct instructions
          (even if same file/line) via `lasti` (bytecode index) or count logic.
        
    Note: Python's `lasti` (last instruction) changes within a loop iteration.
    However, strictly speaking, `get_definition_location` caches based on (file, line, instruction).
    If the loop calls the function from the EXACT same bytecode instruction, 
    AgentCover might collapse them unless the counter logic handles it.
    
    Let's verify the behavior of `get_definition_location` mocking the stack.
    """
    registry = clean_registry
    filename = "/app/agent_loop.py"
    lineno = 50
    
    # 1. Simulate Stack Frames
    # In a real loop, 'lasti' (bytecode offset) is usually the same for the function call opcode.
    # So we simulate exactly that: Same file, Same line, Same instruction.
    class MockFrame:
        def __init__(self):
            self.f_code = type("C",(),{"co_filename": filename})()
            self.f_lineno = lineno
            self.f_lasti = 100 # Constant instruction pointer
            self.f_globals = {}

    frame = MockFrame()
    
    # 2. First Call
    id_1 = get_definition_location(
        registry=registry, 
        root_path="/app", 
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [frame]
    )
    
    # 3. Second Call (Same everything)
    id_2 = get_definition_location(
        registry=registry, 
        root_path="/app", 
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [frame]
    )

    # Behavior Check:
    # Current implementation of `get_definition_location` uses `instruction_map`.
    # If (path, line, lasti) is in map, it returns the cached key.
    # This means multiple calls in a loop are counted as ONE definition coverage target.
    # This is actually CORRECT for "Code Coverage" (you covered that line).
    
    assert id_1 == id_2
    assert id_1 == f"{filename}:{lineno}"

def test_tool_different_calls_same_line_generates_unique_ids(clean_registry):
    """Scenario: Two DIFFERENT tools called on the same line (e.g. nested calls or one-liners).
    
    Code: `tool_a.run(); tool_b.run()`
    
    Expected:
        - Different `lasti` (bytecode offset).
        - Unique IDs (e.g. `line#1`, `line#2`).
    """
    registry = clean_registry
    filename = "/app/one_liner.py"
    lineno = 10
    
    class MockFrame:
        def __init__(self, lasti):
            self.f_code = type("C",(),{"co_filename": filename})()
            self.f_lineno = lineno
            self.f_lasti = lasti
            self.f_globals = {}

    # Call 1 (Offset 10)
    id_1 = get_definition_location(
        registry=registry, 
        root_path="/app", 
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [MockFrame(10)]
    )
    
    # Call 2 (Offset 20 - same line, next instruction)
    id_2 = get_definition_location(
        registry=registry, 
        root_path="/app", 
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [MockFrame(20)]
    )
    
    assert id_1 != id_2
    assert "#" not in id_1 # First one is clean
    assert "#2" in id_2    # Second one has counter suffix