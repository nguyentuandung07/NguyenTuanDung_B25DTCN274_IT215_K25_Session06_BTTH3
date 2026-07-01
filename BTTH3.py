from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
from datetime import date

app = FastAPI(title="Room Booking Management API")


class RoomStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    IN_USE = "IN_USE"
    MAINTENANCE = "MAINTENANCE"


class TimeSlot(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    EVENING = "EVENING"


class RoomBase(BaseModel):
    code: str = Field(..., min_length=1, description="Mã phòng không được để trống")
    name: str = Field(..., min_length=1, description="Tên phòng không được để trống")
    capacity: int = Field(..., gt=0, description="Sức chứa phải lớn hơn 0")
    status: RoomStatus


class RoomCreate(RoomBase):
    pass


class Room(RoomBase):
    id: int


class BookingBase(BaseModel):
    room_id: int
    class_name: str = Field(..., min_length=1)
    student_count: int = Field(
        ..., gt=0, description="Số lượng học viên phải lớn hơn 0"
    )
    date: date
    slot: TimeSlot


class BookingCreate(BookingBase):
    pass


class Booking(BookingBase):
    id: int


rooms_db = [
    {
        "id": 1,
        "code": "R101",
        "name": "Room 101",
        "capacity": 30,
        "status": "AVAILABLE",
    },
    {
        "id": 2,
        "code": "R102",
        "name": "Room 102",
        "capacity": 20,
        "status": "AVAILABLE",
    },
    {
        "id": 3,
        "code": "R103",
        "name": "Room 103",
        "capacity": 40,
        "status": "MAINTENANCE",
    },
]

bookings_db = [
    {
        "id": 1,
        "room_id": 1,
        "class_name": "Python Basic",
        "student_count": 25,
        "date": date(2026, 7, 1),
        "slot": "MORNING",
    }
]


def get_next_room_id():
    return max([r["id"] for r in rooms_db], default=0) + 1


def get_next_booking_id():
    return max([b["id"] for b in bookings_db], default=0) + 1


@app.post("/rooms", response_model=Room, tags=["Rooms"])
def create_room(room: RoomCreate):
    # Check trùng code
    if any(r["code"] == room.code for r in rooms_db):
        raise HTTPException(status_code=400, detail="Room code already exists.")

    new_room = room.model_dump()
    new_room["id"] = get_next_room_id()
    rooms_db.append(new_room)
    return new_room


@app.get("/rooms", response_model=List[Room], tags=["Rooms"])
def get_rooms(
    keyword: Optional[str] = Query(None, description="Tìm theo code hoặc name"),
    status: Optional[RoomStatus] = Query(None, description="Lọc theo trạng thái"),
    min_capacity: Optional[int] = Query(
        None, description="Lọc theo sức chứa tối thiểu"
    ),
):
    result = rooms_db

    if keyword:
        kw = keyword.lower()
        result = [
            r for r in result if kw in r["code"].lower() or kw in r["name"].lower()
        ]

    if status:
        result = [r for r in result if r["status"] == status.value]

    if min_capacity is not None:
        result = [r for r in result if r["capacity"] >= min_capacity]

    return result


@app.get("/rooms/{room_id}", response_model=Room, tags=["Rooms"])
def get_room(room_id: int):
    room = next((r for r in rooms_db if r["id"] == room_id), None)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found.")
    return room


@app.put("/rooms/{room_id}", response_model=Room, tags=["Rooms"])
def update_room(room_id: int, room_update: RoomCreate):
    room_index = next(
        (index for (index, r) in enumerate(rooms_db) if r["id"] == room_id), None
    )
    if room_index is None:
        raise HTTPException(status_code=404, detail="Room not found.")

    existing_room = rooms_db[room_index]
    if existing_room["code"] != room_update.code:
        if any(r["code"] == room_update.code for r in rooms_db):
            raise HTTPException(status_code=400, detail="New room code already exists.")

    updated_data = room_update.model_dump()
    updated_data["id"] = room_id
    rooms_db[room_index] = updated_data
    return updated_data


@app.delete("/rooms/{room_id}", tags=["Rooms"])
def delete_room(room_id: int):
    room_index = next(
        (index for (index, r) in enumerate(rooms_db) if r["id"] == room_id), None
    )
    if room_index is None:
        raise HTTPException(status_code=404, detail="Room not found.")

    rooms_db.pop(room_index)
    return {"message": "Room deleted successfully."}


@app.post("/room-bookings", response_model=Booking, tags=["Bookings"])
def create_booking(booking: BookingCreate):
    room = next((r for r in rooms_db if r["id"] == booking.room_id), None)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found.")

    if room["status"] != RoomStatus.AVAILABLE.value:
        raise HTTPException(status_code=400, detail="Room is not AVAILABLE.")

    if booking.student_count > room["capacity"]:
        raise HTTPException(
            status_code=400,
            detail=f"Student count exceeds room capacity ({room['capacity']}).",
        )

    is_conflict = any(
        b["room_id"] == booking.room_id
        and b["date"] == booking.date
        and b["slot"] == booking.slot.value
        for b in bookings_db
    )
    if is_conflict:
        raise HTTPException(
            status_code=400, detail="Room is already booked for this date and slot."
        )

    new_booking = booking.model_dump()
    new_booking["id"] = get_next_booking_id()
    bookings_db.append(new_booking)

    return new_booking


@app.get("/room-bookings", response_model=List[Booking], tags=["Bookings"])
def get_bookings():
    return bookings_db
