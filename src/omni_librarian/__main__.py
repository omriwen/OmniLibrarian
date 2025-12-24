"""Entry point for running omni-librarian as a module: python -m omni_librarian."""

from omni_librarian.cli.main import app  # type: ignore[import-not-found]

if __name__ == "__main__":
    app()
