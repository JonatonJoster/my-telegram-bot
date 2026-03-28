import datetime as dt

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from aiogram.utils.chat_action import ChatActionSender

from config import config
from database import db
from keyboards.common import (
    main_menu_kb,
    subscription_check_kb,
    dates_keyboard,
    times_keyboard,
    portfolio_keyboard,
    confirm_booking_kb,
)
from states.booking_states import BookingStates


router = Router()


async def _is_subscribed(message: Message) -> bool:
    """
    Перевіряє підписку користувача на канал через getChatMember.
    У разі помилки (невірний CHANNEL_ID, бот не має доступу тощо)
    повертає False, щоб не падати з помилкою.
    """
    try:
        member = await message.bot.get_chat_member(
            config.CHANNEL_ID, message.from_user.id
        )
    except Exception:
        return False
    return member.status in ("member", "administrator", "creator")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """
    Обробник /start. Виводить головне меню.
    """
    await state.clear()
    await message.answer(
        "<b>Вітаємо!</b>\n"
        "Це бот запису до майстра манікюру.\n"
        "Оберіть потрібний пункт меню нижче.",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "to_main_menu")
async def cb_to_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Повернення до головного меню.
    """
    await state.clear()
    await callback.message.edit_text(
        "<b>Головне меню</b>\nОберіть дію:",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "menu_prices")
async def cb_prices(callback: CallbackQuery) -> None:
    """
    Відправляє прайси (без використання FSM).
    """
    text = (
        "<b>Прайс-лист</b>\n\n"
        "Френч — <b>1000₽</b>\n"
        "Квадрат — <b>500₽</b>"
    )
    await callback.answer()
    await callback.message.answer(text, parse_mode="HTML")


@router.callback_query(F.data == "menu_portfolio")
async def cb_portfolio(callback: CallbackQuery) -> None:
    """
    Відправляє повідомлення з кнопкою переходу до портфоліо.
    """
    await callback.answer()
    await callback.message.answer(
        "<b>Портфоліо робіт</b>",
        reply_markup=portfolio_keyboard(
            "https://ru.pinterest.com/crystalwithluv/_created/"
        ),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu_book")
async def cb_menu_book(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Початок процесу запису. Перевіряє підписку.
    """
    message = callback.message
    user = callback.from_user

    async with ChatActionSender.typing(chat_id=message.chat.id, bot=callback.bot):
        if not await _is_subscribed(message):
            await callback.answer()
            await message.answer(
                "Для запису необхідно підписатися на канал.",
                reply_markup=subscription_check_kb(config.CHANNEL_LINK),
                parse_mode="HTML",
            )
            return

        db.get_or_create_user(user.id)

        await state.set_state(BookingStates.choosing_date)
        dates = db.get_available_days_with_slots(limit_days=30)
        if not dates:
            await callback.answer()
            await message.answer(
                "На жаль, зараз немає доступних днів для запису.",
                parse_mode="HTML",
            )
            return

        await callback.answer()
        await message.answer(
            "<b>Оберіть дату для запису:</b>",
            reply_markup=dates_keyboard(dates),
            parse_mode="HTML",
        )


@router.callback_query(F.data == "check_subscription")
async def cb_check_subscription(callback: CallbackQuery) -> None:
    """
    Перевірка підписки користувача на канал.
    """
    if await _is_subscribed(callback.message):
        db.set_user_subscription(callback.from_user.id, True)
        await callback.message.answer(
            "Дякуємо за підписку! Тепер ви можете записатися на прийом.\n"
            "Натисніть «📅 Записатися» в головному меню.",
            parse_mode="HTML",
        )
    else:
        await callback.message.answer(
            "Підписка не підтверджена. Будь ласка, підпишіться на канал і спробуйте ще раз.",
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data.startswith("date_"))
async def cb_choose_date(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Обробка вибору дати.
    """
    if await state.get_state() != BookingStates.choosing_date:
        await callback.answer()
        return

    date_str = callback.data.split("_", maxsplit=1)[1]
    await state.update_data(date=date_str)

    slots = db.get_available_slots_for_date(date_str)
    if not slots:
        await callback.answer("На цю дату немає доступних слотів.", show_alert=True)
        return

    await state.set_state(BookingStates.choosing_time)
    await callback.message.edit_text(
        f"<b>Оберіть час на {date_str}:</b>",
        reply_markup=times_keyboard(slots),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "back_to_dates")
async def cb_back_to_dates(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Повернення до вибору дати.
    """
    dates = db.get_available_days_with_slots(limit_days=30)
    if not dates:
        await callback.message.edit_text(
            "Наразі немає доступних днів для запису.",
            parse_mode="HTML",
        )
        await callback.answer()
        return

    await state.set_state(BookingStates.choosing_date)
    await callback.message.edit_text(
        "<b>Оберіть дату для запису:</b>",
        reply_markup=dates_keyboard(dates),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("time_"))
async def cb_choose_time(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Обробка вибору часу.
    """
    if await state.get_state() != BookingStates.choosing_time:
        await callback.answer()
        return

    slot_id = int(callback.data.split("_", maxsplit=1)[1])
    slot = db.get_slot_info(slot_id)
    if not slot:
        await callback.answer("Слот не знайдено.", show_alert=True)
        return

    await state.update_data(slot_id=slot_id, date=slot["date"], time=slot["time"])
    await state.set_state(BookingStates.entering_name)
    await callback.message.edit_text(
        f"Ви обрали <b>{slot['date']} {slot['time']}</b>.\n"
        "Будь ласка, введіть ваше ім'я:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(BookingStates.entering_name)
async def process_name(message: Message, state: FSMContext) -> None:
    """
    Зберігає ім'я клієнта.
    """
    await state.update_data(name=message.text.strip())
    await state.set_state(BookingStates.entering_phone)
    await message.answer(
        "Введіть, будь ласка, ваш номер телефону:",
        parse_mode="HTML",
    )


@router.message(BookingStates.entering_phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    """
    Зберігає телефон клієнта та просить підтвердити запис.
    """
    phone = message.text.strip()
    data = await state.get_data()
    date_str = data["date"]
    time_str = data["time"]

    await state.update_data(phone=phone)

    text = (
        "<b>Підтвердження запису</b>\n\n"
        f"Дата: <b>{date_str}</b>\n"
        f"Час: <b>{time_str}</b>\n"
        f"Ім'я: <b>{data['name']}</b>\n"
        f"Телефон: <b>{phone}</b>\n\n"
        "Якщо все вірно, надішліть будь-яке повідомлення зі словом "
        "<b>Підтверджую</b>."
    )
    await state.set_state(BookingStates.confirming)
    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=confirm_booking_kb(),
    )


async def schedule_reminder_for_booking(
    booking_id: int,
    user_tg_id: int,
    appointment_dt: dt.datetime,
    bot,
) -> None:
    """
    Планує нагадування за 24 години до візиту, якщо є достатньо часу.
    Зберігає ID задачі в базі.
    """
    scheduler = getattr(bot, "scheduler", None)
    if scheduler is None:
        return
    now = dt.datetime.now(appointment_dt.tzinfo)
    delta = appointment_dt - now
    reminder_time = appointment_dt - dt.timedelta(hours=24)

    if delta <= dt.timedelta(hours=24):
        return

    job = scheduler.add_job(
        send_reminder_job,
        "date",
        run_date=reminder_time,
        args=[bot.token, user_tg_id, appointment_dt.isoformat()],
        id=f"booking_{booking_id}",
        replace_existing=True,
    )
    db.set_booking_reminder_job(booking_id, job.id)


async def send_reminder_job(bot_token: str, user_tg_id: int, appointment_iso: str) -> None:
    """
    Функція, яку викликає APScheduler для надсилання нагадування.
    """
    from aiogram import Bot  # імпортуємо локально для задачі

    bot = Bot(token=bot_token, parse_mode="HTML")
    try:
        appointment_dt = dt.datetime.fromisoformat(appointment_iso)
        time_str = appointment_dt.strftime("%H:%M")
        text = (
            f"Нагадуємо, що ви записані на нарощування вій завтра о {time_str}.\n"
            "Чекаємо на вас ❤️"
        )
        await bot.send_message(chat_id=user_tg_id, text=text)
    finally:
        await bot.session.close()


async def _finalize_booking(message: Message, state: FSMContext, skip_word_check: bool) -> None:
    """
    Загальна логіка підтвердження запису.
    Викликається як з тексту, так і з кнопки.
    """
    if not skip_word_check:
        text = message.text.lower()
        if "підтверджую" not in text and "подтверждаю" not in text:
            await message.answer(
                "Щоб підтвердити запис, надішліть повідомлення зі словом <b>Підтверджую</b> "
                "або натисніть кнопку <b>«✅ Підтверджую»</b> під повідомленням.",
                parse_mode="HTML",
            )
            return
    data = await state.get_data()
    user_tg_id = message.from_user.id
    user_id = db.get_or_create_user(user_tg_id)

    if db.user_has_active_booking(user_id):
        await message.answer(
            "У вас вже є активний запис. Спочатку скасуйте його, щоб записатися знову.",
            parse_mode="HTML",
        )
        await state.clear()
        return

    db.update_user_info(user_tg_id, data["name"], data["phone"])

    slot = db.get_slot_info(data["slot_id"])
    if not slot:
        await message.answer(
            "Обраний слот більше недоступний. Спробуйте ще раз.",
            parse_mode="HTML",
        )
        await state.clear()
        return

    db.mark_slot_unavailable(slot["slot_id"])

    appointment_dt = dt.datetime.fromisoformat(f"{slot['date']}T{slot['time']}:00")
    created_at = dt.datetime.now().isoformat()

    booking_id = db.create_booking(
        user_id=user_id,
        day_id=slot["day_id"],
        slot_id=slot["slot_id"],
        appointment_datetime=appointment_dt.isoformat(),
        created_at=created_at,
    )

    if booking_id is None:
        await message.answer(
            "У вас вже є активний запис. Спочатку скасуйте його, щоб записатися знову.",
            parse_mode="HTML",
        )
        db.mark_slot_available(slot["slot_id"])
        await state.clear()
        return

    await schedule_reminder_for_booking(
        booking_id=booking_id,
        user_tg_id=user_tg_id,
        appointment_dt=appointment_dt,
        bot=message.bot,
    )

    confirm_text = (
        "<b>Ваше замовлення успішно оформлено!</b>\n\n"
        "Ви зробили запис до майстра манікюру.\n\n"
        f"Дата: <b>{slot['date']}</b>\n"
        f"Час: <b>{slot['time']}</b>\n"
        f"Ім'я: <b>{data['name']}</b>\n"
        f"Телефон: <b>{data['phone']}</b>\n\n"
        "Якщо потрібно скасувати запис, використайте кнопку "
        "«❌ Скасувати запис» в меню."
    )
    await message.answer(confirm_text, parse_mode="HTML")

    admin_text = (
        "<b>Новий запис клієнта</b>\n\n"
        f"Дата: <b>{slot['date']}</b>\n"
        f"Час: <b>{slot['time']}</b>\n"
        f"Ім'я: <b>{data['name']}</b>\n"
        f"Телефон: <b>{data['phone']}</b>\n"
        f"Telegram ID: <code>{user_tg_id}</code>"
    )
    await message.bot.send_message(
        chat_id=config.ADMIN_ID,
        text=admin_text,
        parse_mode="HTML",
    )

    await message.bot.send_message(
        chat_id=config.SCHEDULE_CHANNEL_ID,
        text=admin_text,
        parse_mode="HTML",
    )

    await state.clear()


@router.message(BookingStates.confirming)
async def process_confirmation(message: Message, state: FSMContext) -> None:
    """
    Підтвердження запису текстом (слово "Підтверджую").
    """
    await _finalize_booking(message, state, skip_word_check=False)


@router.callback_query(F.data == "booking_confirm")
async def cb_booking_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Підтвердження запису через кнопку.
    """
    await callback.answer()
    await _finalize_booking(callback.message, state, skip_word_check=True)


@router.callback_query(F.data == "booking_cancel")
async def cb_booking_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Відміна поточного процесу запису (ще до створення бронювання).
    """
    await state.clear()
    await callback.answer()
    await callback.message.edit_text(
        "Запис скасовано. Ви можете почати знову з головного меню.",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu_cancel_booking")
async def cb_cancel_booking(callback: CallbackQuery) -> None:
    """
    Скасування вже створеного запису користувача.
    """
    await callback.answer()

    try:
        row = db.cancel_booking_by_user(callback.from_user.id)
        if not row:
            await callback.message.answer(
                "У вас немає активного запису.",
                parse_mode="HTML",
            )
            return

        # Отримуємо планувальник, якщо він збережений у bot.scheduler
        scheduler = getattr(callback.bot, "scheduler", None)

        job_id = row["reminder_job_id"]
        if scheduler and job_id:
            try:
                scheduler.remove_job(job_id)
            except Exception:
                pass
            db.set_booking_reminder_job(row["booking_id"], None)

        db.mark_slot_available(row["time_slot_id"])

        text = (
            "<b>Ваш запис скасовано.</b>\n\n"
            f"Дата: <b>{row['date']}</b>\n"
            f"Час: <b>{row['time']}</b>"
        )
        await callback.message.answer(text, parse_mode="HTML")
    except Exception as e:
        # Тимчасове детальне повідомлення для діагностики помилки
        await callback.message.answer(
            "Сталася помилка при скасуванні запису:\n"
            f"<code>{type(e).__name__}: {e}</code>",
            parse_mode="HTML",
        )

