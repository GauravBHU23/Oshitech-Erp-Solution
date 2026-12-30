"""Kombu 5.7 visibility recovery on the Windows Redis 5 service."""
from functools import cached_property

from kombu.transport.redis import Channel as RedisChannel, Transport as RedisTransport
from redis import Redis


class BrokerClient(Redis):
    def zrange(self, name, start, end, *args, **options):
        # Kombu requests overdue messages in descending score order. Redis
        # before 6.2 provides this operation as a separate command.
        if options.get("byscore") and options.get("desc") and not args:
            return self.zrevrangebyscore(
                name, start, end, start=options.get("offset"), num=options.get("num"),
                withscores=options.get("withscores", False),
                score_cast_func=options.get("score_cast_func", float),
            )
        return super().zrange(name, start, end, *args, **options)


class Channel(RedisChannel):
    @cached_property
    def _refresh_binding(self):
        # Redis 5 has no ZADD GT. Compare and extend in one atomic script so a
        # shorter-lived consumer cannot move the binding deadline backwards.
        return self._create_client().register_script("""
            redis.call('SADD', KEYS[1], ARGV[1])
            local now = redis.call('TIME')
            local deadline = now[1] * 1000 + math.floor(now[2] / 1000) + tonumber(ARGV[3])
            local previous = redis.call('ZSCORE', KEYS[2], ARGV[2])
            if not previous or tonumber(previous) < deadline then
                redis.call('ZADD', KEYS[2], deadline, ARGV[2])
            end
        """)

    def _get_client(self):
        client = super()._get_client()
        return BrokerClient if client is Redis else client


class Transport(RedisTransport):
    Channel = Channel
