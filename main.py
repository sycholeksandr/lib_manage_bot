import asyncio
import logging
import selectors

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from bot.router import register_routers
from bot.middlewares.db import DbSessionMiddleware
from core.config import settings
from db.connection import async_session_factory


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)

stop_event = asyncio.Event()


def selector_loop_factory() -> asyncio.SelectorEventLoop:
    return asyncio.SelectorEventLoop(
        selectors.SelectSelector()
    )


async def polling_loop(bot: Bot, dp: Dispatcher):

    while not stop_event.is_set():

        try:

            logger.info("Starting polling...")
            await dp.start_polling(
                bot,
                allowed_updates=dp.resolve_used_update_types(),
                polling_timeout=30,
                handle_as_tasks=True,
            )

        except asyncio.CancelledError:

            logger.warning(
                "Polling task cancelled"
            )

            break

        except Exception as e:

            logger.exception(
                f"Polling crashed: {e}"
            )

            logger.info(
                "Restarting polling in 5 seconds..."
            )

            await asyncio.sleep(5)


async def shutdown(bot: Bot, dp: Dispatcher):

    logger.warning("Stopping bot...")

    stop_event.set()

    try:
        await dp.stop_polling()
    except Exception:
        pass

    await bot.session.close()

    logger.info("Bot stopped")


async def main():

    session = AiohttpSession(timeout=60)

    bot = Bot(
        token=settings.TELEGRAM_BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        ),
    )

    dp = Dispatcher()

    register_routers(dp)

    dp.update.middleware(
        DbSessionMiddleware(async_session_factory)
    )

    polling_task = asyncio.create_task(
        polling_loop(bot, dp)
    )

    try:

        await polling_task

    except KeyboardInterrupt:

        logger.warning(
            "KeyboardInterrupt received"
        )

        polling_task.cancel()

    finally:

        await shutdown(bot, dp)


if __name__ == "__main__":

    asyncio.run(
        main(),
        loop_factory=selector_loop_factory
    )