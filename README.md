# ASCII Auto

A small Python app that turns any image into ASCII art and saves it as a PNG. Pick a photo or paste a copied file, and the result lands on your Desktop.

Two modes: **Green** (classic terminal look) and **Full color** (each character takes the color of its spot in the picture).

## Tested on

Xubuntu 26.04

## Requirements

- Python 3 with Tkinter
- Pillow
- JetBrains Mono Bold (recommended). If it isn't installed, the app falls back to DejaVu Sans Mono Bold.

```
sudo apt install python3-tk python3-pil fonts-jetbrains-mono
```

## Run

```
python3 ascii_drop.py
```

Click the window to choose an image, or copy an image file and press **Ctrl+V**. Switching modes or changing the Columns box redoes the last image.

Output is saved to `~/Desktop` as `<name>_ascii_green.png` or `<name>_ascii_color.png`.

## Settings

The settings are at the top of `ascii_drop.py`. Open the file in a text editor and change the numbers:

- `COLS_NORMAL` / `COLS_COLOR` - characters across (more = more detail)
- `LINE_RATIO` - line spacing (lower = tighter)
- `LOW_PERCENT` / `HIGH_PERCENT` - how dark and bright the image is stretched
- `GREEN` - the green mode text color

## License

MIT
