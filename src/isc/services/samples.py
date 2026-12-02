"""Generate small original geometric test images locally; no artwork is downloaded."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def create_samples(directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    outputs = []
    for name, mode, color, format in [
        ("sample.png", "RGBA", (42, 105, 209, 0), "PNG"),
        ("sample.jpg", "RGB", (40, 116, 117), "JPEG"),
        ("sample.webp", "RGBA", (151, 85, 186, 255), "WEBP"),
    ]:
        path = directory / name
        if path.exists():
            raise FileExistsError(f"Sample already exists: {path}; choose an empty sample folder")
        with Image.new(mode, (128, 128), color) as image:
            drawing = ImageDraw.Draw(image)
            drawing.rounded_rectangle((14, 14, 114, 114), radius=20, fill=(68, 139, 218))
            drawing.ellipse((35, 35, 93, 93), fill=(242, 198, 83))
            drawing.polygon(((64, 46), (82, 82), (46, 82)), fill=(255, 255, 255))
            image.save(path, format=format)
        outputs.append(path)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for path in create_samples(args.directory):
        print(path)


if __name__ == "__main__":
    main()
