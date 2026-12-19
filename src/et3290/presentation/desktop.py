from copy import deepcopy
from functools import partial
from uuid import uuid4

from PySide6.QtCore import QObject,QThread,Signal,Slot,Qt
from PySide6.QtWidgets import (QAbstractItemView,QCheckBox,QComboBox,QDialog,QDialogButtonBox,QFormLayout,
 QHBoxLayout,QHeaderView,QLabel,QLineEdit,QMainWindow,QMessageBox,QPlainTextEdit,QPushButton,
 QGridLayout,QStackedWidget,QTableView,QVBoxLayout,QWidget)

from et3290.presentation import presets
from et3290.application.access import has_permission, readable_departments
from et3290.application.receiving import local_iso
from et3290.domain.errors import AuthenticationError,BusinessError,CommitIndeterminate,CommitUnknown,PermissionDenied
from et3290.domain.receipt import DraftLine,InspectionLine
from et3290.presentation.dialogs import DraftLineDialog,FormDialog,InspectionDialog,ReportDialog,SignatureDialog,TimeInput,number
from et3290.presentation.models import RecordsModel,STATE_NAMES,UNIT_NAMES
from et3290.presentation.package_lookup import PackageLookupPage
from et3290.presentation.window_layout import fit_window, scroll_body


ACTION_NAMES={"XU_LY_LAI":"Quyết định và hồ sơ xử lý lại","PHAN_ANH_SU_CO":"Phản ánh sự cố của khoa","DOI_CHIEU_SU_CO":"Đối chiếu sự cố","GHI_NHAN_LAI":"Ghi và đối chiếu nhận lại","BAN_GIAO":"Bàn giao nhiều đợt và chứng từ","XEM_PHIEU":"Xem phiếu","XEM_LICH_SU_NHAN":"Xem lịch sử nhận",
 "XAC_NHAN_CHAT_LUONG":"Xác nhận chất lượng theo phạm vi",
 "DE_NGHI_SUA_GIAM_SAT":"Đề nghị sửa giám sát đã xác nhận",
 "LAP_BO_SUNG_RUT_DINH_CHINH_GIAO":"Lập/bổ sung/rút đính chính bàn giao",
 "XAC_NHAN_DINH_CHINH_GIAO":"Xác nhận đính chính bàn giao",
 "GHI_LUU_GIU":"Ghi lưu giữ và kiểm điều kiện giao",
 "DOI_CHIEU_CAN_CU_NGUON":"Đối chiếu căn cứ phần nguồn",
 "GHI_CONG_DOAN":"Ghi công đoạn theo phần nguồn",
 "DONG_GOI":"Phân bổ nguồn và đóng gói",
 "QUAN_LY_MAY":"Quản lý máy dùng chung có căn cứ","GHI_CHU_TRINH":"Ghi mẻ và kết quả xử lý",
 "LAP_SUA_NHAP":"Lập/sửa nháp","GUI_KIEM_NHAN":"Gửi kiểm nhận","GHI_KIEM_NHAN":"Ghi kiểm nhận",
 "GHI_CAN_CU_KY":"Ghi căn cứ ký","CHOT_NHAN":"Chốt nhận","KET_THUC_TRA_TOAN_BO":"Kết thúc trả toàn bộ",
 "LAP_BO_SUNG_RUT_DINH_CHINH_NHAN":"Lập/bổ sung/rút đề nghị đính chính nhận",
 "XAC_NHAN_DINH_CHINH_NHAN":"Xác nhận đính chính nhận","GHI_BIEN_BAN_NHAN":"Ghi biên bản nhận",
 "QUAN_LY_TAI_KHOAN":"Quản lý tài khoản","GAN_QUYEN":"Gán quyền","QUAN_LY_KHOA":"Quản lý khoa",
 "QUAN_LY_DUNG_CU_DINH_MUC":"Quản lý dụng cụ/định mức","LUU_NHAP":"Lưu nháp","TRA_TOAN_BO":"Trả toàn bộ",
 "GHI_BIEN_BAN":"Ghi biên bản"}


class Task(QObject):
    succeeded=Signal(object);failed=Signal(object);finished=Signal()
    def __init__(self,function):super().__init__();self.function=function
    @Slot()
    def run(self):
        try:self.succeeded.emit(self.function())
        except Exception as exc:self.failed.emit(exc)
        finally:
            self.function=None
            self.finished.emit()


def table(columns):
    view=QTableView();model=RecordsModel(columns,parent=view);view.setModel(model)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    view.horizontalHeader().setStretchLastSection(True)
    return view,model


class DesktopWindow(QMainWindow):
    def __init__(self,services):
        super().__init__();self.services=services
        self.session=None;self.metadata=None;self.document=None;self.current_id=None
        self.dirty=False;self.loading=False;self.unknown_command=None;self.saved_confirmed=False
        self.refresh_required=False;self.management_unknown=False;self.save_forbidden=False;self.mode="view"
        self.draft_lines=[];self.inspection=[]
        self._thread=None;self._worker=None;self._outcome=None;self._callback=None;self.generation=0
        self._after_save=None
        self.setWindowTitle("Quản lý dụng cụ y tế — ET3290");fit_window(self, 1180, 720)
        self.pages=QStackedWidget();self.setCentralWidget(self.pages)
        self._build_login();self._build_workspace()
        self.pages.setCurrentWidget(self.login_page)
        self.statusBar().showMessage("Đăng nhập bằng tài khoản ứng dụng được cấp.")

    def _build_login(self):
        self.login_page=QWidget();layout=QVBoxLayout(self.login_page);layout.addStretch()
        card=QWidget();card.setMaximumWidth(560);form=QFormLayout(card);self.username=QLineEdit();self.password=QLineEdit();self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_button=QPushButton("Đăng nhập");self.login_button.clicked.connect(self.login);self.password.returnPressed.connect(self.login)
        title=QLabel("Quản lý dụng cụ y tế");title.setStyleSheet("font-size:22px;font-weight:bold")
        form.addRow(title);form.addRow("Tên đăng nhập",self.username);form.addRow("Mật khẩu",self.password);form.addRow(self.login_button)
        centered=QHBoxLayout();centered.addStretch();centered.addWidget(card);centered.addStretch()
        layout.addLayout(centered);layout.addStretch();self.pages.addWidget(self.login_page)

    def _build_workspace(self):
        self.workspace=QWidget();root=QVBoxLayout(self.workspace)
        bar=QHBoxLayout();self.user_label=QLabel();bar.addWidget(self.user_label);bar.addStretch()
        self.list_button=QPushButton("Phiếu nhận");self.list_button.clicked.connect(lambda:self.navigate(self.show_list))
        self.catalog_button=QPushButton("Tài khoản & danh mục");self.catalog_button.clicked.connect(lambda:self.navigate(self.show_catalog))
        self.cycles_button=QPushButton("Máy và mẻ xử lý");self.cycles_button.clicked.connect(lambda:self.navigate(self.open_cycles))
        self.monitoring_button=QPushButton("Sửa / đánh giá lại giám sát");self.monitoring_button.clicked.connect(lambda:self.navigate(self.open_monitoring))
        self.quality_button=QPushButton("Đánh giá chất lượng");self.quality_button.clicked.connect(lambda:self.navigate(self.open_quality))
        self.keeping_button=QPushButton("Lưu giữ");self.keeping_button.clicked.connect(lambda:self.navigate(self.open_keeping))
        self.handover_button=QPushButton("Bàn giao");self.handover_button.clicked.connect(lambda:self.navigate(self.open_handover))
        self.reprocessing_button=QPushButton("Xử lý lại");self.reprocessing_button.clicked.connect(lambda:self.navigate(self.open_reprocessing))
        self.incidents_button=QPushButton("Sự cố / nhận lại");self.incidents_button.clicked.connect(lambda:self.navigate(self.open_incidents))
        self.lookup_button = QPushButton("Tra cứu gói")
        self.lookup_button.clicked.connect(lambda: self.navigate(self.open_package_lookup))
        self.lookup_button.hide()
        self.resolve_button=QPushButton("Đối chiếu lần lưu chưa rõ");self.resolve_button.clicked.connect(self.resolve_unknown);self.resolve_button.hide()
        self.logout_button=QPushButton("Đăng xuất");self.logout_button.clicked.connect(lambda:self.navigate(self.logout))
        for button in (self.list_button, self.lookup_button, self.catalog_button, self.logout_button):
            bar.addWidget(button)
        root.addLayout(bar)
        workflow = QGridLayout()
        for index, button in enumerate((
            self.cycles_button, self.quality_button, self.monitoring_button, self.keeping_button,
            self.handover_button, self.incidents_button, self.reprocessing_button, self.resolve_button,
        )):
            workflow.addWidget(button, index // 4, index % 4)
        root.addLayout(workflow)
        self.body=QStackedWidget();root.addWidget(self.body)
        self._build_list();self._build_receipt();self._build_catalog();self.pages.addWidget(self.workspace)
        self.lookup_page = PackageLookupPage(self)
        self.body.addWidget(self.lookup_page)

    def _build_list(self):
        self.list_page=QWidget();layout=QVBoxLayout(self.list_page)
        filters=QHBoxLayout();self.filter_code=QLineEdit();self.filter_code.setPlaceholderText("Mã phiếu")
        self.filter_state=QComboBox();self.filter_state.addItem("Mọi trạng thái","")
        for code,label in STATE_NAMES.items():self.filter_state.addItem(label,code)
        self.filter_start=TimeInput();self.filter_end=TimeInput()
        filters.addWidget(self.filter_code);filters.addWidget(self.filter_state)
        layout.addLayout(filters)
        dates=QFormLayout();dates.addRow("Tạo từ (UTC+07:00, có thể trống)",self.filter_start);dates.addRow("Tạo trước (không gồm mốc này)",self.filter_end);layout.addLayout(dates)
        buttons=QHBoxLayout();refresh=QPushButton("Làm mới danh sách");refresh.clicked.connect(self.refresh_list)
        self.new_button=QPushButton("Lập phiếu mới");self.new_button.clicked.connect(lambda:self.navigate(self.new_receipt))
        opened=QPushButton("Mở phiếu");opened.clicked.connect(self.open_selected_receipt)
        for button in (refresh,self.new_button,opened):buttons.addWidget(button)
        layout.addLayout(buttons)
        self.receipts,self.receipts_model=table([("MaPhieu","Mã phiếu"),("TenKhoaLucLap","Khoa"),("StateLabel","Trạng thái"),("TenHienThi","Người lập"),("MocTao","Ngày tạo")])
        self.receipts.doubleClicked.connect(self.open_selected_receipt);layout.addWidget(self.receipts)
        self.body.addWidget(self.list_page)

    def _build_receipt(self):
        self.receipt_page=QWidget()
        outer=QVBoxLayout(self.receipt_page);outer.setContentsMargins(0, 0, 0, 0)
        layout=scroll_body(outer)
        self.receipt_title=QLabel();self.receipt_title.setWordWrap(True);layout.addWidget(self.receipt_title)
        self.summary=QLabel();self.summary.setWordWrap(True);layout.addWidget(self.summary)
        fields=QFormLayout();self.preliminary=QComboBox();self.note=QLineEdit();self.edit_reason=QLineEdit()
        self.preliminary_person=QLineEdit();self.preliminary_at=TimeInput()
        presets.attach_presets(self.preliminary_person, presets.STAFF_CLINICAL)
        presets.attach_presets(self.note, presets.NORMAL_NOTES)
        presets.attach_presets(self.edit_reason, presets.AMEND_REASONS)
        fields.addRow("Sơ bộ / KSNK đối chiếu",self.preliminary);fields.addRow("Khoa khai người làm sơ bộ nếu biết",self.preliminary_person);fields.addRow("Giờ làm sơ bộ nếu biết (UTC+07:00)",self.preliminary_at)
        fields.addRow("Ghi chú",self.note);fields.addRow("Lý do sửa kiểm nhận đã lưu",self.edit_reason);layout.addLayout(fields)
        self.lines,self.lines_model=table([("Name","Dụng cụ / bộ"),("Unit","Đơn vị"),("Declared","Khoa khai"),("Counted","Thực kiểm"),("Accepted","Hợp lệ"),("Returned","Trả"),("Reason","Lý do / ghi chú")])
        self.lines.setMinimumHeight(140)
        self.lines.doubleClicked.connect(self.edit_line);layout.addWidget(self.lines)
        row=QHBoxLayout();self.add_button=QPushButton("Thêm dòng");self.add_button.clicked.connect(self.add_line)
        self.edit_button=QPushButton("Nhập / sửa dòng");self.edit_button.clicked.connect(self.edit_line)
        self.remove_button=QPushButton("Bỏ dòng nháp");self.remove_button.clicked.connect(self.remove_line)
        for b in (self.add_button,self.edit_button,self.remove_button):row.addWidget(b)
        row.addStretch();layout.addLayout(row)
        row=QHBoxLayout();self.actions={}
        for key,label,method in (("save","Lưu",self.save_current),("send","Gửi kiểm nhận",self.send_current),
                                 ("sign","Ghi căn cứ ký giấy",self.sign_current),("finalize","Chốt nhận",self.finalize_current),
                                 ("return","Kết thúc trả toàn bộ",self.return_current),("report","Lập biên bản",self.report_current),
                                 ("history","Hồ sơ & lịch sử",self.show_history),("refresh","Làm mới phiếu",lambda:self.navigate(self.reload_document))):
            if key=="return":layout.addLayout(row);row=QHBoxLayout()
            button=QPushButton(label);button.clicked.connect(method);row.addWidget(button);self.actions[key]=button
        layout.addLayout(row)
        self.processing_button=QPushButton("Công đoạn theo phần nguồn")
        self.processing_button.clicked.connect(self.open_processing)
        self.packaging_button=QPushButton("Phân bổ nguồn và đóng gói")
        self.packaging_button.clicked.connect(self.open_packaging)
        self.corrections_button=QPushButton('Đính chính tiếp nhận');self.corrections_button.clicked.connect(self.open_corrections)
        self.source_basis_button=QPushButton('Đối chiếu căn cứ phần nguồn');self.source_basis_button.clicked.connect(self.open_source_basis)
        downstream=QGridLayout()
        downstream.addWidget(self.processing_button, 0, 0)
        downstream.addWidget(self.packaging_button, 0, 1)
        downstream.addWidget(self.corrections_button, 1, 0)
        downstream.addWidget(self.source_basis_button, 1, 1)
        layout.addLayout(downstream);self.body.addWidget(self.receipt_page)
        self.note.textChanged.connect(self.mark_dirty);self.edit_reason.textChanged.connect(self.mark_dirty);self.preliminary.currentIndexChanged.connect(self.mark_dirty)
        self.preliminary_person.textChanged.connect(self.mark_dirty);self.preliminary_at.textChanged.connect(self.mark_dirty)

    def open_processing(self):
        if not self.current_id or self._thread is not None:return
        if self.dirty:
            QMessageBox.information(self,"Cần lưu riêng","Lưu hoặc bỏ bản nhập phiếu trước khi mở công đoạn.");return
        from et3290.presentation.processing import ProcessingDialog
        dialog=ProcessingDialog(self,self.current_id);dialog.load();dialog.exec();self.reload_document()

    def open_corrections(self):
        if not self.current_id or self._thread is not None:return
        if self.dirty:QMessageBox.information(self,'Cần lưu riêng','Lưu hoặc bỏ bản nhập phiếu trước khi mở đính chính.');return
        from et3290.presentation.corrections import ReceiptCorrectionsDialog
        dialog=ReceiptCorrectionsDialog(self,self.current_id);dialog.load();dialog.exec();self.reload_document()

    def open_source_basis(self):
        if not self.current_id or self._thread is not None:return
        if self.dirty:QMessageBox.information(self,'Cần lưu riêng','Lưu hoặc bỏ bản nhập phiếu trước khi mở đối chiếu căn cứ.');return
        from et3290.presentation.corrections import SourceReconciliationDialog
        dialog=SourceReconciliationDialog(self,self.current_id);dialog.load();dialog.exec();self.reload_document()

    def open_packaging(self):
        if not self.current_id or self._thread is not None:return
        if self.dirty:
            QMessageBox.information(self,"Cần lưu riêng","Lưu hoặc bỏ bản nhập phiếu trước khi mở đóng gói.");return
        from et3290.presentation.packaging import PackagingDialog
        dialog=PackagingDialog(self,self.current_id);dialog.load();dialog.exec();self.reload_document()

    def open_cycles(self):
        if not self.session or self._thread is not None:return
        from et3290.presentation.cycles import CyclesDialog
        dialog=CyclesDialog(self);dialog.load();dialog.exec()

    def open_quality(self):
        if not self.session or self._thread is not None:return
        from et3290.presentation.quality import QualityDialog
        dialog=QualityDialog(self);dialog.load();dialog.exec()

    def open_monitoring(self):
        if not self.session or self._thread is not None:return
        from et3290.presentation.monitoring import MonitoringDialog
        dialog=MonitoringDialog(self);dialog.load();dialog.exec()

    def open_keeping(self):
        if not self.session or self._thread is not None:return
        from et3290.presentation.keeping import KeepingDialog
        dialog=KeepingDialog(self);dialog.load();dialog.exec()

    def open_reprocessing(self):
        if not self.session or self._thread is not None:return
        from et3290.presentation.reprocessing import ReprocessingDialog
        dialog=ReprocessingDialog(self);dialog.load();dialog.exec()

    def open_incidents(self):
        if not self.session or self._thread is not None:return
        from et3290.presentation.incidents_returns import IncidentReturnDialog
        dialog=IncidentReturnDialog(self);dialog.load();dialog.exec()

    def open_handover(self):
        if not self.session or self._thread is not None:return
        from et3290.presentation.handover import HandoverDialog
        dialog=HandoverDialog(self);dialog.load();dialog.exec()

    def _build_catalog(self):
        self.catalog_page=QWidget();layout=QVBoxLayout(self.catalog_page)
        row=QGridLayout();self.catalog_kind=QComboBox();self.catalog_kind.currentIndexChanged.connect(self.render_catalog)
        reload_button=QPushButton("Làm mới");reload_button.clicked.connect(self.show_catalog)
        self.catalog_add=QPushButton("Thêm mới");self.catalog_add.clicked.connect(lambda:self.edit_catalog(False))
        self.catalog_edit=QPushButton("Sửa / ngừng sử dụng");self.catalog_edit.clicked.connect(lambda:self.edit_catalog(True))
        self.grant_button=QPushButton("Phân quyền tài khoản");self.grant_button.clicked.connect(self.manage_grants)
        history=QPushButton("Lịch sử quản trị / danh mục");history.clicked.connect(self.show_admin_history)
        for index, control in enumerate((self.catalog_kind, reload_button, self.catalog_add,
                                         self.catalog_edit, self.grant_button, history)):
            row.addWidget(control, index // 3, index % 3)
        layout.addLayout(row);self.catalog_table,self.catalog_model=table([("Code","Mã / tên đăng nhập"),("Name","Tên"),("Info","Thông tin"),("Active","Tình trạng")]);layout.addWidget(self.catalog_table)
        self.body.addWidget(self.catalog_page)

    def run_job(self,function,callback):
        if self._thread is not None:return False
        self._callback=callback;self._outcome=None;self._job_generation=self.generation
        self._thread=QThread(self);self._worker=Task(function);self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run);self._worker.succeeded.connect(self._succeeded);self._worker.failed.connect(self._failed)
        self._worker.finished.connect(self._thread.quit);self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._job_finished);self._thread.finished.connect(self._thread.deleteLater)
        self.pages.setEnabled(False);self.statusBar().showMessage("Đang xử lý…");self._thread.start();return True

    @Slot(object)
    def _succeeded(self,value):self._outcome=(True,value)
    @Slot(object)
    def _failed(self,error):self._outcome=(False,error)

    @Slot()
    def _job_finished(self):
        self._thread.wait();self._thread=None;self._worker=None;self.pages.setEnabled(True)
        outcome,callback=self._outcome,self._callback;self._outcome=None;self._callback=None
        if self._job_generation!=self.generation:return
        if outcome and outcome[0]:
            try:callback(outcome[1])
            except Exception as exc:self.show_error(exc)
        elif outcome:self.show_error(outcome[1])

    def show_error(self,error):
        self._after_save=None
        if isinstance(error,CommitUnknown):
            self.unknown_command=error.command_id;self.resolve_button.show()
            self.set_write_buttons();message=str(error)
        elif isinstance(error,CommitIndeterminate):
            self.management_unknown=bool(self.session)
            if self.session:self.catalog_add.setEnabled(False);self.catalog_edit.setEnabled(False);self.grant_button.setEnabled(False)
            message="Chưa xác định được kết quả cập nhật. Tải lại danh mục và đối chiếu trước khi thực hiện thao tác mới; không tự gửi lại."
        elif isinstance(error,BusinessError):message=str(error)
        else:message="Không hoàn tất thao tác do lỗi kỹ thuật. Dữ liệu đang nhập được giữ; kiểm kết nối hoặc liên hệ người quản trị."
        if isinstance(error,AuthenticationError) or (isinstance(error,PermissionDenied) and error.action in ("LAP_SUA_NHAP","GHI_KIEM_NHAN")):
            self.save_forbidden=True;self.set_write_buttons()
        if self.saved_confirmed:
            self.refresh_required=True;self.set_write_buttons()
            message="Đã lưu thành công nhưng chưa tải lại được dữ liệu. Chỉ dùng Làm mới để xem kết quả.\n"+message
        self.statusBar().showMessage(message);QMessageBox.warning(self,"Kết quả thao tác",message)

    def login(self):
        if self._thread is not None:return
        username,password=self.username.text(),self.password.text();self.password.clear()
        def execute():
            session=self.services.auth.login(username,password)
            try:return session,self.services.catalog.metadata(session)
            except Exception:self.services.sessions.end(session);raise
        self.run_job(execute,self.logged_in)

    def logged_in(self,result):
        self.session,self.metadata=result;self.generation+=1
        self.user_label.setText(self.session.display_name);self.pages.setCurrentWidget(self.workspace)
        self.lookup_button.setVisible(bool(readable_departments(self.metadata["account"], self.metadata["grants"])))
        self.new_button.setEnabled(self.can("LAP_SUA_NHAP",self.metadata["account"]["KhoaCongTacId"]))
        if any(g["MaThaoTac"]=="XEM_PHIEU" for g in self.metadata["grants"]):self.show_list()
        else:self.show_catalog()

    def can(self,action,department=None):
        return bool(self.metadata and has_permission(self.metadata["account"],self.metadata["grants"],action,department))

    def show_list(self):self.body.setCurrentWidget(self.list_page);self.refresh_list()

    def open_package_lookup(self):
        self.lookup_page.clear_result()
        self.body.setCurrentWidget(self.lookup_page)
        self.lookup_page.code.setFocus()

    def refresh_list(self):
        try:args=(self.filter_code.text(),self.filter_state.currentData(),self.filter_start.value(),self.filter_end.value())
        except BusinessError as exc:self.show_error(exc);return
        self.run_job(partial(self.services.receiving.list,self.session,*args),self.list_loaded)

    def list_loaded(self,rows):
        for row in rows:row["StateLabel"]=STATE_NAMES[row["TrangThaiPN"]]
        self.receipts_model.replace(rows);self.statusBar().showMessage(f"Đã tải {len(rows)} phiếu trong phạm vi quyền.")

    @staticmethod
    def selected(view,model):
        index=view.currentIndex()
        return model.rows[index.row()] if index.isValid() and index.row()<len(model.rows) else None

    def open_selected_receipt(self,*args):
        row=self.selected(self.receipts,self.receipts_model)
        if row:self.navigate(partial(self.load_document,row["PhieuId"]))

    def load_document(self,identifier):
        def read():return self.services.catalog.metadata(self.session),self.services.receiving.get(self.session,identifier)
        self.run_job(read,self.document_loaded)

    def reload_document(self):
        if self.current_id:self.load_document(self.current_id)
        else:self.new_receipt()

    def new_receipt(self):
        self.current_id=None;self.document=None;self.draft_lines=[];self.inspection=[];self.dirty=False;self.mode="draft";self.refresh_required=False;self.save_forbidden=False
        self.fill_document()

    def document_loaded(self,result):
        self.metadata,self.document=result;header=self.document["header"];self.current_id=header["PhieuId"]
        declared=self.document["declaration"]
        self.draft_lines=[DraftLine(r["LoaiId"],r["SoLuong"],r["DongId"],r["GhiChu"] or "") for r in declared["lines"]] if declared else []
        previous={l.line_id:l for l in self.services.receiving.inspection_lines(self.document["content"])}
        self.inspection=[previous.get(r["DongId"],InspectionLine(r["DongId"],definition_id=r["DinhMucLucGuiId"])) for r in declared["lines"]] if declared else []
        department=header["KhoaId"]
        self.mode="draft" if header["TrangThaiPN"]=="PN-01" and header["NguoiLapId"]==self.session.account_id and self.can("LAP_SUA_NHAP",department) else "inspection" if header["TrangThaiPN"] in ("PN-02","PN-03","PN-04") and self.can("GHI_KIEM_NHAN",department) else "view"
        self.dirty=False;self.saved_confirmed=False;self.refresh_required=False;self.save_forbidden=False;self.fill_document()

    def fill_document(self):
        self.loading=True;self.body.setCurrentWidget(self.receipt_page)
        header=self.document["header"] if self.document else None;content=self.document["content"] if self.document else None
        self.receipt_title.setText(f"{header['MaPhieu']} — {header['TenKhoaLucLap']} — {STATE_NAMES[header['TrangThaiPN']]}" if header else "Phiếu mới — chưa lưu")
        self.preliminary.clear()
        options=[("CHUA_KHAI","Chưa khai báo"),("DA_LAM","Khoa khai đã làm"),("CHUA_LAM","Khoa khai chưa làm"),("KHONG_RO","Khoa chưa rõ")] if self.mode=="draft" else [("CHUA_DOI_CHIEU","KSNK chưa đủ căn cứ đối chiếu"),("DA_LAM","KSNK đối chiếu đã làm"),("CHUA_LAM","KSNK đối chiếu chưa làm"),("KHONG_RO","Chưa rõ")]
        for code,label in options:self.preliminary.addItem(label,code)
        data=self.document["declaration"] if self.mode=="draft" and self.document else content
        declaration=self.document["declaration"] if self.document else None
        self.preliminary_person.setText(declaration["NguoiLamSoBo"] or "" if declaration else "")
        self.preliminary_at.setText(TimeInput(declaration["MocLamSoBo"] if declaration else None).text())
        key="SoBoKhaiBao" if self.mode=="draft" else "SoBoDoiChieu"
        if data:self.preliminary.setCurrentIndex(max(0,self.preliminary.findData(data[key])))
        self.note.setText(data["GhiChu"] or "" if data else "");self.edit_reason.clear()
        self.note.setReadOnly(self.mode=="view");self.preliminary.setEnabled(self.mode!="view");self.edit_reason.setEnabled(self.mode=="inspection")
        def amounts(rows):
            if not rows or not any(r["SoHopLe"] is not None for r in rows):return "Chưa ghi"
            totals={}
            for row in rows:
                if row["SoHopLe"] is not None:totals[row["DonVi"]]=totals.get(row["DonVi"],0)+row["SoHopLe"]
            return "; ".join(f"{v} {UNIT_NAMES[k]}" for k,v in totals.items())
        official=self.document["official"] if self.document else None
        self.summary.setText("Nhận hợp lệ đã ghi: "+amounts(content["lines"] if content else [])+"   |   Nhận chính thức: "+(amounts(official["lines"]) if official else "Chưa có số chính thức")+(f"\nNội dung nhận bản {content['SoBan']} — ghi lúc {local_iso(content['MocLuu'])}" if content else ""))
        if declaration:
            preliminary_names={"CHUA_KHAI":"chưa khai báo","DA_LAM":"đã làm","CHUA_LAM":"chưa làm","KHONG_RO":"chưa rõ"}
            self.summary.setText(self.summary.text()+"\nKhoa khai sơ bộ: "+preliminary_names[declaration["SoBoKhaiBao"]])
        if self.document and self.document["pending"]:self.summary.setText(self.summary.text()+"\nCó đề nghị đính chính đang chờ; số chính thức vẫn theo bản đã xác nhận.")
        self.render_lines();self.loading=False;self.set_write_buttons();self.statusBar().showMessage("Đã tải phiếu." if header else "Soạn phiếu mới; Lưu không tự Gửi.")

    def render_lines(self):
        types={t["LoaiId"]:t for t in self.metadata["types"]};rows=[]
        if self.mode=="draft":
            for line in self.draft_lines:
                item=types.get(line.type_id,{})
                rows.append({"Name":item.get("TenLoai","Chưa chọn"),"Unit":UNIT_NAMES.get(item.get("DonVi"),""),"Declared":line.amount,"Reason":line.note})
        elif self.document and self.document["declaration"]:
            for original,line in zip(self.document["declaration"]["lines"],self.inspection):
                rows.append({"Name":original["TenLoaiLucKhai"],"Unit":UNIT_NAMES[original["DonVi"]],"Declared":original["SoLuong"],"Counted":line.counted,"Accepted":line.accepted,"Returned":line.returned,"Reason":line.reason or ("Chưa kiểm" if line.counted is None else "")})
        self.lines_model.replace(rows)

    def mark_dirty(self,*args):
        if not self.loading and self.mode!="view":self.dirty=True;self.saved_confirmed=False

    def set_write_buttons(self):
        locked=bool(self.unknown_command or self.refresh_required);header=self.document["header"] if self.document else None
        department=header["KhoaId"] if header else self.metadata["account"]["KhoaCongTacId"] if self.metadata else None
        self.processing_button.setEnabled(bool(header and not locked and self.can("GHI_CONG_DOAN",department)))
        self.packaging_button.setEnabled(bool(header and not locked and self.can("DONG_GOI",department)))
        self.corrections_button.setEnabled(bool(header and header['TrangThaiPN']=='PN-05' and not locked and self.can('XEM_PHIEU',department)))
        self.source_basis_button.setEnabled(bool(header and not locked and self.can('DOI_CHIEU_CAN_CU_NGUON',department)))
        self.add_button.setEnabled(self.mode=="draft" and not locked);self.remove_button.setEnabled(self.mode=="draft" and not locked)
        self.edit_button.setText("Xem chi tiết dòng" if self.mode=="view" else "Nhập / sửa dòng")
        self.edit_button.setEnabled(bool(self.lines_model.rows) and not locked)
        for key,button in self.actions.items():
            enabled={"save":self.mode in ("draft","inspection"),"send":self.mode=="draft" and self.can("GUI_KIEM_NHAN",department),
                     "sign":bool(header and header["TrangThaiPN"] in ("PN-03","PN-04","PN-06") and header["NoiDungNhanHienHanhId"] and self.can("GHI_CAN_CU_KY",department)),
                     "finalize":bool(header and header["TrangThaiPN"]=="PN-04" and self.can("CHOT_NHAN",department)),
                     "return":bool(header and header["TrangThaiPN"] in ("PN-03","PN-04") and self.can("KET_THUC_TRA_TOAN_BO",department)),
                     "report":bool(header and header["NoiDungNhanHienHanhId"] and self.can("GHI_BIEN_BAN_NHAN",department)),
                     "history":bool(header),"refresh":True}[key]
            button.setEnabled(enabled and (not self.save_forbidden or key!="save") and (not locked or key in ("history","refresh")))
        self.note.setReadOnly(self.mode=="view" or locked);self.preliminary.setEnabled(self.mode!="view" and not locked);self.edit_reason.setReadOnly(self.mode!="inspection" or locked)
        self.preliminary_person.setReadOnly(self.mode!="draft" or locked);self.preliminary_at.setReadOnly(self.mode!="draft" or locked)

    def add_line(self):
        if self.mode!="draft" or self.unknown_command:return
        dialog=DraftLineDialog(self.metadata["types"],parent=self)
        if dialog.exec()==QDialog.DialogCode.Accepted:self.draft_lines.append(dialog.result_data);self.mark_dirty();self.render_lines()

    def edit_line(self,*args):
        if self.unknown_command:return
        index=self.lines.currentIndex().row()
        if index<0:return
        if self.mode=="view":
            self.show_line_details(index);return
        dialog=DraftLineDialog(self.metadata["types"],self.draft_lines[index],self) if self.mode=="draft" else InspectionDialog(self.document["declaration"]["lines"][index],self.inspection[index],self.metadata["definitions"],self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            (self.draft_lines if self.mode=="draft" else self.inspection)[index]=dialog.result_data
            self.mark_dirty();self.render_lines()

    def show_line_details(self,index):
        if not self.document or not self.document["declaration"]:return
        original=self.document["declaration"]["lines"][index];line=self.inspection[index]
        dialog=QDialog(self);dialog.setWindowTitle("Chi tiết dòng — chỉ đọc");layout=QVBoxLayout(dialog)
        fit_window(dialog, 750, 550, allow_maximize=True)
        edit=QPlainTextEdit();edit.setReadOnly(True)
        details=[original["TenLoaiLucKhai"],f"Khoa kê khai: {original['SoLuong']} {UNIT_NAMES[original['DonVi']]}",
                 f"Thực kiểm: {line.counted if line.counted is not None else 'chưa ghi'}; hợp lệ: {line.accepted if line.accepted is not None else 'chưa ghi'}; trả: {line.returned if line.returned is not None else 'chưa ghi'}",
                 f"Giờ giao nhận thực tế: {line.received_at or 'chưa ghi'}",f"Người giao: {line.delivered_by or 'chưa ghi'}; người nhận: {line.received_by or 'chưa ghi'}",
                 "Tình trạng: "+line.condition,"Lý do trả: "+line.reason]
        if self.document["content"]:
            content_row=next((r for r in self.document["content"]["lines"] if r["DongId"]==line.line_id),None)
            if content_row:
                for item in content_row["sets"]:details.append(f"Bộ {item['SoThuTuBo']}: "+", ".join(f"{c.get('TenLoaiLucKiem','Thành phần')}={c['SoLuong']}" for c in item["components"])+"; "+(item["GhiChu"] or ""))
        edit.setPlainText("\n".join(details));layout.addWidget(edit);dialog.exec()

    def remove_line(self):
        index=self.lines.currentIndex().row()
        if self.mode=="draft" and not self.unknown_command and index>=0:
            self.draft_lines.pop(index);self.mark_dirty();self.render_lines()

    def save_current(self,*args):
        if self.mode=="view" or self.unknown_command or self.refresh_required or self.save_forbidden or self._thread is not None:return
        command=str(uuid4());version=self.document["header"]["PhienBan"] if self.document else None
        if self.mode=="draft":
            try:preliminary_at=self.preliminary_at.value()
            except BusinessError as exc:self.show_error(exc);return
            function=partial(self.services.receiving.save_draft,self.session,command,self.current_id,version,deepcopy(self.draft_lines),self.preliminary.currentData(),self.note.text(),self.preliminary_person.text(),preliminary_at)
        else:
            function=partial(self.services.receiving.save_inspection,self.session,command,self.current_id,version,deepcopy(self.inspection),self.edit_reason.text(),self.preliminary.currentData(),self.note.text())
        self.run_job(function,self.saved)

    def saved(self,result):
        self.current_id=result["receipt_id"];self.dirty=False;self.saved_confirmed=True;self.refresh_required=True
        self.set_write_buttons()
        self.statusBar().showMessage(result["message"])
        if self._after_save:
            callback=self._after_save;self._after_save=None;callback()
        else:self.load_document(self.current_id)

    def require_clean(self):
        if self.dirty:
            QMessageBox.information(self,"Cần lưu riêng","Hãy bấm Lưu trước, rồi chọn lại thao tác. Lưu không tự Gửi hoặc Chốt.");return False
        return bool(self.document and not self.unknown_command)

    def send_current(self):
        if not self.require_clean():return
        self.run_job(partial(self.services.receiving.send,self.session,str(uuid4()),self.current_id,self.document["header"]["PhienBan"]),self.saved)

    def sign_current(self):
        if not self.require_clean():return
        content=self.document["content"]
        dialog=SignatureDialog(content["SoBan"],self,signatures=self.document["signatures"])
        if dialog.exec()==QDialog.DialogCode.Accepted:
            self.run_job(partial(self.services.receiving.sign,self.session,str(uuid4()),self.current_id,self.document["header"]["PhienBan"],content["NoiDungNhanId"],**dialog.result_data),self.saved)

    def finalize_current(self):
        if not self.require_clean():return
        answer=QMessageBox.question(self,"Chốt nhận","Đã đối chiếu giấy hai bên đúng nội dung đang xem và muốn xác lập số nhận chính thức?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if answer==QMessageBox.StandardButton.Yes:
            self.run_job(partial(self.services.receiving.finalize,self.session,str(uuid4()),self.current_id,self.document["header"]["PhienBan"],self.document["content"]["NoiDungNhanId"]),self.saved)

    def return_current(self):
        if not self.require_clean():return
        if QMessageBox.question(self,"Kết thúc trả toàn bộ","Kết thúc kiểm nhận khi không có phần nhận hợp lệ? Tình trạng giấy vẫn được giữ riêng.")==QMessageBox.StandardButton.Yes:
            self.run_job(partial(self.services.receiving.finish_return,self.session,str(uuid4()),self.current_id,self.document["header"]["PhienBan"]),self.saved)

    def report_current(self):
        if not self.require_clean():return
        dialog=ReportDialog(self.document["declaration"]["lines"],self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            self.run_job(partial(self.services.receiving.report,self.session,str(uuid4()),self.current_id,self.document["header"]["PhienBan"],dialog.result_data),self.saved)

    def resolve_unknown(self):
        if not self.unknown_command:return
        def resolved(result):
            if result is None:
                QMessageBox.information(self,"Chưa xác định","Chưa thấy kết quả đã lưu. Điều này chưa chứng minh thao tác đã thất bại; tiếp tục đối chiếu, không tự gửi lại.")
            else:
                self.unknown_command=None;self.resolve_button.hide();self.saved(result)
        self.run_job(partial(self.services.receiving.resolve,self.session,self.unknown_command),resolved)

    def navigate(self,callback):
        if self._thread is not None:return False
        if self.unknown_command:
            QMessageBox.information(self,"Còn lần lưu chưa rõ","Hãy đối chiếu lần lưu trước khi đổi màn hình hoặc kết thúc phiên.");return False
        if not self.dirty:callback();return True
        box=QMessageBox(self);box.setWindowTitle("Dữ liệu chưa lưu");box.setText("Bạn muốn xử lý thay đổi đang nhập thế nào?")
        save=box.addButton("Lưu",QMessageBox.ButtonRole.AcceptRole) if self.mode!="view" and not self.save_forbidden else None
        discard=box.addButton("Bỏ thay đổi",QMessageBox.ButtonRole.DestructiveRole)
        stay=box.addButton("Ở lại",QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
        if box.clickedButton()==discard:self.dirty=False;callback();return True
        if save is not None and box.clickedButton()==save:self._after_save=callback;self.save_current()
        return False

    def logout(self):
        self.loading=True;self.mode="view"
        self.services.sessions.end(self.session);self.session=None;self.generation+=1;self.document=None;self.current_id=None
        self.draft_lines=[];self.inspection=[];self.dirty=False;self.metadata=None;self.saved_confirmed=False
        self.refresh_required=False;self.management_unknown=False;self.save_forbidden=False
        self.receipts_model.replace([]);self.lines_model.replace([]);self.catalog_model.replace([])
        self.lookup_page.code.clear()
        self.lookup_page.clear_result()
        self.lookup_button.hide()
        self.note.clear();self.edit_reason.clear();self.preliminary_person.clear();self.preliminary_at.clear();self.summary.clear();self.receipt_title.clear();self.password.clear()
        self.loading=False;self.dirty=False
        self.pages.setCurrentWidget(self.login_page);self.statusBar().showMessage("Đã đăng xuất.")

    def closeEvent(self,event):
        if self._thread is not None:
            self.statusBar().showMessage("Đang xử lý; vui lòng chờ kết quả trước khi đóng.");event.ignore();return
        if self.unknown_command:
            box=QMessageBox(self);box.setWindowTitle("Kết quả lưu chưa xác định")
            box.setText("Chưa xác định kết quả lưu. Mã tra cứu: "+self.unknown_command+"\nĐóng ứng dụng sẽ mất mã trong bộ nhớ và bản đang nhập. Hãy giữ mã, đối chiếu phiếu/lịch sử trước thao tác mới; không gửi lại lệnh ghi chỉ vì chưa thấy kết quả.")
            box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            leave=box.addButton("Đã giữ mã, đóng ứng dụng",QMessageBox.ButtonRole.DestructiveRole)
            stay=box.addButton("Ở lại",QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
            if box.clickedButton()!=leave:event.ignore();return
            if self.session:self.services.sessions.end(self.session)
            event.accept();return
        if self.dirty:
            self.navigate(self.close);event.ignore();return
        if self.session:self.services.sessions.end(self.session)
        event.accept()

    def show_catalog(self):
        def loaded(metadata):
            self.metadata=metadata;self.body.setCurrentWidget(self.catalog_page);self.catalog_kind.blockSignals(True);self.catalog_kind.clear()
            for key,label,permission in (("accounts","Tài khoản","QUAN_LY_TAI_KHOAN"),("departments","Khoa","QUAN_LY_KHOA"),("types","Dụng cụ / bộ","QUAN_LY_DUNG_CU_DINH_MUC"),("definitions","Phiên bản định mức","QUAN_LY_DUNG_CU_DINH_MUC")):
                if self.can(permission):self.catalog_kind.addItem(label,key)
            self.catalog_kind.blockSignals(False);self.render_catalog()
            if self.management_unknown:
                if QMessageBox.question(self,"Đối chiếu cập nhật","Đã tải lại danh mục. Bạn đã đối chiếu hồ sơ/lịch sử và xác định được kết quả lần cập nhật trước?")==QMessageBox.StandardButton.Yes:
                    self.management_unknown=False;self.render_catalog()
        self.run_job(partial(self.services.catalog.metadata,self.session),loaded)

    def show_admin_history(self):
        def loaded(rows):
            dialog=QDialog(self);dialog.setWindowTitle("Lịch sử quản trị / danh mục trong quyền")
            fit_window(dialog, 1050, 650, allow_maximize=True)
            layout=QVBoxLayout(dialog);view,model=table([("MocGhi","Giờ ghi"),("TenHienThi","Người thực hiện"),("LoaiThaoTac","Thao tác"),("NoiDung","Nội dung / căn cứ")])
            model.replace(rows);layout.addWidget(view);dialog.exec()
        self.run_job(partial(self.services.catalog.history,self.session),loaded)

    def render_catalog(self,*args):
        kind=self.catalog_kind.currentData();rows=[]
        departments={d["KhoaId"]:d["TenKhoa"] for d in self.metadata["departments"]}
        for original in self.metadata.get(kind,[]) if kind else []:
            if kind=="accounts":row={"Code":original["TenDangNhap"],"Name":original["TenHienThi"],"Info":"Khoa công tác: "+departments.get(original["KhoaCongTacId"],"—"),"Active":"Đang dùng" if original["ConSuDung"] else "Ngừng"}
            elif kind=="departments":row={"Code":original["MaKhoa"],"Name":original["TenKhoa"],"Active":"Đang dùng" if original["ConSuDung"] else "Ngừng"}
            elif kind=="types":row={"Code":original["MaLoai"],"Name":original["TenLoai"],"Info":UNIT_NAMES[original["DonVi"]],"Active":"Đang dùng" if original["ConSuDung"] else "Ngừng"}
            else:
                name=next((t["TenLoai"] for t in self.metadata["types"] if t["LoaiId"]==original["LoaiBoId"]),"")
                row={"Code":"Bản "+str(original["SoPhienBan"]),"Name":name,"Info":original["CanCu"],"Active":"Hiệu lực" if original["ConHieuLuc"] else "Đã thay thế"}
            row["original"]=original;rows.append(row)
        self.catalog_model.replace(rows);self.grant_button.setEnabled(not self.management_unknown and kind=="accounts" and self.can("GAN_QUYEN"));self.catalog_add.setEnabled(not self.management_unknown and kind is not None);self.catalog_edit.setEnabled(not self.management_unknown and kind not in (None,"definitions"))
        self.statusBar().showMessage("Danh mục trong phạm vi quyền hiện hành.")

    def edit_catalog(self,editing):
        if self.management_unknown:return
        selected=self.selected(self.catalog_table,self.catalog_model);old=selected["original"] if editing and selected else None
        if editing and old is None:return
        kind=self.catalog_kind.currentData()
        if not kind:return
        dialog=FormDialog("Cập nhật danh mục" if old else "Thêm mới",self)
        name=QLineEdit(old.get("TenHienThi",old.get("TenKhoa",old.get("TenLoai",""))) if old else "")
        code=QLineEdit(old.get("TenDangNhap",old.get("MaKhoa",old.get("MaLoai",""))) if old else "")
        active=QCheckBox("Còn sử dụng");active.setChecked(bool(old.get("ConSuDung",True)) if old else True)
        if kind!="definitions":dialog.form.addRow("Mã / tên đăng nhập",code);dialog.form.addRow("Tên",name);dialog.form.addRow(active)
        if kind=="accounts":
            password=QLineEdit();password.setEchoMode(QLineEdit.EchoMode.Password);password.setEnabled(old is None);code.setReadOnly(old is not None)
            department=QComboBox();department.addItem("Không có khoa công tác",None)
            for d in self.metadata["departments"]:department.addItem(d["TenKhoa"],d["KhoaId"])
            if old:department.setCurrentIndex(max(0,department.findData(old["KhoaCongTacId"])))
            dialog.form.addRow("Mật khẩu ban đầu (chỉ khi tạo)",password);dialog.form.addRow("Khoa công tác nếu có vai K",department)
            dialog.form.addRow(QLabel("Đổi khoa không tự chuyển các quyền cũ; cần phân công lại đúng khoa."))
            def extract():return dict(identifier=old["TaiKhoanId"] if old else None,version=old["PhienBan"] if old else None,username=code.text(),display=name.text(),password=password.text() if old is None else None,department=department.currentData(),active=active.isChecked())
            dialog.extract=extract
            action=lambda data:partial(self.services.catalog.save_account,self.session,**data)
        elif kind=="departments":
            dialog.extract=lambda:(old["KhoaId"] if old else None,old["PhienBan"] if old else None,code.text(),name.text(),active.isChecked())
            action=lambda data:partial(self.services.catalog.save_department,self.session,*data)
        elif kind=="types":
            classification=QComboBox();classification.addItem("Bộ","BO");classification.addItem("Dụng cụ lẻ","LE")
            if old:classification.setCurrentIndex(max(0,classification.findData(old["PhanLoai"])));classification.setEnabled(False)
            dialog.form.addRow("Phân loại",classification)
            dialog.extract=lambda:(old["LoaiId"] if old else None,old["PhienBan"] if old else None,code.text(),name.text(),classification.currentData(),active.isChecked())
            action=lambda data:partial(self.services.catalog.save_type,self.session,*data)
        else:
            selected_type=QComboBox()
            for t in self.metadata["types"]:
                if t["PhanLoai"]=="BO" and t["ConSuDung"]:selected_type.addItem(t["TenLoai"],t["LoaiId"])
            basis=QLineEdit();dialog.form.addRow("Loại bộ",selected_type);dialog.form.addRow("Căn cứ phiên bản mới",basis)
            entries={}
            for t in self.metadata["types"]:
                if t["PhanLoai"]=="LE" and t["ConSuDung"]:
                    edit=QLineEdit();edit.setPlaceholderText("Để trống nếu không có trong bộ");entries[t["LoaiId"]]=edit;dialog.form.addRow(t["TenLoai"],edit)
            dialog.extract=lambda:(selected_type.currentData(),{i:number(e.text()) for i,e in entries.items() if e.text().strip()},basis.text())
            action=lambda data:partial(self.services.catalog.save_definition,self.session,*data)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            function=action(dialog.result_data)
            if kind=="accounts":password.clear();dialog.result_data=None
            self.run_job(function,lambda result:self.show_catalog())

    def manage_grants(self):
        if self.management_unknown:return
        row=self.selected(self.catalog_table,self.catalog_model)
        if not row:return
        account=row["original"]
        self.run_job(partial(self.services.catalog.account_grants,self.session,account["TaiKhoanId"]),partial(self.grants_loaded,account))

    def grants_loaded(self,account,grants):
        dialog=FormDialog("Phân quyền — "+account["TenHienThi"],self)
        revoke=QComboBox();revoke.addItem("Cấp quyền mới",None)
        departments={d["KhoaId"]:d["TenKhoa"] for d in self.metadata["departments"]}
        for grant in grants:revoke.addItem(f"Thu hồi: {grant['VaiTro']} / {ACTION_NAMES.get(grant['MaThaoTac'],grant['MaThaoTac'])} / {departments.get(grant['KhoaId'],'Hệ thống')}",grant["PhanCongId"])
        choices=QComboBox()
        for item in self.metadata["grant_options"]:choices.addItem(f"{item['VaiTro']} — {ACTION_NAMES.get(item['MaThaoTac'],item['MaThaoTac'])}",item)
        department=QComboBox();department.addItem("Hệ thống (chỉ cho thao tác quản trị/danh mục)",None)
        for d in self.metadata["departments"]:department.addItem(d["TenKhoa"],d["KhoaId"])
        basis=QLineEdit()
        for label,field in (("Ý định",revoke),("Quyền được cấp",choices),("Phạm vi",department),("Căn cứ / lý do",basis)):dialog.form.addRow(label,field)
        dialog.extract=lambda:(revoke.currentData(),choices.currentData(),department.currentData(),basis.text())
        if dialog.exec()==QDialog.DialogCode.Accepted:
            revoked,item,khoa,reason=dialog.result_data
            function=partial(self.services.catalog.revoke,self.session,account["TaiKhoanId"],revoked,reason) if revoked else partial(self.services.catalog.assign,self.session,account["TaiKhoanId"],item["VaiTro"],item["MaThaoTac"],item["LoaiPhamVi"],khoa,reason)
            self.run_job(function,lambda result:self.show_catalog())

    def show_history(self):
        if not self.current_id:return
        self.run_job(partial(self.services.receiving.get,self.session,self.current_id),self.history_loaded)

    def history_loaded(self,document):
        dialog=QDialog(self);dialog.setWindowTitle("Hồ sơ giấy và lịch sử");layout=QVBoxLayout(dialog)
        fit_window(dialog, 950, 650, allow_maximize=True)
        paper=QPlainTextEdit();paper.setReadOnly(True)
        lines=[f"Nội dung hiện hành: bản {document['content']['SoBan']}" if document["content"] else "Chưa có nội dung nhận"]
        for s in document["signatures"]:lines.append(f"{'Bên giao' if s['BenKy']=='GIAO_KHOA' else 'Bên nhận'} — {s['TenNguoiKy']} — {s['ThamChieuGiay']}")
        for r in document["reports"]:
            lines.append(f"Biên bản: {r['NoiDung']} | Chuyển Điều dưỡng trưởng: {'đã ghi chuyển' if r['DaChuyenDieuDuongTruong'] else 'chưa ghi chuyển'}")
            lines.extend(f"  Căn cứ ký: {s['BenKy']} — {s['TenNguoiKy']} — {s['ThamChieuGiay']}" for s in r["signatures"])
        paper.setPlainText("\n".join(lines));layout.addWidget(paper)
        view,model=table([("RecordedAt","Giờ ghi"),("TenHienThi","Người thực hiện"),("Action","Thao tác"),("LyDo","Lý do")])
        rows=document["history"]
        for r in rows:r["Action"]=ACTION_NAMES.get(r["LoaiThaoTac"],r["LoaiThaoTac"])
        model.replace(rows);layout.addWidget(view)
        buttons=QHBoxLayout()
        def open_snapshot(key):
            selected=self.selected(view,model)
            if selected and selected.get(key):
                identifier=selected[key]
                dialog.accept()
                self.run_job(partial(self.services.receiving.snapshot,self.session,self.current_id,identifier),self.snapshot_loaded)
        for label,key in (("Xem bản trước","NoiDungTruocId"),("Xem bản sau","NoiDungSauId")):
            button=QPushButton(label);button.clicked.connect(partial(open_snapshot,key));buttons.addWidget(button)
        layout.addLayout(buttons);dialog.exec()

    def snapshot_loaded(self,content):
        dialog=QDialog(self);dialog.setWindowTitle(f"Nội dung nhận bản {content['SoBan']} — chỉ đọc");layout=QVBoxLayout(dialog)
        fit_window(dialog, 850, 600, allow_maximize=True)
        edit=QPlainTextEdit();edit.setReadOnly(True)
        lines=[f"Người lưu: {content['NguoiLuuTen']}; giờ ghi: {local_iso(content['MocLuu'])}","Lý do sửa: "+(content["LyDoSua"] or "—")]
        type_names={t["LoaiId"]:t["TenLoai"] for t in self.metadata["types"]}
        for row in content["lines"]:
            lines.append(f"{row['TenLoaiLucNhan']}: kiểm {row['SoDem'] if row['SoDem'] is not None else 'chưa ghi'}, hợp lệ {row['SoHopLe'] if row['SoHopLe'] is not None else 'chưa ghi'}, trả {row['SoTra'] if row['SoTra'] is not None else 'chưa ghi'} {UNIT_NAMES[row['DonVi']]} — {row['LyDoTra'] or ''}")
            for item in row["sets"]:lines.append(f"  Bộ {item['SoThuTuBo']}: "+", ".join(f"{c.get('TenLoaiLucKiem') or type_names.get(c['LoaiDungCuId'],'Thành phần')}={c['SoLuong']}" for c in item["components"])+f"; {item['GhiChu'] or ''}")
        edit.setPlainText("\n".join(lines));layout.addWidget(edit);dialog.exec()
