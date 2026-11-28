from _common import ok
from shopkit.repo import UserRepo
r = UserRepo()
r.add("a@x.io", "Alice"); r.add("b@x.io", "Bob")
ok(len(r.find_by_email("a@x.io")) == 1, "normal lookup")
ok(r.find_by_email("' OR '1'='1") == [], "injection returns rows")
ok(r.find_by_email("o'neil@x.io") == [], "quote breaks query")
print("PASS")
