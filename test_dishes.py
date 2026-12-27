"""API test REQ-01 đến REQ-03. Quy ước: lớp TestReqNN..., hàm test_positive_/negative_/edge_..."""
import pytest
from jsonschema import validate

from schemas import DISH, DISH_PAGE, ERROR


class TestReq01Pagination:
    def test_positive_default_page_has_5_items(self, api):
        # Act
        r = api.get("/dishes")
        # Status
        assert r.status_code == 200
        # Giá trị
        body = r.json()
        # TODO: validate schema DISH_PAGE, kiểm tra page, limit, total, total_pages
        validate(body, DISH_PAGE)
        assert len(body["items"]) == 5
        assert body["page"] == 1
        assert body["limit"] == 5
        assert body["total"] == 10
        assert body["total_pages"] == 2

    def test_positive_page_2_limit_5(self, api):
        r = api.get("/dishes?page=2&limit=5")
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        assert len(body["items"]) == 5
        assert body["page"] == 2
        assert body["total"] == 10
        assert body["total_pages"] == 2

    # TODO: edge cho page/limit, negative 422 bằng parametrize
    def test_edge_limit_min_1(self, api):
        r = api.get("/dishes?page=1&limit=1")
        assert r.status_code == 200
        body = r.json()
        assert len(body["items"]) == 1
        assert body["total"] == 10
        assert body["total_pages"] == 10

    def test_edge_limit_max_20(self, api):
        r = api.get("/dishes?page=1&limit=20")
        assert r.status_code == 200
        body = r.json()
        assert len(body["items"]) == 10
        assert body["total"] == 10
        assert body["total_pages"] == 1

    def test_edge_page_exceeds_total(self, api):
        r = api.get("/dishes?page=99&limit=5")
        assert r.status_code == 200
        body = r.json()
        assert body["items"] == []
        assert body["page"] == 99
        assert body["total"] == 10
        assert body["total_pages"] == 2

    @pytest.mark.parametrize(
        "query, expected_field",
        [
            ("page=0", "page"),
            ("limit=0", "limit"),
            ("limit=21", "limit"),
            ("limit=abc", "limit"),
            ("limit=", "limit"),
        ],
    )
    def test_negative_invalid_pagination(self, api, query, expected_field):
        r = api.get(f"/dishes?{query}")
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_PARAM"
        assert body["error"].get("field") == expected_field


class TestReq02Filter:
    # TODO
    def test_positive_filter_category_case_insensitive(self, api):
        r = api.get("/dishes?category=rice&limit=20")
        assert r.status_code == 200
        body = r.json()
        assert body["total"] == 2
        assert {d["id"] for d in body["items"]} == {1, 2}
        assert all(d["category"] == "RICE" for d in body["items"])

    def test_positive_filter_available_true(self, api):
        r = api.get("/dishes?available=true&limit=20")
        assert r.status_code == 200
        body = r.json()
        assert body["total"] == 9
        assert 8 not in [d["id"] for d in body["items"]]
        assert all(d["stock"] > 0 for d in body["items"])

    def test_edge_category_with_spaces_and_lowercase(self, api):
        r = api.get("/dishes?category=%20noodle%20&limit=20")
        assert r.status_code == 200
        body = r.json()
        assert body["total"] == 3
        assert {d["id"] for d in body["items"]} == {3, 4, 5}

    def test_negative_invalid_category(self, api):
        r = api.get("/dishes?category=dessert")
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_PARAM"
        assert body["error"].get("field") == "category"


class TestReq03DishDetail:
    # TODO: schema, available, 404, id không phải số
    def test_positive_get_in_stock_dish(self, api):
        r = api.get("/dishes/1")
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH)
        assert body["id"] == 1
        assert body["name"] == "Cơm gà xối mỡ"
        assert body["stock"] == 20
        assert body["available"] is True

    def test_edge_get_out_of_stock_dish(self, api):
        r = api.get("/dishes/8")
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH)
        assert body["id"] == 8
        assert body["stock"] == 0
        assert body["available"] is False

    def test_negative_dish_not_found(self, api):
        r = api.get("/dishes/999")
        assert r.status_code == 404
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "DISH_NOT_FOUND"

    def test_negative_dish_id_not_integer(self, api):
        r = api.get("/dishes/abc")
        assert r.status_code == 422
        body = r.json()
        validate(body, ERROR)
        assert body["error"]["code"] == "INVALID_PARAM"
        assert body["error"].get("field") == "id"
