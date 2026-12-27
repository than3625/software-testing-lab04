"""API test REQ-08 đến REQ-12: đặt món, tồn kho, quyền sở hữu đơn, trạng thái và hợp đồng chung."""
import time

import pytest
from jsonschema import validate

from schemas import ERROR, ORDER


class TestReq08CreateOrder:
    # TODO: 201, total = Σ quantity × price, biên quantity 1/10, 422 cho items sai
    def test_positive_create_order(self, api, sv1_headers, create_dish):
        dish = create_dish(price=35000, stock=10)
        r = api.post("/orders", json={"items": [{"dish_id": dish["id"], "quantity": 2}]}, headers=sv1_headers)
        assert r.status_code == 201
        body = r.json()
        validate(body, ORDER)
        assert r.headers["Location"] == f"/orders/{body['id']}"
        assert body["status"] == "PENDING"
        assert body["total"] == 70000
        api.post(f"/orders/{body['id']}/cancel", headers=sv1_headers)

    @pytest.mark.parametrize("qty", [1, 10])
    def test_edge_quantity_boundaries(self, api, sv1_headers, create_dish, qty):
        dish = create_dish(price=20000, stock=20)
        r = api.post("/orders", json={"items": [{"dish_id": dish["id"], "quantity": qty}]}, headers=sv1_headers)
        assert r.status_code == 201
        body = r.json()
        assert body["total"] == 20000 * qty
        api.post(f"/orders/{body['id']}/cancel", headers=sv1_headers)

    def test_edge_5_distinct_items(self, api, sv1_headers, create_dish):
        dishes = [create_dish(price=10000, stock=5) for _ in range(5)]
        items = [{"dish_id": d["id"], "quantity": 1} for d in dishes]
        r = api.post("/orders", json={"items": items}, headers=sv1_headers)
        assert r.status_code == 201
        body = r.json()
        assert len(body["items"]) == 5
        assert body["total"] == 50000
        api.post(f"/orders/{body['id']}/cancel", headers=sv1_headers)

    @pytest.mark.parametrize(
        "items",
        [
            [],
            [{"dish_id": i, "quantity": 1} for i in range(1, 7)],
            [{"dish_id": 1, "quantity": 0}],
            [{"dish_id": 1, "quantity": 11}],
            [{"dish_id": 1, "quantity": 1}, {"dish_id": 1, "quantity": 2}],
        ],
    )
    def test_negative_invalid_items(self, api, sv1_headers, items):
        r = api.post("/orders", json={"items": items}, headers=sv1_headers)
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert body["error"].get("field") == "items"


class TestReq09Stock:
    # TODO: trừ đúng kho; vượt kho -> 409 và KHÔNG trừ kho món nào (kiểm tra state)
    def test_positive_stock_deducted_correctly(self, api, sv1_headers, create_dish):
        dish = create_dish(stock=20)
        r = api.post("/orders", json={"items": [{"dish_id": dish["id"], "quantity": 2}]}, headers=sv1_headers)
        assert r.status_code == 201
        assert api.get(f"/dishes/{dish['id']}").json()["stock"] == 18
        api.post(f"/orders/{r.json()['id']}/cancel", headers=sv1_headers)

    def test_negative_out_of_stock_must_not_deduct_previous_item(self, api, sv1_headers, create_dish):
        dish1 = create_dish(stock=10)
        r = api.post(
            "/orders",
            json={"items": [{"dish_id": dish1["id"], "quantity": 1}, {"dish_id": 8, "quantity": 1}]},
            headers=sv1_headers,
        )
        assert r.status_code == 409
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "OUT_OF_STOCK"
        assert body["error"].get("dish_id") == 8
        assert api.get(f"/dishes/{dish1['id']}").json()["stock"] == 10

    def test_negative_nonexistent_second_dish_must_not_deduct_stock(self, api, sv1_headers, create_dish):
        dish1 = create_dish(stock=10)
        r = api.post(
            "/orders",
            json={"items": [{"dish_id": dish1["id"], "quantity": 1}, {"dish_id": 999, "quantity": 1}]},
            headers=sv1_headers,
        )
        assert r.status_code == 404
        validate(r.json(), ERROR)
        assert api.get(f"/dishes/{dish1['id']}").json()["stock"] == 10


class TestReq10OrderOwnership:
    # TODO: chủ đơn/STAFF xem được, SV khác 403, không token 401
    def test_positive_owner_can_view_order(self, api, sv1_headers, create_order):
        order = create_order()
        r = api.get(f"/orders/{order['id']}", headers=sv1_headers)
        assert r.status_code == 200
        body = r.json()
        validate(body, ORDER)
        assert body["id"] == order["id"]
        assert body["student_id"] == 1

    def test_positive_staff_can_view_order(self, api, staff_headers, create_order):
        order = create_order()
        r = api.get(f"/orders/{order['id']}", headers=staff_headers)
        assert r.status_code == 200
        assert r.json()["id"] == order["id"]

    def test_negative_other_student_forbidden(self, api, sv2_headers, create_order):
        order = create_order()
        r = api.get(f"/orders/{order['id']}", headers=sv2_headers)
        assert r.status_code == 403
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "FORBIDDEN"

    def test_negative_no_token_unauthorized(self, api, create_order):
        order = create_order()
        r = api.get(f"/orders/{order['id']}")
        assert r.status_code == 401
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "UNAUTHORIZED"


class TestReq11Cancel:
    # TODO: hủy trả lại kho, hủy 2 lần 409, SV khác 403
    def test_positive_owner_cancel_restores_stock(self, api, sv1_headers, create_dish, create_order):
        dish = create_dish(stock=10)
        order = create_order(items=[{"dish_id": dish["id"], "quantity": 3}])
        assert api.get(f"/dishes/{dish['id']}").json()["stock"] == 7
        r = api.post(f"/orders/{order['id']}/cancel", headers=sv1_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "CANCELLED"
        assert api.get(f"/dishes/{dish['id']}").json()["stock"] == 10

    def test_negative_cancel_twice_returns_409(self, api, sv1_headers, create_order):
        order = create_order()
        assert api.post(f"/orders/{order['id']}/cancel", headers=sv1_headers).status_code == 200
        r = api.post(f"/orders/{order['id']}/cancel", headers=sv1_headers)
        assert r.status_code == 409
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "INVALID_STATUS"

    def test_negative_cancel_preparing_order_returns_409(self, api, sv1_headers, staff_headers, create_order):
        order = create_order()
        api.patch(f"/orders/{order['id']}/status", json={"status": "PREPARING"}, headers=staff_headers)
        r = api.post(f"/orders/{order['id']}/cancel", headers=sv1_headers)
        assert r.status_code == 409
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "INVALID_STATUS"

    def test_negative_other_student_cannot_cancel(self, api, sv1_headers, sv2_headers, create_order):
        order = create_order()
        r = api.post(f"/orders/{order['id']}/cancel", headers=sv2_headers)
        assert r.status_code == 403
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "FORBIDDEN"
        assert api.get(f"/orders/{order['id']}", headers=sv1_headers).json()["status"] == "PENDING"


class TestReq12StatusAndContract:
    # TODO: chuyển trạng thái, JSON, thời gian, lỗi không lộ traceback, không 5xx
    def test_positive_valid_status_flow_and_latency(self, api, staff_headers, create_order):
        order = create_order()
        t0 = time.perf_counter()
        r1 = api.patch(f"/orders/{order['id']}/status", json={"status": "PREPARING"}, headers=staff_headers)
        r2 = api.patch(f"/orders/{order['id']}/status", json={"status": "DONE"}, headers=staff_headers)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert r1.status_code == 200 and r1.json()["status"] == "PREPARING"
        assert r2.status_code == 200 and r2.json()["status"] == "DONE"
        assert elapsed_ms < 500

    def test_negative_skip_status_pending_to_done(self, api, staff_headers, create_order):
        order = create_order()
        r = api.patch(f"/orders/{order['id']}/status", json={"status": "DONE"}, headers=staff_headers)
        assert r.status_code == 409
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_TRANSITION"
        assert "Traceback" not in r.text
