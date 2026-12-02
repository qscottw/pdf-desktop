# PDF Desk
Native desktop PDF review app using PyMuPDF and PySide6 Essentials.

## Windows
Copy this directory to a local Windows directory (not a UNC path), install Python 3.10+, and double click run_windows.bat. To package a native Windows executable, run build_windows.bat; output: dist/PDFDesk/PDFDesk.exe. No Windows build has been verified yet.

## WSL/Linux
Create a venv with uv venv .venv-linux; then uv pip install --python .venv-linux/bin/python -r requirements.txt.
Run .venv-linux/bin/python app.py (requires a desktop display).
Tests: QT_QPA_PLATFORM=offscreen .venv-linux/bin/python smoke_test.py

## Features
Open and render PDFs, navigate pages, zoom, fit width, blue dashed text region selection, read/copy extracted text, search, highlight selected text, add review notes/suggested corrections, and save to a new PDF. Original page content is preserved. This is a review/annotation editor, not a direct page-content text replacement tool. Scanned PDFs do not have text regions unless OCR text is already present. Encrypted PDFs are not supported in this version.

## Libraries
https://github.com/pymupdf/PyMuPDF
https://doc.qt.io/qtforpython-6/
PyMuPDF is AGPL/commercial; Qt for Python is LGPL/GPL/commercial. Review license obligations before distribution.
