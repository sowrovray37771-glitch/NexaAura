import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import nexa
from java import jclass, dynamic_proxy


# ==========================================================
# NEXA AURA - MULTI-ADMIN LOCK SYSTEM
# Bangladesh Time: UTC+6
#
# ADMIN MANAGER should edit ONLY the MANAGED DATA BLOCK.
# Keep the BEGIN/END markers unchanged.
#
# Each admin has:
#   expiry       -> overall admin subscription expiry
#   max_devices  -> maximum allowed device records
#   devices      -> device_id, date, time, optional name
#
# Access rule:
#   A device is allowed if ANY matching admin has BOTH:
#   1) an active admin expiry, and
#   2) an active device expiry.
#
# If more than one matching admin is active, the latest
# effective expiry (min(admin expiry, device expiry)) wins.
# ==========================================================


# === BEGIN MANAGED DATA ===

MASTER_KEY = "PREYONKORNEXATRIAL"
MASTER_EXPIRY = "2026-12-25 11:59 PM"

ADMINS = {
    "sumon": {
        "expiry": "2026-12-20 15:30",
        "max_devices": 11,
        "devices": [
            {
                "device_id": "410728cb4351e78c",
                "date": "2027-01-15",
                "time": "14:00",
                "name": "Device 1",
            },
            {
                "device_id": "410728ch4351e78c",
                "date": "2027-01-15",
                "time": "14:00",
                "name": "Device 2",
            },
        ],
    },

    "kamolhasan12": {
        "expiry": "2026-12-20 15:30",
        "max_devices": 10,
        "devices": [
            {
                "device_id": "410728uj4351e78c",
                "date": "2027-01-15",
                "time": "14:00",
                "name": "Device 3",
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
                activity = ref.get()
                if activity is not None:
                    return activity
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
                value = field.get(None)
                if value is None:
                    continue
                if isinstance(value, WeakReference):
                    value = value.get()
                if value is not None and isinstance(value, Activity):
                    return value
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
    error = {"msg": None}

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
                error["msg"] = str(exc)
            finally:
                shown.set()

    activity.runOnUiThread(ShowAlertRunnable())
    shown.wait(3.0)

    if error["msg"]:
        print(f"Native alert error: {error['msg']}")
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
                Toast.makeText(
                    activity, str(message), Toast.LENGTH_SHORT
                ).show()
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
        context.getContentResolver(), Secure.ANDROID_ID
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
            request = urllib.request.Request(
                url,
                method="HEAD",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                date_header = response.headers.get("Date")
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


def get_device_expiry(device_data):
    """Build a device expiry datetime from its date and time fields."""
    device_date = str(device_data.get("date", "")).strip()
    device_time = str(device_data.get("time", "")).strip()

    if not device_date:
        raise ValueError("Device date is missing.")

    if not device_time:
        # A date-only device expiry remains valid through 11:59:59 PM.
        return parse_expiry_datetime(device_date)

    return parse_expiry_datetime(f"{device_date} {device_time}")


def find_device_records(android_id):
    """
    Return every record matching this Android ID.
    Duplicate IDs across different admins are intentionally allowed.
    """
    target = str(android_id).strip().lower()
    matches = []

    for admin_username, admin_data in ADMINS.items():
        if not isinstance(admin_data, dict):
            continue

        devices = admin_data.get("devices", [])
        if not isinstance(devices, list):
            continue

        for device_data in devices:
            if not isinstance(device_data, dict):
                continue

            saved_id = str(device_data.get("device_id", "")).strip().lower()
            if saved_id and saved_id == target:
                matches.append((admin_username, admin_data, device_data))

    return matches


def deny_access(android_id, title="Access Denied", message=None):
    copy_android_id(android_id)

    if message is None:
        message = f"Android id: {android_id}\n{CONTACT_INFO}"

    print(message)
    show_native_alert(title, message)
    time.sleep(0.3)
    open_external_url(CHANNEL_URL)
    return False


def show_connection_error():
    message = "Internet connection required to verify online date and time."
    print(message)
    show_native_alert("Connection Error", message)
    return False


def verify_subscription():
    # 1. Read this Android device's ID.
    try:
        android_id = get_android_id()
    except Exception as exc:
        message = f"Unable to read Android ID: {exc}"
        print(message)
        show_native_alert("Device Error", message)
        return False

    if not android_id:
        message = "Unable to read Android ID."
        print(message)
        show_native_alert("Device Error", message)
        return False

    now_bd = None

    # 2. Master Trial check. It applies globally to all devices.
    master_key_enabled = bool(
        str(MASTER_KEY).strip() and str(MASTER_EXPIRY).strip()
    )

    if master_key_enabled:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            return show_connection_error()

        try:
            master_expiry_dt = parse_expiry_datetime(MASTER_EXPIRY)
        except ValueError as exc:
            message = f"Master expiry configuration error: {exc}"
            print(message)
            show_native_alert("Configuration Error", message)
            return False

        if now_bd <= master_expiry_dt:
            formatted_expiry = master_expiry_dt.strftime(
                "%Y-%m-%d %I:%M %p (BD)"
            )
            message = (
                "Trial On\n"
                f"Android Id: {android_id}\n"
                f"Date, time: {formatted_expiry}"
            )
            print(message)
            show_native_alert("Trial On", message)
            return True

        # Trial expired: continue to normal Admin/Device verification.

    # 3. Find this Android ID under every Admin.
    try:
        matches = find_device_records(android_id)
    except Exception as exc:
        message = f"Database Error: {exc}"
        print(message)
        show_native_alert("Database Error", message)
        return False

    if not matches:
        return deny_access(android_id)

    # 4. Get online BD time if it was not already fetched for Trial.
    if now_bd is None:
        now_bd = get_online_bd_datetime()
        if now_bd is None:
            return show_connection_error()

    active_candidates = []
    matching_record_errors = []

    # 5. Check each matching Admin and its matching Device.
    for admin_username, admin_data, device_data in matches:
        try:
            admin_expiry_str = admin_data.get("expiry", "")
            admin_expiry_dt = parse_expiry_datetime(admin_expiry_str)
            device_expiry_dt = get_device_expiry(device_data)

            # Both must be active. Equality is treated as active,
            # matching the original script's expiry comparison.
            if now_bd <= admin_expiry_dt and now_bd <= device_expiry_dt:
                effective_expiry = min(admin_expiry_dt, device_expiry_dt)
                active_candidates.append(
                    (
                        effective_expiry,
                        admin_username,
                        device_data,
                    )
                )
        except Exception as exc:
            matching_record_errors.append(
                f"{admin_username}: {exc}"
            )

    # 6. Option A: any one active Admin/Device pair grants access.
    if active_candidates:
        # If multiple Admin records are active, use the latest
        # effective expiry among those valid records.
        active_candidates.sort(key=lambda item: item[0], reverse=True)
        effective_expiry, _admin_username, device_data = active_candidates[0]

        formatted_expiry = effective_expiry.strftime(
            "%Y-%m-%d %I:%M %p (BD)"
        )

        # Preserve the original Subscription On output format.
        message = (
            "Subscription On\n"
            f"Android Id: {android_id}\n"
            f"Date, time: {formatted_expiry}"
        )
        print(message)
        show_native_alert("Subscription On", message)
        return True

    # 7. Matching ID exists, but none of its Admin/Device pairs is active.
    # If all matching records are malformed, report a configuration error.
    if matching_record_errors and len(matching_record_errors) == len(matches):
        message = (
            "Subscription configuration error.\n"
            + "\n".join(matching_record_errors)
        )
        print(message)
        show_native_alert("Configuration Error", message)
        return False

    # Preserve the original expired-subscription output and redirect.
    message = f"Date is over.\nAndroid id: {android_id}\n{CONTACT_INFO}"
    return deny_access(
        android_id,
        title="Subscription Expired",
        message=message,
    )


if verify_subscription():
    # Next automation steps can be added here later.
    pass
