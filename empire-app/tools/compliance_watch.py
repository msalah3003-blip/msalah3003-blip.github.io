"""Thin shim. The excerpt audit moved to policy_excerpt_audit.py, which the compliance
line owns and guards against overwrites. Kept so older callers keep working.
"""
import os, runpy, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "policy_excerpt_audit.py")
if not os.path.exists(TARGET):
    sys.exit("policy_excerpt_audit.py is missing: the excerpt audit cannot run")
runpy.run_path(TARGET, run_name="__main__")
