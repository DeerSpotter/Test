"""Compatibility entry point for the original archive scripts."""
from regionvault.store import (Store, Denied, build, canonical, create_key, native_fields,
                               publish, encode, decode, binding, insert, read_record)

if __name__ == "__main__":
    from regionvault.cli import main
    main()
