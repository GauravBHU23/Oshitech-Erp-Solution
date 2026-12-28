from app.core.router_support import router


def test_support_request_delete_route_is_registered():
    methods = {
        method
        for route in router.routes
        if getattr(route, "path", "").endswith("/support-requests/{request_id}/")
        for method in getattr(route, "methods", set())
    }
    assert {"DELETE", "PATCH"} <= methods
