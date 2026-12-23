"""List every mounted path in order. FastAPI 0.165+ wraps included routers in an
_IncludedRouter object (no .path); its effective_candidates() yields the real routes."""


def route_paths(app):
    paths = []
    for route in app.routes:
        if hasattr(route, "path"):
            paths.append(route.path)
        elif hasattr(route, "effective_candidates"):
            paths.extend(candidate.path for candidate in route.effective_candidates() if hasattr(candidate, "path"))
    return paths
