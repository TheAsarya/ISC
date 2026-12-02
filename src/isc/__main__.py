"""Desktop entry point; optional GUI dependencies are imported only when launching."""


def main(argv: list[str] | None = None) -> int:
    try:
        import PIL  # noqa: F401 - report a missing imaging extra before opening the GUI

        from isc.desktop.app import main as launch
    except ImportError as error:
        print(f"Image Set Creator (ISC): desktop dependencies unavailable ({error}).")
        print("Install them with: uv sync --locked --extra desktop --extra imaging")
        return 1
    return launch(argv)


if __name__ == "__main__":
    raise SystemExit(main())
