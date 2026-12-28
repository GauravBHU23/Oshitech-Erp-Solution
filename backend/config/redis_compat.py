"""Kombu 5.7 visibility recovery on the Windows Redis 5 service."""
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
    def _get_client(self):
        client = super()._get_client()
        return BrokerClient if client is Redis else client


class Transport(RedisTransport):
    Channel = Channel
