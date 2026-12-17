"""Atomic fixed-window DRF throttles backed by the configured shared cache."""
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle, UserRateThrottle

from .audit import get_client_ip


class AtomicThrottleMixin:
    def get_ident(self, request):
        # Authenticated traffic must be isolated per account. If we always use
        # the ingress IP here, every school user behind Cloudflare/Next shares
        # one bucket and normal dashboard activity causes false 429s.
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            return f"user:{user.pk}"
        return get_client_ip(request) or "unknown"

    def allow_request(self, request, view):
        self.key = self.get_cache_key(request, view)
        if self.key is None:
            return True
        self.now = self.timer()
        if self.cache.add(self.key, 1, self.duration):
            return True
        try:
            count = self.cache.incr(self.key)
        except ValueError:
            if self.cache.add(self.key, 1, self.duration):
                return True
            count = self.cache.incr(self.key)
        return count <= self.num_requests

    def wait(self):
        # DRF uses this value for Retry-After. Returning the whole window made
        # a request that arrived near the window boundary incorrectly say
        # "wait 60 seconds" even when only a few seconds remained.
        try:
            ttl = self.cache.ttl(self.key)
            if ttl is not None and ttl > 0:
                return ttl
        except (AttributeError, TypeError, ValueError):
            pass
        return self.duration


class AtomicAnonRateThrottle(AtomicThrottleMixin, AnonRateThrottle):
    pass


class AtomicUserRateThrottle(AtomicThrottleMixin, UserRateThrottle):
    pass


class AtomicScopedRateThrottle(AtomicThrottleMixin, ScopedRateThrottle):
    """DRF's own ScopedRateThrottle.allow_request() ALWAYS allows the request unless the
    *view* declares a `throttle_scope` attribute — it never looks at a `scope` set on the
    throttle subclass itself. Every throttle in this codebase is written the other way
    (e.g. `class StreThrottle(AtomicScopedRateThrottle): scope = "stre"`), which silently
    disabled rate limiting on every endpoint using this base class. Falling back to the
    throttle's own `scope` class attribute here makes that existing pattern actually work,
    without having to add `throttle_scope = "..."` to every single view."""
    def allow_request(self, request, view):
        self.scope = getattr(view, self.scope_attr, None) or getattr(type(self), "scope", None)
        if not self.scope:
            return True
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)


class PublicSiteVisitorThrottle(AtomicScopedRateThrottle):
    scope = "public_site_visitors"


class PublicSiteOverviewThrottle(AtomicScopedRateThrottle):
    scope = "public_site_overview"


class PublicNoticesThrottle(AtomicScopedRateThrottle):
    scope = "public_notices"


class PublicTeacherDirectoryThrottle(AtomicScopedRateThrottle):
    scope = "public_teacher_directory"


class SubscriptionCatalogThrottle(AtomicScopedRateThrottle):
    scope = "subscription_catalog"
