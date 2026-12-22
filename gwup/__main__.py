"""`python -m gwup` still works; tools that look for this file (X-PlaneWEDBacklog) find the clone by it."""
import runpy

runpy.run_module("ottoupdater", run_name="__main__")
