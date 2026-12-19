import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import nexa
from java import jclass

# ==========================================
# Add allowed Android IDs and expiry date + time (BD Time UTC+6)
# Supported formats:
#   "YYYY-MM-DD HH:MM AM/PM"  -> e.g. "2026-12-31 11:30 PM"
#   "YYYY-MM-DD HH:MM"        -> e.g. "2026-12-31 23:30" (24-hour)
#   "YYYY-MM-DD"              -> valid until 11:59:59 PM of that date
# ==========================================
ALLOWED_USERS = {
    "410728cb4351e78c": "2026-12-31 11:30 PM", #my device
    "16f3ffdaab3f8b54": "2026-12-18 11:30 PM",
    "68b522263c678576": "2026-12-18 11:30 PM",
    "af07805ff2b6244e": "2026-12-18 11:30 PM",
    "617eba7aa8c308a6": "2026-12-18 11:30 PM",
    "517c0d18d39b845e": "2026-12-18 11:30 PM",
    "5d90d71a4519f1ef": "2026-12-18 11:30 PM",
    "14b4b73977374596": "2026-12-18 11:30 PM",
    "f6c792c9253895fd": "2026-12-18 11:30 PM",
    "5b2ff971b6e99833": "2026-12-18 11:30 PM",
    "a5a17cf8885e2902": "2026-12-18 11:30 PM",
    "89423d0895fc4f38": "2026-12-18 11:30 PM",
    "4abaabab825f6ade": "2026-12-18 11:30 PM",
    "b1a4fb5da9969ed7": "2026-12-21 11:30 PM",
    "fef97ee4edd4c36c": "2026-12-18 11:30 PM",
    "167d5eb62b793f13": "2026-12-18 11:30 PM",
    "90eb7e35b11d3cdb": "2026-12-20 11:30 PM", #gourango
    "0c4fb23ac67f7757": "2026-12-18 11:30 PM",
    "3d9dab73e22c1d2f": "2026-12-25 11:30 PM", # @sujon18nov dosto
    "7707612b9275b2ca": "2026-12-18 11:30 PM",
    "83127aab9f18d0c4": "2026-12-18 11:30 PM",
    "f0819e9b8890dc37": "2026-12-18 11:30 PM",
    "83127aab9f18d0c4": "2026-12-18 11:30 PM",
    "47c06eb15c69669b": "2026-12-18 11:30 PM",
    "475d1a8e2f694c1d": "2026-12-18 11:30 PM",
    "3ce186d8de0f8451": "2026-12-18 11:30 PM",
    "113d1e4a86f808ee": "2026-12-18 11:30 PM",
    "b20e371c39e92f2b": "2026-12-18 11:30 PM",
    "4e2d121010bdef08": "2026-12-18 11:30 PM",
    "aed77f6920bbb2d2": "2026-12-18 11:30 PM",
    "765f095532512d25": "2026-12-18 11:30 PM",
    "348b1449bb2b9106": "2026-12-18 11:30 PM",
    "d2210ceb2ac4f1a1": "2026-12-18 11:30 PM",
    "c181bf1abdd034e5": "2026-12-18 11:30 PM",
    "4f68423c9c5fd680": "2026-12-18 11:30 PM",
    "32cb5a5f0435e1f4": "2026-12-18 11:30 PM",
    "53c32c54fbe85e17": "2026-12-21 11:30 PM",
    "cc0b51270d4e6dfb": "2026-12-21 11:30 PM",
    "311a194649192740": "2026-12-18 11:30 PM",
    "32cb5a5f0435e1f4": "2026-12-18 11:30 PM",
    "4fe497fde25b4274": "2026-12-18 11:30 PM",
    "36d6996f5f44c07d": "2026-12-18 11:30 PM",

    




    




   

    
    "put_android_id_2_here": "2027-01-15 14:00",
    "put_android_id_3_here": "2027-01-20",
}

CHANNEL_URL = "https://t.me/NexaBrowse"
CONTACT_INFO = (
    "Contact to Admin\n"
    "Telegram: @NexaSupport134\n"
    "Channel: https://t.me/NexaBrowse\n"
    "Group: https://t.me/fbidcreatezone"
)

BD_TZ = timezone(timedelta(hours=6))


def get_android_context():
    context = None
    try:
        Python = jclass("com.chaquo.python.Python")
        context = Python.getPlatform().getApplication()
    except Exception:
        pass

    if context is None:
        ActivityThread = jclass("android.app.ActivityThread")
        context = ActivityThread.currentApplication()

    if context is None:
        raise RuntimeError("Unable to access Android context.")
    return context


def get_android_id():
    context = get_android_context()
    Secure = jclass("android.provider.Settings$Secure")
    android_id = Secure.getString(context.getContentResolver(), Secure.ANDROID_ID)
    return str(android_id).strip() if android_id is not None else ""


def open_external_url(url):
    try:
        context = get_android_context()
        Intent = jclass("android.content.Intent")
        Uri = jclass("android.net.Uri")
        intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
    except Exception as exc:
        print(f"Could not open external link: {exc}")


def get_online_bd_datetime():
    endpoints = [
        "https://www.google.com/generate_204",
        "https://www.cloudflare.com",
        "https://1.1.1.1",
        "https://www.microsoft.com",
    ]
    for url in endpoints:
        date_header = None
        try:
            req = urllib.request.Request(
                url,
                method="HEAD",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                date_header = resp.headers.get("Date")
        except urllib.error.HTTPError as err:
            date_header = err.headers.get("Date") if err.headers else None
        except Exception:
            continue

        if date_header:
            dt = parsedate_to_datetime(date_header)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(BD_TZ)

    return None


def parse_expiry_datetime(expiry_str):
    cleaned = " ".join(expiry_str.strip().upper().split())
    formats = (
        "%Y-%m-%d %I:%M:%S %p",
        "%Y-%m-%d %I:%M %p",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
    )
    for fmt in formats:
        try:
            dt = datetime.strptime(cleaned, fmt)
            if fmt == "%Y-%m-%d":
                dt = dt.replace(hour=23, minute=59, second=59)
            return dt.replace(tzinfo=BD_TZ)
        except ValueError:
            continue
    raise ValueError(f"Invalid date/time format: {expiry_str}")


def verify_subscription():
    android_id = get_android_id()
    normalized_users = {
        k.strip().lower(): v.strip() for k, v in ALLOWED_USERS.items()
    }
    expiry_str = normalized_users.get(android_id.lower())

    # 1. Android ID check
    if not expiry_str:
        try:
            nexa.app.copy(android_id, "Android ID")
            nexa.gui.toast("Android ID copied")
        except Exception:
            pass

        msg = f"Android id: {android_id}\n{CONTACT_INFO}"
        print(msg)
        nexa.gui.alert("Access Denied", msg)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    # 2. Online Date & Time check (Bangladesh Time, UTC+6)
    now_bd = get_online_bd_datetime()
    if now_bd is None:
        msg = "Internet connection required to verify online date and time."
        print(msg)
        nexa.gui.alert("Connection Error", msg)
        return False

    expiry_dt = parse_expiry_datetime(expiry_str)

    if now_bd > expiry_dt:
        msg = f"Date is over.\n{CONTACT_INFO}"
        print(msg)
        nexa.gui.alert("Subscription Expired", msg)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    # 3. Both checks passed
    formatted_expiry = expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
    msg = (
        "Subscription On\n"
        f"Android Id: {android_id}\n"
        f"Date: {formatted_expiry}"
    )
    print(msg)
    nexa.gui.alert("Subscription On", msg)
    return True


if verify_subscription():
    # Next automation steps can be added here later
    pass
