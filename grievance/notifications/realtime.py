import logging
import os
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings

from .models import DeviceToken, Notification

logger = logging.getLogger("civicconnect")
_firebase_app = None


def _get_firebase_messaging():
    """Initialize Firebase Admin SDK only when credentials file exists in settings."""
    global _firebase_app
    cred_path = os.getenv("FCM_CREDENTIALS_FILE", "").strip()
    if not cred_path or not os.path.exists(cred_path):
        return None
    try:
        import firebase_admin
        from firebase_admin import credentials, messaging

        if _firebase_app is None:
            if not firebase_admin._apps:
                cred = credentials.Certificate(cred_path)
                _firebase_app = firebase_admin.initialize_app(cred)
            else:
                _firebase_app = firebase_admin.get_app()
        return messaging
    except Exception as exc:
        logger.warning("Firebase Admin unavailable: %s", exc)
        return None


def send_fcm_push(user_ids, title, body, data_payload=None):
    """Dispatch FCM push notifications to active Android tokens and prune stale ones."""
    messaging = _get_firebase_messaging()
    if messaging is None:
        return 0

    tokens = list(DeviceToken.objects.filter(user_id__in=user_ids, is_active=True))
    if not tokens:
        return 0

    sent_count = 0
    str_data = {str(k): str(v) for k, v in (data_payload or {}).items()}
    for dt in tokens:
        try:
            msg = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                data=str_data,
                token=dt.token,
            )
            messaging.send(msg)
            sent_count += 1
        except Exception as exc:
            err_text = str(exc).lower()
            if "unregistered" in err_text or "not-found" in err_text or "invalid-argument" in err_text:
                dt.is_active = False
                dt.save(update_fields=["is_active"])
            logger.warning("FCM delivery error for user %s: %s", dt.user_id, exc)
    return sent_count


def broadcast_realtime_event(user_ids, event_type, payload, department_id=None, include_admins=False):
    """Push real-time WebSocket event to affected user, department, and admin groups."""
    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        groups = {f"user_{uid}" for uid in user_ids if uid}
        if department_id:
            groups.add(f"dept_{department_id}")
        if include_admins:
            groups.add("admins")

        message = {"type": "civic_event", "event": event_type, "payload": payload}
        for group in groups:
            async_to_sync(channel_layer.group_send)(group, message)
    except Exception as exc:
        logger.warning("WebSocket broadcast skipped: %s", exc)


def notify_and_broadcast(users, complaint, message, event_type, title="CivicConnect Update", extra_data=None):
    """Create persistent Notification records, broadcast WebSocket event, and dispatch FCM."""
    unique_users = []
    seen_ids = set()
    for u in users:
        if u and u.id not in seen_ids:
            seen_ids.add(u.id)
            unique_users.append(u)

    if unique_users:
        Notification.objects.bulk_create([
            Notification(user=u, complaint=complaint, message=message)
            for u in unique_users
        ])

    payload = {
        "event": event_type,
        "complaint_id": complaint.complaint_id if complaint else "",
        "status": complaint.status if complaint else "",
        "message": message,
        **(extra_data or {}),
    }
    broadcast_realtime_event(
        user_ids=list(seen_ids),
        event_type=event_type,
        payload=payload,
        department_id=complaint.department_id if complaint else None,
        include_admins=True,
    )
    send_fcm_push(list(seen_ids), title, message, payload)
