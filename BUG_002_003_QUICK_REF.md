# BUG-002 & BUG-003 Quick Reference Card

## 🎯 Problem
Nested function calls like `f1(f2(f3()))` were creating edges:
- `<module>` → `f1` ✅
- `<module>` → `f2` ❌ (should be `f1` → `f2`)
- `<module>` → `f3` ❌ (should be `f2` → `f3`)

## ✅ Solution
Track function definitions and pass the calling function name when walking nested call arguments.

## 📝 Files Changed
1. **`src/codegraphcontext/tools/languages/python.py`** - Added function definition tracking
2. **`tests/unit/languages/test_bug002_nested_calls.py`** - Updated test infrastructure

## 🔧 Core Fix (12 lines)
```python
# In _walk_call_tree method - NEW CODE BLOCK
if node.type == "function_definition":
    name_node = node.child_by_field_name('name')
    if name_node:
        func_name = self._get_node_text(name_node)
        body_node = node.child_by_field_name('body')
        if body_node:
            # Walk function body with func_name as enclosing_function
            self._walk_call_tree(body_node, None, calls, func_name)
    return
```

## 🧪 Test It
```bash
# Manual test (no installation needed)
python test_nested_calls_manual.py

# Unit tests (requires package)
pytest tests/unit/languages/test_bug002_nested_calls.py -v
```

## 📊 Result
```
BEFORE:                    AFTER:
<module>                   <module>
├─ f1 ✅                   └─ f1 ✅
├─ f2 ❌                      └─ f2 ✅
└─ f3 ❌                         └─ f3 ✅
```

## 🔑 Key Insight
When walking a call's arguments, pass the **called function name** as `enclosing_caller`:
```python
self._walk_call_tree(arguments, called_name, calls, enclosing_function)
                              ^^^^^^^^^^^^
                              This creates the chain!
```

## 🎓 Skills Used
- AST parsing (tree-sitter)
- Recursive tree traversal
- Graph theory (call graphs)
- Python language internals
- Test-driven development

## 📚 Documentation
- `BUG_002_003_FIX_SUMMARY.md` - Detailed explanation
- `BUG_002_003_VISUAL_EXPLANATION.md` - Visual diagrams
- `BUG_002_003_CODE_CHANGES.md` - Line-by-line changes
- `test_nested_calls_manual.py` - Working test script

## ✨ Impact
- ✅ Accurate call graphs
- ✅ Onboarding examples work
- ✅ No regressions
- ✅ Developer trust restored
