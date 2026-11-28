try:
    import bcrypt

    def hash_password(plain: str) -> str:
        return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

    def verify_password(plain: str, hashed: str) -> bool:
        if hashed.startswith("$2b$") or hashed.startswith("$2a$"):
            return bcrypt.checkpw(plain.encode(), hashed.encode())
        import hashlib
        return hashlib.sha256(plain.encode()).hexdigest() == hashed

except ImportError:
    import hashlib

    def hash_password(plain: str) -> str:
        return hashlib.sha256(plain.encode()).hexdigest()

    def verify_password(plain: str, hashed: str) -> bool:
        return hashlib.sha256(plain.encode()).hexdigest() == hashed
