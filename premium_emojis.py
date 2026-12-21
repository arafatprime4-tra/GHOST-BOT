# premium_emojis.py
# GHOST bot premium emoji + color button helper
#
# main.py te import:
# from premium_emojis import EMOJI, pe, pbtn, collect_emoji_ids
#
# Button example:
# pbtn("My Profile", callback_data="my_profile", style="primary", emoji="profile")
#
# Message example:
# f"{pe('premium')} <b>GHOST PREMIUM</b>"
# parse_mode="HTML" dite hobe

from telegram import InlineKeyboardButton

# name: (custom_emoji_id, fallback_emoji)
EMOJI = {
    # Main / GHOST
    "ghost": ("5375559335139125630", "🎭"),
    "profile": ("5377333229646817062", "👤"),
    "premium": ("5375176683617825737", "👑"),
    "admin": ("5377857039563271172", "👑"),
    "diamond": ("5375539720023482854", "💎"),
    "star": ("5375476253291751195", "⭐️"),
    "fire": ("5341360932922628281", "🔥"),
    "lightning": ("5375241352940398894", "⚡️"),
    "rocket": ("5375514371126502514", "🚀"),
    "robot": ("5377351277099393979", "🤖"),
    "ai": ("5377351277099393979", "🤖"),
    "sparkles": ("5377411131763631171", "✨"),

    # Navigation / buttons
    "home": ("5377624385479813003", "🏠"),
    "menu": ("5375242315013072146", "📋"),
    "back": ("5377521667041960931", "↩️"),
    "next": ("5375049934837948806", "📤"),
    "search": ("5375532736406662473", "🔍"),
    "settings": ("5375428214082543344", "⚙️"),
    "help": ("5377524055043779442", "❓"),
    "support": ("5375172242621639171", "🛟"),
    "info": ("5377387273220301631", "ℹ️"),
    "yes": ("5375113590548243707", "✔️"),
    "no": ("5375246098879259188", "❌"),
    "close": ("5375246098879259188", "❌"),
    "verified": ("5377674855640508021", "✅"),
    "add": ("5377369388976480153", "➕"),
    "remove": ("5375307426717278770", "➖"),
    "edit": ("5375296053643882327", "✏️"),
    "delete": ("5377743252994696808", "🗑"),
    "copy": ("5375085668965851878", "📑"),
    "refresh": ("5375606777347875750", "🔄"),
    "play": ("5375449109098442086", "▶️"),
    "pause": ("5375402225235436797", "⏸️"),

    # Trading / signal
    "signal": ("5377855849857329516", "📈"),
    "chart_up": ("5377855849857329516", "📈"),
    "chart_down": ("5377454025602014517", "📉"),
    "up": ("5375221368457569024", "⬆️"),
    "down": ("5375050673572322548", "⬇️"),
    "direction": ("5375316068191481717", "🧭"),
    "asset": ("5375430112458089160", "📍"),
    "stats": ("5377528324241271193", "📊"),
    "win": ("5375400356924663563", "🏆"),
    "loss": ("5375269192918413460", "👎"),
    "pending": ("5377432529290702174", "⏳"),
    "time": ("5375294468800947490", "🕒"),
    "timer": ("5377578270415955399", "⏱️"),
    "date": ("5375379736786673499", "📅"),
    "sureshot": ("5377674855640508021", "✅"),
    "risky": ("5375568242901296171", "⚠️"),
    "warning": ("5375568242901296171", "⚠️"),

    # User / member / access
    "users": ("5377706943341174187", "👥"),
    "member": ("5375420805263972323", "👥"),
    "join": ("5375420805263972323", "👥"),
    "leave": ("5375426405901314544", "🚪"),
    "kick": ("5375080867192415573", "🚫"),
    "banned": ("5375416523181566154", "🚫"),
    "approved": ("5377674855640508021", "✅"),
    "suspended": ("5375402225235436797", "⏸️"),
    "id_card": ("5375579804953257502", "🪪"),
    "token": ("5377401987778258291", "🎫"),
    "key": ("5375481845339169482", "🔑"),
    "lock": ("5375542430147852290", "🔒"),
    "unlock": ("5377758019092261163", "🔓"),
    "shield": ("5375542017830985842", "🛡"),

    # Payment
    "wallet": ("5377427980920331952", "👛"),
    "card": ("5375076293052244813", "💳"),
    "deposit": ("5375076293052244813", "💳"),
    "payment": ("5375076293052244813", "💳"),
    "withdraw": ("5375199936570763192", "💱"),
    "exchange": ("5375199936570763192", "💱"),
    "receipt": ("5375325482759792449", "🧾"),
    "gift": ("5375449375386411426", "🎁"),

    # Channel / contact
    "channel": ("5375232818840381387", "📣"),
    "telegram": ("5377739559322821721", "📨"),
    "chat": ("5375531585355426321", "💬"),
    "mail": ("5375452983158940411", "✉️"),
    "link": ("5375328179999252334", "🔗"),
    "website": ("5377519395004265172", "🌐"),
    "app": ("5377553686023154752", "🔳"),
    "phone": ("5375361594844817432", "📱"),
    "bell": ("5375086446354932409", "🔔"),

    # Storage / media
    "folder": ("5377299909290534600", "📁"),
    "storage": ("5375556745273848357", "🗃"),
    "backup": ("5375293386469191503", "☁️"),
    "photo": ("5375553335069812857", "🖼"),
    "camera": ("5375548692210163941", "📷"),
    "screenshot": ("5375548692210163941", "📷"),
    "video": ("5375582102760758764", "🎥"),
    "file": ("5375166023508994487", "📄"),
    "download": ("5375050673572322548", "⬇️"),
    "upload": ("5375221368457569024", "⬆️"),
}

def eid(name):
    """Premium emoji ID return korbe."""
    item = EMOJI.get(name)
    if not item:
        return ""
    return item[0]

def pe(name):
    """Message er jonno premium emoji HTML return korbe."""
    item = EMOJI.get(name)
    if not item:
        return ""
    emoji_id, fallback = item
    if not emoji_id:
        return fallback
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'

# Long name
pemoji = pe

def pbtn(text, callback_data=None, url=None, style="primary", emoji=None):
    """
    Color + premium emoji button.

    style:
        "primary" = blue
        "success" = green
        "danger"  = red

    emoji:
        EMOJI dict er name, jemon "profile", "premium", "back"
    """
    data = {}

    if style in ("primary", "success", "danger"):
        data["style"] = style

    if emoji:
        emoji_id = eid(emoji)
        if emoji_id:
            data["icon_custom_emoji_id"] = emoji_id

    return InlineKeyboardButton(
        text,
        callback_data=callback_data,
        url=url,
        api_kwargs=data if data else None,
    )

# Short alias
btn = pbtn

async def collect_emoji_ids(update, context):
    """
    Bot ke premium emoji pathale bot ID list reply dibe.
    main.py te handler:
    app.add_handler(MessageHandler(filters.ALL, collect_emoji_ids), group=5)
    """
    msg = update.message
    if not msg or not msg.entities:
        return

    ids = [
        entity.custom_emoji_id
        for entity in msg.entities
        if entity.type == "custom_emoji"
    ]

    if ids:
        text = "\n".join(
            f"{number}. {emoji_id}"
            for number, emoji_id in enumerate(ids, start=1)
        )
        await msg.reply_text(text)

# Old name alias
emoji_id = collect_emoji_ids

__all__ = [
    "EMOJI",
    "eid",
    "pe",
    "pemoji",
    "pbtn",
    "btn",
    "collect_emoji_ids",
    "emoji_id",
]
