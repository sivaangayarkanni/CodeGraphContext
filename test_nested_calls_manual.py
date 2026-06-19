"""
Manual test script to verify BUG-002 & BUG-003 fix for nested function calls.
This can be run directly without installing the package.
"""

import sys
from pathlib import Path

# Add src to path so we can import
sys.path.insert(0, str(Path(__file__).parent / "src"))

from tree_sitter import Parser
from codegraphcontext.tools.languages.python import PythonTreeSitterParser
from codegraphcontext.utils.tree_sitter_manager import get_tree_sitter_manager


class _DummyGenericParserWrapper:
    def __init__(self):
        self.language_name = "python"
        self.ts_manager = get_tree_sitter_manager()
        self.language = self.ts_manager.get_language_safe("python")
        self.parser = Parser(self.language)


def test_nested_calls():
    """Test that nested function calls create proper edges"""
    print("=" * 70)
    print("Testing BUG-002 & BUG-003 Fix: Nested Function Call Analysis")
    print("=" * 70)
    
    code = """
def f1(x): return x + 1
def f2(x): return x * 2
def f3(x): return x - 3

result = f1(f2(f3(10)))
"""
    
    print("\nTest Code:")
    print(code)
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    print("\nExtracted Function Calls:")
    print("-" * 70)
    for call in calls:
        print(f"  {call['name']:10} | context: {call['context']}")
    
    # Find the three function calls
    f1_call = next((c for c in calls if c["name"] == "f1"), None)
    f2_call = next((c for c in calls if c["name"] == "f2"), None)
    f3_call = next((c for c in calls if c["name"] == "f3"), None)
    
    print("\nVerification:")
    print("-" * 70)
    
    # Verify f1 context
    if f1_call:
        caller = f1_call["context"][0]
        expected = "<module> or None"
        status = "✓" if caller in ("<module>", None) else "✗"
        print(f"  {status} f1 called by: {caller} (expected: {expected})")
    else:
        print("  ✗ f1 call not found!")
    
    # Verify f2 context (THE KEY FIX)
    if f2_call:
        caller = f2_call["context"][0]
        expected = "f1"
        status = "✓" if caller == expected else "✗"
        print(f"  {status} f2 called by: {caller} (expected: {expected}) [BUG-002 FIX]")
    else:
        print("  ✗ f2 call not found!")
    
    # Verify f3 context (THE KEY FIX)
    if f3_call:
        caller = f3_call["context"][0]
        expected = "f2"
        status = "✓" if caller == expected else "✗"
        print(f"  {status} f3 called by: {caller} (expected: {expected}) [BUG-003 FIX]")
    else:
        print("  ✗ f3 call not found!")
    
    # Overall result
    all_correct = (
        f1_call and f1_call["context"][0] in ("<module>", None) and
        f2_call and f2_call["context"][0] == "f1" and
        f3_call and f3_call["context"][0] == "f2"
    )
    
    print("\n" + "=" * 70)
    if all_correct:
        print("✓ ALL TESTS PASSED - Nested calls are properly tracked!")
    else:
        print("✗ TESTS FAILED - Nested calls not properly tracked")
    print("=" * 70)
    
    return all_correct


def test_nested_in_function():
    """Test nested calls inside a function body"""
    print("\n\n" + "=" * 70)
    print("Testing Nested Calls Inside Function Body")
    print("=" * 70)
    
    code = """
def helper1(x): return x + 1
def helper2(x): return x * 2
def helper3(x): return x - 3

def main():
    result = helper1(helper2(helper3(10)))
    return result
"""
    
    print("\nTest Code:")
    print(code)
    
    wrapper = _DummyGenericParserWrapper()
    parser = PythonTreeSitterParser(wrapper)
    
    tree = wrapper.parser.parse(bytes(code, "utf8"))
    calls = parser._find_calls(tree.root_node)
    
    print("\nExtracted Function Calls:")
    print("-" * 70)
    for call in calls:
        print(f"  {call['name']:10} | context: {call['context']}")
    
    h1_call = next((c for c in calls if c["name"] == "helper1"), None)
    h2_call = next((c for c in calls if c["name"] == "helper2"), None)
    h3_call = next((c for c in calls if c["name"] == "helper3"), None)
    
    print("\nVerification:")
    print("-" * 70)
    
    if h1_call:
        caller = h1_call["context"][0]
        expected = "main"
        status = "✓" if caller == expected else "✗"
        print(f"  {status} helper1 called by: {caller} (expected: {expected})")
    else:
        print("  ✗ helper1 call not found!")
    
    if h2_call:
        caller = h2_call["context"][0]
        expected = "helper1"
        status = "✓" if caller == expected else "✗"
        print(f"  {status} helper2 called by: {caller} (expected: {expected})")
    else:
        print("  ✗ helper2 call not found!")
    
    if h3_call:
        caller = h3_call["context"][0]
        expected = "helper2"
        status = "✓" if caller == expected else "✗"
        print(f"  {status} helper3 called by: {caller} (expected: {expected})")
    else:
        print("  ✗ helper3 call not found!")
    
    all_correct = (
        h1_call and h1_call["context"][0] == "main" and
        h2_call and h2_call["context"][0] == "helper1" and
        h3_call and h3_call["context"][0] == "helper2"
    )
    
    print("\n" + "=" * 70)
    if all_correct:
        print("✓ ALL TESTS PASSED - Nested calls in functions work!")
    else:
        print("✗ TESTS FAILED - Nested calls in functions broken")
    print("=" * 70)
    
    return all_correct


if __name__ == "__main__":
    try:
        test1_passed = test_nested_calls()
        test2_passed = test_nested_in_function()
        
        print("\n\n" + "=" * 70)
        print("FINAL RESULT")
        print("=" * 70)
        if test1_passed and test2_passed:
            print("✓ BUG-002 & BUG-003 FIXED - All tests passed!")
            sys.exit(0)
        else:
            print("✗ Some tests failed - Fix incomplete")
            sys.exit(1)
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
