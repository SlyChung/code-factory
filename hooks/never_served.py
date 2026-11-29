"""never_served.py -- one list of what is never served or read as a secret (v17.4, K5). Standard library only.

The factory's MCP server never serves these from a file root (factory_mcp/server.py), and the read hook refuses the millwright a
read, search or command naming one (hooks/read_fence/hook.py). One list, so the two never drift apart.
"""
import fnmatch

NEVER_DIRS = (".git", ".claude", "node_modules", "__pycache__", ".factory")   # .factory: v17.8, an agent's handoff note
NEVER_NAMES = ("*.env", ".env*", "mailroom.env", "mailroom.json", ".denylist.local", "*.bundle",
               "*.pem", "*.key", "id_rsa*", "id_ed25519*")


def secret_name(name):
    """True for a file name the never-served patterns cover (case ignored)."""
    return any(fnmatch.fnmatchcase(name.lower(), g) for g in NEVER_NAMES)
