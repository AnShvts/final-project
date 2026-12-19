from sqlalchemy import func, select, update

from app.models import Booking, IdempotencyRecord


ACTIVE = ("pending", "confirmed")


class BookingRepository:
    def __init__(self, session):
        self.session = session

    async def get(self, booking_id, lock=False):
        query = select(Booking).where(
            Booking.id == booking_id
        )

        if lock:
            query = query.with_for_update()

        return await self.session.scalar(query)

    async def create(self, **values):
        booking = Booking(**values)
        self.session.add(booking)
        await self.session.flush()
        return booking

    async def expire_pending(self, cutoff):
        result = await self.session.execute(
            update(Booking)
            .where(
                Booking.status == "pending",
                Booking.created_at <= cutoff,
            )
            .values(status="cancelled")
        )

        return result.rowcount

    async def set_state(self, booking, state):
        booking.status = state
        await self.session.flush()
        return booking

    async def overlap(self, resource_id, starts, ends):
        return await self.session.scalar(
            select(Booking.id)
            .where(
                Booking.resource_id == resource_id,
                Booking.status.in_(ACTIVE),
                Booking.starts_at < ends,
                Booking.ends_at > starts,
            )
            .limit(1)
        )

    async def occupied(self, resource_id, starts, ends):
        rows = await self.session.scalars(
            select(Booking)
            .where(
                Booking.resource_id == resource_id,
                Booking.status.in_(ACTIVE),
                Booking.starts_at < ends,
                Booking.ends_at > starts,
            )
            .order_by(Booking.starts_at)
        )

        return list(rows)

    async def count_active(self, user_id, now):
        return await self.session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(
                Booking.user_id == user_id,
                Booking.status.in_(ACTIVE),
                Booking.ends_at > now,
            )
        )

    async def list(
        self,
        user_id,
        limit,
        offset,
        resource_id,
        state,
        from_dt,
        to_dt,
        sort,
    ):
        conditions = [Booking.user_id == user_id]

        if resource_id is not None:
            conditions.append(
                Booking.resource_id == resource_id
            )

        if state is not None:
            conditions.append(Booking.status == state)

        if from_dt is not None:
            conditions.append(Booking.starts_at >= from_dt)

        if to_dt is not None:
            conditions.append(Booking.starts_at < to_dt)

        column = {
            "starts_at": Booking.starts_at,
            "created_at": Booking.created_at,
        }[sort.lstrip("-")]

        if sort.startswith("-"):
            order = (column.desc(), Booking.id.desc())
        else:
            order = (column.asc(), Booking.id.asc())

        total = await self.session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(*conditions)
        )

        rows = await self.session.scalars(
            select(Booking)
            .where(*conditions)
            .order_by(*order)
            .limit(limit)
            .offset(offset)
        )

        return list(rows), total

    async def idempotency(self, user_id, key):
        return await self.session.get(
            IdempotencyRecord, (user_id, key)
        )

    async def remember(
        self,
        user_id,
        key,
        fingerprint,
        booking_id,
        response,
    ):
        self.session.add(
            IdempotencyRecord(
                user_id=user_id,
                key=key,
                fingerprint=fingerprint,
                booking_id=booking_id,
                response=response,
            )
        )

        await self.session.flush()