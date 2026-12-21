import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import nexa
from java import jclass, dynamic_proxy

# ==========================================
# Master Trial Key & Allowed Android IDs (BD Time UTC+6)
# Supported formats:
#   "YYYY-MM-DD HH:MM AM/PM"  -> e.g. "2026-12-31 11:30 PM"
#   "YYYY-MM-DD HH:MM"        -> e.g. "2026-12-31 23:30" (24-hour)
#   "YYYY-MM-DD"              -> valid until 11:59:59 PM of that date
#
# Comment out (#) or remove PREYONKORNEXATRIAL to disable Trial mode.
# ==========================================
ALLOWED_USERS = {
   # "PREYONKORNEXATRIAL": "2026-12-25 11:59 PM",
    #"410728cb4351e78c": "2026-12-18 11:30 PM",
    "put_android_id_2_here": "2027-01-15 14:00",
}

MASTER_KEY = "PREYONKORNEXATRIAL"
CHANNEL_URL = "https://t.me/auranumberbot"
CONTACT_INFO = (
    "AURA FAMILY\n"
    "Telegram: @NexaSupport134\n"
    "Telegram: @FACEBOOK983\n"
   "Channel: https://t.me/auranumberbot\n"
    "Group: https://t.me/FBID1M"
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


def get_main_activity():
    try:
        app = get_android_context()
        bridge_cls = app.getClassLoader().loadClass("com.nexabrowse01.app.BrowserBridge")

        try:
            field = bridge_cls.getDeclaredField("activityRef")
            field.setAccessible(True)
            ref = field.get(None)
            if ref is not None:
                act = ref.get()
                if act is not None:
                    return act
        except Exception:
            pass

        Modifier = jclass("java.lang.reflect.Modifier")
        WeakReference = jclass("java.lang.ref.WeakReference")
        Activity = jclass("android.app.Activity")

        for field in bridge_cls.getDeclaredFields():
            try:
                if not Modifier.isStatic(field.getModifiers()):
                    continue
                field.setAccessible(True)
                val = field.get(None)
                if val is None:
                    continue
                if isinstance(val, WeakReference):
                    val = val.get()
                if val is not None and isinstance(val, Activity):
                    return val
            except Exception:
                continue
    except Exception:
        pass
    return None


def show_native_alert(title, message):
    activity = get_main_activity()
    if activity is None:
        nexa.gui.alert(title, message)
        return

    AlertDialogBuilder = jclass("android.app.AlertDialog$Builder")
    Runnable = jclass("java.lang.Runnable")
    shown = threading.Event()
    err = {"msg": None}

    class ShowAlertRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                if not activity.isFinishing():
                    builder = AlertDialogBuilder(activity)
                    builder.setTitle(str(title))
                    builder.setMessage(str(message))
                    builder.setCancelable(True)
                    builder.setPositiveButton("OK", None)
                    builder.show()
            except Exception as exc:
                err["msg"] = str(exc)
            finally:
                shown.set()

    activity.runOnUiThread(ShowAlertRunnable())
    shown.wait(3.0)
    if err["msg"]:
        print(f"Native alert error: {err['msg']}")
        nexa.gui.alert(title, message)


def show_native_toast(message):
    activity = get_main_activity()
    if activity is None:
        return

    Toast = jclass("android.widget.Toast")
    Runnable = jclass("java.lang.Runnable")
    done = threading.Event()

    class ShowToastRunnable(dynamic_proxy(Runnable)):
        def __init__(self):
            super().__init__()

        def run(self):
            try:
                Toast.makeText(activity, str(message), Toast.LENGTH_SHORT).show()
            except Exception:
                pass
            finally:
                done.set()

    activity.runOnUiThread(ShowToastRunnable())
    done.wait(2.0)


def get_android_id():
    context = get_android_context()
    Secure = jclass("android.provider.Settings$Secure")
    android_id = Secure.getString(context.getContentResolver(), Secure.ANDROID_ID)
    return str(android_id).strip() if android_id is not None else ""


def copy_android_id(android_id):
    try:
        nexa.app.copy(android_id, "Android ID")
        show_native_toast("Android ID copied")
    except Exception:
        pass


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
        k.strip().lower(): v.strip()
        for k, v in ALLOWED_USERS.items()
        if k and k.strip()
    }

    now_bd = None

    # 1. Master Key (Trial for Everyone) check first
    master_expiry_str = normalized_users.get(MASTER_KEY.lower(), "")
    if master_expiry_str:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            msg = "Internet connection required to verify online date and time."
            print(msg)
            show_native_alert("Connection Error", msg)
            return False

        master_expiry_dt = parse_expiry_datetime(master_expiry_str)
        if now_bd <= master_expiry_dt:
            formatted_expiry = master_expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
            msg = (
                "Trial On\n"
                f"Android Id: {android_id}\n"
                f"Date, time: {formatted_expiry}"
            )
            print(msg)
            show_native_alert("Trial On", msg)
            return True
        # If Master Key date/time is over, continue to normal Android ID check

    # 2. Normal Android ID check
    user_expiry_str = (
        normalized_users.get(android_id.lower(), "")
        if android_id.lower() != MASTER_KEY.lower()
        else ""
    )

    if not user_expiry_str:
        copy_android_id(android_id)
        msg = f"Android id: {android_id}\n{CONTACT_INFO}"
        print(msg)
        show_native_alert("Access Denied", msg)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    # 3. Online Date & Time check for matched Android ID
    if now_bd is None:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            msg = "Internet connection required to verify online date and time."
            print(msg)
            show_native_alert("Connection Error", msg)
            return False

    user_expiry_dt = parse_expiry_datetime(user_expiry_str)

    if now_bd > user_expiry_dt:
        copy_android_id(android_id)
        msg = f"Date is over.\nAndroid id: {android_id}\n{CONTACT_INFO}"
        print(msg)
        show_native_alert("Subscription Expired", msg)
        time.sleep(0.3)
        open_external_url(CHANNEL_URL)
        return False

    # 4. Both Android ID and Date/Time passed
    formatted_expiry = user_expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
    msg = (
        "Subscription On\n"
        f"Android Id: {android_id}\n"
        f"Date, time: {formatted_expiry}"
    )
    print(msg)
    show_native_alert("Subscription On", msg)
    return True


if verify_subscription():
    # Next automation steps can be added here later
    pass
