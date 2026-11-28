import ast
from _common import ok
tree = ast.parse(open("shopkit/tax.py", encoding="utf-8").read())
funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
ok(len(funcs) == 3, "functions changed")
ok(all(ast.get_docstring(f) for f in funcs), "missing docstring")
from shopkit.tax import gross_price, vat_amount
ok(gross_price(100, "DE") == 119.0 and vat_amount(50, "ES") == 10.5, "behaviour changed")
print("PASS")
