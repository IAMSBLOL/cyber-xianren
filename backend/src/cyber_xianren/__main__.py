"""Runnable module entry point for Cyber Xianren."""

from typing import Final

STARTUP_MESSAGE: Final = "Cyber Xianren is ready."


def main() -> None:
    """Run the application."""
    print(STARTUP_MESSAGE)


if __name__ == "__main__":
    main()
