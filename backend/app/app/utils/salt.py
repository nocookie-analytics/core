import secrets
import string

# Same format as the removed crypt.mksalt() (SHA-512 method): "$6$" + 16 salt characters
_SALT_CHARS = string.ascii_letters + string.digits + "./"


def mksalt() -> str:
    return "$6$" + "".join(secrets.choice(_SALT_CHARS) for _ in range(16))
