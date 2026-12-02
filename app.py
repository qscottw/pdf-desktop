"""PDF Desk: native PDF review and annotation application."""
import sys
from pathlib import Path
import pymupdf as pdf
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QAction, QColor, QBrush, QPen, QPixmap, QImage, QTextDocument, QFont, QPageSize, QPdfWriter
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QGraphicsItem, QDockWidget, QPlainTextEdit,
    QWidget, QVBoxLayout, QLabel, QFileDialog, QMessageBox, QInputDialog,
    QSpinBox, QToolBar, QPushButton
)


class Region(QGraphicsRectItem):
    def __init__(self, rect, text, owner):
        super().__init__(rect)
        self.text = text
        self.owner = owner
        pen = QPen(QColor("#2686dc"), 1)
        pen.setCosmetic(True)
        pen.setStyle(Qt.PenStyle.DashLine)
        self.setPen(pen)
        self.setBrush(QBrush(QColor(30, 140, 255, 12)))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setAcceptHoverEvents(True)

    def hoverEnterEvent(self, event):
        self.setBrush(QBrush(QColor(30, 140, 255, 45)))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setBrush(QBrush(QColor(30, 140, 255, 12)))
        super().hoverLeaveEvent(event)


class Canvas(QGraphicsView):
    def __init__(self, scene, owner):
        super().__init__(scene)
        self.owner = owner
        self.setBackgroundBrush(QBrush(QColor("#e4e9ef")))
        self.setDragMode(QGraphicsView.DragMode.NoDrag)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.owner.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
            event.accept()
        else:
            super().wheelEvent(event)


class Editor(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Desk")
        self.resize(1280, 850)
        self.doc = None
        self.source = None
        self.index = 0
        self.scale = 1.2
        self.dirty = False
        self.scene = QGraphicsScene(self)
        self.canvas = Canvas(self.scene, self)
        self.setCentralWidget(self.canvas)
        self.scene.selectionChanged.connect(self.selection_changed)
        self.regions = []
        self.search_term = ""
        self.revisions = {}
        self.make_toolbar()
        self.make_inspector()
        self.statusBar().showMessage("Open a PDF to get started.")

    def make_toolbar(self):
        bar = QToolBar("Document")
        bar.setMovable(False)
        self.addToolBar(bar)
        def action(label, callback, shortcut=None, checkable=False):
            act = QAction(label, self)
            act.setCheckable(checkable)
            if shortcut:
                act.setShortcut(shortcut)
            act.triggered.connect(callback)
            bar.addAction(act)
            return act
        action("Open", self.open_pdf, "Ctrl+O")
        action("Save As", self.save_as, "Ctrl+Shift+S")
        bar.addSeparator()
        action("Previous", lambda: self.navigate(-1), "PgUp")
        self.page_box = QSpinBox()
        self.page_box.setMinimum(1)
        self.page_box.valueChanged.connect(self.go_to)
        bar.addWidget(self.page_box)
        action("Next", lambda: self.navigate(1), "PgDown")
        bar.addSeparator()
        action("Zoom -", lambda: self.zoom(1/1.2), "Ctrl+-")
        action("Zoom +", lambda: self.zoom(1.2), "Ctrl+=")
        action("Fit width", self.fit_width)
        bar.addSeparator()
        self.boxes = action("Text regions", self.render, checkable=True)
        self.boxes.setChecked(True)
        action("Find", self.find, "Ctrl+F")
        action("Highlight", self.highlight)
        action("Add note", self.note)
        action("Export revised text", self.export_revised_text)

    def make_inspector(self):
        dock = QDockWidget("Text inspector", self)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.info = QLabel("Select a dashed text region.")
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setPlaceholderText("Select a region to edit its draft text.")
        layout.addWidget(self.text)
        self.apply_button = QPushButton("Apply text revision")
        self.apply_button.setEnabled(False)
        self.apply_button.clicked.connect(self.apply_revision)
        layout.addWidget(self.apply_button)
        hint = QLabel("Revisions are saved as review notes in the original layout. "
                      "Export revised text creates a new, reflowed PDF.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        dock.setWidget(panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)

    def confirm_discard(self):
        if not self.dirty:
            return True
        choice = QMessageBox.question(
            self, "Unsaved annotations", "Discard unsaved changes?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        return choice == QMessageBox.StandardButton.Discard

    def open_pdf(self):
        if not self.confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open PDF", "", "PDF (*.pdf)")
        if path:
            self.load_path(path)

    def load_path(self, path):
        candidate = None
        try:
            candidate = pdf.open(path)
            if not candidate.is_pdf or not len(candidate) or candidate.needs_pass:
                raise ValueError("A nonempty, unencrypted PDF is required.")
        except Exception as exc:
            if candidate is not None:
                candidate.close()
            QMessageBox.warning(self, "Open failed", str(exc))
            return False
        if self.doc:
            self.doc.close()
        self.doc = candidate
        self.source = Path(path).resolve()
        self.index = 0
        self.search_term = ""
        self.revisions = {}
        self.dirty = False
        self.page_box.blockSignals(True)
        self.page_box.setMaximum(len(self.doc))
        self.page_box.setValue(1)
        self.page_box.blockSignals(False)
        self.render()
        return True

    def render(self, *_):
        if self.doc is None:
            return
        page = self.doc[self.index]
        self.scene.clear()
        self.regions = []
        self.text.clear()
        self.text.setReadOnly(True)
        self.apply_button.setEnabled(False)
        self.info.setText("Select a dashed text region.")
        pix = page.get_pixmap(matrix=pdf.Matrix(self.scale, self.scale),
                              colorspace=pdf.csRGB, alpha=False)
        image = QImage(pix.samples, pix.width, pix.height, pix.stride,
                       QImage.Format.Format_RGB888).copy()
        self.scene.addPixmap(QPixmap.fromImage(image))
        self.scene.setSceneRect(0, 0, pix.width, pix.height)
        if self.boxes.isChecked():
            for block in page.get_text("blocks"):
                if block[6] != 0 or not block[4].strip():
                    continue
                raw = pdf.Rect(block[:4])
                r = raw * page.rotation_matrix
                item = Region(QRectF(r.x0*self.scale, r.y0*self.scale,
                                     r.width*self.scale, r.height*self.scale),
                              block[4], self)
                item.pdf_rect = raw
                item.block_number = block[5]
                if (self.index, item.block_number) in self.revisions:
                    pen = QPen(QColor("#159565"), 2)
                    pen.setCosmetic(True)
                    pen.setStyle(Qt.PenStyle.DashLine)
                    item.setPen(pen)
                self.scene.addItem(item)
                self.regions.append(item)
        if self.search_term:
            for raw in page.search_for(self.search_term):
                r = raw * page.rotation_matrix
                item = self.scene.addRect(
                    QRectF(r.x0*self.scale, r.y0*self.scale,
                           r.width*self.scale, r.height*self.scale),
                    QPen(QColor("#e4a328")), QBrush(QColor(255, 196, 0, 75)))
                item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.setWindowTitle("PDF Desk — " + self.source.name + (" *" if self.dirty else ""))
        self.statusBar().showMessage(
            f"Page {self.index+1}/{len(self.doc)} | {self.scale*100:.0f}% | {len(self.regions)} text regions")

    def selection_changed(self):
        item = self.selected()
        if item:
            key = (self.index, item.block_number)
            self.text.setReadOnly(False)
            self.apply_button.setEnabled(True)
            self.text.setPlainText(self.revisions.get(key, item.text.strip()))
            r = item.pdf_rect
            self.info.setText(f"Text region | {r.width:.1f} × {r.height:.1f} pt")
        else:
            self.text.clear()
            self.text.setReadOnly(True)
            self.apply_button.setEnabled(False)

    def apply_revision(self):
        item = self.selected()
        if item is None:
            return
        key = (self.index, item.block_number)
        revised = self.text.toPlainText()
        if revised == self.revisions.get(key, item.text.strip()):
            return
        self.revisions[key] = revised
        page = self.doc[self.index]
        note = page.add_text_annot(
            item.pdf_rect.tl, "Suggested text revision:\n" + (revised or "[delete text]"))
        note.set_info(title="PDF Desk — text revision")
        note.update()
        self.dirty = True
        block_number = item.block_number
        self.render()
        for region in self.regions:
            if region.block_number == block_number:
                region.setSelected(True)
                break
        self.statusBar().showMessage("Revision applied. Save As for review notes, or export revised text.", 8000)

    def revised_text(self):
        pages = []
        for index, page in enumerate(self.doc):
            paragraphs = [
                self.revisions.get((index, block[5]), block[4].strip())
                for block in page.get_text("blocks", sort=True)
                if block[6] == 0 and block[4].strip()
            ]
            pages.append("\n\n".join(p for p in paragraphs if p.strip()))
        return "\n\n".join(pages)

    def export_revised_text(self):
        if self.doc is None:
            return
        target, _ = QFileDialog.getSaveFileName(
            self, "Export reflowed text draft",
            str(self.source.with_name(self.source.stem+"-text-draft.pdf")),
            "PDF (*.pdf)")
        if not target:
            return
        target = Path(target)
        if target.suffix.lower() != ".pdf":
            target = target.with_suffix(".pdf")
        if target.resolve() == self.source:
            QMessageBox.warning(self, "Export", "Choose a different filename.")
            return
        try:
            printer = QPdfWriter(str(target))
            printer.setResolution(96)
            printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            doc = QTextDocument()
            doc.setDefaultFont(QFont("Arial", 11))
            doc.setPlainText("Revised text draft — reflowed from PDF\n\n" + self.revised_text())
            doc.print_(printer)
            del printer
            self.statusBar().showMessage(f"Exported text draft: {target}", 8000)
        except Exception as exc:
            QMessageBox.warning(self, "Export failed", str(exc))

    def selected(self):
        return next((i for i in self.scene.selectedItems() if isinstance(i, Region)), None)

    def go_to(self, number):
        if self.doc is not None:
            self.index = max(0, min(len(self.doc)-1, number-1))
            self.render()

    def navigate(self, delta):
        if self.doc is not None:
            self.page_box.setValue(max(1, min(len(self.doc), self.index+1+delta)))

    def zoom(self, factor):
        self.scale = min(4, max(.3, self.scale*factor))
        self.render()

    def fit_width(self):
        if self.doc is not None:
            self.scale = min(4, max(.3, (self.canvas.viewport().width()-30) /
                                     self.doc[self.index].rect.width))
            self.render()

    def find(self):
        if self.doc is None:
            return
        query, ok = QInputDialog.getText(self, "Find text", "Search:", text=self.search_term)
        if not ok:
            return
        self.search_term = query.strip()
        if self.search_term:
            for offset in range(len(self.doc)):
                i = (self.index+offset) % len(self.doc)
                if self.doc[i].search_for(self.search_term):
                    self.page_box.setValue(i+1)
                    self.render()
                    return
            QMessageBox.information(self, "Find", "No matching text.")
        self.render()

    def highlight(self):
        item = self.selected()
        if item is None:
            return
        page = self.doc[self.index]
        # Highlight the selected text using its individual word boxes.
        rects = [pdf.Rect(w[:4]) for w in page.get_text("words")
                 if w[5] == item.block_number]
        if rects:
            annot = page.add_highlight_annot(rects)
            annot.set_info(title="PDF Desk")
            annot.update()
            self.dirty = True
            self.render()

    def note(self):
        item = self.selected()
        if item is None:
            return
        content, ok = QInputDialog.getMultiLineText(self, "Review note", "Comment / suggested correction:")
        if ok and content.strip():
            page = self.doc[self.index]
            annot = page.add_text_annot(item.pdf_rect.tl, content.strip())
            annot.set_info(title="PDF Desk")
            annot.update()
            self.dirty = True
            self.render()

    def save_as(self):
        if self.doc is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save reviewed copy", str(self.source.with_name(self.source.stem+"-reviewed.pdf")),
            "PDF (*.pdf)")
        if not path:
            return
        target = Path(path)
        if target.suffix.lower() != ".pdf":
            target = target.with_suffix(".pdf")
        if target.resolve() == self.source:
            QMessageBox.warning(self, "Save As", "Choose a different filename to preserve the original.")
            return
        try:
            self.doc.save(str(target), garbage=3, deflate=True)
            self.dirty = False
            self.render()
            self.statusBar().showMessage(f"Saved reviewed copy: {target}", 8000)
        except Exception as exc:
            QMessageBox.warning(self, "Save failed", str(exc))

    def closeEvent(self, event):
        if self.confirm_discard():
            if self.doc:
                self.doc.close()
            event.accept()
        else:
            event.ignore()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Editor()
    window.show()
    if len(sys.argv) > 1:
        window.load_path(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
