import os
import tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pymupdf as pdf
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox
from app import Editor

app = QApplication([])
def fail_dialog(*args):
    raise RuntimeError(str(args[2]))
QMessageBox.warning = fail_dialog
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
    editor.regions[0].setSelected(True)
    assert not editor.text.isReadOnly()
    editor.text.setPlainText("Revised sample paragraph")
    editor.apply_revision()
    assert editor.text.toPlainText() == "Revised sample paragraph"
    assert "Revised sample paragraph" in editor.revised_text()
    assert len(list(editor.doc[0].annots())) == 3
    draft = Path(d) / "draft.pdf"
    QFileDialog.getSaveFileName = lambda *args, **kwargs: (str(draft), "PDF (*.pdf)")
    editor.export_revised_text()
    with pdf.open(str(draft)) as doc:
        content = "\n".join(page.get_text() for page in doc)
        assert "Revised sample paragraph" in content, content
        assert "Page two" in content
        assert "Revised text draft" in content
        assert "Sample document for review" not in content
    assert source.read_bytes() == original
    editor.dirty = False
    editor.close()
print("PASS: render, text regions, navigation, zoom, highlight, note, save as, text revisions, draft export and original preservation")
