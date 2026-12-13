import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import nexa
from java import jclass

# ==========================================
# Add allowed Android IDs and expiry dates (YYYY-MM-DD)
# Subscription stays active through the given date (BD Time UTC+6)
# ==========================================
ALLOWED_USERS = {
    "1d10e688f3897c83": "2026-12-30", #sowrov
    "put_android_id_2_here": "2027-01-15",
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


def get_online_bd_date():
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
            return dt.astimezone(BD_TZ).date()

    return None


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

    # 2. Online Date check (Bangladesh Time, UTC+6)
    today_bd = get_online_bd_date()
    if today_bd is None:
        msg = "Internet connection required to verify online date."
        print(msg)
        nexa.gui.alert("Connection Error", msg)
        return False

    expiry_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()

    if today_bd > expiry_date:
        msg = f"Date is over.\n{CONTACT_INFO}"
        print(msg)
        nexa.gui.alert("Subscription Expired", msg)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    # 3. Both checks passed
    msg = (
        "Subscription On\n"
        f"Android Id: {android_id}\n"
        f"Date: {expiry_str}"
    )
    print(msg)
    nexa.gui.alert("Subscription On", msg)
    return True


if verify_subscription():
    # Next automation steps can be added here later
    pass
