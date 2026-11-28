import os, sys
sys.path.insert(0, os.getcwd())
def ok(cond, msg):
    if not cond:
        print("FAIL:", msg); sys.exit(1)
