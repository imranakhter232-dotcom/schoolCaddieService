from django.urls import path
from .views import *

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    
    # Classes
    path('add-class/', AddSchoolClassView.as_view(), name='add-class'),
    path('get-classes/', GetSchoolClassesView.as_view(), name='get-classes'),
    path('update-class/<int:pk>/', UpdateSchoolClassView.as_view(), name='update-class'),
    path('delete-class/<int:pk>/', DeleteSchoolClassView.as_view(), name='delete-class'),

    # Subjects
    path('subjects/', SubjectListCreateView.as_view(), name='subjects'),
    
    # Routine
    path('class-routine/', ClassRoutineView.as_view(), name='class-routine'),
    
    # Communication
    path('messages/', ChatMessagesView.as_view(), name='messages'),

    path('get-student-teachers/', GetStudentTeachersView.as_view(), name='get-student-teachers'),
    
    # Exams
    path('exams/', ExaminationView.as_view(), name='exams'),
    path('exam-schedule/', ExamScheduleView.as_view(), name='exam-schedule'),

    # Sections
    path('add-section/', AddSectionView.as_view(), name='add-section'),
    path('get-sections/', GetSectionsView.as_view(), name='get-sections'),
    path('update-section/<int:pk>/', UpdateSectionView.as_view(), name='update-section'),
    path('delete-section/<int:pk>/', DeleteSectionView.as_view(), name='delete-section'),

    path('teacher/login/', TeacherLoginView.as_view(), name='teacher-login'),

    path("teacher/students/", TeacherStudentsView.as_view(), name="teacher-students"),


    # Students
    path('add-student/', AddStudentView.as_view(), name='add-student'),
    path('get-students/', GetStudentsView.as_view(), name='get-students'),
    path('get-student/<int:pk>/', GetStudentByIdView.as_view(), name='get-student-by-id'),
    path('update-student/<int:pk>/', UpdateStudentView.as_view(), name='update-student'),
    path('delete-student/<int:pk>/', DeleteStudentView.as_view(), name='delete-student'),

    #Teacher
    path('add-teacher/', AddTeacherView.as_view(), name='add-teacher'),
    path('get-teachers/', GetTeachersView.as_view(), name='get-teachers'),
    path('update-teacher/<int:pk>/', UpdateTeacherView.as_view(), name='update-teacher'),
    path('delete-teacher/<int:pk>/', DeleteTeacherView.as_view(), name='delete-teacher'),

    #studentResult
    path('student-result/<int:student_id>/', StudentResultListCreateView.as_view(), name='student-result'),

    #recitation
    path("recitation/<int:student_id>/", RecitationLogListView.as_view()),
    path("recitation/<int:student_id>/add/", RecitationLogCreateView.as_view()),
    path("recitation/<int:student_id>/stats/", RecitationStatsView.as_view()),
    path("recitation/update/<int:pk>/", RecitationLogUpdateView.as_view()),
    path("recitation/delete/<int:pk>/", RecitationLogDeleteView.as_view()),

    path("recitation/<int:student_id>/progress-summary/", RecitationProgressSummaryView.as_view()),

    path("student/<int:student_id>/leaves/", StudentLeaveListCreateView.as_view(), name="student-leaves-list"),
    path("student/<int:student_id>/leaves/apply/", StudentLeaveListCreateView.as_view(), name="student-leaves-apply"),
    # delete/update single leave
    path("student/leaves/<int:leave_id>/", StudentLeaveDetailView.as_view(), name="student-leave-detail"),
    # attendance list
    path("student/<int:student_id>/attendance/", StudentAttendanceListView.as_view(), name="student-attendance-list"),
    # update attendance item
    path("student/<int:student_id>/attendance/<int:attendance_id>/", StudentAttendanceUpdateView.as_view(), name="student-attendance-update"),

    path("attendance/bulk-manage/", BulkAttendanceManageView.as_view(), name="bulk-attendance-manage"),
    path("attendance/list/", AttendanceListView.as_view()),

    path('student/login/', StudentLoginView.as_view(), name='student-login'),

    path("student/me/", StudentProfileView.as_view(), name="student-profile"),

    path('payments/get-plans/', GetSubscriptionPlansView.as_view(), name='get-plans'),
    path('payments/create-checkout-session/', CreateCheckoutSessionView.as_view(), name='create-checkout-session'),

   # Super Admin Auth
    path('superadmin/login/', SuperAdminLoginView.as_view(), name='super-admin-login'),
    
    # Super Admin Data
    path('superadmin/stats/', SuperAdminDashboardStatsView.as_view(), name='super-admin-stats'),
    path('superadmin/all-schools/', AllSchoolsListView.as_view(), name='all-schools'),
    path('superadmin/all-teachers/', AllTeachersListView.as_view(), name='all-teachers'),
    path('superadmin/all-students/', AllStudentsListView.as_view(), name='all-students'),

    path('school/dashboard-stats/', SchoolDashboardStatsView.as_view(), name='school-stats'),
    path('teacher/dashboard-stats/', TeacherDashboardStatsView.as_view(), name='teacher-stats'),
    # path('student/dashboard-stats/', StudentDashboardStatsView.as_view(), name='student-dashboard-stats'),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),

    path(
    'payments/verify-payment/',
    VerifyPaymentView.as_view(),
    name='verify-payment'
    ),


    path(
        "student/<int:student_id>/leave/apply-or-update/",
        ApplyOrUpdateStudentLeaveView.as_view(),
    ),

    path(
        "student/leaves/<int:leave_id>/status/",
        UpdateStudentLeaveStatusView.as_view(),
        name="update-leave-status"
    ),

    path(
        "attendance/class-wise/",
        ClassWiseAttendanceView.as_view(),
        name="class-wise-attendance"
    ),

    path(
        "attendance/student/<int:student_id>/history/",
        StudentAttendanceHistoryView.as_view(),
        name="student-attendance-history"
    ),


    path(
        "attendance/class/<int:class_id>/weekly/",
        WeeklyAttendanceView.as_view(),
    ),

    path(
        "timetable/create/",
        ClassRoutineCreateView.as_view(),
    ),


    path(
        "teacher/timetable/",
        TeacherTimeTableView.as_view(),
    ),

    
    path(
        "student/timetable/",
        StudentTimeTableView.as_view(),
        name="student-timetable"
    ),

    path('school/profile/', SchoolProfileDetailView.as_view(), name='school-profile-detail'),
    path('school/info/', SchoolProfilePublicView.as_view(), name='school-public-info'),

    path('chat/messages/', ChatMessageView.as_view(), name='chat-messages'),
    
    # List of people you have chatted with (Inbox)
    path('chat/inbox/', ChatInboxView.as_view(), name='chat-inbox'),


    path('auth/forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('auth/reset-password/', ResetPasswordView.as_view(), name='reset-password'),

]