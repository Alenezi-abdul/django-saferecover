"""django-saferecover: account recovery that is safe by default, for Django."""
from .integration import get_recover
from ._core import SafeRecover, Hooks, Config, RecoveryError, WeakPassword

__all__ = ["get_recover", "SafeRecover", "Hooks", "Config", "RecoveryError", "WeakPassword"]
__version__ = "0.1.0"
