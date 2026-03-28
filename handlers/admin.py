import datetime as dt

from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from config import config
from database import db
from keyboards.common import admin_menu_kb, admin_dates_kb, admin_slots_kb, admin_confirm_kb


router = Router()


def _is_admin(message: Message | CallbackQuery) -> bool:
    """
    Перевірка, що користувач є адміністратором бота.
    """
    from_user = message.from_user if isinstance(message, Message) else message.from_user
    return from_user.id == config.ADMIN_ID


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    """
    Вхід до адмін-панелі.
    """
    if not _is_admin(message):
        return

    await state.clear()
    await message.answer(
        "<b>Адмін-панель</b>\nОберіть дію:",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "admin_add_day")
async def cb_admin_add_day(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Додає робочий день. Очікує ввід дати у форматі YYYY-MM-DD.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    await callback.message.answer(
        "Надішліть дату робочого дня у форматі <b>YYYY-MM-DD</b>.",
        parse_mode="HTML",
    )
    await state.set_state("admin_add_day_waiting_date")


@router.message(StateFilter("admin_add_day_waiting_date"), F.text.regexp(r"^\d{4}-\d{2}-\d{2}$"))
async def admin_add_day_date(message: Message, state: FSMContext) -> None:
    """
    Обробляє дату робочого дня, створює запис у БД.
    """
    date_str = message.text.strip()
    try:
        dt.date.fromisoformat(date_str)
    except ValueError:
        await message.answer("Невірний формат дати. Використовуйте YYYY-MM-DD.")
        return

    db.create_work_day(date_str)
    await message.answer(
        f"Робочий день <b>{date_str}</b> додано.",
        parse_mode="HTML",
    )
    await state.clear()


@router.callback_query(F.data == "admin_add_slot")
async def cb_admin_add_slot(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Додає часовий слот. Очікує дату та час у форматі YYYY-MM-DD HH:MM.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    await callback.message.answer(
        "Надішліть дату та час слоту у форматі <b>YYYY-MM-DD HH:MM</b>.",
        parse_mode="HTML",
    )
    await state.set_state("admin_add_slot_waiting_datetime")


@router.message(
    StateFilter("admin_add_slot_waiting_datetime"),
    F.text.regexp(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}$"),
)
async def admin_add_slot_datetime(message: Message, state: FSMContext) -> None:
    """
    Обробляє дату та час слоту.
    """
    text = message.text.strip()
    date_part, time_part = text.split()
    try:
        dt.datetime.fromisoformat(f"{date_part}T{time_part}:00")
    except ValueError:
        await message.answer("Невірний формат. Використовуйте YYYY-MM-DD HH:MM.")
        return

    db.add_time_slot(date_part, time_part)
    await message.answer(
        f"Часовий слот <b>{date_part} {time_part}</b> додано.",
        parse_mode="HTML",
    )
    await state.clear()


@router.callback_query(F.data == "admin_close_day")
async def cb_admin_close_day(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Повністю закриває день.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    await callback.message.answer(
        "Надішліть дату дня, який потрібно закрити, у форматі <b>YYYY-MM-DD</b>.",
        parse_mode="HTML",
    )
    await state.set_state("admin_close_day_waiting_date")


@router.message(StateFilter("admin_close_day_waiting_date"), F.text.regexp(r"^\d{4}-\d{2}-\d{2}$"))
async def admin_close_day_date(message: Message, state: FSMContext) -> None:
    """
    Обробляє закриття дня.
    """
    date_str = message.text.strip()
    try:
        dt.date.fromisoformat(date_str)
    except ValueError:
        await message.answer("Невірний формат дати. Використовуйте YYYY-MM-DD.")
        return

    db.close_day(date_str)
    await message.answer(
        f"День <b>{date_str}</b> закрито.",
        parse_mode="HTML",
    )
    await state.clear()


@router.callback_query(F.data == "admin_view_day")
async def cb_admin_view_day(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Перегляд розкладу на вибрану дату.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    await callback.message.answer(
        "Надішліть дату для перегляду розкладу у форматі <b>YYYY-MM-DD</b>.",
        parse_mode="HTML",
    )
    await state.set_state("admin_view_day_waiting_date")


@router.callback_query(F.data == "admin_remove_slot")
async def cb_admin_remove_slot(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Видалення часового слоту через вибір кнопками.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    dates = db.admin_get_days_with_slots(limit_days=60)
    if not dates:
        await callback.message.answer("Немає жодних слотів у базі.", parse_mode="HTML")
        return

    await state.clear()
    await callback.message.answer(
        "<b>Оберіть дату</b>, щоб показати слоти:",
        parse_mode="HTML",
        reply_markup=admin_dates_kb(dates, callback_prefix="admin_rm_slot_date_", back_cb="admin_back"),
    )


@router.callback_query(F.data.startswith("admin_rm_slot_date_"))
async def cb_admin_remove_slot_pick_date(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Показує слоти на обрану дату.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    date_str = callback.data.split("admin_rm_slot_date_", maxsplit=1)[1]

    slots_rows = db.admin_get_slots_for_date(date_str)
    if not slots_rows:
        await callback.message.answer("На цю дату слотів немає.", parse_mode="HTML")
        return

    slots = [(r["slot_id"], r["time"], r["is_available"]) for r in slots_rows]
    await state.update_data(admin_rm_slot_date=date_str)
    await callback.message.answer(
        f"<b>Слоти на {date_str}</b> (натисніть, щоб видалити):",
        parse_mode="HTML",
        reply_markup=admin_slots_kb(
            slots,
            callback_prefix="admin_rm_slot_",
            back_cb="admin_rm_slot_back_to_dates",
        ),
    )


@router.callback_query(F.data == "admin_rm_slot_back_to_dates")
async def cb_admin_rm_slot_back_to_dates(callback: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(callback):
        await callback.answer()
        return
    await callback.answer()
    dates = db.admin_get_days_with_slots(limit_days=60)
    await state.clear()
    await callback.message.answer(
        "<b>Оберіть дату</b>, щоб показати слоти:",
        parse_mode="HTML",
        reply_markup=admin_dates_kb(dates, callback_prefix="admin_rm_slot_date_", back_cb="admin_back"),
    )


@router.callback_query(F.data.startswith("admin_rm_slot_"))
async def cb_admin_remove_slot_do(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Видаляє слот за slot_id.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    try:
        slot_id = int(callback.data.split("admin_rm_slot_", maxsplit=1)[1])
    except ValueError:
        await callback.message.answer("Некоректний слот.", parse_mode="HTML")
        return

    ok = db.delete_time_slot_by_id(slot_id)
    data = await state.get_data()
    date_str = data.get("admin_rm_slot_date")

    if not ok:
        await callback.message.answer(
            "Слот неможливо видалити (або його нема, або є активний запис).",
            parse_mode="HTML",
        )
    else:
        await callback.message.answer("Слот видалено.", parse_mode="HTML")

    if date_str:
        slots_rows = db.admin_get_slots_for_date(date_str)
        if slots_rows:
            slots = [(r["slot_id"], r["time"], r["is_available"]) for r in slots_rows]
            await callback.message.answer(
                f"<b>Слоти на {date_str}</b> (натисніть, щоб видалити):",
                parse_mode="HTML",
                reply_markup=admin_slots_kb(
                    slots,
                    callback_prefix="admin_rm_slot_",
                    back_cb="admin_rm_slot_back_to_dates",
                ),
            )


@router.callback_query(F.data == "admin_remove_day")
async def cb_admin_remove_day(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Видалення робочого дня через вибір кнопками.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    dates = db.admin_get_days_with_slots(limit_days=60)
    if not dates:
        await callback.message.answer("Немає жодних днів зі слотами.", parse_mode="HTML")
        return

    await state.clear()
    await callback.message.answer(
        "<b>Оберіть день</b>, який потрібно видалити.\n"
        "Увага: день не видалиться, якщо є активні записи.",
        parse_mode="HTML",
        reply_markup=admin_dates_kb(dates, callback_prefix="admin_rm_day_", back_cb="admin_back"),
    )


@router.callback_query(F.data.startswith("admin_rm_day_"))
async def cb_admin_remove_day_do(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Видаляє день за датою.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    date_str = callback.data.split("admin_rm_day_", maxsplit=1)[1]
    deleted = db.delete_work_day_by_date(date_str)
    if not deleted:
        await callback.message.answer(
            "День не знайдено або його неможливо видалити (може бути активний запис).",
            parse_mode="HTML",
        )
    else:
        await callback.message.answer(f"День <b>{date_str}</b> видалено.", parse_mode="HTML")

    dates = db.admin_get_days_with_slots(limit_days=60)
    if dates:
        await callback.message.answer(
            "<b>Оберіть день</b>, який потрібно видалити.\n"
            "Увага: день не видалиться, якщо є активні записи.",
            parse_mode="HTML",
            reply_markup=admin_dates_kb(dates, callback_prefix="admin_rm_day_", back_cb="admin_back"),
        )


@router.callback_query(F.data == "admin_back")
async def cb_admin_back(callback: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(callback):
        await callback.answer()
        return
    await state.clear()
    await callback.answer()
    await callback.message.answer(
        "<b>Адмін-панель</b>\nОберіть дію:",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "admin_clear_bookings")
async def cb_admin_clear_bookings(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Підтвердження повного очищення історії записів.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await state.clear()
    await callback.answer()
    await callback.message.answer(
        "<b>Підтвердіть дію</b>\n\n"
        "Це видалить <b>всі</b> записи з історії та зробить всі слоти доступними знову.\n"
        "Відмінити це буде неможливо.",
        parse_mode="HTML",
        reply_markup=admin_confirm_kb("admin_clear_bookings_yes", cancel_cb="admin_back"),
    )


@router.callback_query(F.data == "admin_clear_bookings_yes")
async def cb_admin_clear_bookings_yes(callback: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(callback):
        await callback.answer()
        return

    await state.clear()
    await callback.answer()
    deleted = db.admin_clear_all_bookings()
    await callback.message.answer(
        f"Готово. Видалено записів: <b>{deleted}</b>.",
        parse_mode="HTML",
        reply_markup=admin_menu_kb(),
    )


@router.callback_query(F.data == "admin_cancel_booking")
async def cb_admin_cancel_booking(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Скасування запису клієнта адміном за Telegram ID.
    """
    if not _is_admin(callback):
        await callback.answer()
        return

    await callback.answer()
    await callback.message.answer(
        "Надішліть Telegram ID клієнта (тільки цифри), запис якого потрібно скасувати.",
        parse_mode="HTML",
    )
    await state.set_state("admin_cancel_booking_waiting_tg_id")


@router.message(StateFilter("admin_cancel_booking_waiting_tg_id"), F.text.regexp(r"^\d{5,20}$"))
async def admin_cancel_booking_tg_id(message: Message, state: FSMContext) -> None:
    """
    Обробляє скасування запису клієнта адміном.
    """
    tg_id = int(message.text.strip())
    try:
        row = db.cancel_booking_by_user(tg_id)
        if not row:
            await message.answer("Активного запису для цього ID не знайдено.", parse_mode="HTML")
            return

        scheduler = getattr(message.bot, "scheduler", None)
        job_id = row["reminder_job_id"]
        if scheduler and job_id:
            try:
                scheduler.remove_job(job_id)
            except Exception:
                pass
            db.set_booking_reminder_job(row["booking_id"], None)

        db.mark_slot_available(row["time_slot_id"])
        await message.answer(
            "<b>Запис клієнта скасовано.</b>\n\n"
            f"Дата: <b>{row['date']}</b>\n"
            f"Час: <b>{row['time']}</b>",
            parse_mode="HTML",
        )
    except Exception as e:
        await message.answer(
            "Сталася помилка при скасуванні запису:\n"
            f"<code>{type(e).__name__}: {e}</code>",
            parse_mode="HTML",
        )
    finally:
        await state.clear()


@router.message(StateFilter("admin_view_day_waiting_date"), F.text.regexp(r"^\d{4}-\d{2}-\d{2}$"))
async def admin_view_day_date(message: Message, state: FSMContext) -> None:
    """
    Виводить всі записи на вказану дату.
    """
    date_str = message.text.strip()
    try:
        dt.date.fromisoformat(date_str)
    except ValueError:
        await message.answer("Невірний формат дати. Використовуйте YYYY-MM-DD.")
        return

    rows = db.admin_get_bookings_for_date(date_str)
    if not rows:
        await message.answer(
            f"На дату <b>{date_str}</b> записів немає.",
            parse_mode="HTML",
        )
        await state.clear()
        return

    lines = [f"<b>Записи на {date_str}:</b>"]
    for r in rows:
        lines.append(
            f"{r['time']} — {r['name'] or 'Без імені'} "
            f"({r['phone'] or 'Без телефону'}), "
            f"ID: <code>{r['tg_id']}</code>, статус: <b>{r['status']}</b>"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")
    await state.clear()

