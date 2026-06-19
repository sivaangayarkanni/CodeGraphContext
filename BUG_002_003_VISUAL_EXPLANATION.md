# Visual Explanation: BUG-002 & BUG-003 Fix

## The Problem: Incorrect Call Graph

### Code Example
```python
def f1(x): return x + 1
def f2(x): return x * 2
def f3(x): return x - 3

result = f1(f2(f3(10)))
```

### BEFORE the Fix (WRONG) ❌

```
┌─────────────┐
│  <module>   │
└──────┬──────┘
       │
       ├─────────┐
       │         │
       ▼         ▼
    ┌────┐   ┌────┐
    │ f1 │   │ f2 │ ❌ Should be f1 → f2
    └────┘   └─┬──┘
               │
               ▼
            ┌────┐
            │ f3 │ ❌ Should be f2 → f3
            └────┘
```

**Problem**: All calls appear to come from `<module>`, which is incorrect!

### AFTER the Fix (CORRECT) ✅

```
┌─────────────┐
│  <module>   │
└──────┬──────┘
       │
       ▼
    ┌────┐
    │ f1 │ ✅ Called by <module>
    └─┬──┘
      │
      ▼
    ┌────┐
    │ f2 │ ✅ Called by f1 (nested in f1's arguments)
    └─┬──┘
      │
      ▼
    ┌────┐
    │ f3 │ ✅ Called by f2 (nested in f2's arguments)
    └────┘
```

**Solution**: Proper chain of calls representing actual execution flow!

---

## How the Fix Works: Tree Walking

### AST Structure for `f1(f2(f3(10)))`

```
assignment_statement
  ├─ identifier: result
  └─ call [f1 CALL]
      ├─ function: identifier(f1)
      └─ arguments
          └─ call [f2 CALL]
              ├─ function: identifier(f2)
              └─ arguments
                  └─ call [f3 CALL]
                      ├─ function: identifier(f3)
                      └─ arguments
                          └─ integer: 10
```

### Walk Through with Fix Applied

#### Step 1: Walking Module Level
```
_walk_call_tree(root_node, enclosing_caller=None, enclosing_function=None)
  │
  ├─ Encounters: call node for f1
  │  └─> _record_call(f1, enclosing_caller=None, enclosing_function=None)
  │      Context: (<module>, module, line) ✅
  │
  └─ Then walks f1's arguments with: enclosing_caller="f1"
```

**Result**: `<module>` → `f1` edge created ✅

#### Step 2: Walking f1's Arguments
```
_walk_call_tree(f1_arguments, enclosing_caller="f1", enclosing_function=None)
  │
  ├─ Encounters: call node for f2
  │  └─> _record_call(f2, enclosing_caller="f1", enclosing_function=None)
  │      Context: (f1, function, line) ✅
  │
  └─ Then walks f2's arguments with: enclosing_caller="f2"
```

**Result**: `f1` → `f2` edge created ✅

#### Step 3: Walking f2's Arguments
```
_walk_call_tree(f2_arguments, enclosing_caller="f2", enclosing_function=None)
  │
  ├─ Encounters: call node for f3
  │  └─> _record_call(f3, enclosing_caller="f2", enclosing_function=None)
  │      Context: (f2, function, line) ✅
  │
  └─ Then walks f3's arguments with: enclosing_caller="f3"
```

**Result**: `f2` → `f3` edge created ✅

---

## Nested Calls Inside Functions

### Code Example
```python
def helper1(x): return x + 1
def helper2(x): return x * 2
def helper3(x): return x - 3

def main():
    result = helper1(helper2(helper3(10)))
```

### Call Graph (CORRECT) ✅

```
┌─────────────┐
│  <module>   │
└─────────────┘

┌────────┐
│  main  │ (function definition)
└───┬────┘
    │
    ▼
 ┌─────────┐
 │ helper1 │ ✅ Called by main
 └────┬────┘
      │
      ▼
 ┌─────────┐
 │ helper2 │ ✅ Called by helper1
 └────┬────┘
      │
      ▼
 ┌─────────┐
 │ helper3 │ ✅ Called by helper2
 └─────────┘
```

### Walk Through

#### Step 1: Encounter Function Definition
```
_walk_call_tree(root, enclosing_caller=None, enclosing_function=None)
  │
  └─ Encounters: function_definition for "main"
      └─> _walk_call_tree(main_body, enclosing_caller=None, enclosing_function="main")
```

#### Step 2: Walking main's Body
```
_walk_call_tree(main_body, enclosing_caller=None, enclosing_function="main")
  │
  ├─ Encounters: call node for helper1
  │  └─> _record_call(helper1, enclosing_caller=None, enclosing_function="main")
  │      Context: (main, function, line) ✅
  │
  └─ Then walks helper1's arguments with: enclosing_caller="helper1"
```

**Result**: `main` → `helper1` edge created ✅

#### Step 3: Walking helper1's Arguments (still inside main)
```
_walk_call_tree(helper1_args, enclosing_caller="helper1", enclosing_function="main")
  │
  ├─ Encounters: call node for helper2
  │  └─> _record_call(helper2, enclosing_caller="helper1", enclosing_function="main")
  │      Context: (helper1, function, line) ✅ (enclosing_caller wins!)
  │
  └─ Then walks helper2's arguments with: enclosing_caller="helper2"
```

**Result**: `helper1` → `helper2` edge created ✅

---

## Context Priority in `_record_call`

The fix uses this priority order:

```python
if enclosing_caller:
    # HIGHEST PRIORITY: Nested call relationship
    context = (enclosing_caller, "function", line)
    
elif enclosing_function:
    # MEDIUM PRIORITY: Call from within a function body
    context = (enclosing_function, "function", line)
    
else:
    # LOWEST PRIORITY: Module or class level call
    context = self._get_parent_context(call_node)
```

### Priority Examples

| Scenario | enclosing_caller | enclosing_function | Resulting Context |
|----------|------------------|-------------------|-------------------|
| `f1(f2())` - f2 | `"f1"` | `None` | `("f1", "function")` ✅ |
| Inside main: `f1()` | `None` | `"main"` | `("main", "function")` ✅ |
| Module level: `f1()` | `None` | `None` | `("<module>", "module")` ✅ |
| Inside main: `f1(f2())` - f2 | `"f1"` | `"main"` | `("f1", "function")` ✅ |

---

## Key Insight: The Chain Effect

The magic happens because each call's arguments are walked with the **called function** as the new `enclosing_caller`:

```
f1(f2(f3(10)))

Walk f1: enclosing_caller=None
  └─> Record: <module> → f1
  └─> Walk f1's args: enclosing_caller="f1"
      └─> Walk f2: enclosing_caller="f1"
          └─> Record: f1 → f2
          └─> Walk f2's args: enclosing_caller="f2"
              └─> Walk f3: enclosing_caller="f2"
                  └─> Record: f2 → f3
                  └─> Walk f3's args: enclosing_caller="f3"
                      └─> No more calls
```

This creates a perfect chain of relationships! 🎯

---

## Summary

### What Changed
1. **Added function definition tracking** - Know when we're inside a function
2. **Pass called function name as enclosing_caller** - Chain nested calls correctly
3. **Priority-based context resolution** - Use the most specific context available

### Impact
- ✅ Nested calls create proper Function → Function edges
- ✅ Call graphs accurately represent execution flow
- ✅ Onboarding examples work correctly
- ✅ No regression on simple calls

### Result
**Accurate, useful call graphs that developers can trust!** 🚀
