"""API keys kept in Windows Credential Manager (18 Nov, with GUI stage 4).

    import credentials
    credentials.save("OPENAI_API_KEY", "sk-…")     # the window's Settings → Set API key…
    credentials.get("OPENAI_API_KEY")              # providers.py: used before the environment variable
    credentials.remove("OPENAI_API_KEY")

Why here and not in a file: Credential Manager encrypts the key with the person's Windows login, so it is
never in the project folder (config.toml, logs, backups – which get copied and shared) and never in plain
text in the user's environment variables. Anything running under the same Windows account can still read
it, as with any saved password.

The key is stored as a generic credential named "Compliance Agent: <name>" (name = the profile's
api_key_env), using Windows' own functions through ctypes – no package to install. On other systems
(the cloud workspace) STORE is None and every call returns "not saved"; tests put a MemoryStore in.
"""
import sys

PREFIX = "Compliance Agent: "


class CredentialError(Exception):
    pass


class MemoryStore:
    """For tests: the same three calls, in a dict."""

    def __init__(self):
        self.items: dict[str, str] = {}

    def read(self, target):
        return self.items.get(target)

    def write(self, target, secret):
        self.items[target] = secret

    def delete(self, target):
        return self.items.pop(target, None) is not None


class WindowsStore:
    """CredReadW / CredWriteW / CredDeleteW from advapi32 (generic credentials, this user, this computer)."""
    CRED_TYPE_GENERIC = 1
    CRED_PERSIST_LOCAL_MACHINE = 2  # this user on this computer – not copied to other computers
    ERROR_NOT_FOUND = 1168

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ctypes = ctypes

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                        ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                        ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
                        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD),
                        ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR),
                        ("UserName", wintypes.LPWSTR)]
        self.CREDENTIAL = CREDENTIAL
        adv = ctypes.WinDLL("advapi32", use_last_error=True)
        self._read = adv.CredReadW
        self._read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
        self._read.restype = wintypes.BOOL
        self._write = adv.CredWriteW
        self._write.argtypes = [ctypes.POINTER(CREDENTIAL), wintypes.DWORD]
        self._write.restype = wintypes.BOOL
        self._delete = adv.CredDeleteW
        self._delete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._delete.restype = wintypes.BOOL
        self._free = adv.CredFree
        self._free.argtypes = [ctypes.c_void_p]

    def _fail(self, what):
        code = self.ctypes.get_last_error()
        raise CredentialError(f"Windows Credential Manager couldn't {what} (error {code}).")

    def read(self, target):
        ctypes = self.ctypes
        p = ctypes.POINTER(self.CREDENTIAL)()
        if not self._read(target, self.CRED_TYPE_GENERIC, 0, ctypes.byref(p)):
            if ctypes.get_last_error() == self.ERROR_NOT_FOUND:
                return None
            self._fail("read the key")
        try:
            c = p.contents
            blob = ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize)
        finally:
            self._free(p)
        return blob.decode("utf-16-le")

    def write(self, target, secret):
        ctypes = self.ctypes
        data = secret.encode("utf-16-le")
        buf = ctypes.create_string_buffer(data, len(data))
        c = self.CREDENTIAL()
        c.Type = self.CRED_TYPE_GENERIC
        c.TargetName = target
        c.Comment = "API key used by Compliance Agent (compliance-filler)"
        c.CredentialBlobSize = len(data)
        c.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))
        c.Persist = self.CRED_PERSIST_LOCAL_MACHINE
        c.UserName = "compliance-filler"
        if not self._write(ctypes.byref(c), 0):
            self._fail("save the key")

    def delete(self, target):
        if not self._delete(target, self.CRED_TYPE_GENERIC, 0):
            if self.ctypes.get_last_error() == self.ERROR_NOT_FOUND:
                return False
            self._fail("remove the key")
        return True


def _default_store():
    if sys.platform != "win32":
        return None
    try:
        return WindowsStore()
    except Exception:
        return None


STORE = _default_store()


def available() -> bool:
    return STORE is not None


def get(name: str) -> str | None:
    """The saved key for `name` (a profile's api_key_env), or None – never raises (a broken store = not saved)."""
    if STORE is None or not name:
        return None
    try:
        return STORE.read(PREFIX + name) or None
    except Exception:
        return None


def save(name: str, secret: str):
    secret = (secret or "").strip()
    if not secret:
        raise CredentialError("The key is empty.")
    if any(ch.isspace() for ch in secret):
        raise CredentialError("The key has a space or line break in it – paste only the key itself.")
    if STORE is None:
        raise CredentialError("Saving a key needs Windows (Credential Manager). Set the environment variable instead.")
    STORE.write(PREFIX + name, secret)


def remove(name: str) -> bool:
    """True if a saved key was removed."""
    if STORE is None:
        return False
    return STORE.delete(PREFIX + name)


def masked(secret: str | None) -> str:
    """'sk-…wxyz' – enough to tell two keys apart, never the key."""
    if not secret:
        return ""
    return f"{secret[:3]}…{secret[-4:]}" if len(secret) > 10 else "…"
