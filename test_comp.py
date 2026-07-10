from ai_engine.tools.complexity_analyzer import ComplexityAnalyzer

analyzer = ComplexityAnalyzer()

# 1. The Nightmare Python Function
bad_python = """
def nightmare_function(data):
""" + ("    # padding line to trigger the LOC > 50 flag\n" * 55) + """
    if data:
        for item in data:
            if item:
                while True:
                    try:
                        if item == 1: pass
                        elif item == 2: pass
                        elif item == 3: pass
                        break
                    except Exception:
                        pass
    return True
"""

# 2. Unsupported Language
bad_cobol = "IDENTIFICATION DIVISION.\nPROGRAM-ID. HELLO."

print("--- Running DevSight Complexity Analyzer ---\n")

print("🔍 Testing Python File (Expecting High Complexity & Nesting)...")
py_result = analyzer._run(code=bad_python, filename="math_stuff.py")

if isinstance(py_result, list):
    for item in py_result:
        print(f"✅ Found Function: {item.get('name', 'Unknown')}")
        print(f"   - Cyclomatic Complexity: {item.get('complexity', 0)}")
        print(f"   - Max Nesting Depth: {item.get('max_nesting', 0)}")
        print(f"   - Flags Triggered: {item.get('flags', [])}\n")

print("🔍 Testing Unsupported File (.cobol)...")
cobol_result = analyzer._run(code=bad_cobol, filename="legacy.cobol")

if "unsupported" in str(cobol_result).lower() or getattr(cobol_result, "unsupported", False):
    print("✅ SUCCESS! Gracefully flagged as unsupported without crashing.")
else:
    print(f"⚠️ Unexpected COBOL result: {cobol_result}")