"""Điểm ghép các adapter cụ thể; các ca sử dụng chỉ nhận cổng đã truyền vào."""
from et3290.application.auth import Authenticate
from et3290.application.catalog import Catalog
from et3290.application.receiving import Receiving
from et3290.application.session import Sessions
from et3290.storage.passwords import Passwords
from et3290.application.processing import Processing
from et3290.storage.processing import ProcessingStorage
from et3290.application.packaging import Packaging
from et3290.storage.packaging import PackagingStorage
from et3290.application.cycles import Cycles
from et3290.storage.cycles import CycleStorage
from et3290.application.quality import Quality
from et3290.storage.quality import QualityStorage
from et3290.application.keeping import Keeping
from et3290.storage.keeping import KeepingStorage
from et3290.application.handover import Handover
from et3290.storage.handover import HandoverStorage
from et3290.application.corrections import ReceiptCorrections,SourceReconciliation
from et3290.storage.corrections import CorrectionStorage
from et3290.application.monitoring import MonitoringCorrections
from et3290.storage.monitoring import MonitoringStorage
from et3290.application.handover_corrections import HandoverCorrections
from et3290.storage.handover_corrections import HandoverCorrectionStorage


from et3290.application.incidents_returns import IncidentReturns
from et3290.storage.incidents_returns import IncidentReturnStorage

from et3290.application.reprocessing import Reprocessing
from et3290.storage.reprocessing import ReprocessingStorage
from et3290.application.package_lookup import PackageLookup
from et3290.storage.package_lookup import PackageLookupStorage

class Services:
    def __init__(self,storage):
        self.sessions=Sessions()
        self.passwords=Passwords()
        self.auth=Authenticate(storage,self.passwords,self.sessions)
        self.catalog=Catalog(storage,self.sessions,self.passwords)
        self.receiving=Receiving(storage,self.sessions)
        self.processing=Processing(ProcessingStorage(storage),self.sessions)
        self.packaging=Packaging(PackagingStorage(storage),self.sessions)
        self.cycles=Cycles(CycleStorage(storage),self.sessions)
        self.quality=Quality(QualityStorage(storage),self.sessions)
        self.keeping=Keeping(KeepingStorage(storage),self.sessions)
        self.handover=Handover(HandoverStorage(storage),self.sessions)
        self.receipt_corrections=ReceiptCorrections(CorrectionStorage(storage),self.sessions)
        self.source_reconciliation=SourceReconciliation(CorrectionStorage(storage),self.sessions)
        self.monitoring=MonitoringCorrections(MonitoringStorage(storage),self.sessions)
        self.handover_corrections=HandoverCorrections(HandoverCorrectionStorage(storage),self.sessions)

        self.incidents_returns=IncidentReturns(IncidentReturnStorage(storage),self.sessions)

        self.reprocessing=Reprocessing(ReprocessingStorage(storage),self.sessions)
        self.package_lookup=PackageLookup(PackageLookupStorage(storage),self.sessions)
