from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_GET, require_POST

from .forms import HostingRequestForm
from .models import HostingRequest, RequestImage
from .progress import FILTERS, filter_key, filter_requests, history_item, status_snapshot
from .services import grav_login_request, request_deletion, send_hosting_request


def index(request):
    return render(request, "hosting/index.html")


@never_cache
def page_not_found(request, exception):
    return HttpResponse(status=404)


@login_required
def hosting_request(request):
    if request.method == "POST":
        form = HostingRequestForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                with transaction.atomic():
                    hosting = form.save(commit=False)
                    hosting.user = request.user
                    hosting.status = "pending"
                    hosting.save(force_insert=True)
                    image_data = form.cleaned_data["image_file"]
                    image = RequestImage.objects.create(request=hosting, **image_data) if image_data else None
            except IntegrityError:
                form.add_error("subdomain", "이미 사용 중인 서브도메인입니다.")
            else:
                send_hosting_request(hosting, image)
                return redirect("hosting:status", request_id=hosting.id)
    else:
        form = HostingRequestForm()
    return render(request, "hosting/request.html", {"form": form})


@never_cache
@login_required
@require_GET
def request_image(request, request_id):
    image = get_object_or_404(RequestImage, request_id=request_id, request__user=request.user)
    response = HttpResponse(image.data, content_type=image.media_type)
    extension = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[image.media_type]
    response["Content-Disposition"] = f'attachment; filename="image.{extension}"'
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@require_POST
def hosting_deletion_request(request, request_id):
    hosting = get_object_or_404(HostingRequest, id=request_id, user=request.user)
    if hosting.deletion_active or hosting.deletion_requested_at:
        return redirect("hosting:status", request_id=hosting.id)
    if not request_deletion(hosting):
        messages.error(request, "삭제 요청 접수를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.")
    return redirect("hosting:status", request_id=hosting.id)


@never_cache
@login_required
@require_GET
def hosting_status(request, request_id):
    hosting = get_object_or_404(HostingRequest, id=request_id, user=request.user)
    return render(request, "hosting/status.html", {
        "hosting_request": hosting,
        "progress": status_snapshot(hosting),
        "has_image": hosting.site_type == "ai" and RequestImage.objects.filter(request=hosting).exists(),
    })


@never_cache
@login_required
@require_POST
@csrf_protect
@sensitive_variables()
def grav_login(request, request_id, *, confirm=False):
    hosting = get_object_or_404(HostingRequest, pk=request_id, user=request.user, site_type="grav")
    if hosting.status != "completed":
        return JsonResponse({"message": "사이트를 만드는 중입니다."}, status=409)

    status, data = grav_login_request(hosting, confirm=confirm)
    if status == 200:
        return JsonResponse(data)
    if status == 409:
        return JsonResponse({"message": "사이트를 만드는 중입니다."}, status=409)
    if status == 410:
        return JsonResponse({"message": "이미 확인한 비밀번호입니다. 다시 볼 수 없습니다."}, status=410)
    return JsonResponse({"message": "잠시 후 다시 시도해 주세요."}, status=503)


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
