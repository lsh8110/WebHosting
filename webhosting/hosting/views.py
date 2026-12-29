from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .forms import HostingRequestForm
from .models import HostingRequest
from .progress import DESIGN_CONTENT, FILTERS, design_preview, filter_key, filter_requests, history_item, status_snapshot
from .services import send_hosting_request


def index(request):
    return render(request, "hosting/index.html")


@login_required
def hosting_request(request):
    if request.method == "POST":
        form = HostingRequestForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    hosting = form.save(commit=False)
                    hosting.user = request.user
                    hosting.status = "pending"
                    hosting.save(force_insert=True)
            except IntegrityError:
                form.add_error("subdomain", "이미 사용 중인 서브도메인입니다.")
            else:
                send_hosting_request(hosting)
                return redirect("hosting:status", request_id=hosting.id)
    else:
        form = HostingRequestForm(initial={
            "primary_color": "#2563EB",
            "secondary_color": "#F1F5F9",
        })
    return render(request, "hosting/request.html", {"form": form, "designs": DESIGN_CONTENT})


@login_required
def hosting_status(request, request_id):
    hosting = get_object_or_404(HostingRequest, id=request_id, user=request.user)
    return render(request, "hosting/status.html", {
        "hosting_request": hosting,
        "progress": status_snapshot(hosting),
        "preview": design_preview(hosting),
    })


@never_cache
@login_required
@require_GET
def hosting_status_data(request, request_id):
    hosting = get_object_or_404(HostingRequest, id=request_id, user=request.user)
    return JsonResponse(status_snapshot(hosting))

# 회원가입 페이지
def signup(request):
    # 인증된 사용자라면 메인 화면으로 리디렉션
    if request.user.is_authenticated:
        return redirect("hosting:index")
    # POST 요청이라면 UserCreationForm을 통해 사용자 생성 -> 로그인 -> 호스팅 요청 페이지 이동
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("hosting:request")
    # 회원가입 페이지로 이동
    else:
        form = UserCreationForm()
    return render(request, "registration/signup.html", {"form": form})


def owned_history(request):
    selected = filter_key(request.GET.get("status", "all"))
    queryset = HostingRequest.objects.filter(user=request.user).order_by("-created_at")
    return selected, [history_item(item) for item in filter_requests(queryset, selected)]


@login_required
def hosting_history(request):
    selected, items = owned_history(request)
    return render(request, "hosting/history.html", {
        "hosting_requests": items,
        "selected_filter": selected,
        "filters": FILTERS,
    })


@never_cache
@login_required
@require_GET
def hosting_history_data(request):
    selected, items = owned_history(request)
    return JsonResponse({"selected_filter": selected, "requests": items})
