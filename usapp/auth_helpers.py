# auth_helpers.py
from .models import TeacherAuthToken, StudentAuthToken


def get_teacher_from_request(request):
    """
    Teacher auth:
    - Authorization: Token <key>
    """
    auth = request.META.get("HTTP_AUTHORIZATION", "")

    if not auth.startswith("Token "):
        return None

    key = auth.split(" ", 1)[1]

    try:
        token = TeacherAuthToken.objects.select_related("teacher").get(key=key)
        return token.teacher
    except TeacherAuthToken.DoesNotExist:
        return None


def get_student_from_request(request):
    """
    Student auth:
    - Authorization: Token <key>
    """
    auth = request.META.get("HTTP_AUTHORIZATION", "")

    if not auth.startswith("Token "):
        return None

    key = auth.split(" ", 1)[1]

    try:
        token = StudentAuthToken.objects.select_related("student").get(key=key)
        return token.student
    except StudentAuthToken.DoesNotExist:
        return None