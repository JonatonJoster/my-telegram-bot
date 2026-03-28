from aiogram.fsm.state import StatesGroup, State


class BookingStates(StatesGroup):
    """
    Стан машини станів для процесу запису клієнта.
    """

    choosing_date = State()
    choosing_time = State()
    entering_name = State()
    entering_phone = State()
    confirming = State()

