import os
import tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pymupdf as pdf
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog
from app import Editor

app = QApplication([])
with tempfile.TemporaryDirectory() as d:
    source = Path(d) / "demo.pdf"
    target = Path(d) / "reviewed.pdf"
    with pdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 80), "Sample document for review")
        page.insert_text((72, 120), "A second paragraph")
        page = doc.new_page()
        page.insert_text((72, 80), "Page two")
        doc.save(str(source))
    original = source.read_bytes()
    editor = Editor()
    assert editor.load_path(str(source))
    assert len(editor.regions) == 2, len(editor.regions)
    editor.regions[0].setSelected(True)
    assert "Sample document" in editor.text.toPlainText()
    editor.highlight()
    assert len(list(editor.doc[0].annots())) == 1
    editor.regions[0].setSelected(True)
    QInputDialog.getMultiLineText = lambda *args, **kwargs: ("Review comment", True)
    editor.note()
    assert len(list(editor.doc[0].annots())) == 2
    editor.navigate(1)
    assert editor.index == 1
    assert len(editor.regions) == 1
    editor.zoom(1.2)
    editor.navigate(-1)
    assert editor.index == 0
    QFileDialog.getSaveFileName = lambda *args, **kwargs: (str(target), "PDF (*.pdf)")
    editor.save_as()
    assert target.exists()
    assert source.read_bytes() == original
    with pdf.open(str(target)) as doc:
        assert len(doc) == 2
        assert len(list(doc[0].annots())) == 2
        assert "Sample document" in doc[0].get_text()
    editor.close()
print("PASS: render, text regions, navigation, zoom, highlight, note, save as and original preservation")
