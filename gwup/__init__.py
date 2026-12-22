"""Old name of ottoupdater, kept so that existing airport scripts (`from gwup import ...`) still run."""
import sys

import ottoupdater

sys.modules[__name__] = ottoupdater
