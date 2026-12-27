"""API test REQ-04 đến REQ-07: đăng nhập, phân quyền STAFF, tạo/sửa/xóa món."""
import pytest
from jsonschema import validate

from conftest import account, dish_payload
from schemas import DISH, ERROR, LOGIN


class TestReq04Login:
    def test_negative_wrong_password_returns_401(self, api):
        r = api.post("/auth/login", json={**account("SV1"), "password": "sai"})
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # TODO: positive theo vai trò, thiếu trường, khóa sau 3 lần sai (dùng SV3)
    def test_positive_login_student(self, api):
        r = api.post("/auth/login", json=account("SV1"))
        assert r.status_code == 200
        body = r.json()
        validate(body, LOGIN)
        assert body["role"] == "STUDENT"

    @pytest.mark.parametrize(
        "payload, expected_field",
        [
            ({"password": "Sv01@123"}, "email"),
            ({"email": "sv01@edu.vn"}, "password"),
            ({"email": 123, "password": "Sv01@123"}, "email"),
            ({"email": "sv01@edu.vn", "password": 123456}, "password"),
        ],
    )
    def test_negative_missing_or_wrong_type(self, api, payload, expected_field):
        r = api.post("/auth/login", json=payload)
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert body["error"].get("field") == expected_field

    def test_negative_lock_account_after_3_failed_attempts(self, api):
        sv3 = account("SV3")
        for _ in range(3):
            r = api.post("/auth/login", json={"email": sv3["email"], "password": "sai"})
            assert r.status_code == 401
        r4 = api.post("/auth/login", json=sv3)
        assert r4.status_code == 429
        body = r4.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "TOO_MANY_ATTEMPTS"


class TestReq05StaffOnly:
    # TODO: 401 không token, 403 STUDENT cho POST/PATCH/DELETE; kiểm tra dữ liệu KHÔNG đổi
    def test_negative_post_dish_without_token(self, api):
        before = api.get("/dishes").json()["total"]
        r = api.post("/dishes", json=dish_payload())
        assert r.status_code == 401
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "UNAUTHORIZED"
        assert api.get("/dishes").json()["total"] == before

    def test_negative_post_dish_as_student(self, api, sv1_headers):
        before = api.get("/dishes").json()["total"]
        r = api.post("/dishes", json=dish_payload(), headers=sv1_headers)
        assert r.status_code == 403
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "FORBIDDEN"
        assert api.get("/dishes").json()["total"] == before

    def test_negative_patch_dish_as_student(self, api, sv1_headers):
        r = api.patch("/dishes/1", json={"price": 50000}, headers=sv1_headers)
        assert r.status_code == 403
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "FORBIDDEN"
        assert api.get("/dishes/1").json()["price"] == 35000

    def test_negative_delete_dish_as_student(self, api, sv1_headers):
        r = api.delete("/dishes/1", headers=sv1_headers)
        assert r.status_code == 403
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "FORBIDDEN"
        assert api.get("/dishes/1").status_code == 200

    def test_negative_delete_dish_invalid_token(self, api):
        r = api.delete("/dishes/1", headers={"Authorization": "Bearer fake_token_xyz"})
        assert r.status_code == 401
        validate(r.json(), ERROR)
        assert r.json()["error"]["code"] == "UNAUTHORIZED"


class TestReq06CreateDish:
    # TODO: 201 + Location, biên hợp lệ, 422 kèm field, 409 trùng tên, 400 JSON hỏng
    def test_positive_create_dish(self, api, staff_headers):
        payload = dish_payload(category="RICE", price=25000, stock=10)
        r = api.post("/dishes", json=payload, headers=staff_headers)
        assert r.status_code == 201
        body = r.json()
        validate(body, DISH)
        assert r.headers["Location"] == f"/dishes/{body['id']}"
        assert api.get(r.headers["Location"]).status_code == 200
        api.delete(f"/dishes/{body['id']}", headers=staff_headers)

    @pytest.mark.parametrize(
        "field, value, expected_available",
        [
            ("price", 1000, True),
            ("price", 200000, True),
            ("stock", 0, False),
            ("stock", 500, True),
            ("name", "ab", True),
            ("name", "A" * 60, True),
        ],
    )
    def test_edge_valid_boundaries(self, api, staff_headers, create_dish, field, value, expected_available):
        dish = create_dish(**{field: value})
        assert dish[field] == value
        assert dish["available"] is expected_available

    @pytest.mark.parametrize(
        "changes, expected_field",
        [
            ({"price": 999}, "price"),
            ({"price": 201000}, "price"),
            ({"price": 1500}, "price"),
            ({"stock": -1}, "stock"),
            ({"stock": 501}, "stock"),
            ({"stock": 10.5}, "stock"),
            ({"stock": "10"}, "stock"),
            ({"stock": True}, "stock"),
            ({"name": "A"}, "name"),
            ({"name": "A" * 61}, "name"),
            ({"name": "   "}, "name"),
            ({"name": 123}, "name"),
        ],
    )
    def test_negative_invalid_dish_fields(self, api, staff_headers, changes, expected_field):
        r = api.post("/dishes", json=dish_payload(**changes), headers=staff_headers)
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert body["error"].get("field") == expected_field

    def test_negative_duplicate_name_case_insensitive(self, api, staff_headers):
        r = api.post("/dishes", json=dish_payload(name="cơm gà xối mỡ"), headers=staff_headers)
        assert r.status_code == 409
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "DUPLICATE_NAME"
        assert body["error"].get("field") == "name"

    def test_negative_invalid_json_syntax(self, api, staff_headers):
        hdrs = {**staff_headers, "Content-Type": "application/json"}
        r = api.post("/dishes", data="{bad json", headers=hdrs)
        assert r.status_code == 400
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_JSON"


class TestReq07UpdateDeleteDish:
    # TODO: PATCH một phần, DELETE 204 rồi 404, 409 DISH_IN_USE
    def test_positive_patch_partial_update(self, api, staff_headers, create_dish):
        dish = create_dish(price=30000, stock=15)
        r = api.patch(f"/dishes/{dish['id']}", json={"price": 45000}, headers=staff_headers)
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH)
        assert body["price"] == 45000
        assert body["stock"] == 15

    def test_positive_delete_unused_dish(self, api, staff_headers, create_dish):
        dish = create_dish()
        r = api.delete(f"/dishes/{dish['id']}", headers=staff_headers)
        assert r.status_code == 204
        assert r.text == ""
        assert api.get(f"/dishes/{dish['id']}").status_code == 404

    def test_negative_delete_dish_in_pending_order(self, api, staff_headers, create_dish, create_order):
        dish = create_dish(stock=10)
        create_order(items=[{"dish_id": dish["id"], "quantity": 1}])
        r = api.delete(f"/dishes/{dish['id']}", headers=staff_headers)
        assert r.status_code == 409
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "DISH_IN_USE"

    def test_negative_patch_nonexistent_dish(self, api, staff_headers):
        r = api.patch("/dishes/999", json={"price": 20000}, headers=staff_headers)
        assert r.status_code == 404
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "DISH_NOT_FOUND"
