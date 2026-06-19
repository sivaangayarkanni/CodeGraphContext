"""
Test for BUG-002 & BUG-003: Nested Function Call Graph Analysis
Ensures that nested function calls like f1(f2(f3())) create proper Function→Function CALLS edges.
"""

import pytest
from tree_sitter import Parser
from pathlib import Path
from codegraphcontext.tools.languages.python import PythonTreeSitterParser
from codegraphcontext.utils.tree_sitter_manager import get_tree_sitter_manager


class _DummyGenericParserWrapper:
    def __init__(self):
        self.language_name = "python"
        self.ts_manager = get_tree_sitter_manager()
        self.language = self.ts_manager.get_language_safe("python")
        self.parser = Parser(self.language)


def test_nested_function_calls_create_proper_edges():
    """
    BUG-002/003: Nested calls like f1(f2(f3(10))) should create:
    - <module> → f1
    - f1 → f2
    - f2 → f3
    
    NOT just:
    - <module> → f1
    - <module> → f2
    - <module> → f3
    """
    code = """
def f1(x): return x + 1
def f2(x): return x * 2
def f3(x): return x - 3

result = f1(f2(f3(10)))
"""
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    # Find the three function calls
    f1_call = next((c for c in calls if c["name"] == "f1"), None)
    f2_call = next((c for c in calls if c["name"] == "f2"), None)
    f3_call = next((c for c in calls if c["name"] == "f3"), None)
    
    assert f1_call is not None, "f1 call should be recorded"
    assert f2_call is not None, "f2 call should be recorded"
    assert f3_call is not None, "f3 call should be recorded"
    
    # Check f1 context - should be called by <module>
    assert f1_call["context"][0] == "<module>" or f1_call["context"][0] is None, \
        "f1 should be called by <module>, got: {}".format(f1_call["context"])
    
    # BUG FIX ASSERTION: f2 should be called by f1, not <module>
    assert f2_call["context"][0] == "f1", \
        "BUG-002 FIX: f2 should be called by f1, got: {}".format(f2_call["context"])
    assert f2_call["context"][1] == "function", \
        "f2's context type should be 'function', got: {}".format(f2_call["context"][1])
    
    # BUG FIX ASSERTION: f3 should be called by f2, not <module>
    assert f3_call["context"][0] == "f2", \
        "BUG-002 FIX: f3 should be called by f2, got: {}".format(f3_call["context"])
    assert f3_call["context"][1] == "function", \
        "f3's context type should be 'function', got: {}".format(f3_call["context"][1])


def test_deeply_nested_calls():
    """Test calls nested more than 3 levels deep"""
    code = """
def a(x): return x
def b(x): return x
def c(x): return x
def d(x): return x
def e(x): return x

result = a(b(c(d(e(42)))))
"""
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    # Create a map of function calls
    call_map = {c["name"]: c for c in calls}
    
    # Verify the chain: <module> → a → b → c → d → e
    assert call_map["a"]["context"][0] in ("<module>", None)
    assert call_map["b"]["context"][0] == "a"
    assert call_map["c"]["context"][0] == "b"
    assert call_map["d"]["context"][0] == "c"
    assert call_map["e"]["context"][0] == "d"


def test_nested_calls_in_function_body():
    """Test nested calls that occur inside a function definition"""
    code = """
def helper1(x): return x + 1
def helper2(x): return x * 2
def helper3(x): return x - 3

def main():
    result = helper1(helper2(helper3(10)))
    return result
"""
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    # Find the nested calls
    h1_call = next((c for c in calls if c["name"] == "helper1"), None)
    h2_call = next((c for c in calls if c["name"] == "helper2"), None)
    h3_call = next((c for c in calls if c["name"] == "helper3"), None)
    
    assert h1_call is not None
    assert h2_call is not None
    assert h3_call is not None
    
    # helper1 should be called by main (the function it's inside)
    assert h1_call["context"][0] == "main", \
        "helper1 should be called by main, got: {}".format(h1_call["context"])
    
    # helper2 should be called by helper1 (nested)
    assert h2_call["context"][0] == "helper1", \
        "helper2 should be called by helper1, got: {}".format(h2_call["context"])
    
    # helper3 should be called by helper2 (nested)
    assert h3_call["context"][0] == "helper2", \
        "helper3 should be called by helper2, got: {}".format(h3_call["context"])


def test_method_chaining_vs_nested_calls():
    """Test that method chaining (text.strip().lower()) is different from nested calls"""
    code = """
text = '  Hello  '
result = text.strip().lower()
"""
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    # Method chaining should still be recorded (implementation specific)
    # This test just ensures we don't break existing behavior
    assert len(calls) >= 2, "Should record method calls in chain"


def test_multiple_nested_calls_same_line():
    """Test multiple nested call expressions on the same line"""
    code = """
def f1(x): return x
def f2(x): return x
def f3(x): return x
def f4(x): return x

# Two separate nested calls
result1 = f1(f2(10))
result2 = f3(f4(20))
"""
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    # Should have 4 calls total
    assert len([c for c in calls if c["name"] in ("f1", "f2", "f3", "f4")]) == 4
    
    # Verify both nested pairs
    f1_calls = [c for c in calls if c["name"] == "f1"]
    f2_calls = [c for c in calls if c["name"] == "f2"]
    f3_calls = [c for c in calls if c["name"] == "f3"]
    f4_calls = [c for c in calls if c["name"] == "f4"]
    
    assert f1_calls[0]["context"][0] in ("<module>", None)
    assert f2_calls[0]["context"][0] == "f1"
    assert f3_calls[0]["context"][0] in ("<module>", None)
    assert f4_calls[0]["context"][0] == "f3"


def test_closure_nested_calls():
    """Test nested calls with closures like make_adder(2)(8)"""
    code = """
def make_adder(n):
    def adder(x):
        return x + n
    return adder

result = make_adder(2)(8)
"""
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    # Find make_adder calls - there should be at least one
    make_adder_calls = [c for c in calls if c["name"] == "make_adder"]
    
    assert len(make_adder_calls) >= 1, "Should record make_adder call"
    
    # The first make_adder should be called by <module>
    assert make_adder_calls[0]["context"][0] in ("<module>", None)
    
    # Note: The second call (the result of make_adder being called) 
    # might not be parseable as a simple function call since it's calling
    # the return value. This is a known limitation of static analysis.


def test_no_regression_simple_calls():
    """Ensure simple non-nested calls still work correctly"""
    code = """
def func1(): pass
def func2(): pass
def func3(): pass

func1()
func2()
func3()
"""
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    # All three calls should be at module level
    for call in calls:
        if call["name"] in ("func1", "func2", "func3"):
            assert call["context"][0] in ("<module>", None), \
                f"{call['name']} should be called by <module>, got: {call['context']}"
