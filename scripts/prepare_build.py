from pathlib import Path
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT_DIR / "build"
ICON_PNG = ROOT_DIR / "icon.png"
ICON_ICO = BUILD_DIR / "icon.ico"
VERSION_FILE = BUILD_DIR / "file_version_info.txt"


def build_ico() -> None:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    if not ICON_PNG.exists():
        img = Image.new("RGBA", (256, 256), (12, 12, 12, 255))
        img.save(ICON_PNG, format="PNG")

    with Image.open(ICON_PNG) as im:
        rgba = im.convert("RGBA")
        side = max(rgba.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(rgba, ((side - rgba.width) // 2, (side - rgba.height) // 2))
        sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        square.save(ICON_ICO, format="ICO", sizes=sizes)


def build_version_info() -> None:
    content = """# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=(1, 0, 0, 0),
    prodvers=(1, 0, 0, 0),
    mask=0x3F,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '080404b0',
        [
          StringStruct('CompanyName', '泸沽实验三班'),
          StringStruct('FileDescription', '《彝汉大词典》彝文识别软件'),
          StringStruct('FileVersion', '1.0.0'),
          StringStruct('InternalName', 'bburmazhy'),
          StringStruct('LegalCopyright', '泸沽实验三班'),
          StringStruct('OriginalFilename', 'bburmazhy.exe'),
          StringStruct('ProductName', 'bburmazhy'),
          StringStruct('ProductVersion', '1.0.0')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [0x0804, 1200])])
  ]
)
"""
    VERSION_FILE.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    build_ico()
    build_version_info()
    print("Generated build/icon.ico and build/file_version_info.txt successfully.")
