# ET3290 · Hệ thống quản lý tập trung dụng cụ y tế

Ứng dụng desktop cho Windows giúp khoa gửi dụng cụ và bộ phận kiểm soát nhiễm khuẩn (KSNK) theo dõi từng gói từ lúc tiếp nhận đến khi bàn giao. Khi một gói được nhận lại và đóng lại, người dùng vẫn tra được nguồn và lịch sử của mã cũ.

**[Tải mã nguồn RC7 dạng ZIP](https://github.com/Nguyen-Cong-Dong/ET3290-QuanLyDungCuYTe/archive/refs/tags/rc7-docs.1.zip)** · [Thử một phiếu](#demo) · [Cài lần đầu](#setup) · [Mở lại ứng dụng](#start)

Có thể xem quy trình và ví dụ bên dưới ngay trên GitHub. Để chạy trực tiếp trên Windows x64, hãy tải ZIP mã nguồn và làm theo hướng dẫn cài lần đầu. Ứng dụng dùng Python 3.14, PySide6 và SQL Server. Chỉ sử dụng dữ liệu mô phỏng.

## Xem nhanh qua một ví dụ

Khoa kê khai **9 chiếc kéo**. Khi phiếu vừa gửi, số nhận chính thức vẫn để trống. Sau khi KSNK kiểm đủ, đối chiếu và chốt nhận, 9 chiếc mới trở thành nguồn để xử lý.

```mermaid
flowchart TD
    A["Khoa gửi 9 chiếc"] --> B["KSNK kiểm và chốt nhận 9 chiếc"]
    B --> C["Ghi và đối chiếu công đoạn"]
    C --> D["Gói A · 4 chiếc"]
    C --> E["Gói B · 5 chiếc"]
    D --> F["Xử lý theo mẻ và đánh giá từng gói"]
    E --> F
    F --> G["Gói đạt · Ghi lưu giữ và kiểm điều kiện giao"]
    F --> H["Thiếu căn cứ · Chưa được giao"]
    G --> I["Bàn giao theo từng đợt và theo dõi chứng từ"]
```

- **Kiểm soát lượng.** Hai gói đã dùng đủ 4 + 5 chiếc. Nếu phân bổ thêm 1 chiếc từ phần nguồn đó, hệ thống từ chối.
- **Kiểm soát giao.** Kết quả máy được lưu riêng với kết luận chất lượng. Gói đã giao thực tế nhưng còn thiếu chữ ký được theo dõi để bổ sung giấy và bị chặn giao trùng.
- **Truy vết.** Nếu nhận lại gói B rồi mở và đóng lại đủ 5 chiếc, mã kế tiếp thay mã cũ. Tổng nguồn vẫn là 9 chiếc. Tra cứu bằng mã hoặc ảnh QR tuân theo quyền của tài khoản.

<a id="demo"></a>
## Thử một phiếu sau khi cài

Bản cài mới có danh mục và tài khoản mô phỏng. Phiếu, mẻ và gói được tạo trong khi sử dụng. Có thể dừng sau bước 3 để kiểm tra nhanh việc lưu, gửi và đọc lại dữ liệu giữa hai vai trò.

| Bước | Thao tác | Kết quả cần thấy |
| --- | --- | --- |
| 1 | Đăng nhập `demo.k`, mở **Phiếu nhận** → **Lập phiếu mới** → **Thêm dòng**. Chọn `DEMO-KEO` (Kéo mô phỏng), nhập `9`, bấm **Đồng ý** rồi **Lưu**. | Phiếu ở trạng thái **Nháp**. Ghi lại mã `PN-…` trên màn hình. |
| 2 | Chờ lưu xong, bấm **Gửi kiểm nhận**. Sau khi màn hình cập nhật, **Đăng xuất**. | Trạng thái chuyển sang **Chờ kiểm nhận**. |
| 3 | Đăng nhập `demo.n`. Vào **Phiếu nhận** → **Làm mới danh sách**. Chọn đúng mã vừa ghi rồi bấm **Mở phiếu**. | Cột **Khoa khai** là 9 chiếc. Dòng còn **Chưa kiểm**, chưa có số nhận chính thức. |

<details>
<summary>Thử thêm việc tạo gói và tra cứu QR</summary>

1. Với `demo.n`, chọn dòng kéo, bấm **Nhập / sửa dòng**. Nhập thực kiểm 9, hợp lệ 9 và trả 0. Điền thông tin giao nhận mô phỏng, đối chiếu sơ bộ, lưu rồi **Ghi căn cứ ký giấy** cho cả bên giao và bên nhận trên cùng bản. Bấm **Chốt nhận** khi đủ căn cứ.
2. Trong **Công đoạn theo phần nguồn**, tạo phần 9 chiếc. Lần lượt ghi làm sạch, khử khuẩn, làm khô. Dùng tên giả, mốc thực tế theo thứ tự, kết quả và căn cứ mô phỏng. **Lưu thực tế** và **Đối chiếu cho bước tiếp** cho từng công đoạn.
3. Trong **Phân bổ nguồn và đóng gói**, chọn phần vừa đối chiếu. Phân bổ 4 chiếc, khai thành phần thực tế gồm 4 kéo, người đóng, giờ, bao gói và căn cứ rồi tạo gói. Lặp lại với 5 chiếc còn lại. Ghi lại mã `GO-…` thực tế.
4. Vào **Tra cứu gói**, nhập một mã vừa tạo và bấm **Tra cứu / Làm mới**. Chọn **Lưu ảnh QR PNG** vào thư mục cá nhân có quyền ghi. Bấm **Mở ảnh QR** và chọn lại ảnh đó. Đối chiếu mã gói, nguồn phiếu và số lượng giữa hai lần tra.

Các tài khoản khác gồm `demo.t` để đánh giá chất lượng khi đã có hồ sơ mẻ gửi đánh giá và `demo.q` để quản trị tài khoản, danh mục và phân quyền. Quyền quản trị riêng lẻ không cấp quyền xem hồ sơ gói.

</details>

<a id="setup"></a>
## Cài lần đầu

**Có thể cài trực tiếp trên máy tính Windows x64.** Hướng dẫn dưới đây dùng Windows 11 và SQL Server 2025 Developer. Gói mã nguồn chưa kèm trình thông dịch Python. Nếu máy đã có Python 3.14 x64, chạy `py -3.14 --version` để kiểm tra và dùng lại bản đó.

**Trước khi cài**, kiểm tra máy có đang sử dụng SQL Server cho công việc khác hay không. Các bước này tạo cơ sở dữ liệu và tài khoản Windows, cấp quyền tệp, thêm chứng chỉ tin cậy cục bộ và khởi động lại dịch vụ SQL Server. Nếu instance mặc định đã phục vụ ứng dụng khác, có dữ liệu thật hoặc có chứng chỉ riêng, hãy dừng trước khi thay đổi cấu hình. Không chạy các lệnh thiết lập trên máy chủ dùng chung.

### 1. Chuẩn bị máy

- Cần Internet để tải phần mềm và các gói Python. Nếu máy chưa có, cài [CPython 3.14 x64](https://www.python.org/downloads/windows/) dùng chung cho mọi tài khoản Windows, kèm lệnh `py`. Phiên bản đã dùng là 3.14.10.
- Cài [SQL Server 2025 Developer](https://www.microsoft.com/en-us/sql-server/sql-server-downloads) với Database Engine, instance mặc định `MSSQLSERVER` và Windows Authentication. Thêm tài khoản cài đặt làm quản trị SQL. Cài [Microsoft ODBC Driver 18 for SQL Server x64](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server).
- Trong SQL Server Configuration Manager, [bật TCP/IP cho MSSQLSERVER](https://learn.microsoft.com/en-us/sql/database-engine/configure-windows/enable-or-disable-a-server-network-protocol), kiểm tra cổng TCP 1433 và khởi động lại dịch vụ SQL Server. Chỉ thử cục bộ, không mở cổng ra Internet.
- Giải nén ZIP. Chép nội dung thư mục chứa README vào `C:\ET3290` sao cho có `C:\ET3290\tools\start_app.cmd`. Tránh lồng thêm một cấp thư mục.

### 2. Cài chương trình

Mở **Windows PowerShell 64 bit với quyền quản trị** bằng tài khoản có quyền quản trị SQL. Chạy từng dòng, dừng nếu có lỗi. Các bước 2–4 dùng cùng cửa sổ.

```powershell
Set-Location C:\ET3290
py -3.14 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
& .\.venv\Scripts\python.exe -m pip install --no-deps .
& .\.venv\Scripts\python.exe -m pip check
Copy-Item .\config.example.toml .\config.local.toml
```

Kết quả mong đợi của `pip check` là `No broken requirements found.` Cấu hình mẫu kết nối đến `127.0.0.1,1433` bằng danh tính Windows. Không điền mật khẩu vào tệp cấu hình.

### 3. Tạo dữ liệu mô phỏng

Chỉ chạy trên instance mới chưa có CSDL `ET3290`. Nếu CSDL đã tồn tại, dừng để kiểm tra, không xóa hoặc nạp lại dữ liệu.

```powershell
& .\.venv\Scripts\python.exe -X utf8 .\tools\manage_db.py create
& .\.venv\Scripts\python.exe -X utf8 .\tools\manage_db.py migrate
& .\.venv\Scripts\python.exe -X utf8 .\tools\seed_demo.py
.\tools\prepare_demo_access.cmd
```

Lệnh cuối yêu cầu tự đặt và nhập lại mật khẩu cho từng tài khoản `demo.k`, `demo.n`, `demo.q` và `demo.t` theo tên hiện ra. Ghi nhớ riêng từng mật khẩu. Kho mã không chứa mật khẩu mặc định.

### 4. Cấp quyền chạy và cấu hình kết nối

Tạo tài khoản Windows thường `ET3290App` trên máy mới. Dùng mật khẩu riêng cho tài khoản này khi Windows hỏi ở bước mở ứng dụng.

```powershell
$account = New-LocalUser -Name ET3290App -Password (Read-Host -AsSecureString 'Windows ET3290App')
$group = Get-LocalGroup -SID 'S-1-5-32-545'
if ((Get-LocalGroupMember -Group $group.Name).SID.Value -notcontains $account.SID.Value) {
    Add-LocalGroupMember -Group $group.Name -Member "$env:COMPUTERNAME\ET3290App"
}
& .\.venv\Scripts\python.exe -X utf8 .\tools\manage_db.py grant-runtime --windows-login "$env:COMPUTERNAME\ET3290App"
```

Đọc [công cụ TLS](tools/configure_local_tls.ps1) và [công cụ cấp quyền đọc](tools/grant_local_read_access.ps1) trước khi chạy. Công cụ TLS tạo chứng chỉ tự ký cho máy demo, thêm vào kho tin cậy của máy và khởi động lại SQL. Nếu instance đã chọn chứng chỉ, dừng và kiểm tra cấu hình đang có. Công cụ cấp quyền đọc cho phép `ET3290App` đọc, chạy dự án và Python, đồng thời ghi thư mục kết quả kiểm tra.

```powershell
.\tools\configure_local_tls.ps1
.\tools\grant_local_read_access.ps1
```

Nếu PowerShell chặn tệp tải về, xem [hướng dẫn kiểm tra và bỏ chặn tệp của Microsoft](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/unblock-file). Chỉ sau khi kiểm tra nguồn và nội dung, có thể dùng `Unblock-File -LiteralPath .\tools\configure_local_tls.ps1` và làm tương tự cho `grant_local_read_access.ps1`. Nếu cần và được phép, dùng `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` [chỉ trong cửa sổ hiện tại](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies). Chạy lại riêng bước bị chặn. Không bỏ qua chính sách quản trị của đơn vị.

### 5. Kiểm tra kết nối một lần

Mở **Command Prompt (cmd.exe) thường**. Nhập mật khẩu Windows của `ET3290App` khi được hỏi. Màn hình không hiện ký tự mật khẩu.

```bat
runas /profile /user:%COMPUTERNAME%\ET3290App "cmd.exe /k C:\ET3290\tools\check_runtime.cmd"
```

Chỉ tiếp tục khi cửa sổ mới hiển thị `Runtime check exit code: 0`, `passed: true`, `migrations: 26`, `tls_validated: true` và `permissions_match: true`. Đây là kiểm tra kết nối và quyền. Nếu thất bại, kiểm tra dịch vụ SQL, TCP 1433, chứng chỉ, ODBC 18 và tài khoản Windows đã cấp quyền. Không tắt xác minh TLS hoặc chạy ứng dụng bằng quản trị SQL.

<a id="start"></a>
## Mở ứng dụng sau khi cài

Trong **Command Prompt thường**, chạy lệnh sau và nhập mật khẩu Windows `ET3290App`.

```bat
runas /profile /user:%COMPUTERNAME%\ET3290App "cmd.exe /c C:\ET3290\tools\start_app.cmd"
```

Khi cửa sổ ứng dụng xuất hiện, dùng mật khẩu của `demo.k` để [thử một phiếu](#demo). Nếu đã đăng nhập Windows bằng `ET3290App`, có thể mở trực tiếp `C:\ET3290\tools\start_app.cmd`. Các lần sau chỉ cần bảo đảm dịch vụ SQL đang chạy và mở ứng dụng.

## Cấu trúc mã nguồn

| Thành phần | Trách nhiệm |
| --- | --- |
| [presentation](src/et3290/presentation) | Giao diện PySide6, nhập liệu và hiển thị kết quả |
| [application](src/et3290/application) | Điều phối thao tác, phiên và kiểm tra quyền |
| [domain](src/et3290/domain) | Quy tắc nghiệp vụ và kiểm tra tính hợp lệ |
| [storage](src/et3290/storage) | Truy cập SQL Server qua pyodbc và quản lý giao dịch |
| [sql/migrations](sql/migrations) | 26 bản thay đổi cấu trúc CSDL theo thứ tự |
| [tools](tools) | Cài đặt, tạo dữ liệu mẫu, kiểm tra quyền và khởi chạy |
