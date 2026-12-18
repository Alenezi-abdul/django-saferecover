"""
Ready-to-use views. Plain forms, no template files required.
Wire them with django_saferecover.urls, or call get_recover() yourself
from your own views / DRF API.
"""

from django.http import HttpResponse
from django.utils.html import escape
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from ._core import RecoveryError


def _client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
from .integration import get_recover


def _page(title, body):
    return HttpResponse(
        f"<!doctype html><meta charset='utf-8'><title>{escape(title)}</title>"
        f"<h1>{escape(title)}</h1>{body}")


@csrf_protect
@require_http_methods(["GET", "POST"])
def forgot(request):
    if request.method == "POST":
        msg = get_recover().request_reset(request.POST.get("email", ""),
                                          ip=_client_ip(request))
        return _page("Forgot password", f"<p>{escape(msg)}</p>")
    return _page("Forgot password",
                 "<form method='post'>"
                 + _csrf(request) +
                 "<input name='email' type='email' placeholder='Your email' required>"
                 "<button>Send me a code</button></form>")


@csrf_protect
@require_http_methods(["GET", "POST"])
def reset(request):
    if request.method == "POST":
        try:
            msg = get_recover().confirm(
                request.POST.get("request", ""),
                request.POST.get("code", ""),
                request.POST.get("password", ""),
                ip=_client_ip(request))
            return _page("Reset", f"<p>{escape(msg)}</p>")
        except RecoveryError as e:
            return _page("Reset", f"<p>{escape(str(e))}</p>")
    rid = request.GET.get("request", "")
    return _page("Enter your code",
                 "<form method='post'>" + _csrf(request) +
                 f"<input name='request' value='{escape(rid)}' placeholder='Request ID' required>"
                 "<input name='code' placeholder='Code' required>"
                 "<input name='password' type='password' placeholder='New password' required>"
                 "<button>Reset password</button></form>")


@require_http_methods(["GET"])
def cancel(request):
    ok = get_recover().cancel(request.GET.get("t", ""))
    return _page("This wasn't me",
                 "<p>Cancelled. Every device was signed out.</p>" if ok
                 else "<p>This link is not valid or has expired.</p>")


def _csrf(request):
    from django.middleware.csrf import get_token
    return f"<input type='hidden' name='csrfmiddlewaretoken' value='{get_token(request)}'>"
