from typing import List, Tuple

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def main_menu_kb() -> InlineKeyboardMarkup:
    """
    Головне меню користувача.
    """
    buttons = [
        [
            InlineKeyboardButton(
                text="📅 Записатися",
                callback_data="menu_book",
            )
        ],
        [
            InlineKeyboardButton(
                text="💰 Прайси",
                callback_data="menu_prices",
            )
        ],
        [
            InlineKeyboardButton(
                text="📸 Портфоліо",
                callback_data="menu_portfolio",
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Скасувати запис",
                callback_data="menu_cancel_booking",
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def subscription_check_kb(channel_link: str) -> InlineKeyboardMarkup:
    """
    Кнопки для перевірки підписки на канал.
    """
    buttons = [
        [
            InlineKeyboardButton(
                text="🔔 Підписатися",
                url=channel_link,
            )
        ],
        [
            InlineKeyboardButton(
                text="✅ Перевірити підписку",
                callback_data="check_subscription",
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def dates_keyboard(dates: List[str]) -> InlineKeyboardMarkup:
    """
    Інлайн-календар на основі списку дат (рядки YYYY-MM-DD).
    Виводить їх у вигляді кнопок.
    """
    rows = []
    row: List[InlineKeyboardButton] = []
    for i, d in enumerate(dates, start=1):
        row.append(InlineKeyboardButton(text=d, callback_data=f"date_{d}"))
        if i % 5 == 0:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    rows.append(
        [
            InlineKeyboardButton(
                text="⬅️ Назад у меню",
                callback_data="to_main_menu",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def times_keyboard(times: List[Tuple[int, str]]) -> InlineKeyboardMarkup:
    """
    Клавіатура з доступними часовими слотами.
    times: список кортежів (slot_id, "HH:MM")
    """
    rows = []
    row: List[InlineKeyboardButton] = []
    for i, (slot_id, t) in enumerate(times, start=1):
        row.append(
            InlineKeyboardButton(
                text=t,
                callback_data=f"time_{slot_id}",
            )
        )
        if i % 4 == 0:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    rows.append(
        [
            InlineKeyboardButton(
                text="⬅️ Назад до дат",
                callback_data="back_to_dates",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def portfolio_keyboard(url: str) -> InlineKeyboardMarkup:
    """
    Клавіатура для переходу до портфоліо.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Дивитися портфоліо",
                    url=url,
                )
            ]
        ]
    )


def admin_menu_kb() -> InlineKeyboardMarkup:
    """
    Головне меню адміністратора.
    """
    buttons = [
        [
            InlineKeyboardButton(
                text="➕ Додати робочий день",
                callback_data="admin_add_day",
            )
        ],
        [
            InlineKeyboardButton(
                text="➕ Додати часовий слот",
                callback_data="admin_add_slot",
            )
        ],
        [
            InlineKeyboardButton(
                text="➖ Видалити день",
                callback_data="admin_remove_day",
            )
        ],
        [
            InlineKeyboardButton(
                text="➖ Видалити часовий слот",
                callback_data="admin_remove_slot",
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Скасувати запис клієнта",
                callback_data="admin_cancel_booking",
            )
        ],
        [
            InlineKeyboardButton(
                text="🚫 Закрити день",
                callback_data="admin_close_day",
            )
        ],
        [
            InlineKeyboardButton(
                text="📋 Переглянути розклад на дату",
                callback_data="admin_view_day",
            )
        ],
        [
            InlineKeyboardButton(
                text="🧹 Очистити історію записів",
                callback_data="admin_clear_bookings",
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admin_confirm_kb(confirm_cb: str, cancel_cb: str = "admin_back") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Так", callback_data=confirm_cb),
                InlineKeyboardButton(text="❌ Ні", callback_data=cancel_cb),
            ]
        ]
    )


def admin_dates_kb(dates: List[str], callback_prefix: str, back_cb: str = "admin_back") -> InlineKeyboardMarkup:
    """
    Універсальна клавіатура дат для адмін-дій.
    callback_data: f"{callback_prefix}{date}" де date = YYYY-MM-DD.
    """
    rows = []
    row: List[InlineKeyboardButton] = []
    for i, d in enumerate(dates, start=1):
        row.append(InlineKeyboardButton(text=d, callback_data=f"{callback_prefix}{d}"))
        if i % 4 == 0:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data=back_cb)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_slots_kb(slots: List[Tuple[int, str, int]], callback_prefix: str, back_cb: str) -> InlineKeyboardMarkup:
    """
    Клавіатура слотів для адміна.
    slots: (slot_id, time, is_available)
    """
    rows = []
    row: List[InlineKeyboardButton] = []
    for i, (slot_id, t, is_available) in enumerate(slots, start=1):
        label = t if is_available else f"{t} (закрито)"
        row.append(InlineKeyboardButton(text=label, callback_data=f"{callback_prefix}{slot_id}"))
        if i % 3 == 0:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data=back_cb)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_booking_kb() -> InlineKeyboardMarkup:
    """
    Клавіатура підтвердження запису.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Підтверджую",
                    callback_data="booking_confirm",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Відмінити",
                    callback_data="booking_cancel",
                )
            ],
        ]
    )


