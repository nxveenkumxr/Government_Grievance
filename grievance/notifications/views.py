from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required

from grivance.pagination import paginate_queryset
from .models import Notification


@login_required
def notification_list(request):

    all_notifications = Notification.objects.filter(
        user=request.user
    ).select_related("complaint").order_by("-created_at")

    unread_count = all_notifications.filter(
        is_read=False
    ).count()

    if request.GET.get("filter") == "unread":
        filtered = all_notifications.filter(is_read=False)
    else:
        filtered = all_notifications

    page_obj, query_string = paginate_queryset(request, filtered, per_page=15)

    context = {
        "notifications": page_obj,
        "unread_count": unread_count,
        "query_string": query_string,
    }

    return render(
        request,
        "notifications/notification_list.html",
        context
    )


@login_required
def mark_all_read(request):

    if request.method == "POST":

        Notification.objects.filter(
            user=request.user,
            is_read=False
        ).update(is_read=True)

    return redirect("notifications")


@login_required
def mark_as_read(request, pk):

    notification = get_object_or_404(
        Notification,
        pk=pk,
        user=request.user
    )

    if request.method == "POST":
        notification.is_read = True
        notification.save(update_fields=["is_read"])

    return redirect("notifications")



from complaints.models import Complaint

@login_required
def notification_detail(request, pk):

    notification = get_object_or_404(
        Notification,
        pk=pk,
        user=request.user
    )

    # Mark as Read
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])

    # If complaint exists
    if notification.complaint:
        return redirect(
            "complaint_detail",
            complaint_id=notification.complaint.complaint_id
        )

    return redirect("notifications")