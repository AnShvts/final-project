import hashlib
import json
from datetime import datetime, timedelta, time, timezone

from sqlalchemy.exc import IntegrityError

from app.errors import DomainError, forbidden, invalid, not_found
from app.repositories.bookings import BookingRepository
from app.repositories.resources import ResourceRepository
from app.repositories.users import UserRepository
from app.schemas import BookingResponse
from app.services.common import page, sqlstate


MSK = timezone(timedelta(hours=3))
EXPIRY = timedelta(minutes=15)


def utcnow():
    return datetime.now(timezone.utc)


def fingerprint(data):
    payload = data.model_dump(mode="json")

    for key in ("starts_at", "ends_at"):
        payload[key] = (
            getattr(data, key)
            .astimezone(timezone.utc)
            .isoformat()
        )

    return hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def validate_interval(data, now):
    starts = data.starts_at.astimezone(MSK)
    ends = data.ends_at.astimezone(MSK)

    if starts <= now:
        raise invalid(
            "starts_at",
            "Начало брони должно быть в будущем",
        )

    if not (
        timedelta(minutes=15)
        <= ends - starts
        <= timedelta(hours=8)
    ):
        raise invalid(
            "ends_at",
            "Длительность должна быть от 15 минут до 8 часов",
        )

    if starts.minute % 15 or starts.second or starts.microsecond:
        raise invalid(
            "starts_at",
            "Начало должно быть кратно 15 минутам",
        )

    return starts, ends


def covered_dates(starts, ends):
    day = starts.date()
    last = (ends - timedelta(microseconds=1)).date()

    while day <= last:
        yield day
        day += timedelta(days=1)


def free_intervals(occupied, start, end):
    cursor = start
    slots = []

    for booking in occupied:
        left = max(start, booking.starts_at)
        right = min(end, booking.ends_at)

        if cursor < left:
            slots.append({
                "starts_at": cursor,
                "ends_at": left,
            })

        cursor = max(cursor, right)

    if cursor < end:
        slots.append({
            "starts_at": cursor,
            "ends_at": end,
        })

    return slots


class BookingService:
    def __init__(self, sessions, calendar):
        self.sessions = sessions
        self.calendar = calendar

    async def expire(self):
        async with self.sessions.begin() as session:
            return await BookingRepository(
                session
            ).expire_pending(utcnow() - EXPIRY)

    @staticmethod
    def _replay(record, digest):
        if record.fingerprint != digest:
            raise DomainError(
                "IDEMPOTENCY_MISMATCH",
                "Ключ уже использован с другим телом",
            )

        return BookingResponse.model_validate(
            record.response
        )

    async def create(self, principal, data, key):
        digest = fingerprint(data)

        async with self.sessions() as session:
            repo = BookingRepository(session)

            existing = await repo.idempotency(
                principal.id, key
            )

            if existing:
                return self._replay(existing, digest)

            room = await ResourceRepository(session).get(
                data.resource_id
            )

            if not room:
                raise not_found("Переговорка не найдена")

            if not room.is_active:
                raise DomainError(
                    "RESOURCE_INACTIVE",
                    "Переговорка неактивна",
                )

        starts, ends = validate_interval(data, utcnow())
        stale = False

        for day in covered_dates(starts, ends):
            working, approximate = await self.calendar.is_workday(day)

            if not working:
                raise invalid(
                    "starts_at",
                    f"Нерабочий день: {day.isoformat()}",
                    "NON_WORKING_DAY",
                )

            stale = stale or approximate

        await self.expire()

        try:
            async with self.sessions.begin() as session:
                users = UserRepository(session)
                repo = BookingRepository(session)
                rooms = ResourceRepository(session)

                await users.get(principal.id, lock=True)

                existing = await repo.idempotency(
                    principal.id, key
                )

                if existing:
                    return self._replay(existing, digest)

                now = utcnow()
                validate_interval(data, now)

                room = await rooms.get(data.resource_id)

                if not room:
                    raise not_found(
                        "Переговорка не найдена"
                    )

                if not room.is_active:
                    raise DomainError(
                        "RESOURCE_INACTIVE",
                        "Переговорка неактивна",
                    )

                if await repo.overlap(
                    room.id, starts, ends
                ):
                    raise DomainError(
                        "SLOT_TAKEN",
                        "Это время уже занято",
                    )

                if await repo.count_active(
                    principal.id, now
                ) >= 5:
                    raise DomainError(
                        "BOOKING_LIMIT_REACHED",
                        "Достигнут лимит в 5 активных броней",
                    )

                booking = await repo.create(
                    resource_id=room.id,
                    user_id=principal.id,
                    starts_at=starts,
                    ends_at=ends,
                    status="pending",
                    comment=data.comment,
                    calendar_data_stale=stale,
                )

                response = BookingResponse.model_validate(
                    booking
                )

                await repo.remember(
                    principal.id,
                    key,
                    digest,
                    booking.id,
                    response.model_dump(mode="json"),
                )

                return response

        except IntegrityError as exc:
            if sqlstate(exc) == "23P01":
                raise DomainError(
                    "SLOT_TAKEN",
                    "Это время уже занято",
                ) from None

            raise

    async def get(self, principal, booking_id):
        await self.expire()

        async with self.sessions() as session:
            booking = await BookingRepository(session).get(
                booking_id
            )

            self._assert_owner(booking, principal)

            return BookingResponse.model_validate(booking)

    @staticmethod
    def _assert_owner(booking, principal):
        if booking is None:
            raise not_found("Бронь не найдена")

        if booking.user_id != principal.id:
            raise forbidden(
                "Операция доступна только владельцу брони"
            )

    async def transition(
        self,
        principal,
        booking_id,
        target,
    ):
        await self.expire()
        expired = False

        async with self.sessions.begin() as session:
            repo = BookingRepository(session)

            booking = await repo.get(
                booking_id, lock=True
            )

            self._assert_owner(booking, principal)

            if (
                booking.status == "pending"
                and booking.created_at <= utcnow() - EXPIRY
            ):
                await repo.set_state(booking, "cancelled")
                expired = True

            elif (
                (
                    target == "confirmed"
                    and booking.status != "pending"
                )
                or (
                    target == "cancelled"
                    and booking.status not in (
                        "pending", "confirmed"
                    )
                )
            ):
                raise DomainError(
                    "INVALID_STATE",
                    "Недопустимый переход статуса",
                )

            else:
                await repo.set_state(booking, target)

            result = BookingResponse.model_validate(
                booking
            )

        if expired:
            raise DomainError(
                "INVALID_STATE",
                "Срок подтверждения брони истёк",
            )

        return result

    async def list(
        self,
        principal,
        limit,
        offset,
        resource_id,
        state,
        from_dt,
        to_dt,
        sort,
    ):
        if sort not in (
            "starts_at",
            "-starts_at",
            "created_at",
            "-created_at",
        ):
            raise DomainError(
                "INVALID_REQUEST",
                "Недопустимое значение параметра sort",
            )

        if (
            from_dt is not None
            and to_dt is not None
            and from_dt >= to_dt
        ):
            raise DomainError(
                "INVALID_REQUEST",
                "Параметр from должен быть раньше to",
            )

        await self.expire()
        limit = min(limit, 100)

        async with self.sessions() as session:
            rows, total = await BookingRepository(
                session
            ).list(
                principal.id,
                limit,
                offset,
                resource_id,
                state,
                from_dt,
                to_dt,
                sort,
            )

            return page(
                [
                    BookingResponse.model_validate(x)
                    for x in rows
                ],
                total,
                limit,
                offset,
            )

    async def availability(self, resource_id, date):
        await self.expire()

        start = datetime.combine(
            date, time.min, tzinfo=MSK
        )
        end = start + timedelta(days=1)

        async with self.sessions() as session:
            if not await ResourceRepository(session).get(
                resource_id
            ):
                raise not_found("Переговорка не найдена")

            occupied = await BookingRepository(
                session
            ).occupied(resource_id, start, end)

            return {
                "resource_id": resource_id,
                "date": date,
                "slots": free_intervals(
                    occupied, start, end
                ),
            }