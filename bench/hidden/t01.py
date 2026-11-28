from _common import ok
s = open("README.md", encoding="utf-8").read()
ok("recieve" not in s, "typo still present")
ok("Petite bibliothèque" in s and "Tests :" in s, "README damaged")
print("PASS")
