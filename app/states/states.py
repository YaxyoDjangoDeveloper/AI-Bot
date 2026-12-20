from aiogram.fsm.state import State, StatesGroup


class SlideStates(StatesGroup):
    topic = State()
    count = State()
    style = State()


class AiChatStates(StatesGroup):
    chatting = State()


class TopUpStates(StatesGroup):
    amount = State()
    check_photo = State()


class AdminChannelStates(StatesGroup):
    add_channel = State()


class AdminPriceStates(StatesGroup):
    new_price = State()


class AdminBroadcastStates(StatesGroup):
    message = State()
    confirm = State()
