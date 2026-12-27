# STLab04 — EduCanteen REST API Testing

Bài thực hành kiểm thử tự động REST API cho hệ thống **EduCanteen** (`REQ-01` – `REQ-12`), bao gồm: viết test suite bằng `pytest`, phát hiện và sửa lỗi (v1 → v2), lập báo cáo so sánh kết quả và đánh giá chất lượng bộ test bằng **Mutation Testing**.

## Cấu trúc thư mục

```text
.
├── canteen_api_v1.py       # Mã nguồn API phiên bản gốc (v1 - có lỗi)
├── canteen_api.py          # Mã nguồn API đã sửa lỗi (v2)
├── api_server.py           # Script khởi động/dừng server test cục bộ
├── conftest.py             # Fixtures dùng chung (session token, helper, cleanup)
├── test_dishes.py          # Test case cho /dishes (REQ-01, REQ-02, REQ-03)
├── test_staff.py           # Test case cho phân quyền STAFF (REQ-04, REQ-05, REQ-06)
├── test_orders.py          # Test case cho /orders (REQ-07 → REQ-12)
├── test_report.py          # Script chạy test và xuất báo cáo + biểu đồ
├── reports/
│   ├── v1/                 # Kết quả chạy test trên bản gốc (v1)
│   └── v2/                 # Kết quả regression test trên bản đã sửa (v2)
└── *.ipynb                 # Notebook chạy toàn bộ quy trình & Mutation Testing
```

## Tóm tắt kết quả kiểm thử

| Chỉ số | v1 (Gốc) | v2 (Sau sửa) |
| :--- | :---: | :---: |
| **Executed** | 77 | 77 |
| **PASS / FAIL / BLOCKED** | 60 / 17 / 0 | **77 / 0 / 0** |
| **Pass rate** | 77.9% | **100.0%** |
| **REQ covered** | 12/12 | **12/12 (100% PASS)** |
| **Avg / Max latency** | 6.3 ms / 27.0 ms | 7.0 ms / 25.0 ms |

* **Mutation Testing (trên v2):** `4/4 (100.0%)` mutant bị tiêu diệt (`KILLED`).

## Các lỗi đã sửa (v1 → v2)

* **DEF-01 (REQ-01):** Kiểm tra hợp lệ tham số `limit` (`parse_id`, miền `1..20`), trả `422 INVALID_PARAM` thay vì `500`.
* **DEF-02 (REQ-03):** Sửa điều kiện `available` từ `stock >= 0` thành `stock > 0`.
* **DEF-03 (REQ-05):** Bổ sung phân quyền `"STAFF"` cho `DELETE /dishes/{id}` (chặn sinh viên, trả `403 FORBIDDEN`).
* **DEF-04 (REQ-09):** Đảm bảo tính nguyên tử khi đặt đơn (`create_order`), kiểm tra đủ toàn bộ món trước khi trừ kho.
* **DEF-05 (REQ-11):** Bổ sung kiểm tra chủ đơn khi hủy đơn (`cancel_order`), chặn sinh viên khác hủy đơn (`403 FORBIDDEN`).

## Cách chạy test cục bộ

1. Cài đặt thư viện cần thiết:
   ```bash
   pip install pytest requests
   ```
2. Chạy toàn bộ bộ test bằng `pytest`:
   ```bash
   pytest -q test_dishes.py test_staff.py test_orders.py
   ```
   Hoặc mở file notebook `.ipynb` và chạy lần lượt các cell để tự động khởi động server, chạy báo cáo v1/v2 và kiểm thử đột biến.