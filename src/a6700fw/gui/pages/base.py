from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from a6700fw.gui.widgets import HubContext


class Page(QWidget):
    """Scrollable page. Subclasses fill self.body and implement refresh()."""

    key = ""
    nav_label = ""
    title = ""
    lede = ""

    def __init__(self, ctx: HubContext) -> None:
        super().__init__()
        self.ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(24, 18, 24, 18)
        self.body.setSpacing(10)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

    def refresh(self) -> None:
        pass

    @staticmethod
    def clear(layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                Page.clear(item.layout())
