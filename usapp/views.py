from django.conf import settings
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
import stripe
from .serializers import *
from .models import *
from rest_framework import viewsets, permissions
from rest_framework.exceptions import PermissionDenied, NotFound
from datetime import date, timedelta
from django.db.models import Sum, Avg
from rest_framework.views import APIView
from datetime import datetime, timedelta
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from django.shortcuts import get_object_or_404

from .auth_helpers import get_teacher_from_request, get_student_from_request
from rest_framework.authentication import BaseAuthentication
from .auth import HybridAuthentication
from rest_framework.permissions import IsAdminUser

from django.utils import timezone
from django.db import IntegrityError
from rest_framework.permissions import IsAuthenticated


from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.template.loader import render_to_string

stripe.api_key = settings.STRIPE_SECRET_KEY

class NoAuthentication(BaseAuthentication):
    def authenticate(self, request):
        return None
    
class RegisterView(generics.CreateAPIView):
    queryset = SchoolUser.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def perform_create(self, serializer):
        # ✅ 1. User ko 'is_active=False' ke saath save karein
        # Isse user login toh kar payega (agar humne LoginView update kiya hai), 
        # par dashboard access nahi kar payega.
        user = serializer.save(is_active=False)

        # ✅ 2. Subscription record 'pending' status mein banayein
        # 'get_or_create' use karna safe rehta hai integrity errors se bachne ke liye
        SchoolSubscription.objects.get_or_create(
            school=user,
            defaults={
                'status': 'pending',
                'plan_name': 'Trial/Pending' # Aap default plan name de sakte hain
            }
        )

class VerifyPaymentView(APIView):

    # Stripe redirect ke baad token unreliable ho sakta hai
    permission_classes = [AllowAny]

    def post(self, request):

        session_id = request.data.get("session_id")

        if not session_id:
            return Response(
                {"error": "Session ID required"},
                status=400
            )

        try:
            # 1️⃣ Retrieve Stripe session
            session = stripe.checkout.Session.retrieve(
                session_id
            )

            # 2️⃣ Check payment status
            if session.payment_status != "paid":
                return Response(
                    {"error": "Payment not completed"},
                    status=400
                )

            # 3️⃣ Get user from metadata
            user_id = session.metadata.get("user_id")

            if not user_id:
                return Response(
                    {"error": "User ID not found in metadata"},
                    status=400
                )

            # 4️⃣ Find user
            try:
                user = SchoolUser.objects.get(
                    id=user_id
                )
            except SchoolUser.DoesNotExist:
                return Response(
                    {"error": "User not found"},
                    status=404
                )

            # 5️⃣ Get subscription
            try:
                subscription = SchoolSubscription.objects.get(
                    school=user
                )
            except SchoolSubscription.DoesNotExist:
                return Response(
                    {"error": "Subscription record not found"},
                    status=404
                )

            # 6️⃣ Update subscription
            subscription.stripe_customer_id = session.customer
            subscription.stripe_subscription_id = getattr(
                session,
                "subscription",
                None
            )
            subscription.status = "active"
            subscription.expiry_date = (
                timezone.now() + timedelta(days=365)
            )
            subscription.save()

            # 7️⃣ Activate user
            user.is_active = True
            user.save()

            return Response(
                {
                    "message":
                    "Subscription activated successfully"
                },
                status=200
            )

        except stripe.error.InvalidRequestError:
            return Response(
                {
                    "error":
                    "Invalid Stripe session"
                },
                status=400
            )

        except Exception as e:
            print("VerifyPayment Error:", str(e))

            return Response(
                {
                    "error":
                    "Payment verification failed"
                },
                status=500
            )
        
# views.py mein LoginView ko aise update karein
class LoginView(generics.GenericAPIView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        email = request.data.get('email')
        password = request.data.get('password')
        
        # Manually user find karein (authenticate is_active=False par fail ho sakta hai)
        try:
            user = SchoolUser.objects.get(email=email)
            if not user.check_password(password):
                return Response({"detail": "Invalid credentials"}, status=400)
        except SchoolUser.DoesNotExist:
            return Response({"detail": "User not found"}, status=400)

        token, _ = Token.objects.get_or_create(user=user)

        return Response({
            "token": token.key,
            "is_active": user.is_active, # Frontend ko batane ke liye
            "school_name": user.school_name,
            "school_id": user.school_id,
            "email": user.email,
            "role_id": 1,
        }, status=status.HTTP_200_OK)


# -------------------- CLASS --------------------

class AddSchoolClassView(generics.CreateAPIView):
    serializer_class = SchoolClassSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(school=self.request.user)


class GetSchoolClassesView(generics.ListAPIView):
    serializer_class = SchoolClassSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if isinstance(user, Teacher):
            return SchoolClass.objects.filter(school=user.school)

        return SchoolClass.objects.filter(school=user)

class UpdateSchoolClassView(generics.UpdateAPIView):
    queryset = SchoolClass.objects.all()
    serializer_class = SchoolClassSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        # ✅ Teacher login
        if isinstance(user, Teacher):
            return SchoolClass.objects.filter(school=user.school)

        # ✅ Admin login
        return SchoolClass.objects.filter(school=user)


class DeleteSchoolClassView(generics.DestroyAPIView):
    queryset = SchoolClass.objects.all()
    serializer_class = SchoolClassSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        # ✅ Teacher login
        if isinstance(user, Teacher):
            return SchoolClass.objects.filter(school=user.school)

        # ✅ Admin login
        return SchoolClass.objects.filter(school=user)



# Subjects API
class SubjectListCreateView(generics.ListCreateAPIView):
    serializer_class = SubjectSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Subject.objects.filter(school=self.request.user)

    def perform_create(self, serializer):
        serializer.save(school=self.request.user)

# Routine API (Filter by Class & Section)
class ClassRoutineView(generics.ListCreateAPIView):
    serializer_class = ClassRoutineSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        # Pehle filter karein ki sirf logged-in school ka data dikhe
        queryset = ClassRoutine.objects.filter(school_class__school=user)

        # Ab agar frontend se specific filters aaye hain toh unhe apply karein
        class_id = self.request.query_params.get('class_id')
        section_id = self.request.query_params.get('section_id')

        if class_id:
            queryset = queryset.filter(school_class_id=class_id)
        if section_id:
            queryset = queryset.filter(section_id=section_id)

        return queryset

    def perform_create(self, serializer):
        # Yahan koi extra logic ki zaroorat nahi hai agar model structure sahi hai
        serializer.save()

# Communication API
class ChatMessagesView(generics.ListCreateAPIView):
    serializer_class = CommunicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        teacher_id = self.request.query_params.get('teacher_id')
        student_id = self.request.query_params.get('student_id')
        return Communication.objects.filter(teacher_id=teacher_id, student_id=student_id)



class GetStudentTeachersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        grade_name = request.query_params.get('grade')

        if not grade_name or grade_name == "null":
            return Response([], status=200)

        try:
            # 🔥 Section matching hata di gayi hai
            # Ab sirf SchoolClass ke name se filter hoga
            routines = ClassRoutine.objects.filter(
                school_class__name__icontains=grade_name
            ).select_related('teacher').distinct()

            teacher_ids = routines.values_list('teacher_id', flat=True)
            teachers = Teacher.objects.filter(id__in=teacher_ids)

            serializer = TeacherSerializer(teachers, many=True)
            return Response(serializer.data)
            
        except Exception as e:
            return Response({"error": str(e)}, status=500)
        
        
# Examination & Schedule
class ExaminationView(generics.ListCreateAPIView):
    serializer_class = ExaminationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Sirf us school ke exams dikhao jo login hai
        return Examination.objects.filter(school=self.request.user)

    def perform_create(self, serializer):
        # 🔥 FIX: Save karte waqt school assign karein
        serializer.save(school=self.request.user)

class ExamScheduleView(generics.ListCreateAPIView):
    serializer_class = ExamScheduleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        # Pehle filter karein ki sirf logged-in school ka data dikhe
        # Note: 'exam__school' ka matlab hai Examination model ke andar jo school field hai
        queryset = ExamSchedule.objects.filter(exam__school=user)

        # Ab agar frontend se specific exam filter aaya hai toh apply karein, varna saare dikhayein
        exam_id = self.request.query_params.get('exam_id')
        if exam_id:
            queryset = queryset.filter(exam_id=exam_id)

        return queryset

    def perform_create(self, serializer):
        # Exam schedule create karte waqt school automatic assign ho jata hai 
        # kyunki Exam model school se linked hai. 
        # Bas normal save call karein:
        serializer.save()

# -------------------- SECTION --------------------

class AddSectionView(generics.CreateAPIView):
    serializer_class = SectionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(school=self.request.user)


class GetSectionsView(generics.ListAPIView):
    serializer_class = SectionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Section.objects.filter(school=self.request.user)


class UpdateSectionView(generics.UpdateAPIView):
    queryset = Section.objects.all()
    serializer_class = SectionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Section.objects.filter(school=self.request.user)


class DeleteSectionView(generics.DestroyAPIView):
    queryset = Section.objects.all()
    serializer_class = SectionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Section.objects.filter(school=self.request.user)
    

# -------------------- STUDENT --------------------

class AddStudentView(generics.CreateAPIView):
    serializer_class = StudentSerializer
    authentication_classes = [HybridAuthentication]
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        user = self.request.user

        # 🔹 ADMIN (SchoolUser)
        if isinstance(user, SchoolUser):
            serializer.save(school=user)

        # 🔹 TEACHER
        elif isinstance(user, Teacher):
            serializer.save(school=user.school)

        else:
            raise PermissionDenied("Invalid user")



# class GetStudentsView(generics.ListAPIView):
#     """
#     API view to list all Students belonging to the logged-in school.
#     """
#     serializer_class = StudentSerializer
#     permission_classes = [permissions.IsAuthenticated]

#     def get_queryset(self):
#         # Filter students to only show those associated with the logged-in school
#         return Student.objects.filter(school=self.request.user)
    
class GetStudentsView(generics.ListAPIView):
    serializer_class = StudentSerializer
    permission_classes = [permissions.IsAuthenticated]  # keep this if school admin uses session/token

    def get_queryset(self):
        # If the request has a teacher token, serve teacher-specific students
        teacher = get_teacher_from_request(self.request)
        if teacher:
            # restrict by teacher.school and teacher.assigned_classes
            assigned_classes = teacher.assigned_classes.all()
            # if teacher has no assigned_classes, maybe teacher uses grade field:
            if assigned_classes.exists():
                return Student.objects.filter(
                    school=teacher.school,
                    school_class__in=assigned_classes
                ).order_by("-created_on")
            else:
                # fallback: maybe teacher.grade maps to Student.grade string
                if teacher.grade:
                    return Student.objects.filter(
                        school=teacher.school,
                        grade=teacher.grade
                    ).order_by("-created_on")
                # if nothing assigned, return empty queryset
                return Student.objects.none()

        # else: normal school user -> show entire school's students
        return Student.objects.filter(school=self.request.user)
    

class GetStudentByIdView(APIView):
    authentication_classes = [HybridAuthentication]
    permission_classes = []   # manual permission

    def get(self, request, pk):

        user = request.user

        # =========================
        # 1️⃣ STUDENT LOGIN
        # =========================
        if hasattr(user, "login_email") and user.__class__.__name__ == "Student":
            if user.id != pk:
                raise PermissionDenied("You can only view your own profile.")
            return Response(StudentSerializer(user).data)

        # =========================
        # 2️⃣ TEACHER LOGIN
        # =========================
        if hasattr(user, "assigned_classes"):
            try:
                student = Student.objects.get(
                    id=pk,
                    school=user.school
                )
            except Student.DoesNotExist:
                raise NotFound("Student not found")

            return Response(StudentSerializer(student).data)

        # =========================
        # 3️⃣ ADMIN LOGIN
        # =========================
        if user and user.is_authenticated:
            try:
                student = Student.objects.get(
                    id=pk,
                    school=user
                )
            except Student.DoesNotExist:
                raise NotFound("Student not found")

            return Response(StudentSerializer(student).data)

        # =========================
        # 4️⃣ NO AUTH
        # =========================
        raise PermissionDenied("Authentication required")





class UpdateStudentView(generics.UpdateAPIView):
    """
    API view to update an existing Student (identified by pk).
    Ensures only students belonging to the logged-in school can be updated.
    """
    serializer_class = StudentSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'pk' # Primary key is the default lookup field

    def get_queryset(self):
        # Ensure the student to be updated belongs to the logged-in school
        return Student.objects.filter(school=self.request.user)


class DeleteStudentView(generics.DestroyAPIView):
    """
    API view to delete an existing Student (identified by pk).
    Ensures only students belonging to the logged-in school can be deleted.
    """
    serializer_class = StudentSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'pk'

    def get_queryset(self):
        # Ensure the student to be deleted belongs to the logged-in school
        return Student.objects.filter(school=self.request.user) 


# -------------------- TEACHER --------------------
class AddTeacherView(generics.CreateAPIView):
    serializer_class = TeacherSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        # assign the authenticated school user
        serializer.save(school=self.request.user)


class GetTeachersView(APIView):
    authentication_classes = [HybridAuthentication]
    permission_classes = []

    def get(self, request):

        user = request.user

        # ✅ TEACHER LOGIN
        teacher = get_teacher_from_request(request)
        if teacher:
            return Response(
                TeacherSerializer(teacher).data,
                status=status.HTTP_200_OK
            )

        # ✅ ADMIN LOGIN
        if user and user.is_authenticated:
            teachers = Teacher.objects.filter(school=user)
            return Response(TeacherSerializer(teachers, many=True).data)

        raise PermissionDenied("Authentication required")

class TeacherStudentsView(generics.ListAPIView):
    serializer_class = StudentSerializer
    authentication_classes = [NoAuthentication]
    permission_classes = []

    def get_queryset(self):
        teacher = get_teacher_from_request(self.request)

        if not teacher:
            raise PermissionDenied("Teacher authentication required")

        # teacher ka school
        qs = Student.objects.filter(school=teacher.school)

        # teacher ko jo classes assign hain
        assigned_classes = teacher.assigned_classes.all()

        if assigned_classes.exists():
            qs = qs.filter(school_class__in=assigned_classes)

        # optional fallback: grade based
        elif teacher.grade:
            qs = qs.filter(grade=teacher.grade)

        return qs.order_by("-created_on")
    
    
class UpdateTeacherView(generics.UpdateAPIView):
    serializer_class = TeacherSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'pk'

    def get_queryset(self):
        return Teacher.objects.filter(school=self.request.user)


class DeleteTeacherView(generics.DestroyAPIView):
    serializer_class = TeacherSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'pk'

    def get_queryset(self):
        return Teacher.objects.filter(school=self.request.user)       
    


# --------------------------------------------------------
#   STUDENT RESULT  (LIST + CREATE)
# --------------------------------------------------------
class StudentResultListCreateView(generics.ListCreateAPIView):
    """
    GET  /student/student-result/<student_id>/
        → List ALL exam results for this student.

    POST /student/student-result/<student_id>/
        → Add a new exam result for this student.
    """
    serializer_class = StudentResultSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_student(self):
        """
        Fetch student and ensure the logged-in school owns this student.
        Same logic as your existing Student views.
        """
        student_id = self.kwargs.get("student_id")

        try:
            student = Student.objects.get(pk=student_id)
        except Student.DoesNotExist:
            raise NotFound("Student not found")

        # Enforce school-level data isolation
        if student.school != self.request.user:
            raise PermissionDenied("You do not have permission for this student.")

        return student

    def get_queryset(self):
        """
        Return all results that belong to the student.
        """
        student = self.get_student()
        return StudentResult.objects.filter(student=student).order_by("-created_on")

    def perform_create(self, serializer):
        """
        Save the exam result for this student.
        StudentResultSerializer will calculate totals automatically.
        """
        student = self.get_student()
        serializer.save(student=student)


class RecitationLogCreateView(generics.CreateAPIView):
    serializer_class = RecitationLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        student_id = self.kwargs.get("student_id")
        student = Student.objects.get(id=student_id)

        # School security check
        if student.school != self.request.user:
            raise PermissionDenied("Not allowed.")

        serializer.save(student=student)

class RecitationLogListView(generics.ListAPIView):
    serializer_class = RecitationLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        student_id = self.kwargs.get("student_id")
        student = Student.objects.get(id=student_id)

        if student.school != self.request.user:
            raise PermissionDenied("Not allowed.")

        return RecitationLog.objects.filter(student=student).order_by("-assigned_date")



class RecitationStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, student_id):
        student = Student.objects.get(id=student_id)

        if student.school != request.user:
            raise PermissionDenied("Not allowed.")

        today = date.today()
        week_start = today - timedelta(days=today.weekday())

        qs = RecitationLog.objects.filter(student=student)

        today_minutes = qs.filter(date=today).aggregate(total=Sum("minutes"))["total"] or 0
        weekly_minutes = qs.filter(date__gte=week_start).aggregate(total=Sum("minutes"))["total"] or 0
        avg_quality = qs.aggregate(avg=Avg("quality"))["avg"]

        # streak calculation
        streak = 0
        d = today
        while qs.filter(date=d).exists():
            streak += 1
            d -= timedelta(days=1)

        return Response({
            "todayMinutes": today_minutes,
            "weeklyTotal": weekly_minutes,
            "currentStreak": streak,
            "averageQuality": avg_quality or "good",
            "dailyGoal": 60,
        })
    
class RecitationLogUpdateView(generics.UpdateAPIView):
    serializer_class = RecitationLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = RecitationLog.objects.all()


class RecitationLogDeleteView(generics.DestroyAPIView):
    serializer_class = RecitationLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = RecitationLog.objects.all()


class RecitationProgressSummaryView(generics.GenericAPIView):    
    authentication_classes = [NoAuthentication]   # 🔥 FIX
    permission_classes = []                        # 🔥 FIX
    serializer_class = ProgressSummarySerializer

    def get(self, request, student_id):
        try:
            student = Student.objects.get(id=student_id)
        except Student.DoesNotExist:
            return Response({"error": "Student not found"}, status=404)

        logs = RecitationLog.objects.filter(student=student)

        today = datetime.today().date()

        # ------------------ Today Minutes ------------------
        today_minutes = logs.filter(assigned_date=today).aggregate(
            total=Sum("expected_minutes")
        )["total"] or 0

        # ------------------ Weekly Minutes -----------------
        start_week = today - timedelta(days=today.weekday())
        end_week = start_week + timedelta(days=6)

        weekly_total = logs.filter(
            assigned_date__range=[start_week, end_week]
        ).aggregate(total=Sum("expected_minutes"))["total"] or 0

        # ------------------ Streak -------------------------
        streak = 0
        pointer = today
        while logs.filter(assigned_date=pointer, memorized_verses__gt=0).exists():
            streak += 1
            pointer -= timedelta(days=1)

        # ------------------ Avg Quality --------------------
        quality_map = {"poor": 1, "average": 2, "good": 3, "excellent": 4}
        reverse_map = {v: k for k, v in quality_map.items()}

        qualities = logs.exclude(quality__isnull=True).values_list("quality", flat=True)

        if qualities:
            score = sum(quality_map[q] for q in qualities) / len(qualities)
            avg_quality = reverse_map[round(score)]
        else:
            avg_quality = "N/A"

        # ------------------ Daily Activity ------------------
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        daily_activity = []
        verses_per_day = []

        for i in range(7):
            d = start_week + timedelta(days=i)
            mins = logs.filter(assigned_date=d).aggregate(total=Sum("expected_minutes"))["total"] or 0
            verses = logs.filter(assigned_date=d).aggregate(total=Sum("memorized_verses"))["total"] or 0

            daily_activity.append({"day": days[i], "minutes": mins})
            verses_per_day.append({"day": days[i], "verses": verses})

        # ------------------ Juzz Progress -------------------
        juzz_progress = []
        for j in range(1, 31):  # Juzz 1–30
            juzz_logs = logs.filter(juz_number=j)

            total_assigned = juzz_logs.aggregate(total=Sum("total_verses"))["total"] or 0
            total_mem = juzz_logs.aggregate(total=Sum("memorized_verses"))["total"] or 0

            pct = 0
            if total_assigned > 0:
                pct = int((total_mem / total_assigned) * 100)

            juzz_progress.append({
                "juz": j,
                "pct": pct,
                "sub": f"Juzz {j}"
            })

        # ------------------ Weekly Breakdown (dynamic) ------
        weekly_breakdown = []
        for w in range(1, 5):
            week_start = today - timedelta(days=today.weekday() + (w-1)*7)
            week_end = week_start + timedelta(days=6)

            week_logs = logs.filter(assigned_date__range=[week_start, week_end])

            memorization = week_logs.aggregate(total=Sum("memorized_verses"))["total"] or 0
            recitation = week_logs.aggregate(total=Sum("expected_minutes"))["total"] or 0
            revision = int(memorization * 0.4)  # Example dynamic logic

            weekly_breakdown.append({
                "week": f"Week {w}",
                "memorization": memorization,
                "recitation": recitation,
                "revision": revision
            })

        # ------------------ Build Response ------------------
        data = {
            "todayMinutes": today_minutes,
            "weeklyTotal": weekly_total,
            "currentStreak": streak,
            "avgQuality": avg_quality,

            "dailyActivity": daily_activity,
            "versesPerDay": verses_per_day,
            "weeklyBreakdown": weekly_breakdown,
            "juzzProgress": juzz_progress,
        }

        serializer = self.get_serializer(data)
        return Response(serializer.data)


# List/Create leaves for a student (use path /student/<student_id>/leaves/ or /student/<student_id>/leaves/apply/)
class StudentLeaveListCreateView(generics.ListCreateAPIView):

    serializer_class = StudentLeaveSerializer
    authentication_classes = [NoAuthentication]   # 🔥 FIX
    permission_classes = []                        # 🔥 FIX
    pagination_class = None    

    def get_queryset(self):
        student_id = self.kwargs.get("student_id")
        return StudentLeave.objects.filter(student_id=student_id).order_by("-applied_on")

    def perform_create(self, serializer):
        student_id = self.kwargs.get("student_id")
        student = get_object_or_404(Student, id=student_id)
        serializer.save(student=student)


# Detail / update / delete a single leave — path /student/leaves/<leave_id>/
class StudentLeaveDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = StudentLeaveSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_url_kwarg = "leave_id"

    def get_queryset(self):
        return StudentLeave.objects.all()


# List attendance for a student
class StudentAttendanceListView(APIView):
    def get(self, request, student_id):
        month_param = request.GET.get("month")  # format: YYYY-MM

        if not month_param:
            month_param = datetime.date.today().strftime("%Y-%m")

        year, month = map(int, month_param.split("-"))

        # उस महीने का attendance filter
        records = StudentAttendance.objects.filter(
            student__id=student_id,
            date__year=year,
            date__month=month
        ).order_by("date")

        data = []
        for rec in records:
            data.append({
                "id": rec.id,
                "date": rec.date,
                "status": rec.status
            })

        return Response(data)


# Update a single attendance record (PATCH)
class StudentAttendanceUpdateView(generics.UpdateAPIView):
    serializer_class = StudentAttendanceSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_url_kwarg = "attendance_id"

    def get_queryset(self):
        return StudentAttendance.objects.all()
    
class BulkAttendanceManageView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    def post(self, request):
        data = request.data
        attendance_date_str = data.get("date")
        student_statuses = data.get("statuses")  # <-- correct

        if not attendance_date_str or not student_statuses:
            return Response({"error": "Date and statuses are required"}, status=400)

        attendance_date = datetime.strptime(attendance_date_str, "%Y-%m-%d").date()

        created_count = 0
        updated_count = 0

        for item in student_statuses:
            student_id = item.get("student")
            new_status = item.get("status")

            if not student_id or not new_status: # 🔥 Ensure status exists
                continue

            if not student_id:
                continue

            try:
                student_obj = Student.objects.get(id=student_id)

                obj, created = StudentAttendance.objects.update_or_create(
                    student=student_obj,
                    date=attendance_date,
                    defaults={"status": new_status}
                )

                if created:
                    created_count += 1
                else:
                    updated_count += 1

            except Student.DoesNotExist:
                continue

        return Response({
            "message": "Attendance saved",
            "created": created_count,
            "updated": updated_count
        })


class AttendanceListView(APIView):
    def get(self, request):
        date = request.GET.get("date")

        qs = StudentAttendance.objects.all()

        if date:
            qs = qs.filter(date=date)

        data = []
        for a in qs:
            data.append({
                "id": a.id,
                "date": a.date,
                "student": a.student.id,
                "student_name": f"{a.student.first_name} {a.student.last_name}",
                "grade": a.student.grade,
                "status": a.status,
            })

        return Response(data)


class TeacherLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            return Response({"detail": "Email and password required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            teacher = Teacher.objects.get(login_email=email)
        except Teacher.DoesNotExist:
            return Response({"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        if not teacher.check_password(password):
            return Response({"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        # create or reuse token
        token, _ = TeacherAuthToken.objects.get_or_create(teacher=teacher)

          # ensure teacher.school exists and has school_id
        school_id = None
        if getattr(teacher, "school", None):
            school_id = getattr(teacher.school, "school_id", None)

        return Response({
            "token": token.key,
            "teacher_id": teacher.id,
            "first_name": teacher.first_name,
            "last_name": teacher.last_name,
            "school_id": school_id,
            "role_id": 2,
        }, status=status.HTTP_200_OK)
    

class StudentLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            return Response({"detail": "Email and password required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = Student.objects.get(login_email=email)
        except Student.DoesNotExist:
            return Response({"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        if not student.check_password(password):
            return Response({"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        # create or reuse token
        token, _ = StudentAuthToken.objects.get_or_create(student=student)

        # ensure student.school exists and has school_id
        school_id = None
        if getattr(student, "school", None):
            school_id = getattr(student.school, "school_id", None)

        return Response({
            "token": token.key,
            "student_id": student.id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "school_id": school_id,
            "role_id": 3,
        }, status=status.HTTP_200_OK)
    

class StudentProfileView(APIView):
    authentication_classes = []   # 🔥 VERY IMPORTANT
    permission_classes = []       # 🔥

    def get(self, request):
        student = get_student_from_request(request)

        if not student:
            return Response(
                {"detail": "Invalid or missing student token"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        serializer = StudentSerializer(student)
        return Response(serializer.data)
    


class GetSubscriptionPlansView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            # Stripe se saare active prices fetch karein aur product details expand karein
            prices = stripe.Price.list(
                active=True,
                expand=['data.product']
            )
            
            plans_data = []
            for price in prices.data:
                plans_data.append({
                    "price_id": price.id,
                    "product_name": price.product.name,
                    "amount": price.unit_amount / 100,  # Stripe cents me deta hai (e.g. 5000 = 50.00)
                    "currency": price.currency.upper(),
                    "interval": price.recurring.interval if price.recurring else "one-time",
                    "description": price.product.description
                })
            
            return Response(plans_data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        

class CreateCheckoutSessionView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        price_id = request.data.get("price_id")
        user_id = request.data.get("user_id")

        # -------------------------------
        # Validation
        # -------------------------------

        if not price_id:
            return Response(
                {"error": "Price ID is required"},
                status=400
            )

        if not user_id:
            return Response(
                {"error": "User ID is required"},
                status=400
            )

        try:

            # -------------------------------
            # Get user
            # -------------------------------

            try:
                user = SchoolUser.objects.get(id=user_id)
            except SchoolUser.DoesNotExist:
                return Response(
                    {"error": "User not found"},
                    status=404
                )

            # -------------------------------
            # Ensure subscription exists
            # -------------------------------

            subscription, created = SchoolSubscription.objects.get_or_create(
                school=user,
                defaults={
                    "status": "pending",
                    "plan_name": "Pending Plan"
                }
            )

            # -------------------------------
            # Create Stripe session
            # -------------------------------

            checkout_session = stripe.checkout.Session.create(

                payment_method_types=["card"],

                line_items=[
                    {
                        "price": price_id,
                        "quantity": 1
                    }
                ],

                mode="subscription",

                # 🔥 IMPORTANT — metadata for VerifyPayment
                metadata={
                    "user_id": str(user.id)
                },

                # -------------------------------
                # URLs
                # -------------------------------

                success_url=(
                    "https://schoolcaddie.com/"
                    "payment-success"
                    "?session_id={CHECKOUT_SESSION_ID}"
                ),

                cancel_url=(
                    "https://schoolcaddie.com/pricing"
                ),

                # Optional but recommended
                customer_email=user.email,

            )

            # -------------------------------
            # Response
            # -------------------------------

            return Response({

                "message": "Checkout session created",

                "session_id": checkout_session.id,

                "checkout_url": checkout_session.url,

                "user_id": user.id

            })

        except stripe.error.StripeError as e:

            print("Stripe Error:", str(e))

            return Response(
                {
                    "error": "Stripe error occurred",
                    "details": str(e)
                },
                status=400
            )

        except Exception as e:

            print("CreateCheckoutSession Error:", str(e))

            return Response(
                {
                    "error": "Failed to create checkout session",
                    "details": str(e)
                },
                status=500
            )




class SuperAdminLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        user = authenticate(email=email, password=password)
        
        if user and user.is_superuser:
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                "token": token.key,
                "email": user.email,
                "role_id": 4,
                "message": "Super Admin Login Successful"
            }, status=status.HTTP_200_OK)
        
        return Response({"detail": "Invalid Super Admin credentials"}, status=status.HTTP_401_UNAUTHORIZED)
    

class SuperAdminDashboardStatsView(APIView):
    permission_classes = [IsAdminUser] # Sirf Django Superusers/Staff ke liye

    def get(self, request):
        return Response({
            "total_schools": SchoolUser.objects.filter(is_superuser=False).count(),
            "total_students": Student.objects.count(),
            "total_teachers": Teacher.objects.count(),
        })

class AllSchoolsListView(generics.ListAPIView):
    permission_classes = [IsAdminUser]
    queryset = SchoolUser.objects.filter(is_superuser=False)
    serializer_class = RegisterSerializer # Aap iske liye naya simple serializer bhi bana sakte hain

class AllTeachersListView(generics.ListAPIView):
    permission_classes = [IsAdminUser]
    queryset = Teacher.objects.all()
    serializer_class = TeacherSerializer

class AllStudentsListView(generics.ListAPIView):
    permission_classes = [IsAdminUser]
    queryset = Student.objects.all()
    serializer_class = StudentSerializer


class SchoolDashboardStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        school = request.user
        
        # 1. Basic Counts
        total_students = Student.objects.filter(school=school).count()
        total_teachers = Teacher.objects.filter(school=school).count()
        total_classes = SchoolClass.objects.filter(school=school).count()

        # 2. Performance Analytics (StudentResult model se)
        # Hum students ke percentage ka average nikal kar categories banayenge
        results = StudentResult.objects.filter(student__school=school)
        
        # Categories calculate karna
        top = results.filter(percentage__gte=80).count()       # 80% se upar
        average = results.filter(percentage__gte=50, percentage__lt=80).count() # 50%-80%
        below_avg = results.filter(percentage__lt=50).count()  # 50% se niche

        data = {
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_classes": total_classes,
            "total_subjects": 0,
            "performance": {
                "top": top,
                "average": average,
                "below_avg": below_avg
            }
        }
        return Response(data)


class TeacherDashboardStatsView(APIView):
    authentication_classes = [NoAuthentication]
    permission_classes = []

    def get(self, request):
        teacher = get_teacher_from_request(request)
        if not teacher:
            return Response(
                {"detail": "Invalid teacher token"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # ✅ Teacher grade (single value)
        teacher_grade = teacher.grade

        # ✅ Students count based on grade
        students_count = Student.objects.filter(
            school=teacher.school,
            grade=teacher_grade
        ).count()

        # ✅ Recitation / task logs based on grade
        recent_logs = RecitationLog.objects.filter(
            student__grade=teacher_grade
        )

        completed = recent_logs.filter(status="completed").count()
        pending = recent_logs.filter(status="pending").count()

        return Response({
            "teacher_info": {
                "name": f"{teacher.first_name} {teacher.last_name}",
                "teacher_id": teacher.teacher_id,
                "grade": teacher_grade,          # 🔥 STRING
                "subjects": teacher.subjects or []
            },
            "stats": {
                "total_students": students_count,
                "completed_tasks": completed,
                "pending_tasks": pending
            }
        }, status=status.HTTP_200_OK)



class ApplyOrUpdateStudentLeaveView(APIView):

    permission_classes = [AllowAny]

    def post(self, request, student_id):

        student = get_object_or_404(Student, id=student_id)

        start_date = request.data.get("start_date")
        end_date = request.data.get("end_date")

        # -----------------------------
        # Check existing leave (only if both dates present)
        # -----------------------------
        existing_leave = None

        if start_date and end_date:
            existing_leave = StudentLeave.objects.filter(
                student=student,
                start_date=start_date,
                end_date=end_date
            ).first()

        # -----------------------------
        # UPDATE
        # -----------------------------
        if existing_leave:

            serializer = StudentLeaveSerializer(
                existing_leave,
                data=request.data,
                partial=True
            )

            if serializer.is_valid():
                serializer.save()

                return Response({
                    "message": "Leave updated successfully",
                    "data": serializer.data
                })

            return Response(serializer.errors, status=400)

        # -----------------------------
        # CREATE
        # -----------------------------
        serializer = StudentLeaveSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(student=student)

            return Response({
                "message": "Leave applied successfully",
                "data": serializer.data
            })

        return Response(serializer.errors, status=400)
class UpdateStudentLeaveStatusView(APIView):

    permission_classes = [AllowAny]

    def patch(self, request, leave_id):

        # -----------------------------
        # Get leave
        # -----------------------------

        leave = get_object_or_404(
            StudentLeave,
            id=leave_id
        )

        status_value = request.data.get("status")

        if not status_value:
            return Response(
                {"error": "Status is required"},
                status=400
            )

        # -----------------------------
        # Validate status
        # -----------------------------

        allowed_status = [
            "pending",
            "approved",
            "rejected"
        ]

        if status_value not in allowed_status:

            return Response(
                {
                    "error":
                    "Invalid status value"
                },
                status=400
            )

        # -----------------------------
        # Update status
        # -----------------------------

        leave.status = status_value

        # Optional remarks
        remarks = request.data.get(
            "remarks"
        )

        if remarks:
            leave.remarks = remarks

        leave.save()

        return Response({

            "message":
            "Leave status updated",

            "leave_id":
            leave.id,

            "status":
            leave.status

        }, status=200)

    
class ClassWiseAttendanceView(APIView):

    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request):

        class_id = request.GET.get("class_id")
        date_param = request.GET.get("date")

        # ----------------------------
        # Default today
        # ----------------------------

        if date_param:

            try:
                selected_date = datetime.strptime(
                    date_param,
                    "%Y-%m-%d"
                ).date()

            except ValueError:

                return Response(
                    {
                        "error":
                        "Invalid date format. Use YYYY-MM-DD"
                    },
                    status=400
                )

        else:

            selected_date = timezone.now().date()

        # ----------------------------
        # Filter classes
        # ----------------------------

        classes = SchoolClass.objects.all()

        if class_id:

            classes = classes.filter(
                id=class_id
            )

        result = []

        # ----------------------------
        # Loop classes
        # ----------------------------

        for cls in classes:

            students = Student.objects.filter(
                school_class=cls
            )

            total_students = students.count()

            attendance_records = StudentAttendance.objects.filter(
                student__in=students,
                date=selected_date
            )

            present = attendance_records.filter(
                status="present"
            ).count()

            absent = attendance_records.filter(
                status="absent"
            ).count()

            tardy = attendance_records.filter(
                status="tardy"
            ).count()

            result.append({

                "class_id": cls.id,

                "class_name": cls.name,

                "date": selected_date,

                "total_students": total_students,

                "present": present,

                "absent": absent,

                "tardy": tardy

            })

        return Response(result)



class StudentAttendanceHistoryView(APIView):

    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, student_id):

        quarter = request.GET.get("quarter")

        records = StudentAttendance.objects.filter(
            student_id=student_id
        ).order_by("-date")

        # ----------------------------
        # Quarter filter
        # ----------------------------

        if quarter:

            year = timezone.now().year

            if quarter == "Q1":

                start = date(year, 1, 1)
                end = date(year, 3, 31)

            elif quarter == "Q2":

                start = date(year, 4, 1)
                end = date(year, 6, 30)

            elif quarter == "Q3":

                start = date(year, 7, 1)
                end = date(year, 9, 30)

            elif quarter == "Q4":

                start = date(year, 10, 1)
                end = date(year, 12, 31)

            else:

                return Response(
                    {
                        "error":
                        "Invalid quarter"
                    },
                    status=400
                )

            records = records.filter(
                date__range=[start, end]
            )

        data = []

        for rec in records:

            data.append({

                "id": rec.id,

                "date": rec.date,

                "class": rec.student.school_class.name,

                "code": rec.status,

                "description": rec.status.capitalize(),

                "comment": ""

            })

        return Response(data)


class WeeklyAttendanceView(APIView):

    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, class_id):

        today = timezone.now().date()

        start_week = today - timedelta(
            days=today.weekday()
        )

        end_week = start_week + timedelta(
            days=6
        )

        students = Student.objects.filter(
            school_class_id=class_id
        )

        data = []

        for student in students:

            records = StudentAttendance.objects.filter(
                student=student,
                date__range=[start_week, end_week]
            )

            days = []

            for i in range(7):

                d = start_week + timedelta(
                    days=i
                )

                rec = records.filter(
                    date=d
                ).first()

                days.append(

                    rec.status if rec else "N/A"

                )

            data.append({

                "student_id": student.id,

                "student_name":
                f"{student.first_name} {student.last_name}",

                "attendance": days

            })

        return Response(data)                    

class TeacherTimeTableView(APIView):

    authentication_classes = [HybridAuthentication]
    permission_classes = []

    def get(self, request):

        teacher = get_teacher_from_request(
            request
        )

        if not teacher:

            raise PermissionDenied(
                "Teacher login required"
            )

        routines = ClassRoutine.objects.filter(
            teacher=teacher
        )

        serializer = ClassRoutineSerializer(
            routines,
            many=True
        )

        return Response(serializer.data)



class ClassRoutineCreateView(generics.CreateAPIView):

    serializer_class = ClassRoutineSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):

        user = self.request.user

        if not isinstance(user, SchoolUser):

            raise PermissionDenied(
                "Only admin can create timetable"
            )

        serializer.save()

        
                
class StudentTimeTableView(APIView):

    authentication_classes = [NoAuthentication]
    permission_classes = []

    def get(self, request):

        # 🔹 Same pattern as StudentProfileView
        student = get_student_from_request(
            request
        )

        if not student:

            return Response(
                {
                    "detail":
                    "Invalid or missing student token"
                },
                status=401
            )

        # 🔹 Safety check (optional but recommended)
        if not student.school_class:

            return Response(
                {
                    "detail":
                    "Student class not assigned"
                },
                status=400
            )

        routines = ClassRoutine.objects.filter(
            school_class=student.school_class
        )

        serializer = ClassRoutineSerializer(
            routines,
            many=True
        )

        return Response(serializer.data)



class ChangePasswordView(APIView):
    authentication_classes = [HybridAuthentication]
    permission_classes = []

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        old_password = serializer.validated_data["old_password"]
        new_password = serializer.validated_data["new_password"]

        # =========================
        # 1️⃣ STUDENT
        # =========================
        student = get_student_from_request(request)
        if student:
            if not student.check_password(old_password):
                raise PermissionDenied("Old password is incorrect")

            student.set_password(new_password)
            student.save()

            return Response(
                {"message": "Student password changed successfully"},
                status=status.HTTP_200_OK
            )

        # =========================
        # 2️⃣ TEACHER
        # =========================
        teacher = get_teacher_from_request(request)
        if teacher:
            if not teacher.check_password(old_password):
                raise PermissionDenied("Old password is incorrect")

            teacher.set_password(new_password)
            teacher.save()

            return Response(
                {"message": "Teacher password changed successfully"},
                status=status.HTTP_200_OK
            )

        # =========================
        # 3️⃣ ADMIN (SchoolUser)
        # =========================
        user = request.user
        if user and hasattr(user, "check_password"):
            if not user.check_password(old_password):
                raise PermissionDenied("Old password is incorrect")

            user.set_password(new_password)
            user.save()

            return Response(
                {"message": "Admin password changed successfully"},
                status=status.HTTP_200_OK
            )

        raise PermissionDenied("Authentication failed")         



class SchoolProfileDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = SchoolProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        # GET call par agar profile nahi hai toh create karega, 
        # isse frontend par "None" ki error nahi aayegi.
        obj, created = SchoolProfile.objects.get_or_create(school_user=self.request.user)
        return obj

    def post(self, request, *args, **kwargs):
        # Agar aapko specifically POST method hi chahiye register form ke liye:
        profile = self.get_object()
        serializer = self.get_serializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save(school_user=self.request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def perform_update(self, serializer):
        # PUT/PATCH call ke liye
        serializer.save(school_user=self.request.user)    


class SchoolProfilePublicView(APIView):
    """
    Allow Students and Teachers to GET the school branding and contact info.
    No POST/PUT allowed here.
    """
    authentication_classes = [HybridAuthentication] # Using your custom auth
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        school = None

        # 1. Check if user is a Student
        if hasattr(user, "is_student") and user.is_student:
            school = user.school
        
        # 2. Check if user is a Teacher
        elif hasattr(user, "is_teacher") and user.is_teacher:
            school = user.school
            
        # 3. Fallback for Admin
        elif isinstance(user, SchoolUser):
            school = user

        if not school:
            return Response({"detail": "School context not found"}, status=404)

        # Get the profile record
        profile, created = SchoolProfile.objects.get_or_create(school_user=school)
        serializer = SchoolProfileSerializer(profile)
        
        return Response(serializer.data)

class ChatMessageView(APIView):
    authentication_classes = [HybridAuthentication]
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Get chat history between a specific teacher and student.
        Params: ?teacher_id=1&student_id=5"""
        t_id = request.query_params.get('teacher_id')
        s_id = request.query_params.get('student_id')
        
        if not t_id or not s_id:
            return Response({"error": "teacher_id and student_id are required"}, status=400)
        
        # Fetch messages between these two specific people
        messages = Communication.objects.filter(
            teacher_id=t_id, 
            student_id=s_id
        ).order_by('created_at')
        
        # Mark as read if the recipient is opening the chat
        user = request.user
        if hasattr(user, 'is_teacher'):
            messages.filter(sender_type='student', is_read=False).update(is_read=True)
        elif hasattr(user, 'is_student'):
            messages.filter(sender_type='teacher', is_read=False).update(is_read=True)
        
        serializer = CommunicationSerializer(messages, many=True)
        return Response(serializer.data)
    
    def post(self, request):
        """Send a new message.
        Body: { "teacher": 1, "student": 5, "message": "Hello" }"""
        user = request.user
        data = request.data.copy()
        
        # Automatic Sender Identification
        if hasattr(user, 'is_teacher'):
            data['sender_type'] = 'teacher'
            data['teacher'] = user.id
        elif hasattr(user, 'is_student'):
            data['sender_type'] = 'student'
            data['student'] = user.id
        else:
            return Response({"error": "Only Teachers and Students can chat"}, status=403)
        
        serializer = CommunicationSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)


class ChatInboxView(APIView):
    authentication_classes = [HybridAuthentication]
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        
        if hasattr(user, 'is_teacher'):
            # Get teacher's assigned grade
            teacher = Teacher.objects.get(id=user.id)
            teacher_grade = teacher.grade
            
            # Normalize grade for comparison (remove "Class " prefix, spaces, etc.)
            if teacher_grade:
                # Extract just the number/grade level
                # Handles: "5", "Class 5", "Grade 5", "5th", etc.
                teacher_grade_normalized = ''.join(filter(str.isalnum, str(teacher_grade)))
                
                # Return students whose grade matches (with normalization)
                students = Student.objects.filter(status='Active')
                
                # Filter students by matching grade
                filtered_students = []
                for student in students:
                    if student.grade:
                        student_grade_normalized = ''.join(filter(str.isalnum, str(student.grade)))
                        # Compare normalized grades (case-insensitive)
                        if teacher_grade_normalized.lower() == student_grade_normalized.lower():
                            filtered_students.append(student.id)
                
                students = Student.objects.filter(
                    id__in=filtered_students,
                    status='Active'
                ).order_by('first_name', 'last_name')
            else:
                # If teacher has no grade assigned, return empty list
                students = Student.objects.none()
            
            data = StudentSerializer(students, many=True).data
            
        elif hasattr(user, 'is_student'):
            # Get student's grade
            student = Student.objects.get(id=user.id)
            student_grade = student.grade
            
            # Normalize grade for comparison
            if student_grade:
                # Extract just the number/grade level
                student_grade_normalized = ''.join(filter(str.isalnum, str(student_grade)))
                
                # Return teachers whose grade matches (with normalization)
                teachers = Teacher.objects.filter(status='Active')
                
                # Filter teachers by matching grade
                filtered_teachers = []
                for teacher in teachers:
                    if teacher.grade:
                        teacher_grade_normalized = ''.join(filter(str.isalnum, str(teacher.grade)))
                        # Compare normalized grades (case-insensitive)
                        if student_grade_normalized.lower() == teacher_grade_normalized.lower():
                            filtered_teachers.append(teacher.id)
                
                teachers = Teacher.objects.filter(
                    id__in=filtered_teachers,
                    status='Active'
                ).order_by('first_name', 'last_name')
            else:
                # If student has no grade assigned, return empty list
                teachers = Teacher.objects.none()
            
            data = TeacherSerializer(teachers, many=True).data
        else:
            return Response({"error": "User must be a teacher or student"}, status=403)
        
        return Response(data)


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        
        # Search in all three potential user models
        user = (SchoolUser.objects.filter(email=email).first() or 
                Teacher.objects.filter(login_email=email).first() or 
                Student.objects.filter(login_email=email).first())

        if user:
            # Create Token and UID
            token = default_token_generator.make_token(user)
            uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
            
            # frontend_url should be where your React/Flutter app handles the reset form
            reset_url = f"https://schoolcaddie.com/reset-password/{uidb64}/{token}/"
            
            message = f"Click the link below to reset your password:\n\n{reset_url}"
            
            try:
                send_mail(
                    'Password Reset Request',
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [email],
                    fail_silently=False,
                )
            except Exception as e:
                return Response({"error": "Email could not be sent"}, status=500)

        # We return 200 even if user doesn't exist for security (prevents email harvesting)
        return Response({"message": "If an account exists with this email, a reset link has been sent."}, status=200)

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        uidb64 = serializer.validated_data['uidb64']
        token = serializer.validated_data['token']
        new_password = serializer.validated_data['new_password']

        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            # Again, search across models
            user = (SchoolUser.objects.filter(pk=uid).first() or 
                    Teacher.objects.filter(pk=uid).first() or 
                    Student.objects.filter(pk=uid).first())
            
            if user and default_token_generator.check_token(user, token):
                user.set_password(new_password)
                user.save()
                return Response({"message": "Password reset successful"}, status=200)
            else:
                return Response({"error": "Invalid or expired token"}, status=400)
                
        except Exception:
            return Response({"error": "Invalid request"}, status=400)