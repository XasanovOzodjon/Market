class ReferralCaptureMiddleware:
    """URL da ?ref=KOD yoki ?p=PARTNER_KOD bo'lsa sessiyaga saqlaydi."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ref = request.GET.get("ref")
        if ref:
            request.session["referral_code"] = ref.strip().upper()
        partner = request.GET.get("p")
        if partner:
            request.session["partner_code"] = partner.strip().upper()
        return self.get_response(request)
