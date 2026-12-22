import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import nexa
from java import jclass, dynamic_proxy

# ==========================================================
# MANAGED DATA BLOCK
# The separate Admin Manager will update ONLY this block
# through the GitHub Contents API. Keep the marker comments.
# ==========================================================
# === BEGIN MANAGED DATA ===
MASTER_KEY = "PREYONKORNEXATRIAL"
MASTER_EXPIRY = "2026-12-20 11:59 PM"

# IMPORTANT FOR THE NEXABROWSER APK STARTUP LOCK:
# Every ALLOWED_USERS key must be a plain Android ID (or the Master Key),
# and every value MUST be a plain expiry STRING. Do not put nested dictionaries here.
# Keep the Master Key as the FIRST entry. Its value must match MASTER_EXPIRY.
ALLOWED_USERS = {
    "PREYONKORNEXATRIAL": "2026-12-20 11:59 PM",

    # Admin Manager adds device IDs here as flat ID -> expiry-string entries.
    # Example only (keep commented until it is a real authorized device):
    # "410728cb4351e78c": "2027-01-10 11:59 PM",
}

# Separate management data. This is NOT the APK lock's ALLOWED_USERS format.
# User name is the Admin Manager password. Each user owns up to total_devices.
# For every device below, Admin Manager must also add its Android ID to ALLOWED_USERS.
# The expiry stored in ALLOWED_USERS must equal the EARLIER of user expiry and
# device expiry, so the APK startup lock and this Python verifier agree.
USER_CONFIG = {
    "Sowrov1122": {
        "expiry": "2027-01-15 02:00 PM",
        "total_devices": 10,
        "devices": [
            # Example only:
            # {
            #     "device_id": "410728cb4351e78c",
            #     "date": "2027-01-10",
            #     "time": "11:59 PM",
            #     "name": "Samsung S23",
            # },
              {
                 "device_id": "410728cb4351e78c",
                 "date": "2027-01-10",
                  "time": "11:59 PM",
                  "name": "nexabrowser",
             },
        ],
    },
    "Sumon55": {
        "expiry": "2027-02-15 11:59 PM",
        "total_devices": 10,
        "devices": [],
    },
    # Additional user slots 3-10. These are disabled by an already-expired
    # placeholder expiry until you set each user's real expiry in Admin Manager.
    "User03": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
    "User04": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
    "User05": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
    "User06": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
    "User07": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
    "User08": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
    "User09": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
    "User10": {
        "expiry": "2026-12-22 12:00 AM",
        "total_devices": 10,
        "devices": [],
    },
}
# === END MANAGED DATA ===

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
            try:
                dt = parsedate_to_datetime(date_header)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(BD_TZ)
            except Exception:
                continue

    return None


def parse_expiry_datetime(expiry_str):
    cleaned = " ".join(str(expiry_str).strip().upper().split())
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


def validate_allowed_users_format():
    """Validate the flat format required by the NexaBrowser APK startup lock."""
    if not isinstance(ALLOWED_USERS, dict):
        raise ValueError("ALLOWED_USERS must be a dictionary of Android ID -> expiry string.")

    for key, value in ALLOWED_USERS.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Every ALLOWED_USERS key must be a non-empty Android ID string.")
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                "Every ALLOWED_USERS entry must map an Android ID string to an expiry string."
            )
        # Validate the date string now so malformed values do not reach the APK lock.
        parse_expiry_datetime(value)

    master_key = str(MASTER_KEY).strip()
    if master_key:
        master_expiry = ALLOWED_USERS.get(master_key)
        if master_expiry is None:
            raise ValueError("Master Key must be the first entry in ALLOWED_USERS.")
        if str(MASTER_EXPIRY).strip() != str(master_expiry).strip():
            raise ValueError("MASTER_EXPIRY must match the Master Key expiry in ALLOWED_USERS.")


def find_device_record(android_id):
    """Find one Android ID in USER_CONFIG, without changing ALLOWED_USERS format."""
    target = str(android_id).strip().lower()
    matches = []

    if not isinstance(USER_CONFIG, dict):
        raise ValueError("USER_CONFIG must be a dictionary of User ID to user settings.")

    for username, user_data in USER_CONFIG.items():
        if not isinstance(user_data, dict):
            raise ValueError(f"User configuration for {username} must be a dictionary.")
        devices = user_data.get("devices", [])
        if not isinstance(devices, list):
            raise ValueError(f"Device list for {username} must be a list.")
        limit = int(user_data.get("total_devices", 0))
        if limit < 0 or len(devices) > limit:
            raise ValueError(f"Device limit configuration is invalid for {username}.")

        for device in devices:
            if not isinstance(device, dict):
                raise ValueError(f"A device record for {username} is invalid.")
            saved_id = str(device.get("device_id", "")).strip().lower()
            if saved_id and saved_id == target:
                matches.append((username, user_data, device))

    if len(matches) > 1:
        raise ValueError("This Android ID is assigned to more than one user.")
    return matches[0] if matches else None

def deny_access(android_id, title="Access Denied", message=None):
    copy_android_id(android_id)
    if message is None:
        message = f"Android id: {android_id}\n{CONTACT_INFO}"
    print(message)
    show_native_alert(title, message)
    time.sleep(0.3)
    open_external_url(CHANNEL_URL)
    return False


def verify_subscription():
    try:
        validate_allowed_users_format()
    except Exception as exc:
        msg = f"Subscription data format error: {exc}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    try:
        android_id = get_android_id()
    except Exception as exc:
        msg = f"Unable to read Android ID: {exc}"
        print(msg)
        show_native_alert("Device Error", msg)
        return False

    normalized_users = {
        str(key).strip().lower(): str(value).strip()
        for key, value in ALLOWED_USERS.items()
    }
    normalized_master_key = str(MASTER_KEY).strip().lower()
    now_bd = None

    # 1. Master Key is checked FIRST for every device.
    # If active, it grants global trial access without requiring a device entry.
    master_expiry_str = normalized_users.get(normalized_master_key, "")
    if normalized_master_key and master_expiry_str:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            msg = "Internet connection required to verify online date and time."
            print(msg)
            show_native_alert("Connection Error", msg)
            return False

        try:
            master_expiry_dt = parse_expiry_datetime(master_expiry_str)
        except Exception as exc:
            msg = f"Master expiry configuration error: {exc}"
            print(msg)
            show_native_alert("Configuration Error", msg)
            return False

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
        # Master Key expired: continue to normal Android ID verification.

    # 2. The flat ALLOWED_USERS map is the format read by the APK startup lock:
    # Android ID -> expiry string. No nested user dictionaries are allowed here.
    device_expiry_str = normalized_users.get(android_id.lower(), "")
    if not device_expiry_str:
        return deny_access(android_id)

    if now_bd is None:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            msg = "Internet connection required to verify online date and time."
            print(msg)
            show_native_alert("Connection Error", msg)
            return False

    try:
        allowed_expiry_dt = parse_expiry_datetime(device_expiry_str)
    except Exception as exc:
        msg = f"Android ID expiry configuration error: {exc}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    if now_bd > allowed_expiry_dt:
        msg = f"Date is over.\nAndroid id: {android_id}\n{CONTACT_INFO}"
        return deny_access(android_id, "Subscription Expired", msg)

    # 3. If this ID belongs to a managed user, also enforce that user's expiry
    # and the device's own expiry. Legacy flat Android-ID entries remain supported.
    try:
        matched = find_device_record(android_id)
    except Exception as exc:
        msg = f"Device database configuration error: {exc}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    effective_expiry_dt = allowed_expiry_dt
    username = None
    device_data = None

    if matched:
        username, user_data, device_data = matched
        try:
            user_expiry_dt = parse_expiry_datetime(user_data.get("expiry", ""))
            device_expiry_dt = parse_expiry_datetime(
                str(device_data.get("date", "")).strip() + " " +
                str(device_data.get("time", "")).strip()
            )
        except Exception as exc:
            msg = f"User/device expiry configuration error for {username}: {exc}"
            print(msg)
            show_native_alert("Configuration Error", msg)
            return False

        effective_expiry_dt = min(allowed_expiry_dt, user_expiry_dt, device_expiry_dt)

        # Strict consistency: APK lock expiry must be no later than either
        # the user expiry or device expiry. Admin Manager should write the minimum.
        if allowed_expiry_dt > min(user_expiry_dt, device_expiry_dt):
            msg = (
                "ALLOWED_USERS expiry is later than the User/Device expiry.\n"
                "Update the flat Android ID expiry in GitHub to the earlier date/time."
            )
            print(msg)
            show_native_alert("Database Sync Error", msg)
            return False

        if now_bd > user_expiry_dt:
            msg = (
                f"User subscription is over.\n"
                f"User: {username}\n"
                f"Android id: {android_id}\n{CONTACT_INFO}"
            )
            return deny_access(android_id, "Subscription Expired", msg)

        if now_bd > device_expiry_dt:
            msg = (
                f"Date is over.\n"
                f"User: {username}\n"
                f"Android id: {android_id}\n{CONTACT_INFO}"
            )
            return deny_access(android_id, "Subscription Expired", msg)

    formatted_expiry = effective_expiry_dt.strftime("%Y-%m-%d %I:%M %p (BD)")
    msg = "Subscription On\n"
    if username:
        msg += f"User: {username}\n"
    msg += f"Android Id: {android_id}\nDate, time: {formatted_expiry}"
    if device_data:
        display_name = str(device_data.get("name", "")).strip()
        if display_name:
            msg += f"\nName: {display_name}"

    print(msg)
    show_native_alert("Subscription On", msg)
    return True


if verify_subscription():
    # Next automation steps can be added here later.
    pass
