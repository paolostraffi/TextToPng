# Text to PNG

A simple Python GUI application (PyQt6) designed to quickly turn styled text into a PNG image. The generated image can have a transparent background, making it easy to overlay on any other image.

## Features

- WYSIWYG text editing

- Font family selection with live preview (custom fonts from `fonts/` folder)

- Text formatting: bold, italic, underline, strikethrough

- Character spacing adjustment

- Line height control

- Text color and highlight color

- Outline (stroke) with configurable width and color

- Text alignment (left, center, right, justify)

- Transparent or colored background PNG export

- Project save/load (JSON format, full formatting fidelity)

- Internationalized UI: Italiano, English, Español

- Custom fonts: place `.ttf` files in the `fonts/` folder — they appear at the top of the font list automatically

## Requirements

- Python 3.10+

- PyQt6 \>= 6.5

- Pillow \>= 10.0

## Requirements Installation

```
pip install -r requirements.txt
```

## Usage

```
python TextToPng.py
```

The application opens two windows:

- **Text Editor** — the main editing area where you type and style your text

- **Controls Panel** — tool window for formatting options, font selection, and export

Select text in the editor, then apply formatting from the controls panel. Click **Export .png** to save your styled text as an image.

## Custom Fonts

Place font files in the `fonts/` directory at the project root. The application scans this folder recursively on startup and adds all found fonts to the top of the font selection list, separated from system fonts by a horizontal line.

## Internationalization

Switch between **Italiano**, **English**, and **Español** using the language dropdown in the controls panel. The interface updates immediately.

## License

GNU General Public License v3.0

