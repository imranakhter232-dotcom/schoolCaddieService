from rest_framework.authentication import BaseAuthentication, TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .auth_helpers import get_student_from_request, get_teacher_from_request


class HybridAuthentication(BaseAuthentication):
    """
    Supports:
    - Teacher token
    - Student token
    - Admin (DRF TokenAuthentication)
    """

    def authenticate(self, request):

        # ✅ 1️⃣ TEACHER FIRST (IMPORTANT)
        teacher = get_teacher_from_request(request)
        if teacher:
            return (teacher, None)

        # ✅ 2️⃣ STUDENT
        student = get_student_from_request(request)
        if student:
            return (student, None)

        # ✅ 3️⃣ ADMIN (DRF default)
        try:
            return TokenAuthentication().authenticate(request)
        except AuthenticationFailed:
            return None