"""Top-level PyInstaller entry wrapper so `mobile_deck` loads as a proper package."""

from __future__ import annotations

from mobile_deck.__main__ import main

if __name__ == "__main__":
    main()
