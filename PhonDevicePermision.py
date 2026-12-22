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
# The separate Admin Manager will update ONLY this block.
# Keep the BEGIN/END marker comments unchanged.
#
# MASTER TRIAL:
#   If MASTER_EXPIRY is still valid, the app opens directly.
#   No Android ID is read or checked during an active trial.
#
# ADMIN_USERS:
#   Each admin owns their own devices.
#   Each device has device_id, date, time and comment.
#   "comment" is descriptive only; it is not permission data.
# ==========================================================
# === BEGIN MANAGED DATA ===

MASTER_KEY = "PREYONKORNEXATRIAL"
MASTER_EXPIRY = "2026-12-20 11:59 PM"

ADMIN_USERS = {
    "Sowrov12": {
        "expiry": "2027-01-15 02:00 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "410728cb4351e78c",
                "date": "2027-01-10",
                "time": "11:59 PM",
                "comment": "NexaBrowser",
            },
        ],
    },

    "Sumonkhan": {
        "expiry": "2027-02-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_02",
                "date": "2027-02-10",
                "time": "11:59 PM",
                "comment": "Demo device 02",
            },
        ],
    },

    "User03": {
        "expiry": "2027-03-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_03",
                "date": "2027-03-10",
                "time": "11:59 PM",
                "comment": "Demo device 03",
            },
        ],
    },

    "User04": {
        "expiry": "2027-04-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_04",
                "date": "2027-04-10",
                "time": "11:59 PM",
                "comment": "Demo device 04",
            },
        ],
    },

    "User05": {
        "expiry": "2027-05-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_05",
                "date": "2027-05-10",
                "time": "11:59 PM",
                "comment": "Demo device 05",
            },
        ],
    },

    "User06": {
        "expiry": "2027-06-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_06",
                "date": "2027-06-10",
                "time": "11:59 PM",
                "comment": "Demo device 06",
            },
        ],
    },

    "User07": {
        "expiry": "2027-07-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_07",
                "date": "2027-07-10",
                "time": "11:59 PM",
                "comment": "Demo device 07",
            },
        ],
    },

    "User08": {
        "expiry": "2027-08-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_08",
                "date": "2027-08-10",
                "time": "11:59 PM",
                "comment": "Demo device 08",
            },
        ],
    },

    "User09": {
        "expiry": "2027-09-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_09",
                "date": "2027-09-10",
                "time": "11:59 PM",
                "comment": "Demo device 09",
            },
        ],
    },

    "User10": {
        "expiry": "2027-10-15 11:59 PM",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "DEMO_ANDROID_ID_10",
                "date": "2027-10-10",
                "time": "11:59 PM",
                "comment": "Demo device 10",
            },
        ],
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
        bridge_cls = app.getClassLoader().loadClass(
            "com.nexabrowse01.app.BrowserBridge"
        )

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
    android_id = Secure.getString(
        context.getContentResolver(),
        Secure.ANDROID_ID
    )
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


def format_lock_expiry(dt):
    """Return the exact flat expiry-string style expected by the APK lock."""
    return dt.strftime("%Y-%m-%d %I:%M %p")


def build_allowed_users():
    """
    Build the APK-compatible flat mapping:
        Android ID -> expiry string

    The expiry written for each device is the earlier of:
        1) that admin user's expiry
        2) that device's own expiry

    No admin names, nested dictionaries or comments enter ALLOWED_USERS.
    """
    flat_users = {}
    device_owners = {}

    if not isinstance(ADMIN_USERS, dict):
        raise ValueError("ADMIN_USERS must be a dictionary.")

    for admin_name, admin_data in ADMIN_USERS.items():
        if not isinstance(admin_name, str) or not admin_name.strip():
            raise ValueError("Every admin name must be a non-empty string.")

        if not isinstance(admin_data, dict):
            raise ValueError(f"Admin data for {admin_name} must be a dictionary.")

        admin_expiry_text = str(admin_data.get("expiry", "")).strip()
        admin_expiry = parse_expiry_datetime(admin_expiry_text)

        max_devices = int(admin_data.get("max_devices", 0))
        if max_devices < 0:
            raise ValueError(f"max_devices cannot be negative for {admin_name}.")

        devices = admin_data.get("devices", [])
        if not isinstance(devices, list):
            raise ValueError(f"devices for {admin_name} must be a list.")

        if len(devices) > max_devices:
            raise ValueError(
                f"{admin_name} has {len(devices)} devices, "
                f"but the maximum is {max_devices}."
            )

        for device in devices:
            if not isinstance(device, dict):
                raise ValueError(f"Invalid device record under {admin_name}.")

            device_id = str(device.get("device_id", "")).strip()
            if not device_id:
                raise ValueError(f"Empty device_id found under {admin_name}.")

            normalized_id = device_id.lower()
            if normalized_id in flat_users:
                previous_owner = device_owners[normalized_id]
                raise ValueError(
                    f"Android ID {device_id} is assigned to both "
                    f"{previous_owner} and {admin_name}."
                )

            device_date = str(device.get("date", "")).strip()
            device_time = str(device.get("time", "")).strip()
            device_expiry = parse_expiry_datetime(
                f"{device_date} {device_time}"
            )

            effective_expiry = min(admin_expiry, device_expiry)

            # APK startup-lock compatible flat output:
            # "android_id": "YYYY-MM-DD HH:MM AM/PM"
            flat_users[device_id] = format_lock_expiry(effective_expiry)
            device_owners[normalized_id] = admin_name

    return flat_users, device_owners


DATA_CONFIG_ERROR = None
DEVICE_OWNERS = {}

try:
    # This variable is a plain flat dictionary, not nested user data.
    ALLOWED_USERS, DEVICE_OWNERS = build_allowed_users()
except Exception as exc:
    ALLOWED_USERS = {}
    DATA_CONFIG_ERROR = str(exc)


def validate_allowed_users_format():
    """Check that the final data matches the original APK lock format."""
    if not isinstance(ALLOWED_USERS, dict):
        raise ValueError("ALLOWED_USERS must be a flat dictionary.")

    for android_id, expiry in ALLOWED_USERS.items():
        if not isinstance(android_id, str) or not android_id.strip():
            raise ValueError("Every Android ID must be a non-empty string.")
        if not isinstance(expiry, str) or not expiry.strip():
            raise ValueError(
                "Every ALLOWED_USERS value must be a plain expiry string."
            )
        parse_expiry_datetime(expiry)


def show_connection_error():
    msg = "Internet connection required to verify online date and time."
    print(msg)
    show_native_alert("Connection Error", msg)
    return False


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
    # Stop immediately if the managed data block is malformed.
    if DATA_CONFIG_ERROR:
        msg = f"Subscription data configuration error: {DATA_CONFIG_ERROR}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    try:
        validate_allowed_users_format()
    except Exception as exc:
        msg = f"Subscription data format error: {exc}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    # Get trusted online Bangladesh time before checking any expiry.
    now_bd = get_online_bd_datetime()
    if now_bd is None:
        return show_connection_error()

    # 1. MASTER TRIAL CHECK FIRST.
    # If valid, do not read or check the Android ID at all.
    master_key_enabled = bool(str(MASTER_KEY).strip())
    master_expiry_text = str(MASTER_EXPIRY).strip()

    if master_key_enabled and master_expiry_text:
        try:
            master_expiry = parse_expiry_datetime(master_expiry_text)
        except Exception as exc:
            msg = f"Master trial date/time format error: {exc}"
            print(msg)
            show_native_alert("Configuration Error", msg)
            return False

        if now_bd <= master_expiry:
            formatted_expiry = master_expiry.strftime(
                "%Y-%m-%d %I:%M %p (BD)"
            )
            msg = (
                "Trial On\n"
                f"Master Key: {MASTER_KEY}\n"
                f"Date, time: {formatted_expiry}"
            )
            print(msg)
            show_native_alert("Trial On", msg)
            return True

    # 2. Master trial is expired/disabled. Only now read Android ID.
    try:
        android_id = get_android_id()
    except Exception as exc:
        msg = f"Unable to read Android ID: {exc}"
        print(msg)
        show_native_alert("Device Error", msg)
        return False

    if not android_id:
        return deny_access(android_id, "Access Denied", CONTACT_INFO)

    # 3. Check the APK-compatible flat Android ID -> expiry map.
    normalized_users = {
        str(key).strip().lower(): str(value).strip()
        for key, value in ALLOWED_USERS.items()
    }

    expiry_text = normalized_users.get(android_id.lower(), "")
    if not expiry_text:
        return deny_access(android_id)

    try:
        device_expiry = parse_expiry_datetime(expiry_text)
    except Exception as exc:
        msg = f"Android ID expiry configuration error: {exc}"
        print(msg)
        show_native_alert("Configuration Error", msg)
        return False

    if now_bd > device_expiry:
        msg = (
            f"Date is over.\n"
            f"Android id: {android_id}\n"
            f"{CONTACT_INFO}"
        )
        return deny_access(android_id, "Subscription Expired", msg)

    # 4. Permission granted. The expiry already represents the earlier
    # of the admin expiry and this device's own expiry.
    owner = DEVICE_OWNERS.get(android_id.lower(), "")
    formatted_expiry = device_expiry.strftime("%Y-%m-%d %I:%M %p (BD)")

    msg = "Subscription On\n"
    if owner:
        msg += f"User: {owner}\n"
    msg += (
        f"Android Id: {android_id}\n"
        f"Date, time: {formatted_expiry}"
    )

    print(msg)
    show_native_alert("Subscription On", msg)
    return True


if verify_subscription():
    # Next automation steps can be added here later.
    pass
