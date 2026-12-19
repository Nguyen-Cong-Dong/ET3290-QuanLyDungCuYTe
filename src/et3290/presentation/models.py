from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt


STATE_NAMES={"PN-01":"Nháp","PN-02":"Chờ kiểm nhận","PN-03":"Đang kiểm nhận",
             "PN-04":"Chờ chốt nhận","PN-05":"Đã chốt nhận","PN-06":"Trả toàn bộ"}
UNIT_NAMES={"BO":"bộ","CHIEC":"chiếc"}


class RecordsModel(QAbstractTableModel):
    def __init__(self, columns, rows=None, parent=None):
        super().__init__(parent)
        self.columns=columns
        self.rows=rows or []

    def rowCount(self,parent=QModelIndex()):return 0 if parent.isValid() else len(self.rows)
    def columnCount(self,parent=QModelIndex()):return 0 if parent.isValid() else len(self.columns)

    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role!=Qt.ItemDataRole.DisplayRole:return None
        key,_=self.columns[index.column()]
        value=self.rows[index.row()].get(key)
        return "" if value is None else str(value)

    def headerData(self,section,orientation,role=Qt.ItemDataRole.DisplayRole):
        if role!=Qt.ItemDataRole.DisplayRole:return None
        return self.columns[section][1] if orientation==Qt.Orientation.Horizontal else str(section+1)

    def replace(self,rows):
        self.beginResetModel();self.rows=list(rows);self.endResetModel()
