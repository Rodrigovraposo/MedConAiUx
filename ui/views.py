import io
import json
import logging
import zipfile
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Count, Max, Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_GET, require_POST

from digestor.models import RawExam

from .forms import LoginForm

logger = logging.getLogger(__name__)

# Which JSONField of RawExam is handed to the client. The FHIR conversion is a
# placeholder for now; switch to "content" to hand out the raw data instead.
DOWNLOAD_FIELD = "fhir_content"
PAGE_SIZE = 20

EXAM_TYPES = {
    "blood": (gettext_lazy("Blood test"), "droplet"),
    "urine": (gettext_lazy("Urine test"), "flask"),
}

STATUS_READY, STATUS_CONVERTING, STATUS_ERROR = "ready", "converting", "error"
STATUS_LABELS = {
    STATUS_READY: gettext_lazy("Ready"),
    STATUS_CONVERTING: gettext_lazy("Converting"),
    STATUS_ERROR: gettext_lazy("Conversion error"),
}
STATUS_TONES = {STATUS_READY: "normal", STATUS_CONVERTING: "processing", STATUS_ERROR: "critical"}

PERIODS = {
    "all": (gettext_lazy("All time"), None),
    "today": (gettext_lazy("Today"), 0),
    "7d": (gettext_lazy("Last 7 days"), 7),
    "30d": (gettext_lazy("Last 30 days"), 30),
}


# ---------------------------------------------------------------- helpers

def ready_q():
    return Q(**{f"{DOWNLOAD_FIELD}__isnull": False}) & ~Q(status="error")


def new_q():
    """Ready to download and never downloaded."""
    return ready_q() & Q(downloaded_at__isnull=True)


def mark_downloaded(exams):
    """
    Stamp the first download time. Uses update() on purpose: RawExam.save()
    re-runs the FHIR conversion, which must not happen on a download.
    """
    RawExam.objects.filter(
        pk__in=[e.pk for e in exams], downloaded_at__isnull=True
    ).update(downloaded_at=timezone.now())


def status_q(key):
    if key == STATUS_ERROR:
        return Q(status="error")
    if key == STATUS_READY:
        return ready_q()
    if key == STATUS_CONVERTING:
        return Q(**{f"{DOWNLOAD_FIELD}__isnull": True}) & ~Q(status="error")
    return Q()


def exam_status(exam):
    if exam.status == "error":
        return STATUS_ERROR
    if getattr(exam, DOWNLOAD_FIELD) is not None:
        return STATUS_READY
    return STATUS_CONVERTING


def exam_json_bytes(exam):
    payload = getattr(exam, DOWNLOAD_FIELD)
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def exam_filename(exam):
    stamp = timezone.localtime(exam.uploaded_at).strftime("%Y%m%d-%H%M")
    return f"medconai-{exam.type or 'exam'}-{stamp}-{str(exam.uuid)[:8]}.json"


def type_label(exam):
    return EXAM_TYPES.get(exam.type, (exam.get_type_display() or _("Exam"), "file"))


# ---------------------------------------------------------------- pages

class HomeLoginView(LoginView):
    """Start page: full logo, Dr. Medina and the sign-in card in one screen."""

    template_name = "ui/home.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        if not form.cleaned_data.get("remember"):
            # End the session when the browser closes.
            self.request.session.set_expiry(0)
        return response


@require_POST
def logout_view(request):
    logout(request)
    return redirect("ui:home")


@login_required
@require_GET
def exam_list(request):
    q = request.GET.get("q", "").strip()
    machine = request.GET.get("machine", "")
    status = request.GET.get("status", "")
    period = request.GET.get("period", "all")
    if period not in PERIODS:
        period = "all"
    if status not in STATUS_LABELS:
        status = ""

    exams = RawExam.objects.order_by("-uploaded_at")
    if q:
        compact = q.replace("-", "").lower()
        search = Q(fullname__icontains=q) | Q(machine__icontains=q) | Q(machine_id__icontains=q)
        if compact:
            search |= Q(uuid__icontains=compact)
        for key, (label, _icon) in EXAM_TYPES.items():
            if q.lower() in str(label).lower():
                search |= Q(type=key)
        exams = exams.filter(search)
    if machine:
        exams = exams.filter(machine=machine)
    if status:
        exams = exams.filter(status_q(status))
    days = PERIODS[period][1]
    if days is not None:
        start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
        exams = exams.filter(uploaded_at__gte=start - timedelta(days=days))

    page = Paginator(exams, PAGE_SIZE).get_page(request.GET.get("page"))

    rows = []
    for exam in page.object_list:
        label, icon = type_label(exam)
        st = exam_status(exam)
        size = len(exam_json_bytes(exam)) if st == STATUS_READY else None
        rows.append({
            "exam": exam,
            "uid": str(exam.uuid),
            "short_id": str(exam.uuid)[:8],
            "label": label,
            "icon": icon,
            "status": st,
            "status_label": STATUS_LABELS[st],
            "tone": STATUS_TONES[st],
            "ready": st == STATUS_READY,
            "size": size,
            "downloaded_at": exam.downloaded_at,
        })

    all_exams = RawExam.objects.all()
    stats = {
        "total": all_exams.count(),
        "new": all_exams.filter(new_q()).count(),
        "errors": all_exams.filter(status="error").count(),
    }

    filters_active = bool(q or machine or status or period != "all")
    query = request.GET.copy()
    query.pop("page", None)

    context = {
        "page": page,
        "rows": rows,
        "stats": stats,
        "q": q,
        "machine": machine,
        "status": status,
        "period": period,
        "machines": list(
            RawExam.objects.order_by("machine").values_list("machine", flat=True).distinct()
        ),
        "statuses": STATUS_LABELS.items(),
        "periods": [(k, v[0]) for k, v in PERIODS.items()],
        "filters_active": filters_active,
        "querystring": query.urlencode(),
        "is_empty": stats["total"] == 0,
    }
    return render(request, "ui/exams.html", context)


@login_required
@require_GET
def device_list(request):
    """
    Every machine that has sent at least one exam, grouped by (machine, machine_id).

    There is no Device model yet, so everything comes from RawExam. "Online"
    means the machine sent data in the last DEVICE_ONLINE_MINUTES minutes.
    """
    window = timedelta(minutes=settings.DEVICE_ONLINE_MINUTES)
    online_since = timezone.now() - window

    groups = (
        RawExam.objects.values("machine", "machine_id")
        .annotate(
            total=Count("pk"),
            ready=Count("pk", filter=ready_q()),
            new=Count("pk", filter=new_q()),
            errors=Count("pk", filter=Q(status="error")),
            last=Max("uploaded_at"),
        )
        .order_by("machine", "machine_id")
    )

    kinds = {}
    for row in RawExam.objects.values("machine", "machine_id", "type").distinct():
        kinds.setdefault((row["machine"], row["machine_id"]), []).append(row["type"])

    devices = []
    for g in groups:
        types = sorted(kinds.get((g["machine"], g["machine_id"]), []))
        devices.append({
            **g,
            "online": g["last"] is not None and g["last"] >= online_since,
            "kinds": [
                {"key": t, "label": EXAM_TYPES.get(t, (t or _("Exam"), "file"))[0],
                 "icon": EXAM_TYPES.get(t, ("", "file"))[1]}
                for t in types
            ],
            "icon": EXAM_TYPES.get(types[0], ("", "file"))[1] if len(types) == 1 else "flask",
        })
    # Online machines first, then the most recently active.
    devices.sort(key=lambda d: (not d["online"], -(d["last"].timestamp() if d["last"] else 0)))

    context = {
        "devices": devices,
        "stats": {
            "total": len(devices),
            "online": sum(d["online"] for d in devices),
            "offline": sum(not d["online"] for d in devices),
            "exams": sum(d["total"] for d in devices),
        },
        "online_minutes": settings.DEVICE_ONLINE_MINUTES,
        "nav_active": "devices",
    }
    return render(request, "ui/devices.html", context)


# ---------------------------------------------------------------- downloads

def _json_response(exam):
    response = HttpResponse(exam_json_bytes(exam), content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{exam_filename(exam)}"'
    return response


@login_required
@require_GET
def download_exam(request, pk):
    try:
        exam = RawExam.objects.filter(ready_q()).get(pk=pk)
    except RawExam.DoesNotExist:
        raise Http404(_("This exam is not ready to download."))
    mark_downloaded([exam])
    logger.info("User %s downloaded exam %s", request.user, exam.uuid)
    return _json_response(exam)


@login_required
@require_POST
def download_exams(request):
    """One exam -> .json, several -> .zip. scope=new downloads every new exam."""
    if request.POST.get("scope") == "new":
        exams = list(RawExam.objects.filter(new_q()).order_by("-uploaded_at"))
    else:
        ids = request.POST.getlist("ids")
        exams = list(RawExam.objects.filter(ready_q(), pk__in=ids).order_by("-uploaded_at")) if ids else []

    if not exams:
        return HttpResponseBadRequest(_("No exams ready to download were selected."))

    mark_downloaded(exams)
    logger.info("User %s downloaded %d exam(s)", request.user, len(exams))

    if len(exams) == 1:
        return _json_response(exams[0])

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for exam in exams:
            zf.writestr(exam_filename(exam), exam_json_bytes(exam))
    stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="medconai-exams-{stamp}.zip"'
    return response


@require_GET
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return HttpResponse("ok", content_type="text/plain")
